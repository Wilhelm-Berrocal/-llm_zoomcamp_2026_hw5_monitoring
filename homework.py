"""Helpers for LLM Zoomcamp 2026 Homework 5.

This file keeps the course starter code intact and puts the monitoring
work in a traced subclass plus a SQLite span exporter.
"""

from __future__ import annotations

import argparse
import sqlite3
from collections.abc import Iterable
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import Tracer

from rag_helper import RAGBase


QUERY = "How does the agentic loop keep calling the model until it stops?"
DEFAULT_DB_PATH = "traces.db"


def calculate_cost(model: str, usage) -> float:
    """Cost formula from module 5 lesson code."""
    if usage is None:
        return 0.0

    if "gpt-5.4-mini" in model:
        return (usage.input_tokens * 0.15 + usage.output_tokens * 0.60) / 1_000_000

    return 0.0


class RAGTraced(RAGBase):
    """RAGBase instrumented with one span each for rag, search, and llm."""

    def __init__(self, *args, tracer: Tracer, **kwargs):
        super().__init__(*args, **kwargs)
        self.tracer = tracer

    def rag(self, query):
        with self.tracer.start_as_current_span("rag") as span:
            span.set_attribute("query", query)
            answer = super().rag(query)
            span.set_attribute("answer_length", len(answer or ""))
            return answer

    def search(self, query, num_results=5):
        with self.tracer.start_as_current_span("search") as span:
            span.set_attribute("query", query)
            span.set_attribute("num_results", num_results)
            results = super().search(query, num_results=num_results)
            span.set_attribute("result_count", len(results))
            return results

    def llm(self, prompt):
        with self.tracer.start_as_current_span("llm") as span:
            response = super().llm(prompt)
            usage = response.usage

            span.set_attribute("model", self.model)
            span.set_attribute("prompt_length", len(prompt))

            if usage is not None:
                span.set_attribute("input_tokens", usage.input_tokens)
                span.set_attribute("output_tokens", usage.output_tokens)
                span.set_attribute("total_tokens", usage.total_tokens)
                span.set_attribute("cost", calculate_cost(self.model, usage))

            return response


class SQLiteSpanExporter(SpanExporter):
    """OpenTelemetry exporter that stores finished spans in SQLite."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH):
        self.db_path = str(db_path)
        self.conn: sqlite3.Connection | None = sqlite3.connect(self.db_path)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS spans (
                name TEXT,
                start_time INTEGER,
                end_time INTEGER,
                input_tokens INTEGER,
                output_tokens INTEGER,
                cost REAL
            )
            """
        )
        self.conn.commit()

    def export(self, spans: Iterable[ReadableSpan]) -> SpanExportResult:
        if self.conn is None:
            return SpanExportResult.FAILURE

        for span in spans:
            attrs = dict(span.attributes or {})
            self.conn.execute(
                "INSERT INTO spans VALUES (?, ?, ?, ?, ?, ?)",
                (
                    span.name,
                    span.start_time,
                    span.end_time,
                    attrs.get("input_tokens"),
                    attrs.get("output_tokens"),
                    attrs.get("cost"),
                ),
            )

        self.conn.commit()
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        return True


def configure_tracing(
    exporter: str = "console",
    db_path: str | Path = DEFAULT_DB_PATH,
) -> tuple[TracerProvider, Tracer]:
    """Create a fresh tracer provider for scripts or notebook cells."""
    provider = TracerProvider()

    if exporter == "console":
        span_exporter: SpanExporter = ConsoleSpanExporter()
    elif exporter == "sqlite":
        span_exporter = SQLiteSpanExporter(db_path)
    else:
        msg = f"Unsupported exporter: {exporter}"
        raise ValueError(msg)

    provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    tracer = provider.get_tracer("llm-zoomcamp")
    return provider, tracer


def build_traced_rag(tracer: Tracer, model: str = "gpt-5.4-mini") -> RAGTraced:
    """Load environment variables, import the starter index, and build RAG."""
    load_dotenv()

    from starter import client, index

    return RAGTraced(
        index=index,
        llm_client=client if client is not None else OpenAI(),
        tracer=tracer,
        model=model,
    )


def run_query(rag: RAGTraced, query: str = QUERY) -> str:
    return rag.rag(query)


def spans_dataframe(db_path: str | Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM spans", conn)

    if not df.empty:
        df["duration_ms"] = (df["end_time"] - df["start_time"]) / 1_000_000

    return df


def duration_by_span(df: pd.DataFrame) -> pd.DataFrame:
    children = df[df["name"] != "rag"].copy()
    return (
        children.groupby("name", as_index=False)["duration_ms"]
        .sum()
        .sort_values("duration_ms", ascending=False)
    )


def input_token_values(df: pd.DataFrame) -> list[int]:
    values = df.loc[df["name"] == "llm", "input_tokens"].dropna()
    return [int(value) for value in values]


def token_variation(tokens: list[int]) -> dict[str, float | int | None]:
    if not tokens:
        return {"min": None, "max": None, "relative_range": None}

    min_tokens = min(tokens)
    max_tokens = max(tokens)
    relative_range = None if min_tokens == 0 else (max_tokens - min_tokens) / min_tokens

    return {
        "min": min_tokens,
        "max": max_tokens,
        "relative_range": relative_range,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exporter", choices=["console", "sqlite"], default="console")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--db-path", default=DEFAULT_DB_PATH)
    parser.add_argument("--query", default=QUERY)
    parser.add_argument("--reset-db", action="store_true")
    args = parser.parse_args()

    if args.exporter == "sqlite" and args.reset_db:
        Path(args.db_path).unlink(missing_ok=True)

    provider, tracer = configure_tracing(args.exporter, args.db_path)
    rag = build_traced_rag(tracer)

    for run_number in range(1, args.runs + 1):
        answer = run_query(rag, args.query)
        print(f"\nRun {run_number}")
        print(answer)

    provider.force_flush()
    provider.shutdown()

    if args.exporter == "sqlite":
        df = spans_dataframe(args.db_path)
        print("\nSpan names")
        print(df["name"].value_counts())
        print("\nDuration by span, excluding rag")
        print(duration_by_span(df))
        tokens = input_token_values(df)
        print("\nLLM input tokens")
        print(tokens)
        print(token_variation(tokens))


if __name__ == "__main__":
    main()
