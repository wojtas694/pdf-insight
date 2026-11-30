"""Testy OCR stron-skanów z atrapami (bez wywołań OpenAI)."""

import asyncio
from typing import Any

import pytest
from langchain_core.runnables import RunnableLambda

from app.config import Settings
from app.ocr import LangChainPageReader, extract_document
from app.pdf_reader import PdfError
from app.prompts import OCR_EMPTY
from tests.helpers import SCAN, make_pdf

TEXT_PAGE = "This page has a normal text layer."


class FakeReader:
    """Atrapa OCR: zwraca tekst zależny od numeru strony i zapamiętuje wywołania."""

    def __init__(self, fail_on: set[int] | None = None) -> None:
        self.fail_on = fail_on or set()
        self.calls: list[int] = []

    async def read_page(self, image: bytes, page_number: int) -> str:
        self.calls.append(page_number)
        assert image.startswith(b"\xff\xd8"), "do OCR powinien trafić obraz JPEG"
        if page_number in self.fail_on:
            raise RuntimeError("OCR niedostępny")
        return f"Aneks do umowy, strona {page_number}"


def settings(**overrides: Any) -> Settings:
    return Settings(_env_file=None, ocr_dpi=72, **overrides)


def test_only_scanned_pages_go_to_ocr() -> None:
    reader = FakeReader()
    data = make_pdf([TEXT_PAGE, SCAN, TEXT_PAGE])
    pdf = asyncio.run(extract_document(data, settings(), reader))
    assert reader.calls == [2]  # strony z tekstem czytamy klasycznie
    assert "Aneks do umowy, strona 2" in pdf.text
    assert pdf.ocr_pages == (2,)


def test_fully_scanned_document_is_read_by_ocr() -> None:
    pdf = asyncio.run(extract_document(make_pdf([SCAN, SCAN]), settings(), FakeReader()))
    assert pdf.ocr_pages == (1, 2)
    assert pdf.text.index("strona 1") < pdf.text.index("strona 2")


def test_failed_ocr_page_does_not_break_analysis() -> None:
    reader = FakeReader(fail_on={2})
    pdf = asyncio.run(extract_document(make_pdf([TEXT_PAGE, SCAN, SCAN]), settings(), reader))
    assert pdf.ocr_pages == (3,)
    assert pdf.unread_pages == (2,)


def test_ocr_page_limit() -> None:
    reader = FakeReader()
    data = make_pdf([SCAN, SCAN, SCAN])
    pdf = asyncio.run(extract_document(data, settings(max_ocr_pages=2), reader))
    assert reader.calls == [1, 2]
    assert pdf.unread_pages == (3,)


def test_without_reader_scans_are_skipped() -> None:
    pdf = asyncio.run(extract_document(make_pdf([TEXT_PAGE, SCAN]), settings(), None))
    assert pdf.unread_pages == (2,)


def test_scan_only_document_with_failed_ocr_raises() -> None:
    with pytest.raises(PdfError) as info:
        asyncio.run(extract_document(make_pdf([SCAN]), settings(), FakeReader(fail_on={1})))
    assert info.value.code == "no_text"


def test_page_reader_sends_base64_image_and_handles_empty_page() -> None:
    received: list[dict[str, Any]] = []

    def chain(payload: dict[str, Any]) -> str:
        received.append(payload)
        return f"  {OCR_EMPTY}\n" if payload["page"] == 2 else "  Tekst strony \n"

    reader = LangChainPageReader(RunnableLambda(chain))
    assert asyncio.run(reader.read_page(b"\xff\xd8abc", 1)) == "Tekst strony"
    assert asyncio.run(reader.read_page(b"\xff\xd8abc", 2)) == ""  # pusta strona
    assert received[0]["image"] == "/9hhYmM="  # base64 bajtów obrazu
