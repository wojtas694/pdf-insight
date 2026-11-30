# PDF Insight

[![CI/CD](https://github.com/wojtas694/pdf-insight/actions/workflows/ci.yml/badge.svg)](https://github.com/wojtas694/pdf-insight/actions/workflows/ci.yml)

Aplikacja webowa do analizy dokumentów PDF. Użytkownik wgrywa plik, a aplikacja zwraca
podsumowanie, kluczowe punkty, podmioty i osoby, kwoty, daty oraz słowa kluczowe, czyli
ustrukturyzowany JSON w formacie z sekcji 04 briefu.

## Demo

**https://wojtas694.github.io/pdf-insight/**

![Wynik analizy przykładowej umowy](docs/screenshot.png)

- Backend działa na darmowym planie Render, który usypia serwer po bezczynności. Pierwsza
  analiza po dłuższej przerwie może więc potrwać dłużej (do ok. minuty). Kolejne trwają
  kilkanaście–dwadzieścia kilka sekund.
- Wgrany plik trafia do API OpenAI. Aplikacja informuje o tym na ekranie wgrywania.
- Limit dla jednego adresu IP to 10 analiz na 10 minut.

## Architektura

```mermaid
flowchart LR
    U[Przeglądarka<br/>React + TypeScript] -- "POST /api/analyze<br/>(PDF)" --> A[FastAPI]
    A --> V[Walidacja<br/>typ, rozmiar, limity]
    V --> P[pypdf<br/>tekst stron]
    P -- "strona-skan" --> O[OCR<br/>model wizyjny OpenAI]
    P --> L[LangChain<br/>prompt + Structured Outputs]
    O --> L
    L --> M[OpenAI<br/>gpt-5.4-mini]
    M --> R[Pydantic<br/>walidacja i kwoty]
    R -- "JSON (sekcja 04)" --> U
```

```text
pdf-insight/
├── backend/                 FastAPI + LangChain + Pydantic
│   ├── app/
│   │   ├── main.py          endpointy, CORS, limity, nagłówki z informacjami
│   │   ├── pdf_reader.py    odczyt tekstu, wykrywanie skanów, render stron
│   │   ├── ocr.py           OCR stron-skanów przez model wizyjny
│   │   ├── analyzer.py      analiza (jedno wywołanie lub map-reduce)
│   │   ├── prompts.py       prompty
│   │   ├── schemas.py       modele Pydantic (format wyniku)
│   │   ├── amounts.py       zamiana tekstu kwoty na liczbę
│   │   ├── currencies.py    lista kodów ISO 4217
│   │   ├── rate_limit.py    limity zapytań
│   │   ├── errors.py        jednolity format błędów
│   │   └── config.py        konfiguracja ze zmiennych środowiskowych
│   └── tests/               pytest
├── frontend/                React 19 + Vite 7 + TypeScript (strict)
│   └── src/
│       ├── api/             klient HTTP
│       ├── components/      komponenty widoku
│       └── lib/             schemat Zod, historia, formatowanie, walidacja pliku
├── .github/workflows/ci.yml lint, testy, build, deploy na GitHub Pages
└── render.yaml              konfiguracja backendu na Render
```

## Podjęte decyzje

**Backend w Pythonie: FastAPI, LangChain i Pydantic.** FastAPI daje walidację żądań
i dokumentację API bez dodatkowego kodu, a LangChain spina prompt, model i parser w jeden
łańcuch. Ten sam model Pydantic opisuje format wyniku i służy jako schemat dla modelu,
więc format jest zdefiniowany w jednym miejscu.

**Structured Outputs w trybie strict.** Model nie może zwrócić tekstu ani JSON-a
o innym kształcie, bo OpenAI wymusza zgodność ze schematem już podczas generowania.
Wynik przechodzi potem jeszcze przez walidatory Pydantic (daty, waluty, liczba punktów),
a frontend sprawdza go ponownie schematem Zod.

**Model `gpt-5.4-mini` z rozumowaniem na poziomie `low`.** Porównałem kilka modeli
dostępnych w API na tej samej 12-stronicowej umowie. `gpt-5.4-mini` z poziomem `low`
okazał się najlepszym kompromisem między dokładnością a czasem: ok. 7–9 s lokalnie
i ok. 18–25 s na Renderze, bez zmyślonych wartości. Modele `gpt-5.6-luna` i `gpt-6-luna`
dawały wyraźnie lepsze wyniki (wszystkie kluczowe kwoty w każdym przebiegu), ale
potrzebowały 21–34 s już lokalnie. Na serwerze, z opóźnieniem sieci i zimnym startem,
oznaczałoby to balansowanie na granicy wymaganych 30 s, dlatego z nich zrezygnowałem.
Model zmienia się jedną zmienną środowiskową (`OPENAI_MODEL`), bez zmiany kodu.

**Długie dokumenty: map-reduce.** Tekst do 24 000 znaków jest analizowany jednym
wywołaniem. Dłuższy jest dzielony na fragmenty analizowane równolegle, a ich wyniki są
scalane w ostatnim wywołaniu. Powyżej 150 000 znaków analizowany jest tylko początek
dokumentu, o czym aplikacja informuje.

**Kwoty liczy Python, nie model.** Model zamieniał czasem „27 000 zł” na 27. Teraz
zwraca kwotę dokładnie tak, jak jest zapisana w dokumencie, a liczbę wylicza
deterministyczny parser (`amounts.py`). Obsługuje on spacje i kropki jako separatory
tysięcy, przecinek dziesiętny, skróty „tys.”, „mln”, „mld” i pomija procenty.

**OCR tylko dla stron-skanów.** Strona, z której nie da się odczytać tekstu, a która
zawiera obraz, jest renderowana do JPEG i odczytywana przez model wizyjny OpenAI.
Odczytany tekst trafia w miejsce tej strony. Pozostałe strony czytamy zwykłą metodą,
więc OCR nie zwiększa kosztu ani czasu dla dokumentów bez skanów.

**„Podmioty i osoby” to tylko strony dokumentu.** Prompt definiuje, kim są strony,
zależnie od typu dokumentu (umowa, faktura, oferta, raport) i wylicza, czego nie
zwracać: produktów, urzędów cytowanych jako źródło danych, banków, podwykonawców.
W map-reduce wynik końcowy może zawierać tylko podmioty znalezione we fragmentach.
Szczegóły tej poprawki opisuję w [AI_LOG.md](AI_LOG.md).

**Daty ISO 8601, waluty ISO 4217.** Format daty (`RRRR-MM-DD`) i istnienie dnia
w kalendarzu sprawdza walidator. Kod waluty jest porównywany z pełną listą ISO 4217
po obu stronach. Nieznany kod z modelu zamieniamy na `null`, zamiast przepuścić
np. „ZŁ”.

**JSON dokładnie w formacie briefu.** Wynik ma tylko 7 pól z sekcji 04. Informacje
o przetwarzaniu (strony odczytane przez OCR, nieodczytane skany, przycięcie długiego
tekstu) backend wysyła w nagłówkach HTTP `X-Ocr-Pages`, `X-Unread-Pages`
i `X-Truncated`, a frontend pokazuje je jako komunikaty nad wynikiem.

**Bezpieczeństwo.**
- Klucz OpenAI istnieje tylko na serwerze: w `backend/.env` (poza Gitem) i w panelu
  Render.
- CORS przepuszcza tylko domenę demo.
- Limity:
  - 10 MB na plik;
  - 10 analiz na IP w ciągu 10 minut;
  - 300 analiz dziennie łącznie, co chroni też budżet konta OpenAI.
- Treść PDF jest w prompcie oznaczona jako dane, a nie polecenia. Przetestowałem to na
  dokumencie z próbą prompt injection.
- Frontend nie używa `dangerouslySetInnerHTML`.
- Adres IP do limitów pochodzi z nagłówka ustawianego przez Cloudflare przed Renderem,
  bo `X-Forwarded-For` na Renderze da się podrobić.

**Hosting i CI/CD.** Frontend jest statyczny, więc działa na GitHub Pages. Backend
działa na Render (darmowy plan, konfiguracja w `render.yaml`). GitHub Actions przy każdym
pushu uruchamia lint, formatowanie, sprawdzanie typów i testy obu części, a dopiero po
ich przejściu buduje i publikuje frontend.

**Historia w przeglądarce.** Ostatnie 5 analiz jest zapisywanych w `localStorage`, więc
można do nich wrócić bez ponownego wysyłania pliku i wydawania limitu. Dane z historii
przed wyświetleniem przechodzą przez ten sam schemat co odpowiedź API.

## Format wyniku

`POST /api/analyze` (multipart, pole `file`) zwraca JSON w formacie z sekcji 04 briefu.
Przykład dla testowej umowy, z listami skróconymi do kilku pozycji:

```json
{
  "document": {
    "fileName": "Test_PDF_Insight_umowa_14-2026.pdf",
    "pages": 12,
    "language": "pl",
    "type": "umowa",
    "title": "Umowa ramowa nr 14/2026 o wdrożenie i utrzymanie systemu CRM",
    "date": "2026-03-12"
  },
  "summary": "Umowa ramowa nr 14/2026 została zawarta w Gdańsku dnia 12.03.2026 r. pomiędzy Nordwave Logistics sp. z o.o. jako Zamawiającym oraz Kwadrat Software S.A. jako Wykonawcą. Przedmiotem umowy jest wdrożenie, integracja, migracja danych, szkolenia oraz utrzymanie systemu CRM w modelu SaaS. (…)",
  "keyPoints": [
    "Stronami umowy są Nordwave Logistics sp. z o.o. i Kwadrat Software S.A.",
    "Wartość wdrożenia wynosi 184 500,00 zł netto, a abonament utrzymaniowy 12 300,00 PLN netto miesięcznie do 31.03.2027 r.",
    "Aneks nr 1 zmienia abonament od 1.04.2027 r. na 13 100,00 PLN netto."
  ],
  "entities": {
    "organizations": ["Nordwave Logistics sp. z o.o.", "Kwadrat Software S.A."],
    "people": ["Anna Kowalczyk", "Marek Zieliński", "Paweł Dąbrowski"]
  },
  "amounts": [
    { "value": 184500.0, "currency": "PLN", "context": "wynagrodzenie ryczałtowe za wdrożenie" },
    { "value": 2150.0, "currency": "EUR", "context": "opłata licencyjna roczna za jedną instancję modułu analitycznego" },
    { "value": 890.0, "currency": "USD", "context": "koszt infrastruktury chmurowej miesięcznie" }
  ],
  "dates": [
    { "date": "2026-03-12", "context": "data zawarcia umowy i data podpisania dokumentu" },
    { "date": "2026-04-01", "context": "początek okresu obowiązywania umowy" },
    { "date": "2028-03-31", "context": "koniec okresu obowiązywania umowy" }
  ],
  "keywords": ["wdrożenie CRM", "umowa ramowa", "SaaS", "migracja danych", "SLA"]
}
```

Błędy mają jeden format, `{"error": {"code": "...", "message": "..."}}`, z komunikatem
po polsku, np. `415 not_pdf`, `413 file_too_large`, `429 rate_limited`.

## Uruchomienie lokalne

Wymagania: **Python 3.14** i **Node.js 24**. Polecenia poniżej są dla PowerShell.

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env   # następnie wpisz OPENAI_API_KEY w pliku .env
uvicorn app.main:app --reload --port 8000
```

API działa pod `http://localhost:8000`, a dokumentacja pod `http://localhost:8000/docs`.

### Frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Aplikacja działa pod `http://localhost:5173`.

### Testy i lint

```powershell
cd backend
ruff check .; ruff format --check .; mypy app tests; pytest -q
```

```powershell
cd frontend
npm run lint; npm run format:check; npm run typecheck; npm test
```

## Zmienne środowiskowe

### Backend (`backend/.env`, wzór w `backend/.env.example`)

| Zmienna | Domyślnie | Opis |
|---|---|---|
| `OPENAI_API_KEY` | – | Klucz API OpenAI. **Wymagany.** |
| `OPENAI_MODEL` | `gpt-5.4-mini` | Model używany do analizy i OCR. |
| `OPENAI_REASONING_EFFORT` | `low` | Poziom rozumowania (`low`/`medium`/`high`). Pusta wartość oznacza, że parametr nie jest wysyłany. |
| `OPENAI_TIMEOUT_SECONDS` | `40` | Limit czasu jednego wywołania OpenAI. |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Domeny frontendu dopuszczone przez CORS, rozdzielone przecinkami. |
| `MAX_FILE_MB` | `10` | Maksymalny rozmiar pliku. |
| `MAX_TEXT_CHARS` | `150000` | Maksymalna długość analizowanego tekstu; dalsza część jest pomijana. |
| `CHUNK_SIZE` | `24000` | Rozmiar fragmentu w map-reduce i próg, od którego dokument jest dzielony. |
| `CHUNK_OVERLAP` | `500` | Zakładka między fragmentami. |
| `MAX_CONCURRENCY` | `6` | Maksymalna liczba równoległych wywołań OpenAI. |
| `RATE_LIMIT_PER_IP` | `10` | Liczba analiz z jednego IP w oknie czasowym. |
| `RATE_LIMIT_WINDOW_SECONDS` | `600` | Długość okna czasowego limitu. |
| `DAILY_REQUEST_LIMIT` | `300` | Łączny dzienny limit analiz. |
| `TRUST_PROXY_HEADERS` | `false` | `true` tylko za Cloudflare (Render): IP klienta z nagłówka `True-Client-IP`. |
| `OCR_ENABLED` | `true` | Włącza OCR stron-skanów. |
| `MAX_OCR_PAGES` | `10` | Maksymalna liczba stron odczytywanych przez OCR. |
| `OCR_DPI` | `150` | Rozdzielczość renderowania stron do OCR. |

### Frontend (`frontend/.env.local`, wzór w `frontend/.env.example`)

| Zmienna | Domyślnie | Opis |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | Adres backendu. W produkcji ustawiany w GitHub Actions ze zmiennej repozytorium `VITE_API_URL`. |

## Znane ograniczenia

- **Zmienność wyników modelu.** Przy kolejnych analizach tego samego dokumentu model
  może wybrać nieco inny zestaw kwot lub dat (np. pominąć kwotę z aneksu). Nie podaje
  jednak wartości, których nie ma w dokumencie. Dokładniejsze modele są wolniejsze
  (patrz „Podjęte decyzje”).
- **OCR.** Odczytywanych jest maksymalnie 10 stron-skanów na dokument. Kolejne są
  pomijane, a aplikacja wyświetla ich numery. Tekst ze skanu może zawierać błędy
  odczytu, np. przy słabej jakości lub odręcznym piśmie. Skanem jest strona bez warstwy
  tekstowej, ale z obrazem, więc strona z tekstem i wklejonym skanem nie trafi do OCR.
- **Długie dokumenty.** Analizowane jest pierwsze 150 000 znaków, o czym aplikacja
  informuje.
- **Limity w pamięci serwera.** Liczniki limitów działają w jednej instancji i zerują
  się po restarcie lub uśpieniu serwera. Przy kilku instancjach potrzebny byłby wspólny
  magazyn, np. Redis.
- **CORS nie jest uwierzytelnianiem.** Blokuje inne strony w przeglądarce, ale API
  można wywołać bezpośrednio, np. przez `curl`. Przed nadużyciami chronią limity
  zapytań i rozmiaru, a nie CORS.
- **Zimny start Rendera.** Darmowy plan usypia serwer po 15 minutach bezczynności,
  a wybudzenie trwa do ok. minuty. Frontend wybudza serwer zaraz po otwarciu strony,
  a zewnętrzny ping co 10 minut (cron-job.org na `/health`) zapobiega uśpieniu.
- **Historia tylko lokalnie.** Ostatnie analizy są zapisane w `localStorage` danej
  przeglądarki i nie są synchronizowane między urządzeniami.
- **Vite 7 zamiast 8.** Vite 8 używa nowego natywnego pakietu (Rolldown), który
  Windows Smart App Control blokował jako niepodpisany. Vite 7 działa tak samo dla tego
  projektu.

## Praca z AI

Opis narzędzi AI, kluczowych promptów i błędów AI, które poprawiłem:
[AI_LOG.md](AI_LOG.md).
