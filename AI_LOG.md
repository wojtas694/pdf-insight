# AI_LOG – praca z AI przy projekcie PDF Insight

## Narzędzia

| Narzędzie | Do czego |
|---|---|
| Claude Code (model Claude Opus 5.5) | asystent programistyczny: pisanie kodu backendu i frontendu, testy, konfiguracja CI i hostingu |
| OpenAI `gpt-5.4-mini` (przez LangChain) | model działający w aplikacji: analiza dokumentu i OCR stron-skanów |
| GitHub Actions, Render, GitHub Pages, cron-job.org | CI/CD, hosting backendu i frontendu, utrzymanie serwera w stanie gotowości |

## Jak pracowałem z AI

Podzieliłem pracę tak, jak w zespole dzieli się ją między projektanta a wykonawcę. Ja
ustalałem architekturę, wymagania i kolejność prac oraz testowałem każdy etap na
prawdziwym dokumencie od rekrutacji. Claude Code pisał kod według tych ustaleń,
uruchamiał testy i lintery. Każdą większą zmianę przyjmowałem dopiero po sprawdzeniu
wyniku w działającej aplikacji, a jeśli wynik był zły, wskazywałem problem i kierunek
poprawki.

Trzy zasady, których pilnowałem przez cały projekt:

1. **Najpierw analiza, potem kod.** Zaczęliśmy od przeanalizowania briefu i uzgodnienia
   planu, a dopiero potem od instalowania narzędzi i pisania kodu.
2. **Spójność z tym, co już istnieje.** Przy każdej nowej funkcji (np. OCR) wymagałem,
   żeby korzystała z istniejącego przepływu i konwencji, a nie budowała równoległego
   rozwiązania.
3. **Weryfikacja na wymaganiach briefu.** Standardy kodu i bezpieczeństwa sprawdzałem
   punkt po punkcie według list z briefu, a nie według ogólnego „wygląda dobrze”.

## Moje decyzje projektowe

| Decyzja | Uzasadnienie |
|---|---|
| Backend w całości w Pythonie: FastAPI, LangChain, Pydantic | LangChain daje większą kontrolę nad łańcuchem prompt → model → parser niż wywołania „na surowo”. Pydantic pozwala precyzyjnie modelować ustrukturyzowaną odpowiedź i zamieniać ją na JSON. |
| Zamiana PDF na tekst po stronie backendu | Jedno miejsce przetwarzania dokumentu: frontend tylko wysyła plik i wyświetla wynik. Ułatwiło to później dodanie OCR i limitów. |
| Dostawca modelu: OpenAI | Środki na koncie były już dostępne. Architektura nie zależy od dostawcy, więc zmiana nie wymagała przebudowy. |
| Hosting bez karty płatniczej | Render (darmowy plan) i GitHub Pages; serwer utrzymywany w gotowości pingiem z cron-job.org. |
| Wybór modelu jako konfiguracja, nie architektura | Model zmienia się zmienną środowiskową, więc można było najpierw zbudować całą aplikację, a model dobrać na końcu, podczas testów całości. |
| `gpt-5.4-mini` zamiast modeli `luna` | Modele `gpt-5.6-luna` i `gpt-6-luna` dawały lepsze wyniki, ale trwały 21–34 s już lokalnie. Na serwerze oznaczałoby to balansowanie na granicy wymaganych 30 s. |
| OCR tylko dla stron-skanów | Zaproponowałem sprawdzanie każdej strony osobno: jeśli nie da się z niej odczytać tekstu zwykłą metodą, tylko ta strona idzie do modelu wizyjnego, a tekst wraca w jej miejsce. Dokumenty bez skanów nie płacą za OCR ani czasem, ani kosztem. |
| Wynik dokładnie w formacie briefu | Usunąłem z JSON-a dodatkowe pole `meta`, żeby format nie budził wątpliwości. Informacje techniczne trafiły do nagłówków HTTP. |
| Ogólne reguły zamiast wartości na sztywno | Przy poprawie sekcji „Podmioty i osoby” zastrzegłem, że nie wolno wpisać stron testowej umowy na sztywno – poprawka musi działać dla każdego dokumentu. |

## Kluczowe prompty

Poniżej moje polecenia dla Claude Code, które najbardziej wpłynęły na projekt.
Wygładziłem je tylko językowo – treść i wymagania są takie, jakie przekazałem.

### 1. Architektura i stos technologiczny

```text
Zmieniamy podejście. Jako framework dla elementów korzystających z AI użyjemy LangChain,
bo daje większą kontrolę nad projektem. Do trybu JSON użyjemy Pydantic, bo pozwala
precyzyjnie modelować ustrukturyzowane odpowiedzi, które potem zamieniamy na JSON.
Dostawca modelu: OpenAI. Backend w całości w Pythonie – także zamiana PDF na tekst.
Wszystko trzymamy uporządkowane w jednym katalogu projektu; narzędzia instalujemy
dopiero wtedy, gdy będą potrzebne.
```

**Efekt:** jedna, spójna ścieżka przetwarzania w backendzie: FastAPI → pypdf → LangChain
→ OpenAI (Structured Outputs) → walidacja Pydantic.

### 2. Błąd w kwotach

```text
Zanim zrobimy demo, zajmijmy się wynikami AI. Po kilku testach widzę, że kwoty bywają
źle zapisane, np. 27 000 zostaje zapisane jako 27. To jest niedopuszczalne.
Zajmijmy się na razie tylko tym.
```

**Efekt:** kwoty przestały zależeć od modelu – parsuje je deterministyczny kod
(szczegóły niżej, w części o błędach).

### 3. Projekt OCR

```text
Proponuję wyjątek sprawdzający każdą stronę osobno: czy jest obrazem, z którego nie da
się odczytać tekstu metodą, którą już mamy wdrożoną. Tylko wtedy używamy funkcji wizji
modelu OpenAI, żeby odczytać tekst z obrazu, i dołączamy go do tekstu z pozostałych
stron. Zachowaj spójność z częściami programu, które już istnieją.
```

**Efekt:** OCR jako rozszerzenie istniejącego odczytu, a nie osobny tryb. Strona 11
testowej umowy (aneks w formie skanu) jest odczytywana w ok. 4 s, a pozostałe strony
dalej idą zwykłą ścieżką.

### 4. Sekcja „Podmioty i osoby”

```text
W sekcji „Podmioty i osoby” pojawiają się podmioty tylko pośrednio związane z umową.
Użyteczne po analizie są wyłącznie podmioty, których umowa bezpośrednio dotyczy – tutaj
„Nordwave Logistics sp. z o.o.” i „Kwadrat Software S.A.”. Nie kodujemy tego na sztywno:
popraw prompt odpowiedzialny za tę sekcję tak, żeby działał dla każdego dokumentu.
```

**Efekt:** z 5 organizacji (w tym produkty i urząd) do 2 właściwych stron w 5 na 5
przebiegów (szczegóły niżej).

### 5. Audyt bezpieczeństwa według briefu

```text
Sprawdzamy bezpieczeństwo, punkt po punkcie:
- klucz API nigdy we frontendzie ani w historii Git,
- CORS ograniczony do domeny demo,
- limit żądań i rozmiaru pliku,
- treść PDF to dane, nie instrukcje (prompt injection),
- bez dangerouslySetInnerHTML,
- informacja, że plik trafia do API AI.
```

**Efekt:** każdy punkt został sprawdzony testem, a nie tylko przeglądem kodu:
wyszukanie klucza w historii Git i w zbudowanym frontendzie, żądania z obcej domeny,
plik 11 MB, seria żądań ponad limit, PDF z próbą prompt injection. Audyt ujawnił też
błąd w limitach na Renderze (opisany niżej).

### Prompt w aplikacji: reguła dla „Podmiotów i osób” (`backend/app/prompts.py`)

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

### Kwoty: „27 000 zł” zapisane jako 27

**Problem.** Podczas testów zauważyłem, że model czasem zwraca złą wartość kwoty:
„27 000 zł” stawało się 27. Model gubił część liczby po spacji oddzielającej tysiące.

**Pierwsza próba AI była gorsza.** Claude Code najpierw zaostrzył prompt („wyciągnij
WSZYSTKIE kwoty”). Wynik się pogorszył: procenty trafiały do kwot, „4,2 mln zł”
stawało się 4,2 zł, a jedna data została wymyślona. Ta zmiana została wycofana.

**Poprawka.** Zmieniliśmy podział pracy: model przepisuje kwotę dokładnie tak, jak jest
w dokumencie, a liczbę wylicza kod (`backend/app/amounts.py`). Parser obsługuje spacje
i kropki jako separatory tysięcy, przecinek dziesiętny, skróty „tys.”, „mln”, „mld”
i pomija procenty. Test na umowie testowej: 75 z 75 kwot poprawnie zamienionych na
liczby. Commit: `3be88f6`.

### „Podmioty i osoby” zawierały podmioty niezwiązane bezpośrednio z umową

**Problem.** W sekcji „Podmioty i osoby” obok stron umowy pojawiały się podmioty tylko
wspomniane w treści. Za każdym razem (3 na 3 przebiegi) model zwracał:

```text
Nordwave Logistics sp. z o.o., Kwadrat Software S.A., SAP Business One, Microsoft 365, GUS
```

`SAP Business One` i `Microsoft 365` to produkty, z którymi wdrażany system ma się
integrować, a `GUS` pojawia się tylko jako źródło wskaźnika inflacji.

**Przyczyna.** Pierwotna reguła w prompcie kazała zbierać „firmy, instytucje i inne
podmioty prawne” i zakazywała produktów tylko jednym zdaniem. Model uznawał więc każdą
nazwę organizacji za podmiot dokumentu.

**Poprawka.** Bez wpisywania stron umowy na sztywno:

- reguła definiuje, kim są strony, zależnie od typu dokumentu (umowa, faktura, oferta,
  raport),
- reguła wylicza kategorie podmiotów, których nie należy zwracać (produkty i ich
  producenci, urzędy jako źródło danych, banki, podwykonawcy itd.),
- ta sama zasada dotyczy osób: tylko osoby działające w imieniu stron,
- dla długich dokumentów (map-reduce) kod odrzuca każdą nazwę spoza podmiotów
  znalezionych we fragmentach, więc model nie może niczego dopisać przy scalaniu.

| | Przed | Po |
|---|---|---|
| Organizacje | 5 (w tym 2 produkty i 1 urząd) | 2: Nordwave Logistics sp. z o.o., Kwadrat Software S.A. |
| Poprawne przebiegi | 0 / 3 | 5 / 5 (jedno wywołanie), 3 / 3 (map-reduce, 5 fragmentów) |

Commit: `47311d2`.

### Pole `meta` spoza formatu briefu

**Problem.** AI dodało do wyniku pole `meta` (model, liczba znaków, czas analizy).
Było przydatne technicznie, ale wynik przestał być dokładnie w formacie z sekcji 04
briefu.

**Poprawka.** Zdecydowałem o usunięciu pola. Wynik ma teraz dokładnie 7 pól z briefu,
a informacje o przetwarzaniu (OCR, przycięcie tekstu) idą w nagłówkach HTTP. Test
pilnuje, żeby lista pól zgadzała się z briefem. Commit: `a47503e`.

### Limit zapytań dało się obejść na Renderze

**Problem.** Podczas audytu bezpieczeństwa, który zleciłem, okazało się, że limit
zapytań brał adres IP z nagłówka `X-Forwarded-For`. Na Renderze klient może ten nagłówek
podrobić, bo serwer pośredniczący dopisuje do niego wartości zamiast je zastępować.
Zmieniając nagłówek, można było więc omijać limit analiz.

**Poprawka.** Adres IP jest brany z nagłówka `True-Client-IP` ustawianego przez
Cloudflare przed Renderem (opcja `TRUST_PROXY_HEADERS`). Sprawdziliśmy to na żywym
serwerze: podrobiony nagłówek jest nadpisywany prawdziwym adresem, a po 10 żądaniach
pojawia się błąd 429. Commit: `9c9deae`.

### Biała strona po uruchomieniu frontendu

**Problem.** Po pierwszej wersji frontendu strona była pusta, a w konsoli pojawiał się
błąd `destroy is not a function`. Funkcja „budząca” serwer była wywołana w `useEffect`
w skróconej formie strzałkowej, więc zwracała Promise. React traktował go jako funkcję
sprzątającą i przerywał renderowanie.

**Poprawka.** Funkcja nic nie zwraca (`void`), a błędy zapytania są ignorowane, bo
wybudzanie serwera jest tylko optymalizacją.

### Problemy ze środowiskiem i wersjami narzędzi

- **Vite 8 i Windows Smart App Control.** Vite 8 używa nowego natywnego pakietu
  (Rolldown), który Smart App Control blokował jako niepodpisany. AI próbowało obejść
  to zamiennikami. Zdecydowaliśmy nie osłabiać zabezpieczeń systemu i zostać przy
  Vite 7, który działa tak samo dla tego projektu.
- **TypeScript 7 i typescript-eslint.** Najnowszy TypeScript nie był obsługiwany przez
  typescript-eslint, więc lint nie działał. Wersja została przypięta do TypeScript 6.
- **`localStorage` w testach na Node 26.** Node ma wbudowany `localStorage`, który
  w testach przesłaniał ten z jsdom, przez co testy historii nie działały. W konfiguracji
  testów dodaliśmy prosty magazyn w pamięci.

### Wybór modelu

Na etapie budowy backendu przyjęliśmy model, który w pierwszym teście wyglądał na
najlepszy kompromis, a ostateczny wybór odłożyłem do testów całej aplikacji. Wtedy
porównałem kilka modeli na tej samej umowie. `gpt-5.4-mini` z rozumowaniem
`low` nie wymyśla wartości, ale bywa niestabilny: w kolejnych przebiegach znajdował
od 5 do 8 z 8 kluczowych kwot. Modele `luna` były dokładniejsze, lecz zbyt wolne jak na
wymóg 30 s, więc świadomie zostałem przy szybszym modelu. Opisuję to w README jako
znane ograniczenie.
