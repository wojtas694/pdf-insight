"""Wspólne dane i narzędzia testowe."""

from typing import Any

from fpdf import FPDF


def make_pdf(pages: list[str]) -> bytes:
    """Tworzy prawdziwy PDF z warstwą tekstową (czcionka Helvetica – tylko znaki ASCII)."""
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for text in pages:
        pdf.add_page()
        if text:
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
