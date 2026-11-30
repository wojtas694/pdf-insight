"""Konfiguracja aplikacji wczytywana ze zmiennych środowiskowych (lub pliku .env)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # OpenAI – klucz istnieje wyłącznie po stronie serwera
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-5.4-mini"
    # "low" – najlepszy kompromis jakość/czas w testach (ok. 7-9 s dla 12-stronicowej umowy)
    openai_reasoning_effort: str | None = "low"
    openai_timeout_seconds: float = 40.0

    # CORS – lista domen rozdzielona przecinkami
    allowed_origins: str = "http://localhost:5173"

    # Limity wejścia i dzielenia długich dokumentów
    max_file_mb: int = 10
    max_text_chars: int = 150_000
    chunk_size: int = 24_000
    chunk_overlap: int = 500
    max_concurrency: int = 6

    # OCR stron bez warstwy tekstowej (skanów) przez model wizyjny OpenAI
    ocr_enabled: bool = True
    max_ocr_pages: int = 10  # limit kosztu i czasu: dalsze skany są pomijane
    ocr_dpi: int = 150  # A4 przy 150 DPI = ok. 1240x1754 px – czytelne i niezbyt duże

    # Ochrona przed nadużyciami (i przed wyczerpaniem środków na koncie OpenAI)
    rate_limit_per_ip: int = 10
    rate_limit_window_seconds: int = 600
    daily_request_limit: int = 300
    # Adres IP klienta z nagłówka True-Client-IP / CF-Connecting-IP (ustawia go Cloudflare
    # przed Renderem). Włączać TYLKO za takim serwerem pośredniczącym – bez niego nagłówek
    # podaje sam klient i mógłby obejść limit. X-Forwarded-For na Renderze da się podrobić.
    trust_proxy_headers: bool = False

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def max_file_bytes(self) -> int:
        return self.max_file_mb * 1024 * 1024

    @property
    def reasoning_effort(self) -> str | None:
        # Pusta wartość w .env oznacza „nie wysyłaj parametru”
        return self.openai_reasoning_effort or None


@lru_cache
def get_settings() -> Settings:
    return Settings()
