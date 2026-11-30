"""Analiza tekstu przez LLM (LangChain + OpenAI Structured Outputs).

Przepływ:
- krótki tekst  -> jedno wywołanie (SINGLE_PROMPT -> DocumentAnalysis),
- długi tekst   -> map-reduce: każdy fragment osobno (CHUNK_PROMPT -> ChunkAnalysis, równolegle),
                   potem scalenie (MERGE_PROMPT -> DocumentAnalysis). Encje, kwoty i daty
                   łączymy deterministycznie w Pythonie, żeby model niczego nie zgubił.
Każde wywołanie ma dokładnie 1 ponowną próbę przy niepoprawnej odpowiedzi (wymóg briefu).
"""

import asyncio
import datetime as dt
import json
import logging
from collections.abc import Iterable
from typing import Any, Protocol

from langchain_core.exceptions import ModelRefusalError, OutputParserException
from langchain_core.runnables import Runnable
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, ValidationError

from app.amounts import resolve_amounts
from app.config import Settings
from app.pdf_reader import ExtractedPdf
from app.prompts import (
    CHUNK_PROMPT,
    MERGE_PROMPT,
    SINGLE_PROMPT,
    sanitize_file_name,
    sanitize_untrusted,
)
from app.schemas import (
    AmountMention,
    AnalysisMeta,
    AnalysisResult,
    ChunkAnalysis,
    DateMention,
    DocumentAnalysis,
    DocumentInfo,
    Entities,
)

logger = logging.getLogger(__name__)

# Błędy oznaczające „model odpowiedział, ale niepoprawnie” – tylko te ponawiamy
RETRYABLE_ERRORS = (ValidationError, OutputParserException, ModelRefusalError)
MAX_ATTEMPTS = 2  # pierwsza próba + 1 ponowna


class AnalysisError(Exception):
    """Model dwukrotnie zwrócił odpowiedź niezgodną ze schematem."""


class Analyzer(Protocol):
    async def analyze(self, pdf: ExtractedPdf, file_name: str) -> AnalysisResult: ...


async def invoke_validated[M: BaseModel](
    chain: Runnable[dict[str, Any], Any], payload: dict[str, Any], schema: type[M]
) -> M:
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            raw = await chain.ainvoke(payload)
            # Walidujemy ponownie niezależnie od tego, co zwrócił łańcuch
            return schema.model_validate(raw.model_dump() if isinstance(raw, BaseModel) else raw)
        except RETRYABLE_ERRORS as exc:
            last_error = exc
            logger.warning("Niepoprawna odpowiedź modelu (próba %d): %s", attempt, exc)
    raise AnalysisError("Model nie zwrócił poprawnych danych.") from last_error


def _unique(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.strip().casefold()
        if key and key not in seen:
            seen.add(key)
            result.append(item.strip())
    return result


def merge_entities(parts: list[ChunkAnalysis]) -> Entities:
    return Entities(
        organizations=_unique(o for p in parts for o in p.entities.organizations),
        people=_unique(n for p in parts for n in p.entities.people),
    )


def select_known(chosen: list[str], candidates: list[str]) -> list[str]:
    """Wybór modelu ograniczony do kandydatów z fragmentów (model niczego nie dopisze).

    Pusty wybór = model nie wskazał nikogo, więc zostają wszyscy kandydaci.
    """
    by_key = {c.strip().casefold(): c for c in candidates}
    selected = _unique(by_key[k] for c in chosen if (k := c.strip().casefold()) in by_key)
    return selected or candidates


def select_entities(merged: Entities, parts: list[ChunkAnalysis]) -> Entities:
    candidates = merge_entities(parts)
    return Entities(
        organizations=select_known(merged.organizations, candidates.organizations),
        people=select_known(merged.people, candidates.people),
    )


def merge_amounts(parts: list[ChunkAnalysis]) -> list[AmountMention]:
    # Duplikaty usuwa resolve_amounts – dopiero po policzeniu wartości da się je porównać
    return [a for p in parts for a in p.amounts]


def merge_dates(parts: list[ChunkAnalysis]) -> list[DateMention]:
    seen: set[tuple[str, str]] = set()
    result: list[DateMention] = []
    for mention in (d for p in parts for d in p.dates):
        key = (mention.date, mention.context.strip().casefold())
        if key not in seen:
            seen.add(key)
            result.append(mention)
    return result


class LangChainAnalyzer:
    def __init__(
        self,
        *,
        single_chain: Runnable[dict[str, Any], Any],
        chunk_chain: Runnable[dict[str, Any], Any],
        merge_chain: Runnable[dict[str, Any], Any],
        model_name: str,
        chunk_size: int,
        chunk_overlap: int,
        max_concurrency: int,
    ) -> None:
        self._single = single_chain
        self._chunk = chunk_chain
        self._merge = merge_chain
        self._model_name = model_name
        self._chunk_size = chunk_size
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def analyze(self, pdf: ExtractedPdf, file_name: str) -> AnalysisResult:
        safe_name = sanitize_file_name(file_name)
        text = sanitize_untrusted(pdf.text)

        chunks = [text] if len(text) <= self._chunk_size else self._splitter.split_text(text)
        if len(chunks) == 1:
            analysis = await invoke_validated(
                self._single,
                {"file_name": safe_name, "pages": pdf.pages, "text": chunks[0]},
                DocumentAnalysis,
            )
        else:
            analysis = await self._map_reduce(chunks, safe_name, pdf.pages)

        return AnalysisResult(
            document=DocumentInfo(
                fileName=safe_name,
                pages=pdf.pages,
                **analysis.document.model_dump(),
            ),
            summary=analysis.summary,
            keyPoints=analysis.keyPoints,
            entities=analysis.entities,
            amounts=resolve_amounts(analysis.amounts),  # tekst kwoty -> liczba (w Pythonie)
            dates=analysis.dates,
            keywords=analysis.keywords,
            meta=AnalysisMeta(
                model=self._model_name,
                chunks=len(chunks),
                characters=len(pdf.text),
                truncated=pdf.truncated,
                ocrPages=list(pdf.ocr_pages),
                unreadPages=list(pdf.unread_pages),
                generatedAt=dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            ),
        )

    async def _map_reduce(self, chunks: list[str], file_name: str, pages: int) -> DocumentAnalysis:
        async def analyse_chunk(index: int, chunk: str) -> ChunkAnalysis:
            async with self._semaphore:  # ograniczamy liczbę równoległych zapytań do API
                return await invoke_validated(
                    self._chunk,
                    {
                        "file_name": file_name,
                        "part": index + 1,
                        "parts": len(chunks),
                        "text": chunk,
                    },
                    ChunkAnalysis,
                )

        parts = await asyncio.gather(*(analyse_chunk(i, c) for i, c in enumerate(chunks)))

        notes = json.dumps(
            [
                {
                    "fragment": i + 1,
                    "document": p.document.model_dump(),
                    "summary": p.summary,
                    "keyPoints": p.keyPoints,
                    "keywords": p.keywords,
                    "entities": p.entities.model_dump(),
                }
                for i, p in enumerate(parts)
            ],
            ensure_ascii=False,
        )
        merged = await invoke_validated(
            self._merge,
            {"file_name": file_name, "pages": pages, "notes": sanitize_untrusted(notes)},
            DocumentAnalysis,
        )
        # Encje: model wybiera strony dokumentu, ale tylko spośród encji z fragmentów.
        # Kwoty i daty: deterministyczna unia wyników wszystkich fragmentów.
        return merged.model_copy(
            update={
                "entities": select_entities(merged.entities, parts),
                "amounts": merge_amounts(parts),
                "dates": merge_dates(parts),
            }
        )


def build_openai_analyzer(settings: Settings) -> LangChainAnalyzer:
    # Import tutaj, aby testy mogły działać bez konfiguracji OpenAI
    from langchain_openai import ChatOpenAI

    if settings.openai_api_key is None:
        raise RuntimeError("Brak OPENAI_API_KEY")

    llm = ChatOpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
        max_retries=1,  # ponowienie przy błędach sieci/API (osobne od ponowienia walidacji)
        reasoning_effort=settings.reasoning_effort,
    )

    def structured(schema: type[BaseModel]) -> Runnable[Any, Any]:
        # method="json_schema" + strict=True => OpenAI Structured Outputs: odpowiedź musi
        # spełniać JSON Schema wygenerowany z modelu Pydantic
        return llm.with_structured_output(schema, method="json_schema", strict=True)

    return LangChainAnalyzer(
        single_chain=SINGLE_PROMPT | structured(DocumentAnalysis),
        chunk_chain=CHUNK_PROMPT | structured(ChunkAnalysis),
        merge_chain=MERGE_PROMPT | structured(DocumentAnalysis),
        model_name=settings.openai_model,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        max_concurrency=settings.max_concurrency,
    )
