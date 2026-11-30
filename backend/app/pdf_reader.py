"""Ekstrakcja tekstu z PDF (pypdf) z walidacją pliku i wykrywaniem stron-skanów.

Przebieg:
1. read_pages     – walidacja pliku, tekst każdej strony, wykrycie stron, które są obrazem
                    (skanem) i nie mają warstwy tekstowej,
2. render_pages   – zamiana wskazanych stron na obrazy JPEG (pypdfium2) dla OCR,
3. assemble_text  – złożenie tekstu stron w całość, z tekstem z OCR w miejscu skanów.
Sam OCR (wywołanie modelu) jest w app/ocr.py.
"""

import logging
import re
import threading
from dataclasses import dataclass, field
from io import BytesIO

import pypdfium2 as pdfium
from pypdf import PageObject, PdfReader
from pypdf.errors import DependencyError, PdfReadError

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"
MIN_TEXT_CHARS = 20  # minimum dla całego dokumentu
MIN_PAGE_TEXT_CHARS = 20  # strona z obrazem i mniejszą ilością tekstu = skan
JPEG_QUALITY = 85

# Biblioteka PDFium nie jest bezpieczna wielowątkowo – renderujemy po jednym dokumencie naraz
_PDFIUM_LOCK = threading.Lock()


@dataclass(frozen=True)
class ExtractedPdf:
    text: str
    pages: int
    truncated: bool
    ocr_pages: tuple[int, ...] = ()  # numery stron (od 1) odczytanych przez OCR
    unread_pages: tuple[int, ...] = ()  # skany, których nie udało się odczytać / ponad limit


@dataclass(frozen=True)
class PdfPages:
    """Wynik pierwszego kroku: tekst stron i lista stron do OCR."""

    texts: list[str]  # tekst kolejnych przeczytanych stron ("" dla skanu)
    page_count: int
    truncated: bool
    scanned: list[int] = field(default_factory=list)  # indeksy stron-skanów (od 0)


class PdfError(Exception):
    """Błąd odczytu PDF z komunikatem gotowym do pokazania użytkownikowi."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _normalize(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t\f\v]+", " ", text)  # wielokrotne spacje -> jedna
    text = re.sub(r"\n\s*\n+", "\n\n", text)  # wiele pustych linii -> jedna
    return text.strip()


def _has_images(page: PageObject) -> bool:
    try:
        return len(page.images) > 0  # lista nazw obrazów – bez dekodowania samych obrazów
    except Exception:  # nietypowa struktura strony – traktujemy jak brak obrazów
        return False


def read_pages(data: bytes, max_chars: int) -> PdfPages:
    # Sprawdzamy sygnaturę pliku, a nie tylko rozszerzenie czy nagłówek Content-Type
    if not data.startswith(PDF_MAGIC):
        raise PdfError("not_pdf", "Plik nie jest prawidłowym dokumentem PDF.")

    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted and reader.decrypt("") == 0:
            raise PdfError("encrypted", "Plik PDF jest zabezpieczony hasłem.")
        page_count = len(reader.pages)
    except PdfError:
        raise
    except (PdfReadError, DependencyError, NotImplementedError, ValueError) as exc:
        logger.info("Nie udało się otworzyć PDF: %s", exc)
        raise PdfError(
            "unreadable", "Nie udało się odczytać pliku PDF. Plik może być uszkodzony."
        ) from exc

    texts: list[str] = []
    scanned: list[int] = []
    total = 0
    truncated = False
    for index, page in enumerate(reader.pages):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:  # pojedyncza uszkodzona strona nie przerywa całości
            logger.info("Pominięto stronę %d: %s", index + 1, exc)
            page_text = ""
        # Wyjątek: strona bez tekstu, ale z obrazem -> to skan, odczytamy ją przez OCR
        if len(page_text.strip()) < MIN_PAGE_TEXT_CHARS and _has_images(page):
            scanned.append(index)
            page_text = ""
        texts.append(page_text)
        total += len(page_text)
        if total >= max_chars:
            truncated = index + 1 < page_count  # zostały nieprzeczytane strony
            break

    return PdfPages(texts=texts, page_count=page_count, truncated=truncated, scanned=scanned)


def render_pages(data: bytes, indices: list[int], dpi: int) -> list[bytes]:
    """Renderuje wskazane strony do JPEG – dokładnie tak, jak widzi je człowiek."""
    images: list[bytes] = []
    with _PDFIUM_LOCK:
        document = pdfium.PdfDocument(data)
        try:
            for index in indices:
                bitmap = document[index].render(scale=dpi / 72)  # 72 pkt PDF = 1 cal
                buffer = BytesIO()
                bitmap.to_pil().convert("RGB").save(buffer, "JPEG", quality=JPEG_QUALITY)
                images.append(buffer.getvalue())
        finally:
            document.close()
    return images


def ocr_marker(page_number: int) -> str:
    """Oznaczenie tekstu ze skanu – model wie, że może on zawierać błędy rozpoznawania."""
    return f"[Strona {page_number} – tekst odczytany ze skanu (OCR)]"


def assemble_text(pages: PdfPages, ocr_texts: dict[int, str], max_chars: int) -> ExtractedPdf:
    parts: list[str] = []
    for index, page_text in enumerate(pages.texts):
        if index in ocr_texts:
            parts.append(f"{ocr_marker(index + 1)}\n{ocr_texts[index]}")
        else:
            parts.append(page_text)

    text = _normalize("\n\n".join(parts))
    truncated = pages.truncated
    if len(text) > max_chars:
        text = text[:max_chars]
        truncated = True

    unread = tuple(i + 1 for i in pages.scanned if i not in ocr_texts)
    if len(text) < MIN_TEXT_CHARS:
        if unread:
            raise PdfError(
                "no_text",
                "Dokument jest skanem, a odczytanie tekstu z obrazu nie powiodło się. "
                "Spróbuj ponownie lub prześlij PDF z zaznaczalnym tekstem.",
            )
        raise PdfError("no_text", "Dokument nie zawiera tekstu do analizy.")

    return ExtractedPdf(
        text=text,
        pages=pages.page_count,
        truncated=truncated,
        ocr_pages=tuple(sorted(i + 1 for i in ocr_texts)),
        unread_pages=unread,
    )


def extract_text(data: bytes, max_chars: int) -> ExtractedPdf:
    """Sam odczyt warstwy tekstowej, bez OCR (skany trafiają do unread_pages)."""
    return assemble_text(read_pages(data, max_chars), {}, max_chars)
