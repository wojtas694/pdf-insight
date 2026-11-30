"""Testy deterministycznego odczytu kwot (app.amounts) – bez wywołań OpenAI."""

import pytest

from app.amounts import detect_currency, parse_amount, resolve_amounts
from app.schemas import AmountMention


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Polski zapis: spacja jako separator tysięcy, przecinek dziesiętny
        ("27 000 zł", 27000.0),
        ("27 675,00 zł", 27675.0),
        ("2 500 000,00 zł", 2500000.0),
        ("12 300,00 zł/mies.", 12300.0),
        ("27 675,00 zł", 27675.0),  # twarda spacja
        ("27 675,00 zł", 27675.0),  # wąska twarda spacja
        ("295\n200,00 zł", 295200.0),  # kwota rozbita na dwie linie w PDF
        ("1,15 zł", 1.15),
        ("1 PLN", 1.0),
        ("2 150 EUR", 2150.0),
        # Kropka jako separator tysięcy lub dziesiętny
        ("12.500 zł", 12500.0),
        ("1.200.000 zł", 1200000.0),
        ("12.50 USD", 12.5),
        ("1,200,000.50 USD", 1200000.5),
        ("1.234,56 EUR", 1234.56),
        ("$1,500", 1500.0),
        # Mnożniki słowne
        ("4,2 mln zł", 4200000.0),
        ("4,2\nmln zł", 4200000.0),
        ("15 tys. zł", 15000.0),
        ("1,5 mld zł", 1500000000.0),
        ("10k EUR", 10000.0),
        # Zapis bez separatorów i ujemny
        ("27000", 27000.0),
        ("-150,00 zł", -150.0),
    ],
)
def test_parse_amount(text: str, expected: float) -> None:
    assert parse_amount(text) == expected


def test_prefers_number_next_to_currency() -> None:
    # Gdy model dopisze coś przed kwotą, liczymy liczbę stojącą przy walucie
    assert parse_amount("Rata 2: 27 675,00 zł") == 27675.0
    assert parse_amount("VAT 23%, tj. 42 435,00 zł") == 42435.0


def test_space_does_not_glue_unrelated_numbers() -> None:
    # Po spacji musi być grupa dokładnie 3 cyfr, więc rok i kwota się nie sklejają
    assert parse_amount("2026 15 zł") == 15.0


def test_percentages_are_not_amounts() -> None:
    assert parse_amount("30%") is None
    assert parse_amount("30 %") is None
    assert parse_amount("VAT 23% = 42 435,00 zł") == 42435.0  # kwota obok procentu


def test_returns_none_without_digits() -> None:
    assert parse_amount("bezpłatnie") is None


@pytest.mark.parametrize(
    ("text", "code"),
    [("100 zł", "PLN"), ("100 PLN", "PLN"), ("€ 5", "EUR"), ("$5", "USD"), ("5 CHF", "CHF")],
)
def test_detect_currency(text: str, code: str) -> None:
    assert detect_currency(text) == code


def test_resolve_amounts_deduplicates_and_skips_unreadable() -> None:
    mentions = [
        AmountMention(text="27 000 zł", currency=None, context="Rata"),
        AmountMention(text="27 000,00 zł", currency="PLN", context="rata"),  # duplikat
        AmountMention(text="brak kwoty", currency="PLN", context="x"),  # nieczytelna
        AmountMention(text="40", currency="EUR", context="rekompensata"),  # waluta od modelu
    ]
    result = resolve_amounts(mentions)
    assert [(a.value, a.currency, a.context) for a in result] == [
        (27000.0, "PLN", "Rata"),
        (40.0, "EUR", "rekompensata"),
    ]


def test_resolve_amounts_replaces_unknown_currency_with_null() -> None:
    [amount] = resolve_amounts([AmountMention(text="100", currency="ABC", context="x")])
    assert amount.currency is None  # zmyślony kod -> „waluta nieznana”, nie błąd analizy
