# AI_LOG – praca z AI przy projekcie PDF Insight

## Narzędzia

| Narzędzie | Do czego |
|---|---|
| Claude Code (model Claude Opus 5.5) | asystent programistyczny: kod backendu i frontendu, testy, konfiguracja |
| OpenAI `gpt-5.4-mini` (przez LangChain) | model działający w aplikacji: analiza dokumentu i OCR stron-skanów |

## Kluczowe prompty

### Reguła dla sekcji „Podmioty i osoby” (`backend/app/prompts.py`)

```text
- entities.organizations = ONLY the parties the document directly concerns:
  contract/agreement/annex -> the contracting parties; invoice -> seller and buyer;
  offer -> the offeror and the recipient; report or other -> its author/issuer and the
  organisation it is prepared for. Use the full name as written, with the legal form
  (e.g. "sp. z o.o.", "S.A.", "GmbH").
  Do NOT include organisations that are only mentioned: products, software, systems,
  services or brands and their vendors (even if the product name contains a company
  name), public offices and institutions cited as a data source, registry or regulator
  (e.g. statistics office, court, tax office), banks, insurers, subcontractors,
  competitors, references or example clients.
- entities.people = natural persons directly involved on behalf of those parties
  (representatives, signatories, contact persons, issuer or recipient of the document),
  full names in the nominative case. Skip persons only mentioned in passing. No duplicates.
```

## Gdzie AI się myliło i jak to poprawiłem

### „Podmioty i osoby” zawierały podmioty niezwiązane bezpośrednio z umową

**Problem.** Podczas testów na przykładowej umowie (`Test_PDF_Insight_umowa_14-2026.pdf`)
zauważyłem, że w sekcji „Podmioty i osoby” obok stron umowy pojawiają się podmioty tylko
wspomniane w treści. Za każdym razem (3 na 3 przebiegi) model zwracał:

```text
Nordwave Logistics sp. z o.o., Kwadrat Software S.A., SAP Business One, Microsoft 365, GUS
```

`SAP Business One` i `Microsoft 365` to produkty, z którymi wdrażany system ma się
integrować, a `GUS` pojawia się tylko jako źródło wskaźnika inflacji. Taka lista nie jest
użyteczna po analizie. Użyteczne są wyłącznie podmioty, których umowa bezpośrednio
dotyczy, czyli jej strony.

**Przyczyna.** Pierwotna reguła w prompcie była zbyt ogólna. Kazała zbierać „firmy,
instytucje i inne podmioty prawne” i zakazywała produktów tylko jednym zdaniem. Model
uznawał więc każdą nazwę organizacji w tekście za podmiot dokumentu, a „SAP Business
One” traktował jak firmę, bo nazwa produktu zawiera nazwę producenta.

**Poprawka.** Nie wpisałem stron umowy na sztywno, tylko doprecyzowałem prompt, żeby
działał dla każdego dokumentu:

- reguła definiuje, kim są strony, zależnie od typu dokumentu (umowa, faktura, oferta,
  raport),
- reguła wylicza kategorie podmiotów, które są tylko wspomniane i których nie należy
  zwracać (produkty i ich producenci, urzędy jako źródło danych, banki, podwykonawcy itd.),
- tę samą zasadę bezpośredniego związku zastosowałem do osób: tylko osoby działające
  w imieniu stron,
- opisy pól w schemacie Pydantic `Entities` (one też trafiają do modelu jako JSON Schema)
  dostały to samo znaczenie,
- dla długich dokumentów (map-reduce) fragment ze środka nie widzi nagłówka umowy, więc
  w kroku scalania model wybiera strony z listy podmiotów zebranych z fragmentów. Kod
  odrzuca każdą nazwę spoza tej listy, więc model nie może niczego dopisać.

**Wynik.** Na tym samym pliku:

| | Przed | Po |
|---|---|---|
| Organizacje | 5 (w tym 2 produkty i 1 urząd) | 2: Nordwave Logistics sp. z o.o., Kwadrat Software S.A. |
| Poprawne przebiegi | 0 / 3 | 5 / 5 (jedno wywołanie), 3 / 3 (map-reduce, 5 fragmentów) |

Commit: `47311d2 feat(backend): limit entities to the parties the document directly concerns`
