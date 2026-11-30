import pytest
from pydantic import ValidationError

from app.schemas import DocumentAnalysis
from tests.helpers import valid_analysis


def test_valid_example_from_brief_passes() -> None:
    analysis = DocumentAnalysis.model_validate(valid_analysis())
    assert analysis.document.type == "umowa"
    assert analysis.amounts[0].currency == "PLN"


def test_missing_information_as_null_and_empty_lists() -> None:
    data = valid_analysis(amounts=[], dates=[], keywords=[])
    data["document"] = {**data["document"], "title": None, "date": None}
    analysis = DocumentAnalysis.model_validate(data)
    assert analysis.document.date is None
    assert analysis.amounts == []


@pytest.mark.parametrize(
    "bad_date",
    ["2026-02-31", "01.09.2026", "2026-9-1", "wrzesień 2026"],
)
def test_rejects_invalid_or_non_iso_dates(bad_date: str) -> None:
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(
            valid_analysis(dates=[{"date": bad_date, "context": "termin"}])
        )


@pytest.mark.parametrize("bad_currency", ["zł", "pln", "EURO", "$"])
def test_rejects_non_iso_currency(bad_currency: str) -> None:
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(
            valid_analysis(amounts=[{"text": "1 zł", "currency": bad_currency, "context": "x"}])
        )


def test_currency_may_be_null() -> None:
    data = valid_analysis(amounts=[{"text": "1", "currency": None, "context": "x"}])
    assert DocumentAnalysis.model_validate(data).amounts[0].currency is None


def test_rejects_unknown_document_type() -> None:
    data = valid_analysis()
    data["document"] = {**data["document"], "type": "invoice"}
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(data)


def test_rejects_invalid_language_code() -> None:
    data = valid_analysis()
    data["document"] = {**data["document"], "language": "polski"}
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(data)


@pytest.mark.parametrize("count", [2, 8])
def test_key_points_must_have_3_to_7_items(count: int) -> None:
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(valid_analysis(keyPoints=["p"] * count))


def test_rejects_missing_required_field() -> None:
    data = valid_analysis()
    del data["summary"]
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(data)


def test_rejects_unexpected_fields() -> None:
    with pytest.raises(ValidationError):
        DocumentAnalysis.model_validate(valid_analysis(injected="hello"))


def test_json_schema_is_strict_compatible() -> None:
    """OpenAI strict: każde pole w `required` i additionalProperties=false."""
    schema = DocumentAnalysis.model_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    for definition in schema["$defs"].values():
        assert definition["additionalProperties"] is False
        assert set(definition["required"]) == set(definition["properties"])
