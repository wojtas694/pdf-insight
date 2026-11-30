"""Deterministyczna zamiana kwot z tekstu na liczby.

Model językowy tylko PRZEPISUJE kwotę dokładnie tak, jak jest w dokumencie (np. "27 675,00 zł"),
a liczbę liczy ten moduł. Powód: modele mylą się na separatorach tysięcy zapisanych spacją
("27 000 zł" potrafiły zamienić na 27), a zwykły kod robi to zawsze tak samo.
"""

import logging
import re
from collections.abc import Iterable

from app.currencies import is_iso_4217
from app.schemas import Amount, AmountMention

logger = logging.getLogger(__name__)

# Wszystkie rodzaje spacji (zwykła, twarda, wąska twarda, nowa linia z PDF) -> zwykła spacja
_SPACES_RE = re.compile(r"[\s   ]+")

# Liczba w jednym z dwóch zapisów:
#  1) grupy tysięcy oddzielone spacją/apostrofem: "27 675,00", "2 500 000", "1'200.50"
#     (po spacji muszą być DOKŁADNIE 3 cyfry, więc "2026 15" nie sklei się w jedną liczbę)
#  2) cyfry z kropkami/przecinkami: "27675,00", "1.200.000", "4,2", "1,15"
_NUMBER_RE = re.compile(
    r"(?P<sign>[-−])?"
    r"(?P<num>\d{1,3}(?:[ '’]\d{3})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)*)"
)

# Mnożniki słowne stojące tuż za liczbą ("4,2 mln", "15 tys.", "10k")
_MULTIPLIERS: list[tuple[re.Pattern[str], float]] = [
    (re.compile(r"(mld|mlrd|mrd|miliard\w*|billion\w*|bn)\b", re.IGNORECASE), 1e9),
    (re.compile(r"(mln|mio|milion\w*|million\w*)\b", re.IGNORECASE), 1e6),
    (re.compile(r"(tys|tysi\w*|thousand\w*|k)\b", re.IGNORECASE), 1e3),
]

# Symbole i nazwy walut -> kod ISO 4217
_CURRENCIES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"zł|\bzl\b|\bPLN\b|złot\w*", re.IGNORECASE), "PLN"),
    (re.compile(r"€|\bEUR\b|\beuro\b", re.IGNORECASE), "EUR"),
    (re.compile(r"\$|\bUSD\b|dolar\w*|dollar\w*", re.IGNORECASE), "USD"),
    (re.compile(r"£|\bGBP\b|funt\w*", re.IGNORECASE), "GBP"),
    (re.compile(r"\bCHF\b|frank\w*", re.IGNORECASE), "CHF"),
]
_CURRENCY_BEFORE_RE = re.compile(r"([$€£]|\b(PLN|EUR|USD|GBP|CHF))\s?$")  # "$ 100", "EUR 50"


def _multiplier_after(rest: str) -> float:
    rest = rest.lstrip()
    return next((m for pattern, m in _MULTIPLIERS if pattern.match(rest)), 1.0)


def _is_anchored(text: str, match: re.Match[str]) -> bool:
    """Czy liczba stoi bezpośrednio przy walucie lub mnożniku (to ona jest kwotą)."""
    rest = text[match.end() :].lstrip()
    if _multiplier_after(rest) != 1.0 or any(p.match(rest) for p, _ in _CURRENCIES):
        return True
    return bool(_CURRENCY_BEFORE_RE.search(text[: match.start()]))


def _to_plain_number(token: str, has_multiplier: bool) -> float:
    """'27675,00' / '1.200.000' / '1,200.50' -> float. Spacje i apostrofy już usunięte."""
    if "," in token and "." in token:
        # Oba separatory: ostatni z nich jest dziesiętny, drugi oddziela tysiące
        decimal = "," if token.rfind(",") > token.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        return float(token.replace(thousands, "").replace(decimal, "."))

    for sep in (",", "."):
        if sep in token:
            tail = token.rsplit(sep, 1)[1]
            # Kilka separatorów ("1.200.000") albo dokładnie 3 cyfry po jednym ("12.500")
            # oznaczają tysiące – chyba że za liczbą stoi "mln"/"tys." ("4,200 mln" to 4,2 mln)
            if token.count(sep) > 1 or (len(tail) == 3 and not has_multiplier):
                return float(token.replace(sep, ""))
            return float(token.replace(sep, "."))
    return float(token)


def parse_amount(text: str) -> float | None:
    """Zamienia zapis kwoty z dokumentu na liczbę; None, gdy w tekście nie ma liczby."""
    normalized = _SPACES_RE.sub(" ", text).strip()
    # Procenty (np. "30%") nie są kwotami pieniężnymi
    matches = [
        m
        for m in _NUMBER_RE.finditer(normalized)
        if not normalized[m.end() :].lstrip().startswith("%")
    ]
    if not matches:
        return None
    # Pierwsza liczba stojąca przy walucie/mnożniku; gdy żadnej takiej nie ma – pierwsza w ogóle
    match = next((m for m in matches if _is_anchored(normalized, m)), matches[0])

    multiplier = _multiplier_after(normalized[match.end() :])
    token = re.sub(r"[ '’]", "", match.group("num"))
    try:
        value = _to_plain_number(token, has_multiplier=multiplier != 1.0) * multiplier
    except ValueError:  # nietypowy zapis, którego nie da się jednoznacznie odczytać
        return None
    return round(-value if match.group("sign") else value, 2)


def detect_currency(text: str) -> str | None:
    """Kod waluty rozpoznany z zapisu kwoty (np. 'zł' -> 'PLN') albo None."""
    return next((code for pattern, code in _CURRENCIES if pattern.search(text)), None)


def resolve_amounts(mentions: Iterable[AmountMention]) -> list[Amount]:
    """Kwoty od modelu -> kwoty z policzoną wartością, bez duplikatów i bez nieczytelnych."""
    seen: set[tuple[float, str | None, str]] = set()
    result: list[Amount] = []
    for mention in mentions:
        value = parse_amount(mention.text)
        if value is None:
            logger.warning("Pominięto kwotę, której nie da się odczytać: %r", mention.text)
            continue
        # Waluta zapisana przy kwocie jest pewniejsza niż odpowiedź modelu
        currency = detect_currency(mention.text) or mention.currency
        if currency is not None and not is_iso_4217(currency):
            # Kod spoza ISO 4217 (np. zmyślony) -> „waluta nieznana” zamiast błędu całej analizy
            logger.warning("Nieznany kod waluty %r – zapisano null", currency)
            currency = None
        key = (value, currency, mention.context.strip().casefold())
        if key not in seen:
            seen.add(key)
            result.append(Amount(value=value, currency=currency, context=mention.context))
    return result
