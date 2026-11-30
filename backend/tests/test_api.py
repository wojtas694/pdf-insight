"""Testy endpointów HTTP z atrapą analizatora (bez wywołań OpenAI)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.amounts import resolve_amounts
from app.analyzer import AnalysisError
from app.config import Settings
from app.main import create_app, get_analyzer, get_page_reader
from app.ocr import PageReader
from app.pdf_reader import ExtractedPdf
from app.schemas import AnalysisResult, DocumentAnalysis, DocumentInfo
from tests.helpers import SCAN, make_pdf, valid_analysis

ORIGIN = "https://example.github.io"


class FakeAnalyzer:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    async def analyze(self, pdf: ExtractedPdf, file_name: str) -> AnalysisResult:
        if self.fail:
            raise AnalysisError("zła odpowiedź")
        a = DocumentAnalysis.model_validate(valid_analysis())
        return AnalysisResult(
            document=DocumentInfo(fileName=file_name, pages=pdf.pages, **a.document.model_dump()),
            summary=a.summary,
            keyPoints=a.keyPoints,
            entities=a.entities,
            amounts=resolve_amounts(a.amounts),
            dates=a.dates,
            keywords=a.keywords,
        )


def build_client(
    analyzer: FakeAnalyzer | None = None,
    rate_limit_per_ip: int = 10,
    page_reader: PageReader | None = None,
    trust_proxy_headers: bool = False,
) -> TestClient:
    # _env_file=None: testy nie czytają lokalnego .env (np. prawdziwego klucza API)
    settings = Settings(
        _env_file=None,
        allowed_origins=ORIGIN,
        max_file_mb=1,
        rate_limit_per_ip=rate_limit_per_ip,
        trust_proxy_headers=trust_proxy_headers,
    )
    app = create_app(settings)
    app.dependency_overrides[get_analyzer] = lambda: analyzer or FakeAnalyzer()
    # OCR też podmieniamy – testy nigdy nie wołają prawdziwego OpenAI
    app.dependency_overrides[get_page_reader] = lambda: page_reader
    return TestClient(app)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with build_client() as c:
        yield c


PDF_BYTES = make_pdf(["Service agreement between ACME and Example. Fee 12500 PLN."])


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_analyze_returns_schema_compliant_result(client: TestClient) -> None:
    response = client.post("/api/analyze", files={"file": ("umowa.pdf", PDF_BYTES)})
    assert response.status_code == 200
    body = response.json()
    AnalysisResult.model_validate(body)
    assert body["document"]["fileName"] == "umowa.pdf"
    assert body["document"]["pages"] == 1


def test_rejects_non_pdf_extension(client: TestClient) -> None:
    response = client.post("/api/analyze", files={"file": ("a.txt", b"hello")})
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "not_pdf"


def test_rejects_fake_pdf_by_signature(client: TestClient) -> None:
    response = client.post("/api/analyze", files={"file": ("a.pdf", b"not really a pdf")})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "not_pdf"


def test_rejects_too_large_file(client: TestClient) -> None:
    big = b"%PDF-" + b"0" * (2 * 1024 * 1024)
    response = client.post("/api/analyze", files={"file": ("big.pdf", big)})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_missing_file_gives_polish_message(client: TestClient) -> None:
    response = client.post("/api/analyze", data={"x": "y"})
    assert response.status_code == 422
    assert "PDF" in response.json()["error"]["message"]


def test_invalid_ai_response_maps_to_502() -> None:
    with build_client(FakeAnalyzer(fail=True)) as c:
        response = c.post("/api/analyze", files={"file": ("a.pdf", PDF_BYTES)})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "invalid_ai_response"


def test_rate_limit_per_ip() -> None:
    with build_client(rate_limit_per_ip=2) as c:
        codes = [
            c.post("/api/analyze", files={"file": ("a.pdf", PDF_BYTES)}).status_code
            for _ in range(3)
        ]
    assert codes == [200, 200, 429]


def test_cors_allows_only_configured_origin(client: TestClient) -> None:
    allowed = client.get("/health", headers={"Origin": ORIGIN})
    other = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert allowed.headers.get("access-control-allow-origin") == ORIGIN
    assert "access-control-allow-origin" not in other.headers


class FakePageReader:
    async def read_page(self, image: bytes, page_number: int) -> str:
        return "Aneks nr 1: abonament 13100 PLN"


def test_scanned_page_is_read_by_ocr_and_reported_in_headers() -> None:
    data = make_pdf(["Service agreement between ACME and Example.", SCAN])
    with build_client(page_reader=FakePageReader()) as c:
        response = c.post("/api/analyze", files={"file": ("umowa.pdf", data)})
    assert response.status_code == 200
    assert "meta" not in response.json()  # treść = dokładnie format z briefu
    assert response.headers["X-Ocr-Pages"] == "2"
    assert response.headers["X-Unread-Pages"] == ""
    assert response.headers["X-Truncated"] == "false"


def test_browser_can_read_processing_headers(client: TestClient) -> None:
    # CORS musi jawnie udostępnić nagłówki, inaczej frontend z innej domeny ich nie odczyta
    response = client.post(
        "/api/analyze", files={"file": ("umowa.pdf", PDF_BYTES)}, headers={"Origin": ORIGIN}
    )
    exposed = response.headers["access-control-expose-headers"].lower()
    assert {"x-truncated", "x-ocr-pages", "x-unread-pages"} <= set(exposed.split(", "))


def post_as(c: TestClient, ip: str) -> int:
    headers = {"True-Client-IP": ip}
    files = {"file": ("a.txt", b"x")}  # 415 – limit liczy żądanie, bez wywołania AI
    return c.post("/api/analyze", files=files, headers=headers).status_code


def test_behind_proxy_rate_limit_uses_true_client_ip() -> None:
    with build_client(rate_limit_per_ip=1, trust_proxy_headers=True) as c:
        assert post_as(c, "1.1.1.1") == 415
        assert post_as(c, "1.1.1.1") == 429  # ten sam użytkownik
        assert post_as(c, "2.2.2.2") == 415  # inny użytkownik ma własny limit


def test_without_proxy_client_cannot_bypass_limit_with_header() -> None:
    with build_client(rate_limit_per_ip=1) as c:
        assert post_as(c, "1.1.1.1") == 415
        assert post_as(c, "2.2.2.2") == 429  # podrobiony nagłówek jest ignorowany
