"""API PDF Insight (FastAPI).

Endpointy:
- GET  /health        – sprawdzenie stanu (używa go też „budzik” cron-job.org i frontend)
- POST /api/analyze   – przyjmuje plik PDF (multipart, pole „file”), zwraca AnalysisResult
"""

import logging
from functools import lru_cache
from typing import Annotated

import openai
from fastapi import Depends, FastAPI, File, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from app.analyzer import AnalysisError, Analyzer, build_openai_analyzer
from app.config import Settings, get_settings
from app.errors import ApiError, error_response, register_error_handlers
from app.ocr import PageReader, build_openai_page_reader, extract_document
from app.pdf_reader import PdfError
from app.rate_limit import RateLimiter
from app.schemas import AnalysisResult

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("pdf_insight")

ANALYZE_PATH = "/api/analyze"
MULTIPART_OVERHEAD = 64 * 1024  # zapas na nagłówki multipart ponad sam plik

# Informacje o przetwarzaniu wysyłamy w nagłówkach, a nie w JSON – treść odpowiedzi
# ma dokładnie format z briefu. Frontend pokazuje na ich podstawie komunikaty.
TRUNCATED_HEADER = "X-Truncated"  # "true" = przeanalizowano tylko początek dokumentu
OCR_PAGES_HEADER = "X-Ocr-Pages"  # np. "11" lub "3,4" – strony odczytane ze skanu
UNREAD_PAGES_HEADER = "X-Unread-Pages"  # skany, których nie udało się odczytać
INFO_HEADERS = [TRUNCATED_HEADER, OCR_PAGES_HEADER, UNREAD_PAGES_HEADER]


class BodySizeLimitMiddleware:
    """Odrzuca zbyt duże żądania na podstawie Content-Length, ZANIM serwer wczyta ciało."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] == ANALYZE_PATH and scope["method"] == "POST":
            headers = dict(scope["headers"])
            length = headers.get(b"content-length")
            if length is None or not length.isdigit():
                response = error_response(411, "length_required", "Brak nagłówka Content-Length.")
                await response(scope, receive, send)
                return
            if int(length) > self.max_bytes:
                response = error_response(413, "file_too_large", "Plik jest za duży.")
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


CLIENT_IP_HEADERS = ("true-client-ip", "cf-connecting-ip")


def client_ip(request: Request, trust_proxy_headers: bool) -> str:
    """Adres IP użytkownika do limitu żądań."""
    if trust_proxy_headers:
        for header in CLIENT_IP_HEADERS:
            value = request.headers.get(header, "").strip()
            if value:
                return value
    return request.client.host if request.client else "unknown"


@lru_cache
def get_analyzer() -> Analyzer:
    settings = get_settings()
    if settings.openai_api_key is None:
        raise ApiError(503, "not_configured", "Serwer nie jest skonfigurowany (brak klucza API).")
    return build_openai_analyzer(settings)


@lru_cache
def get_page_reader() -> PageReader | None:
    """OCR skanów; None = wyłączony (strony-skany zostaną pominięte)."""
    settings = get_settings()
    if not settings.ocr_enabled or settings.openai_api_key is None:
        return None
    return build_openai_page_reader(settings)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    ip_limiter = RateLimiter(settings.rate_limit_per_ip, settings.rate_limit_window_seconds)
    daily_limiter = RateLimiter(settings.daily_request_limit, 24 * 60 * 60)

    app = FastAPI(title="PDF Insight API", version="1.0.0")
    register_error_handlers(app)

    # Kolejność: ostatnio dodany middleware jest zewnętrzny. CORS jest na zewnątrz,
    # więc także odpowiedzi 411/413 mają nagłówki CORS i frontend może odczytać komunikat.
    app.add_middleware(
        BodySizeLimitMiddleware, max_bytes=settings.max_file_bytes + MULTIPART_OVERHEAD
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=INFO_HEADERS,  # bez tego przeglądarka ukryje je przed frontendem
        max_age=600,
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(ANALYZE_PATH, response_model=AnalysisResult)
    async def analyze(
        request: Request,
        response: Response,
        file: Annotated[UploadFile, File(description="Plik PDF do analizy")],
        analyzer: Annotated[Analyzer, Depends(get_analyzer)],
        page_reader: Annotated[PageReader | None, Depends(get_page_reader)],
    ) -> AnalysisResult:
        # 1. Limity żądań: na adres IP oraz globalny dzienny (ochrona budżetu API)
        retry_after = ip_limiter.hit(client_ip(request, settings.trust_proxy_headers))
        if retry_after is not None:
            raise ApiError(
                429,
                "rate_limited",
                f"Zbyt wiele analiz. Spróbuj ponownie za {int(retry_after) // 60 + 1} min.",
                headers={"Retry-After": str(int(retry_after))},
            )
        if daily_limiter.hit("global") is not None:
            raise ApiError(429, "daily_limit", "Dzienny limit analiz został wyczerpany.")

        # 2. Walidacja pliku: rozszerzenie, rozmiar (sygnaturę %PDF sprawdza extract_text)
        file_name = file.filename or "dokument.pdf"
        if not file_name.lower().endswith(".pdf"):
            raise ApiError(415, "not_pdf", "Obsługiwane są wyłącznie pliki PDF.")
        data = await file.read(settings.max_file_bytes + 1)
        if len(data) > settings.max_file_bytes:
            raise ApiError(
                413, "file_too_large", f"Plik jest za duży (maks. {settings.max_file_mb} MB)."
            )
        if not data:
            raise ApiError(400, "empty_file", "Przesłany plik jest pusty.")

        # 3. Ekstrakcja tekstu: warstwa tekstowa (pypdf), a dla stron-skanów OCR (model wizyjny)
        try:
            pdf = await extract_document(data, settings, page_reader)
        except PdfError as exc:
            raise ApiError(422, exc.code, exc.message) from exc

        # 4. Analiza AI
        try:
            result = await analyzer.analyze(pdf, file_name)
        except AnalysisError as exc:
            raise ApiError(
                502, "invalid_ai_response", "Model AI zwrócił niepoprawne dane. Spróbuj ponownie."
            ) from exc
        except openai.RateLimitError as exc:
            raise ApiError(
                503, "ai_busy", "Usługa AI jest przeciążona. Spróbuj za chwilę."
            ) from exc
        except openai.APITimeoutError as exc:
            raise ApiError(504, "ai_timeout", "Usługa AI nie odpowiedziała na czas.") from exc
        except openai.APIError as exc:
            logger.error("Błąd API OpenAI: %s", exc)
            raise ApiError(502, "ai_error", "Usługa AI jest chwilowo niedostępna.") from exc

        response.headers[TRUNCATED_HEADER] = "true" if pdf.truncated else "false"
        response.headers[OCR_PAGES_HEADER] = ",".join(map(str, pdf.ocr_pages))
        response.headers[UNREAD_PAGES_HEADER] = ",".join(map(str, pdf.unread_pages))

        logger.info(
            "Analiza OK: stron=%d OCR=%s pominięte=%s przycięty=%s",
            result.document.pages,
            pdf.ocr_pages,
            pdf.unread_pages,
            pdf.truncated,
        )
        return result

    return app


app = create_app()
