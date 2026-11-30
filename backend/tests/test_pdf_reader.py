import pytest

from app.pdf_reader import (
    PdfError,
    assemble_text,
    extract_text,
    ocr_marker,
    read_pages,
    render_pages,
)
from tests.helpers import SCAN, make_pdf


def test_extracts_text_and_page_count() -> None:
    data = make_pdf(["Service agreement between ACME and Example.", "Second page content."])
    result = extract_text(data, max_chars=10_000)
    assert result.pages == 2
    assert "Service agreement" in result.text
    assert "Second page" in result.text
    assert result.truncated is False


def test_rejects_non_pdf_bytes() -> None:
    with pytest.raises(PdfError) as info:
        extract_text(b"GIF89a not a pdf", max_chars=1000)
    assert info.value.code == "not_pdf"


def test_rejects_corrupted_pdf() -> None:
    with pytest.raises(PdfError) as info:
        extract_text(b"%PDF-1.7\nthis is garbage", max_chars=1000)
    assert info.value.code == "unreadable"


def test_rejects_pdf_without_text_layer() -> None:
    with pytest.raises(PdfError) as info:
        extract_text(make_pdf(["", ""]), max_chars=1000)
    assert info.value.code == "no_text"


def test_truncates_long_documents() -> None:
    page = "Lorem ipsum dolor sit amet. " * 40
    result = extract_text(make_pdf([page] * 5), max_chars=1500)
    assert len(result.text) <= 1500
    assert result.truncated is True
    assert result.pages == 5


# --- Strony-skany (wyjątek: obraz bez warstwy tekstowej -> OCR) -------------------------


def test_detects_scanned_page_among_text_pages() -> None:
    data = make_pdf(["First page with a normal text layer.", SCAN, "Third page text."])
    pages = read_pages(data, max_chars=10_000)
    assert pages.scanned == [1]  # tylko środkowa strona jest skanem
    assert pages.texts[1] == ""
    assert pages.page_count == 3


def test_empty_page_without_image_is_not_a_scan() -> None:
    pages = read_pages(make_pdf(["Some text on the first page.", ""]), max_chars=10_000)
    assert pages.scanned == []


def test_renders_scanned_page_to_jpeg() -> None:
    data = make_pdf(["Text page.", SCAN])
    [image] = render_pages(data, [1], dpi=72)
    assert image.startswith(b"\xff\xd8")  # sygnatura JPEG


def test_ocr_text_is_inserted_in_place_of_the_scan() -> None:
    data = make_pdf(["Page one text here.", SCAN, "Page three text here."])
    pdf = assemble_text(read_pages(data, 10_000), {1: "Aneks nr 1"}, 10_000)
    assert pdf.text.index("Page one") < pdf.text.index("Aneks nr 1") < pdf.text.index("three")
    assert ocr_marker(2) in pdf.text
    assert pdf.ocr_pages == (2,)
    assert pdf.unread_pages == ()


def test_scan_without_ocr_is_reported_as_unread() -> None:
    pdf = extract_text(make_pdf(["Page one has a normal text layer.", SCAN]), max_chars=10_000)
    assert pdf.unread_pages == (2,)
    assert "Page one" in pdf.text


def test_scan_only_document_without_ocr_explains_the_problem() -> None:
    with pytest.raises(PdfError) as info:
        extract_text(make_pdf([SCAN]), max_chars=1000)
    assert info.value.code == "no_text"
    assert "skanem" in info.value.message
