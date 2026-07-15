# LLM Zoomcamp 2026 - Homework 5: Monitoring

Homework 5 workspace for Module 5, which instruments the course-lessons RAG with OpenTelemetry, saves spans to SQLite, and inspects timing, token, and cost metrics.

## Homework Review

The homework reuses the same 72 lesson-page RAG from earlier modules:

- `starter.py` loads lesson markdown files from GitHub at commit `8c1834d`, indexes them with `minsearch`, and creates a `RAGBase`.
- `rag_helper.py` contains the base `rag`, `search`, and `llm` methods.
- The new work is tracing: wrap `rag`, `search`, and `llm` in OpenTelemetry spans.
- Q2 adds `input_tokens`, `output_tokens`, and `cost` attributes to the `llm` span.
- Q4 swaps the console exporter for a custom SQLite exporter.
- Q5 and Q6 query `traces.db` with SQL or pandas.

Relevant course material:

- `05-monitoring/code/metrics.py`: token and cost calculation pattern.
- `05-monitoring/code/db_query.py`: querying stored monitoring data.
- `05-monitoring/code/dashboard.py`: simple Streamlit dashboard pattern.
- `05-monitoring/lessons/14-next-steps.md`: where OpenTelemetry fits in production monitoring.

## Setup

Install dependencies:

```bash
uv sync
```

Create your local environment file:

```bash
cp .env.example .env
```

Then set:

```bash
OPENAI_API_KEY=your_key_here
```

## Run The Homework

Start with the notebook:

```bash
uv run jupyter notebook
```

Open `homework.ipynb` and run the cells in order.

You can also use the script directly:

```bash
uv run python homework.py --exporter console --runs 1
uv run python homework.py --exporter sqlite --reset-db --runs 4
```

Launch the optional trace dashboard after creating `traces.db`:

```bash
uv run streamlit run dashboard.py
```

## Homework Answers

Use the same query for all questions:

```text
How does the agentic loop keep calling the model until it stops?
```

Fill the answers after running the console and SQLite exporters:

| Question | Answer | Evidence |
| --- | --- | --- |
| Q1. First trace | TBD | Count `ReadableSpan` entries from `uv run python homework.py --exporter console --runs 1`. |
| Q2. Capturing metrics as span attributes | TBD | Read `input_tokens` from the `llm` span. |
| Q3. Span timing | TBD | Compare `search` and `llm` span durations. |
| Q4. Saving traces to SQLite | TBD | Inspect distinct `name` values in the `spans` table. |
| Q5. Querying trace data | TBD | Sum `duration_ms` by span name, excluding `rag`. |
| Q6. Token stability across runs | TBD | Compare `input_tokens` across four `llm` spans. |

## Files

- `homework.ipynb`: guided notebook skeleton for Q1-Q6.
- `homework.py`: reusable tracing, SQLite exporter, and analysis helpers.
- `dashboard.py`: optional Streamlit dashboard over `traces.db`.
- `starter.py` and `rag_helper.py`: copied starter package from the homework prompt.
- `pyproject.toml`: dependencies for `uv sync`.
