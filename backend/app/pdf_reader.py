"""Ekstrakcja tekstu z PDF (pypdf) z walidacją pliku."""

import logging
import re
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import DependencyError, PdfReadError

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"
MIN_TEXT_CHARS = 20


@dataclass(frozen=True)
class ExtractedPdf:
    text: str
    pages: int
    truncated: bool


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


def extract_text(data: bytes, max_chars: int) -> ExtractedPdf:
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

    parts: list[str] = []
    total = 0
    truncated = False
    for index, page in enumerate(reader.pages):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:  # pojedyncza uszkodzona strona nie przerywa całości
            logger.info("Pominięto stronę %d: %s", index + 1, exc)
            continue
        parts.append(page_text)
        total += len(page_text)
        if total >= max_chars:
            truncated = index + 1 < page_count  # zostały nieprzeczytane strony
            break

    text = _normalize("\n\n".join(parts))
    if len(text) > max_chars:
        text = text[:max_chars]
        truncated = True

    if len(text) < MIN_TEXT_CHARS:
        raise PdfError(
            "no_text",
            "Dokument nie zawiera warstwy tekstowej (np. jest skanem). "
            "Obsługiwane są pliki PDF z zaznaczalnym tekstem.",
        )

    return ExtractedPdf(text=text, pages=page_count, truncated=truncated)
