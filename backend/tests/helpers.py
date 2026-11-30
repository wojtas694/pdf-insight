"""Wspólne dane i narzędzia testowe."""

from io import BytesIO
from typing import Any

from fpdf import FPDF
from PIL import Image, ImageDraw

SCAN = None  # oznaczenie strony-skanu w make_pdf


def _scan_image() -> BytesIO:
    """Obraz „zeskanowanej” strony: sam obraz, bez warstwy tekstowej."""
    image = Image.new("RGB", (400, 560), "white")
    ImageDraw.Draw(image).rectangle((40, 40, 360, 120), fill="black")
    buffer = BytesIO()
    image.save(buffer, "JPEG")
    buffer.seek(0)
    return buffer


def make_pdf(pages: list[str | None]) -> bytes:
    """Tworzy prawdziwy PDF z warstwą tekstową (czcionka Helvetica – tylko znaki ASCII).

    Strona `SCAN` (None) zawiera wyłącznie obraz – tak wygląda skan w PDF.
    """
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for text in pages:
        pdf.add_page()
        if text is SCAN:
            pdf.image(_scan_image(), x=10, y=10, w=190)
        elif text:
            pdf.multi_cell(0, 8, text)
    return bytes(pdf.output())


def valid_analysis(**overrides: Any) -> dict[str, Any]:
    """Poprawna odpowiedź modelu (DocumentAnalysis) – przykład z briefu."""
    data: dict[str, Any] = {
        "document": {
            "language": "pl",
            "type": "umowa",
            "title": "Umowa serwisowa",
            "date": "2026-09-01",
        },
        "summary": (
            "Umowa określa zasady serwisu. Obowiązuje 12 miesięcy. Wynagrodzenie jest stałe."
        ),
        "keyPoints": ["Okres umowy 12 mies.", "Wynagrodzenie 12 500 PLN", "SLA 24h"],
        "entities": {"organizations": ["Przykład sp. z o.o."], "people": []},
        "amounts": [{"text": "12 500,00 zł", "currency": "PLN", "context": "wynagrodzenie"}],
        "dates": [{"date": "2026-10-01", "context": "termin płatności"}],
        "keywords": ["serwis", "SLA"],
    }
    data.update(overrides)
    return data
