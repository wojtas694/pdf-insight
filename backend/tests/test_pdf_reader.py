import pytest

from app.pdf_reader import PdfError, extract_text
from tests.helpers import make_pdf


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
