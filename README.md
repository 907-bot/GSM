# Global Scientific Memory OS (GSM-OS)

A scientific literature ingestion, knowledge-graph link prediction, and bottleneck/hypothesis analysis platform built with FastAPI, Qdrant, Neo4j, Celery/Redis, and React.

---

## Quick Start

### 1. Environment & Installation

Core runtime dependencies install quickly without downloading multi-GB PyTorch/CUDA wheels:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip

# Lightweight install (uses remote HuggingFace embeddings API or hash fallback in tests)
pip install -e ".[dev]"

# Optional: install local sentence-transformers embeddings (pulls PyTorch)
pip install -e ".[dev,embeddings]"
```

### 2. Security & Configuration

Copy `.env.example` to `.env` before running:

```bash
cp .env.example .env
```

* **Production vs Development:**
  * `ENVIRONMENT=production` (default) **refuses to start** if `JWT_SECRET_KEY` is still a default placeholder or shorter than 32 characters, and enforces JWT / `X-API-Key` authentication (`require_auth`) on all LLM, search, bottleneck, hypothesis, and publishing endpoints.
  * For local-only testing, set `ENVIRONMENT=development` or generate a strong secret (`python -c "import secrets; print(secrets.token_hex(32))"`).
* **Provisioning Admin/Researcher Accounts:**  
  GSM-OS does **not** seed default login credentials on startup. Create an initial user via CLI or register via `POST /auth/register`:
  ```bash
  gsm create-admin --email admin@yourlab.org --name "Lab Admin" --role admin
  ```
* **Live LLM Keys (Required for LLM Synthesis):**  
  Configure at least one provider (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `HUGGINGFACE_API_KEY`, or local `OLLAMA_ENDPOINT`). Without a live LLM, `/llm/generate` and streaming endpoints fail honestly with **HTTP 503** instead of emitting canned responses (unless `ALLOW_DEMO_MODE=true` is explicitly enabled), while `BottleneckEngine` falls back strictly to extractive abstract-sentence analysis.

### 3. Running Infrastructure & Server

```bash
docker compose up -d qdrant neo4j redis
gsm serve            # Starts Uvicorn on 0.0.0.0:8000 (use --reload for local dev)
gsm worker           # Optional Celery worker for queued background gap analysis
```

Frontend development & build:

```bash
cd frontend && npm ci && npm run build
```

---

## Empirical Evaluation & Benchmarks

Run the local verification and benchmark suites via CLI:

```bash
gsm benchmark
gsm eval-bottlenecks              # Runs 24-paper evaluation in extractive fallback or live LLM mode
gsm eval-bottlenecks --require-live-llm   # Requires a live GROQ_API_KEY / Ollama / OpenRouter connection
```

### Measured Offline Evaluation Results (Observed Locally)

| Benchmark Suite | Scope | Metric | Measured Result | Mode / Caveats |
| :--- | :--- | :--- | :--- | :--- |
| **24-Paper Labelled Bottleneck Eval** | 24 abstracts across Quantum Computing, AI/ML, Gene Therapy, Materials Science (18 positive, 6 negative controls) | Precision / Recall / F1 | **1.000 / 0.889 / 0.941** | Measured in `extractive_fallback` mode (`provider: none`). Gold Technical Term Grounding: **88.9%**. Quantum vs. AI/ML Jaccard vocabulary overlap: **0.0815**. |
| **SciFact Claim NLI** | 8 curated claim–evidence pairs | Macro-F1 / Precision | **1.000 / 1.000** | Uses local `all-MiniLM-L6-v2` embeddings + polarity verification. |
| **KG Link Prediction** | 10 curated triplets (Poincaré hyperbolic distance) | MRR / Hits@1 | **0.845 / 80.0%** | Evaluated over local benchmark triplets. |
| **Swanson Historical Backtest** | Raynaud/Fish Oil (1986) & Migraine/Magnesium (1988) | Top-1 Acc / Mean $p$-value | **50.0% / 0.0160** | Permutation test ($N=500$). Raynaud ranked #1, Migraine ranked #3. |

> **Honest Scope Notes:**
> * Run `gsm eval-bottlenecks --require-live-llm` with an active `GROQ_API_KEY` or Ollama server to benchmark live LLM extraction quality directly in your environment.
> * When external search APIs (arXiv, OpenAlex, PubMed, Semantic Scholar) are unreachable and local DB has zero matching papers, `GapAnalyzerEngine` returns `mode: "no_literature_available"` (`papers_analyzed_count: 0`) rather than synthesizing placeholder papers.

---

## Architecture

- **Episodic Memory:** Qdrant vector database for paper/finding vectors + SQLite/PostgreSQL for relational metadata
- **Semantic Memory:** Neo4j knowledge graph for concept relationships (`ping()` checked strictly by `/health/readiness`)
- **Research Agents:** Concurrent arXiv, PubMed, OpenAlex, Semantic Scholar, bioRxiv/medRxiv, and CORE ingestion with bounded timeouts
- **Engines:** `BottleneckEngine`, `ContradictionEngine`, `HypothesisGenerator`, `GapAnalyzerEngine`, `NoveltyEngine`, `GraphDiscoveryEngine`, `PaperPublisherEngine`, `ScientificExtractor`
- **Task Queue:** Celery + Redis with automatic async event-loop failover when no worker is attached
- **Frontend:** React + TypeScript + Tailwind + Nginx (`proxy_read_timeout 300s`)
