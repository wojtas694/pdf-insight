"""Modele Pydantic – kontrakt danych zgodny z sekcją 04 briefu.

Te same klasy pełnią dwie role:
1. LangChain zamienia je na JSON Schema, który OpenAI (Structured Outputs, strict) musi spełnić,
2. odpowiedź modelu jest nimi walidowana, zanim trafi do frontendu.

Uwaga: w trybie strict OpenAI wymaga, aby każde pole było obowiązkowe – brak informacji
wyrażamy przez `null` lub pustą listę, a nie przez pominięcie pola. Dlatego pola LLM nie mają
wartości domyślnych.
"""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.currencies import is_iso_4217

DocumentType = Literal["faktura", "umowa", "oferta", "raport", "inne"]

ISO_DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"  # ISO 8601 (data dzienna)
LANGUAGE_PATTERN = r"^[a-z]{2}$"  # ISO 639-1
CURRENCY_PATTERN = r"^[A-Z]{3}$"  # ISO 4217


def _check_real_date(value: str | None) -> str | None:
    """Wzorzec sprawdza format, a ta funkcja – czy data istnieje (np. odrzuca 2026-02-31)."""
    if value is not None:
        dt.date.fromisoformat(value)
    return value


def _check_currency(value: str | None) -> str | None:
    """Wzorzec sprawdza format (3 wielkie litery), a ta funkcja – czy kod istnieje w ISO 4217."""
    if value is not None and not is_iso_4217(value):
        raise ValueError(f"Nieznany kod waluty ISO 4217: {value}")
    return value


def _check_iso_datetime(value: str) -> str:
    """Data i czas ISO 8601 ze strefą czasową, np. 2026-11-30T12:00:00+00:00."""
    if dt.datetime.fromisoformat(value).tzinfo is None:
        raise ValueError("Brak strefy czasowej w dacie ISO 8601")
    return value


class StrictModel(BaseModel):
    # extra="forbid" -> w JSON Schema pojawia się additionalProperties: false (wymóg strict)
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Elementy wspólne
# ---------------------------------------------------------------------------


class Entities(StrictModel):
    organizations: list[str] = Field(
        description="Tylko strony dokumentu (np. strony umowy, sprzedawca i nabywca), "
        "bez podmiotów jedynie wspomnianych (produkty, urzędy, banki, podwykonawcy)."
    )
    people: list[str] = Field(
        description="Osoby działające w imieniu stron (reprezentanci, sygnatariusze, "
        "osoby kontaktowe), w mianowniku."
    )


class AmountMention(StrictModel):
    """Kwota tak, jak zwraca ją model: dosłowny zapis z dokumentu (liczbę liczy app.amounts)."""

    text: str = Field(
        description=(
            "Kwota przepisana DOKŁADNIE jak w dokumencie, ze wszystkimi cyframi, separatorami, "
            "walutą i słowami typu 'tys.'/'mln', np. '27 675,00 zł', '4,2 mln zł', '2 150 EUR'."
        )
    )
    currency: str | None = Field(
        pattern=CURRENCY_PATTERN,
        description="Kod waluty ISO 4217 (np. PLN, EUR) lub null, jeśli waluta nie jest podana.",
    )
    context: str = Field(description="Czego dotyczy kwota, w języku dokumentu.")


class Amount(StrictModel):
    """Kwota w wyniku API (sekcja 04 briefu) – wartość policzona deterministycznie."""

    value: float
    currency: str | None = Field(pattern=CURRENCY_PATTERN)
    context: str

    _valid_currency = field_validator("currency")(_check_currency)


class DateMention(StrictModel):
    date: str = Field(pattern=ISO_DATE_PATTERN, description="Data w formacie RRRR-MM-DD.")
    context: str = Field(description="Czego dotyczy data, w języku dokumentu.")

    _valid_date = field_validator("date")(_check_real_date)


class DocumentMeta(StrictModel):
    """Metadane, które ustala model (nazwę pliku i liczbę stron zna serwer)."""

    language: str = Field(pattern=LANGUAGE_PATTERN, description="Język dokumentu, ISO 639-1.")
    type: DocumentType = Field(description="Rodzaj dokumentu.")
    title: str | None = Field(description="Tytuł dokumentu lub null.")
    date: str | None = Field(
        pattern=ISO_DATE_PATTERN,
        description="Data wystawienia/podpisania dokumentu RRRR-MM-DD lub null.",
    )

    _valid_date = field_validator("date")(_check_real_date)


# ---------------------------------------------------------------------------
# Odpowiedzi modelu (schematy dla Structured Outputs)
# ---------------------------------------------------------------------------


class DocumentAnalysis(StrictModel):
    """Pełna analiza dokumentu zwracana przez model."""

    document: DocumentMeta
    summary: str = Field(description="Podsumowanie: 3-5 zdań, w języku dokumentu.")
    keyPoints: list[str] = Field(min_length=3, max_length=7, description="3-7 kluczowych punktów.")
    entities: Entities
    amounts: list[AmountMention]
    dates: list[DateMention]
    keywords: list[str] = Field(max_length=10, description="Do 10 słów kluczowych.")


class ChunkAnalysis(StrictModel):
    """Częściowa analiza jednego fragmentu długiego dokumentu (krok „map”)."""

    document: DocumentMeta
    summary: str = Field(description="Streszczenie fragmentu: 2-4 zdania, w języku dokumentu.")
    keyPoints: list[str] = Field(max_length=7)
    entities: Entities
    amounts: list[AmountMention]
    dates: list[DateMention]
    keywords: list[str] = Field(max_length=10)


# ---------------------------------------------------------------------------
# Wynik zwracany przez API
# ---------------------------------------------------------------------------


class DocumentInfo(StrictModel):
    fileName: str
    pages: int = Field(ge=0)
    language: str = Field(pattern=LANGUAGE_PATTERN)
    type: DocumentType
    title: str | None
    date: str | None = Field(pattern=ISO_DATE_PATTERN)

    _valid_date = field_validator("date")(_check_real_date)


class AnalysisMeta(StrictModel):
    """Pole dodatkowe (brief pozwala dodawać pola) – przejrzystość przetwarzania."""

    model: str
    chunks: int = Field(ge=1)
    characters: int = Field(ge=0)
    truncated: bool
    ocrPages: list[int]  # strony odczytane ze skanu przez OCR (numeracja od 1)
    unreadPages: list[int]  # strony-skany, których nie udało się odczytać
    generatedAt: str

    _valid_generated_at = field_validator("generatedAt")(_check_iso_datetime)


class AnalysisResult(StrictModel):
    document: DocumentInfo
    summary: str
    keyPoints: list[str] = Field(min_length=3, max_length=7)
    entities: Entities
    amounts: list[Amount]
    dates: list[DateMention]
    keywords: list[str]
    meta: AnalysisMeta
