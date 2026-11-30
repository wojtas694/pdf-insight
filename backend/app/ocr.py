"""OCR stron-skanów przez model wizyjny OpenAI (LangChain) i złożenie pełnego tekstu PDF.

Zasada: strony z warstwą tekstową czytamy klasycznie (pypdf). Tylko wtedy, gdy strona jest
obrazem bez tekstu (skan), renderujemy ją do JPEG i prosimy model o przepisanie tekstu.
Tekst z OCR trafia w miejsce tej strony, a dalej przechodzi zwykłą ścieżką analizy.
Błąd OCR jednej strony nie przerywa analizy – strona trafia do „unread_pages”.
"""

import asyncio
import base64
import logging
from typing import Any, Protocol

from fastapi.concurrency import run_in_threadpool
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable

from app.config import Settings
from app.pdf_reader import ExtractedPdf, assemble_text, read_pages, render_pages
from app.prompts import OCR_EMPTY, OCR_PROMPT

logger = logging.getLogger(__name__)

MAX_OCR_CHARS_PER_PAGE = 20_000  # bezpiecznik na wypadek „rozgadanej” odpowiedzi modelu


class PageReader(Protocol):
    async def read_page(self, image: bytes, page_number: int) -> str: ...


class LangChainPageReader:
    def __init__(self, chain: Runnable[dict[str, Any], str]) -> None:
        self._chain = chain

    async def read_page(self, image: bytes, page_number: int) -> str:
        text = await self._chain.ainvoke(
            {"page": page_number, "image": base64.b64encode(image).decode("ascii")}
        )
        text = text.strip()
        return "" if text == OCR_EMPTY else text[:MAX_OCR_CHARS_PER_PAGE]


async def _read_scans(
    reader: PageReader, indices: list[int], images: list[bytes], max_concurrency: int
) -> dict[int, str]:
    semaphore = asyncio.Semaphore(max_concurrency)

    async def read_one(index: int, image: bytes) -> tuple[int, str]:
        async with semaphore:  # ograniczamy liczbę równoległych zapytań do API
            try:
                return index, await reader.read_page(image, index + 1)
            except Exception as exc:  # OCR jednej strony nie może przerwać całej analizy
                logger.warning("OCR strony %d nie powiódł się: %s", index + 1, exc)
                return index, ""

    results = await asyncio.gather(
        *(read_one(i, img) for i, img in zip(indices, images, strict=True))
    )
    return {index: text for index, text in results if text}


async def extract_document(
    data: bytes, settings: Settings, reader: PageReader | None
) -> ExtractedPdf:
    """Pełny odczyt PDF: warstwa tekstowa + OCR skanów (do limitu MAX_OCR_PAGES)."""
    # Operacje CPU (pypdf, renderowanie) – w osobnym wątku, by nie blokować serwera
    pages = await run_in_threadpool(read_pages, data, settings.max_text_chars)

    ocr_texts: dict[int, str] = {}
    if reader is not None and pages.scanned and settings.max_ocr_pages > 0:
        targets = pages.scanned[: settings.max_ocr_pages]
        if len(pages.scanned) > len(targets):
            logger.info("Skanów: %d, OCR tylko dla %d", len(pages.scanned), len(targets))
        images = await run_in_threadpool(render_pages, data, targets, settings.ocr_dpi)
        ocr_texts = await _read_scans(reader, targets, images, settings.max_concurrency)

    return await run_in_threadpool(assemble_text, pages, ocr_texts, settings.max_text_chars)


def build_openai_page_reader(settings: Settings) -> LangChainPageReader:
    # Import tutaj, aby testy mogły działać bez konfiguracji OpenAI (jak w analyzer.py)
    from langchain_openai import ChatOpenAI

    if settings.openai_api_key is None:
        raise RuntimeError("Brak OPENAI_API_KEY")

    llm = ChatOpenAI(
        model=settings.openai_model,  # ten sam model – obsługuje obrazy (vision)
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
        max_retries=1,
        reasoning_effort=settings.reasoning_effort,
    )
    # LCEL: prompt z obrazem -> model -> zwykły tekst
    return LangChainPageReader(OCR_PROMPT | llm | StrOutputParser())
