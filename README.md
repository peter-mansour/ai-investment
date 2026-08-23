# AI Investment Research Platform

The aim of the project is to build an AI-powered investment research system that combines deterministic quantitative analysis with AI-driven qualitative analysis to produce more informed, transparent, and explainable investment insights. Deterministic models are used for objective and repeatable calculations such as financial metrics, valuation, risk, technical indicators, stock scoring, and backtesting, while AI is used to interpret unstructured information such as SEC filings, earnings reports, news, risks, and business outlook. Combining both approaches allows the system to benefit from the reliability and testability of traditional quantitative methods while using AI to understand context and information that is difficult to capture through fixed rules alone.

## Project Specification

**Version:** 2.0
**Status:** Implementation-ready
**Architecture:** Local-first
**Cost Target:** $0
**Database:** SQLite
**Backend:** Python 3.12+ / FastAPI
**Frontend:** Next.js / React / TypeScript
**AI:** Google Gemini via `google-genai`, optional Ollama via `ollama`
**Primary Goal:** Investment research and stock analysis — not automated trading.
**Primary market universe:** User-supplied tickers initially; S&P 500 universe later
**Primary market-data source:** Yahoo Finance through `yfinance`
**Primary fundamental source:** SEC EDGAR APIs
**Economic source:** FRED API, optional
**News source:** RSS feeds

---

# 1. Core Requirements

The application MUST:

* Run locally on the user's computer.
* Use SQLite as the primary database.
* Avoid paid infrastructure.
* Prefer free/public APIs and data sources.
* Keep API keys on the backend only.
* Separate deterministic quantitative analysis from AI analysis.
* Store historical recommendations so performance can be evaluated.
* Support backtesting.
* Never execute trades automatically.
* Make recommendations explainable and reproducible.

The system SHOULD eventually be able to operate completely without paid APIs by replacing Gemini with a local LLM.

---

# 2. High-Level Architecture

```text
                    EXTERNAL DATA
                         |
        +----------------+----------------+
        |                |                |
      Yahoo              SEC             RSS
        |                |                |
        v                v                v
   Market Provider   SEC Provider    News Provider
        |                |                |
        +----------------+----------------+
                         |
                Canonical Data Layer
                         |
          +--------------+--------------+
          |                             |
          v                             v
   Deterministic Engine          Document Engine
          |                             |
          v                             v
   Financial Metrics              Filing Chunks
   Technical Indicators           FTS Retrieval
   Factor Scores                       |
   Quant Score                         |
          |                            |
          +-------------+--------------+
                        |
                Research Context
                        |
                        v
                  AIProvider
                  /        \
             Gemini       Ollama
                  \        /
                   v      v
                Structured
               ResearchReport
                        |
                        v
                 Evidence Layer
                        |
                        v
               Recommendation
                        |
             +----------+----------+
             |                     |
             v                     v
       Forward Evaluation      Backtesting
             |                     |
             +----------+----------+
                        |
                        v
                     SQLite
                        |
                        v
                    Next.js
```

---

# 3. Free Data / API Strategy

## External API and SDK Matrix

| Capability      | API                                                   | Python package         | Auth       | MVP      |
| --------------- | ----------------------------------------------------- | ---------------------- | ---------- | -------- |
| Market prices   | Yahoo Finance public data accessed through `yfinance` | `yfinance`             | None       | Yes      |
| SEC submissions | `data.sec.gov/submissions`                            | `httpx`                | User-Agent | Yes      |
| SEC XBRL        | `data.sec.gov/api/xbrl/companyfacts`                  | `httpx`                | User-Agent | Yes      |
| SEC filings     | SEC EDGAR Archives                                    | `httpx`                | User-Agent | Yes      |
| SEC RSS         | SEC RSS                                               | `feedparser`/`httpx`   | None       | Later    |
| Macro           | FRED REST API                                         | `httpx`                | API key    | Later    |
| News            | RSS                                                   | `httpx` + `feedparser` | Usually none | Yes    |
| Gemini          | Gemini API                                            | `google-genai`         | API key    | Yes      |
| Local LLM       | Ollama REST API                                       | `ollama`               | None       | Optional |
| Database        | SQLite                                                | `SQLAlchemy`           | None       | Yes      |

## 3.1 Market Data — Yahoo Finance

**Yahoo Finance via `yfinance`**

Used for:

* Current prices
* Historical OHLCV (daily bars: date, open, high, low, close, volume)
* Adjusted close values
* Dividends and stock splits
* Basic company information

Python package: `yfinance`

Primary operations:

```python
yf.Ticker(ticker).history(...)
yf.Ticker(ticker).actions
yf.Ticker(ticker).dividends
yf.Ticker(ticker).splits
yf.Ticker(ticker).info
yf.download(...)
```

Store both raw and adjusted values when available. Do not use adjusted prices as a substitute for corporate-action records.

The application must isolate this behind `MarketDataProvider` so it can be replaced later.

```python
class MarketDataProvider(Protocol):
    async def get_security_info(self, ticker: str) -> SecurityInfo: ...
    async def get_daily_prices(self, ticker: str, start: date, end: date) -> list[PriceBar]: ...
    async def get_actions(self, ticker: str, start: date | None = None, end: date | None = None) -> list[CorporateAction]: ...
```

Implementation: `YahooFinanceProvider`

`yfinance` is intended for research/educational/personal use. Deployment and data usage MUST remain consistent with applicable Yahoo/yfinance terms.

---

## 3.2 SEC Data — EDGAR

**SEC EDGAR** is the authoritative source for U.S. company filing and XBRL financial information.

Used for:
* 10-K, 10-Q, 8-K
* Company facts and XBRL financial information
* Filing metadata

Do NOT depend on a third-party SEC SDK. Use `httpx` directly for control over User-Agent, rate limiting, caching, raw response storage, retries, and point-in-time metadata.

**Required User-Agent:**

```env
SEC_USER_AGENT="AI Investment Research Platform contact@example.com"
```

Every SEC request MUST contain an identifying User-Agent.

**SEC API Endpoints:**

```http
# Company submissions (filing history, accession numbers, form types, dates)
GET https://data.sec.gov/submissions/CIK##########.json

# Company Facts (normalized XBRL facts)
GET https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json

# Filing documents
https://www.sec.gov/Archives/edgar/data/{cik}/{accession_without_dashes}/{primary_document}
```

The CIK MUST be zero-padded to 10 digits (e.g. `CIK0000320193`).

The exact document URL MUST be constructed from SEC submission metadata.

For large-scale ingestion, support `companyfacts.zip` / `submissions.zip` bulk archives. MVP SHOULD use per-company APIs; bulk ingestion can be added later.

Create: `SECDataProvider`

Responsibilities: `get_company()`, `get_filings()`, `get_filing()`, `get_company_facts()`, `download_filing()`

---

## 3.3 Economic Data — FRED

**FRED** — optional, defer in MVP unless macro context is required.

Used for: Federal funds rate, Treasury yields, CPI, unemployment, GDP, inflation.

```env
FRED_API_KEY=
```

Base URL: `https://api.stlouisfed.org/fred/`

Example endpoint: `GET /series/observations` with parameters `series_id`, `api_key`, `file_type=json`, `observation_start`, `observation_end`.

Use `httpx` rather than making `fredapi` a core dependency.

The UI must include, when FRED is enabled:

> This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.

Create: `EconomicDataProvider`

---

## 3.4 News — RSS

The MVP avoids paid news APIs.

Sources: Google News RSS, company RSS feeds, SEC 8-K, public RSS feeds.

Use `httpx` + `feedparser`. News is supplemental and MUST NOT be considered complete market coverage.

Create: `RSSNewsProvider`

---

## 3.5 AI — Gemini

Use the current `google-genai` SDK (not the legacy `google-generativeai`).

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=
```

The API key MUST remain server-side. The frontend must never receive it.

```python
class AIProvider(Protocol):
    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float,
        max_output_tokens: int,
    ) -> AIResult: ...
```

Implementation: `GeminiProvider`

Gemini structured output MUST be used for research results. Pydantic models define the expected schema.

---

## 3.6 AI — Ollama (Free/Local Option)

Use the official `ollama` Python client with `AsyncClient` for FastAPI-compatible async calls.

```env
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=
```

Implementation: `OllamaProvider`

The provider must implement the same `AIProvider` contract as Gemini.

Architecture:

```text
AIProvider
    |
    +-- GeminiProvider
    |
    +-- OllamaProvider
```

The system MUST function without Gemini when `AI_PROVIDER=ollama`.

---

# 4. Technology Stack

## Backend

```text
Python >= 3.12
FastAPI
Uvicorn
Pydantic 2
pydantic-settings
SQLAlchemy 2
Alembic
httpx
```

## Quantitative

```text
NumPy
Pandas
SciPy
scikit-learn
```

Polars is optional — MUST NOT be required unless profiling demonstrates a performance need.

## Market / AI / News / Scheduling

```text
yfinance
google-genai
ollama
feedparser
APScheduler
```

## Frontend

```text
Next.js
React
TypeScript
Tailwind CSS
shadcn/ui
TanStack Query
Zod
Recharts  (or TradingView Lightweight Charts)
```

The frontend should consume FastAPI OpenAPI-generated types rather than manually duplicating backend schemas.

## Testing / Dev

```text
pytest
pytest-asyncio
ruff
mypy
Playwright
```

---

# 5. External SDK Rules

External provider SDKs MUST NOT leak outside provider implementations.

Bad: `from yfinance import Ticker` inside `quant/factors/value.py`

Good:
```text
Quant Engine → MarketDataService → MarketDataProvider → YahooFinanceProvider → yfinance
```

The same isolation rule applies to `google-genai`, `ollama`, and `yfinance`.

SEC and FRED integrations use `httpx` directly.

---

# 6. HTTP Client

All direct HTTP integrations MUST use `httpx`.

Create:
```text
providers/http/
    client.py
    errors.py
    retry.py
```

The shared client provides: timeouts, retries, exponential backoff, request logging, status-code handling, JSON parsing, User-Agent, connection pooling.

Recommended timeouts: connect 10s, read 30s, write 30s, pool 30s.

Do NOT retry: 400, 401, 403, 404.

Retry with bounded exponential backoff: 408, 429, 500, 502, 503, 504.

---

# 7. Project Structure

```text
ai-investment-platform/
│
├── app/
│   │
│   ├── frontend/
│   │   ├── app/
│   │   │   ├── dashboard/
│   │   │   ├── screener/
│   │   │   ├── stocks/
│   │   │   │   └── [ticker]/
│   │   │   ├── portfolio/
│   │   │   ├── research/
│   │   │   ├── backtests/
│   │   │   └── settings/
│   │   │
│   │   ├── components/
│   │   ├── lib/
│   │   └── types/
│   │
│   └── backend/
│       │
│       ├── api/
│       │   ├── routes/
│       │   └── schemas/
│       │
│       ├── core/
│       │   ├── config/
│       │   ├── logging/
│       │   └── exceptions/
│       │
│       ├── db/
│       │   ├── models/
│       │   ├── repositories/
│       │   ├── session.py
│       │   └── migrations/
│       │
│       ├── providers/
│       │   ├── http/
│       │   ├── market/
│       │   ├── sec/
│       │   ├── economic/
│       │   ├── news/
│       │   └── ai/
│       │
│       ├── financials/
│       │   ├── normalization/
│       │   ├── metrics/
│       │   └── services/
│       │
│       ├── quant/
│       │   ├── factors/
│       │   ├── indicators/
│       │   ├── scoring/
│       │   └── services/
│       │
│       ├── research/
│       │   ├── prompts/
│       │   ├── retrieval/
│       │   ├── analyzers/
│       │   └── services/
│       │
│       ├── recommendations/
│       ├── portfolio/
│       ├── backtesting/
│       └── jobs/
│
├── data/
│   ├── investment.db
│   ├── raw/
│   │   ├── sec/
│   │   │   ├── submissions/
│   │   │   ├── companyfacts/
│   │   │   └── filings/
│   │   ├── yahoo/
│   │   │   └── prices/
│   │   ├── fred/
│   │   └── news/
│   ├── documents/
│   └── market/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── quant/
│   ├── sec/
│   ├── market/
│   ├── ai/
│   └── backtesting/
│
├── scripts/
├── notebooks/
├── docs/
│
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```

---

# 8. Database

```text
data/investment.db
```

SQLite configuration:

```sql
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
PRAGMA busy_timeout=5000;
```

No Redis, PostgreSQL, or cloud database required.

## Core Tables

```text
companies               securities
daily_prices            corporate_actions
sec_facts               financial_statements
financial_metrics       metric_definitions
filings                 filing_chunks
news                    news_securities
technical_indicators    quant_scores
analysis_snapshots      research_runs
research_outputs        research_evidence
prompt_templates        recommendations
recommendation_evaluations
portfolios              portfolio_positions
portfolio_transactions  portfolio_snapshots
backtests               backtest_trades
backtest_snapshots      universes
data_ingestion_runs
```

## Required Indexes

```text
daily_prices(security_id, date)
sec_facts(company_id, concept, available_at)
filings(company_id, filing_date)
filing_chunks(filing_id, chunk_index)
financial_metrics(security_id, metric_name, as_of_date)
technical_indicators(security_id, indicator_name, as_of_date)
quant_scores(security_id, as_of_date)
recommendations(security_id, timestamp)
news(published_at)
news_securities(news_id, security_id)
```

---

# 9. Company and Security Model

```text
companies
-------------------------
id
name
cik
sector
industry
description
created_at
updated_at
```

Do NOT make ticker a permanent company attribute (tickers change).

```text
securities
-------------------------
id
company_id
ticker
exchange
currency
security_type
valid_from
valid_to
created_at
updated_at
```

This allows ticker changes and historical security identity.

---

# 10. Price Model

```text
daily_prices
-------------------------
id
security_id
date
open
high
low
close
adjusted_close
volume
created_at
```

Unique constraint: `security_id + date`

```text
corporate_actions
-------------------------
id
security_id
action_type
ex_date
record_date
payment_date
ratio
amount
source
created_at
```

Supported initially: `dividend`, `split`. Later: `spinoff`, `merger`, `ticker_change`.

---

# 11. SEC Data Model

Do not store SEC data directly into `financial_statements`. Use a staging layer:

```text
SEC Raw Data → sec_facts → Normalized Financial Facts → financial_metrics
```

```text
sec_facts
-------------------------
id
company_id
taxonomy
concept
unit
value
period_start
period_end
instant_date
filed_at
available_at
form
filing_id
accession_number
frame
source_url
content_hash
created_at
```

`available_at` MUST represent when the information became publicly available.

---

# 12. Filing Model

```text
filings
-------------------------
id
company_id
accession_number
form
filing_date
accepted_at
period_start
period_end
primary_document
filing_url
content_hash
retrieved_at
created_at
```

Unique: `company_id + accession_number`

```text
filing_chunks
-------------------------
id
filing_id
chunk_index
section
subsection
text
token_count
content_hash
created_at
```

Initial retrieval: SQLite FTS5. Do not introduce a vector database in MVP.

---

# 13. News Model

```text
news
-------------------------
id
source
source_name
url
canonical_url
title
author
summary
published_at
retrieved_at
content
content_hash
```

Deduplication: `canonical_url`, secondarily `content_hash`.

```text
news_securities
-------------------------
news_id
security_id
relevance
```

---

# 14. Financial Metrics

```text
financial_metrics
-------------------------
id
security_id
as_of_date
metric_name
metric_value
source_data_version
calculation_version
coverage
created_at
```

Metrics MUST be derived from normalized facts, not calculated by AI.

```text
metric_definitions
-------------------------
id
metric_name
version
formula_description
required_inputs
frequency
missing_data_policy
negative_value_policy
outlier_policy
created_at
```

## Financial Metric Definitions

Every metric must have a versioned definition. Example:

```text
revenue_growth_ttm_yoy = current TTM revenue / prior TTM revenue - 1
```

Initial metrics:

```text
Revenue Growth      EPS Growth          FCF Growth
Revenue CAGR        EPS CAGR

ROE                 ROA                 ROIC
Gross Margin        Operating Margin    FCF Margin

P/E                 P/S                 P/B
EV/EBITDA           EV/FCF              FCF Yield

Debt/Equity         Debt/EBITDA         Current Ratio
Interest Coverage   FCF/Debt
```

## Missing Data Rules

Raw missing values MUST remain `NULL`. Never convert missing financial data to zero.

For factor scoring, track: available metrics, missing metrics, coverage (e.g. `Quality Score: 82, Coverage: 5/6`).

## Negative and Invalid Metrics

P/E with negative earnings, EV/EBITDA with negative EBITDA, division by zero, etc. MUST produce `NULL` — not an arbitrary number.

---

# 15. Point-in-Time Data

Every financial fact MUST preserve:

```text
period_start
period_end
filed_at
available_at
```

`available_at` means: the earliest timestamp at which the application could legitimately have obtained the information from its source.

Backtests MUST never use a fact whose `available_at > decision_time`.

Every historical data service MUST support:

```python
get_financials(security_id, as_of=datetime(...))
```

Without `as_of`, current data is returned. Backtesting MUST always provide `as_of`.

---

# 16. Quantitative Engine

The quantitative engine MUST be pure and deterministic.

```text
Normalized Data
      |
      v
Metric Calculators
      |
      v
Factor Calculators
      |
      v
Normalization
      |
      v
Factor Scores
      |
      v
Quant Score
```

Functions MUST NOT make database or network calls:

```python
calculate_revenue_growth(data)
calculate_roic(data)
calculate_rsi(prices)
calculate_factor_score(values)
calculate_quant_score(factors)
```

## Factors

### Growth
```text
Revenue Growth, EPS Growth, FCF Growth, Revenue CAGR, EPS CAGR
```

### Quality
```text
ROE, ROA, ROIC, Gross Margin, Operating Margin, FCF Margin
```

### Valuation
```text
P/E, Forward P/E, PEG, P/S, P/B, EV/EBITDA, EV/FCF, FCF Yield
```

### Financial Health
```text
Debt/Equity, Debt/EBITDA, Current Ratio, Interest Coverage, FCF/Debt
```

### Momentum
```text
20-day, 50-day, 200-day momentum, RSI, MACD, Price vs SMA
```

### Risk
```text
Volatility, Maximum Drawdown, Beta, Debt, Earnings Volatility
```

---

# 17. Technical Indicators

Initial indicators:

```text
SMA20, SMA50, SMA200
Momentum20, Momentum50, Momentum200
RSI14, MACD, Volatility20, Maximum Drawdown, Beta
```

Implement important indicators internally rather than depending on opaque third-party calculations. A technical-analysis library may be used as a validation/reference implementation.

---

# 18. Factor Normalization

Initial method: **cross-sectional percentile ranking**

```text
Stock revenue growth: 8%
Universe: 2,000 securities
Percentile: 67
Factor contribution: 67
```

Factor scores are interpretable as: "Better than approximately X% of the eligible universe."

Store both `global_percentile` and `sector_percentile`. MVP default: global percentile.

---

# 19. Universe

MVP: user-provided ticker universe.

Later: S&P 500, Russell 1000, NASDAQ, NYSE.

```text
universes
-------------------------
id
name
version
as_of_date
definition
```

Backtests MUST NOT silently use today's universe for historical dates.

---

# 20. Quant Score

Initial weighting:

```text
Fundamentals    35%
Growth          20%
Valuation       15%
Quality         15%
Momentum        10%
Risk             5%
```

Formula:

```text
Quant Score =
    Fundamentals * 0.35
  + Growth       * 0.20
  + Valuation    * 0.15
  + Quality      * 0.15
  + Momentum     * 0.10
  + Risk         * 0.05
```

All factor scores are 0–100. The score MUST be versioned: `scoring_version = "quant_v1"`.

The weighting MUST eventually be evaluated through backtesting. It is a research hypothesis, not an objectively optimal allocation.

```text
quant_scores
-------------------------
id
security_id
as_of_date
fundamentals_score
growth_score
valuation_score
quality_score
momentum_score
risk_score
composite_score
data_coverage
universe_id
scoring_version
created_at
```

---

# 21. AI Architecture

The AI is an analysis layer, not the source of truth for numerical data.

```text
ResearchRequest
      |
      v
ResearchContextBuilder
      |
      +--> company
      +--> financial facts / metrics
      +--> technical indicators
      +--> quant score / risk score
      +--> SEC filings + filing chunks
      +--> recent news
      |
      v
Prompt Builder
      |
      v
AIProvider
      |
      v
Pydantic Validation
      |
      v
ResearchReport
      |
      v
Evidence Validation
      |
      v
SQLite
```

Do not initially implement a fully autonomous agent. Use `ResearchService` with a fixed workflow. General-purpose tool-using agents are a later feature.

---

# 22. AI Agent Tools

Gemini proposes a function call. The backend executes it. The model never directly accesses SQLite.

Allowed functions:

```text
search_stocks()         get_company()           get_financials()
get_price_history()     get_technical_indicators()
get_quant_score()       get_risk_score()
get_sec_filings()       get_filing()
get_recent_news()       compare_companies()
run_backtest()          get_portfolio()          get_portfolio_risk()
```

Each tool MUST: validate input, enforce scope, apply point-in-time rules, return structured data, limit result size.

---

# 23. AI Tasks

```text
FilingAnalyzer
NewsAnalyzer
RiskAnalyzer
CatalystAnalyzer
ThesisGenerator
PortfolioAnalyst
```

Each task has a dedicated prompt and structured output.

---

# 24. AI Output Schema

The AI MUST NOT decide its own confidence score. Confidence is calculated deterministically after the AI response is received (see §24a).

```python
class ResearchReport(BaseModel):
    thesis: str
    bull_case: list[str]
    bear_case: list[str]
    risks: list[str]
    catalysts: list[str]
    financial_assessment: str
    valuation_assessment: str
    competitive_position: str | None
    management_assessment: str | None
    uncertainty: list[str]   # qualitative uncertainty reasoning from AI
    evidence: list[ResearchEvidenceItem]
```

`confidence` is removed from the AI output schema. The AI provides `uncertainty` as qualitative reasoning only. The deterministic confidence score is calculated separately and stored on the research report record.

## AI Numerical-Claim Rule

The AI MUST NOT independently calculate financial metrics when deterministic application data exists.

Prompt rule:
```text
Treat application-provided numerical values as authoritative.
Do not recalculate them.
If a numerical value is not provided, do not invent it.
If external evidence conflicts with application data, explicitly identify the discrepancy.
Do not produce a confidence score — confidence is calculated by the application.
```

---

# 24a. Research Confidence — Deterministic Calculation

Research Confidence is a deterministic score derived from measurable properties of the AI research output and its supporting evidence. The AI does not decide its own confidence.

## Formula

```text
Research Confidence =
    Evidence Quality      30%
  + Evidence Coverage     25%
  + Source Quality        20%
  + Data Freshness        15%
  + Analysis Consistency  10%
```

Each component is 0–100. The final score is normalised to 0.0–1.0.

```python
research_confidence = (
    evidence_quality    * 0.30
    + evidence_coverage * 0.25
    + source_quality    * 0.20
    + data_freshness    * 0.15
    + analysis_consistency * 0.10
) / 100
```

## Components

### Evidence Quality (30%)
Scores the strength of evidence citations returned by the AI.

```text
Source tier:
  SEC 10-K / 10-Q primary filing  → 100
  Company earnings release / 8-K  → 80
  Reputable news source           → 50
  Aggregated / secondary source   → 20
  No source                       → 0

Claim type:
  Direct quote / specific figure  → ×1.0
  Paraphrase / contextual         → ×0.8
  Inferred / weak                 → ×0.5

Score = mean(tier × claim_type) across all evidence items
If no evidence items: score = 0
```

### Evidence Coverage (25%)
Measures what fraction of major AI claims are supported by an evidence reference.

```text
covered_claims = len(evidence items)
total_claims   = len(bull_case) + len(bear_case) + len(risks) + len(catalysts)

score = min(covered_claims / total_claims, 1.0) × 100
If total_claims = 0: score = 0
```

### Source Quality (20%)
Scores the quality of the underlying data sources used to build the research context.

```text
10-K available and chunked        → +40
10-Q available and chunked        → +30
financial metrics populated ≥ 8   → +20
filing chunks ≥ 20                → +10

score = sum of above (max 100)
```

### Data Freshness (15%)
Penalises stale input data.

```text
Most recent filing < 90 days old  → 100
90–180 days old                   → 70
180–365 days old                  → 40
> 365 days old                    → 10
No filing date available          → 0
```

### Analysis Consistency (10%)
Penalises contradictions between AI qualitative claims and deterministic metrics.

```text
quant_score ≥ 70 and bull_case.count > bear_case.count  → 100  (consistent bullish)
quant_score < 45 and bear_case.count > bull_case.count  → 100  (consistent bearish)
quant_score 45–70                                       → 80   (neutral, no penalty)
quant_score ≥ 70 and bear_case.count ≥ bull_case.count  → 40   (contradiction)
quant_score < 45 and bull_case.count ≥ bear_case.count  → 40   (contradiction)
```

## Storage

Store components alongside the composite for auditability:

```text
research_reports
-------------------------
...
evidence_quality_score       (0–100)
evidence_coverage_score      (0–100)
source_quality_score         (0–100)
data_freshness_score         (0–100)
analysis_consistency_score   (0–100)
research_confidence          (0.0–1.0)
```

## Display

```text
Quant Score: 51   |   AI Confidence: 68%
```

The three concepts remain strictly separate:

```text
{
  "quant_score": 51,
  "data_quality": 86,
  "research_confidence": 0.68
}
```

---

# 25. AI Provider Contract

```text
AIResult
-------------------------
provider
model
request_id
input_tokens
output_tokens
latency_ms
raw_output
parsed_output
created_at
```

Every AI request MUST record: provider, model, prompt_version, research_version, temperature, output token limit, timestamp.

---

# 26. Evidence Model

```text
research_evidence
-------------------------
id
research_run_id
claim_id
source_type
source_id
citation
excerpt
created_at
```

Supported source types: `sec_filing`, `financial_metric`, `market_data`, `news`, `company_information`.

The AI MUST NOT fabricate citations. If evidence is unavailable, `evidence = []` and the claim is marked uncertain.

---

# 27. Research Versioning

```text
research_runs
-------------------------
id
security_id
requested_at
started_at
completed_at
provider
model
prompt_version
research_version
input_snapshot_id
status
error_message
```

```text
research_outputs
-------------------------
id
research_run_id
analysis_type
structured_output
raw_output
created_at
```

```text
analysis_snapshots
-------------------------
id
security_id
created_at
market_data_version
financial_data_version
quant_version
news_cutoff
filing_cutoff
input_json
```

A research run MUST reference an immutable input snapshot, enabling reconstruction of the original context, prompt, and output.

```text
prompt_templates
-------------------------
id
name
version
system_prompt
user_prompt_template
schema_version
created_at
```

Prompts are immutable after publication. Never edit version 1 in place.

---

# 28. Recommendation Engine

The system should NOT blindly ask AI "Should I buy AAPL?" — instead:

```text
Company
   |
   +----------+----------+
   |                     |
   v                     v
Quant Engine         AI Research
   |                     |
   v                     v
Quant Score           AI Score
   |                     |
   +----------+----------+
              |
              v
     Recommendation Engine
              |
              v
       Classification
```

Classification:

```text
90–100    Exceptional
80–89     Strong
70–79     Attractive
60–69     Neutral
50–59     Weak
<50       Poor
```

These are configurable research signals, not guarantees.

## AI Score

MVP SHOULD NOT create a pseudo-precise AI stock score. Instead store: AI confidence, evidence quality, uncertainty, risk flags.

---

# 29. Recommendation History

```text
recommendations
-------------------------
id
security_id
timestamp
price_at_time
quant_score
risk_score
composite_score
classification
investment_horizon
thesis
bull_case
bear_case
research_run_id
input_snapshot_id
scoring_version
research_version
prompt_version
ai_provider
ai_model
created_at
```

Historical recommendations are immutable.

```text
recommendation_evaluations
-------------------------
id
recommendation_id
horizon
evaluation_date
entry_price
exit_price
price_return
total_return
benchmark_return
excess_return
created_at
```

Initial horizons: `1d`, `5d`, `1m`, `3m`, `6m`, `12m`. Evaluation must account for corporate actions.

---

# 30. Backtesting

Backtesting MUST be deterministic and use point-in-time data.

```text
Historical Universe
       |
       v
Point-in-Time Data
       |
       v
Feature Calculation
       |
       v
Ranking
       |
       v
Selection
       |
       v
Allocation
       |
       v
Simulated Execution
       |
       v
Portfolio Time Series
       |
       v
Performance Metrics
```

## Strategy Interface

```python
class Strategy(Protocol):
    def universe(self, context: BacktestContext) -> list[int]: ...
    def rank(self, securities: list[int], context: BacktestContext) -> list[RankedSecurity]: ...
    def select(self, ranked: list[RankedSecurity], context: BacktestContext) -> list[int]: ...
    def allocate(self, selected: list[int], context: BacktestContext) -> dict[int, float]: ...
```

## Initial Strategy — MonthlyQuantStrategy

```text
universe   = user-defined universe
ranking    = Quant Score
selection  = top N
weighting  = equal weight
rebalance  = monthly
execution  = next trading day's open
commission = 0
slippage   = 0
```

All parameters MUST be configurable.

## Backtest Database

```text
backtests
-------------------------
id, name, start_date, end_date, universe_id
strategy, strategy_version
initial_capital, rebalance_frequency
commission, slippage, benchmark
parameters_json, status
created_at, completed_at
```

```text
backtest_trades
-------------------------
id, backtest_id, security_id
timestamp, side, quantity, price
commission, slippage, reason
```

```text
backtest_snapshots
-------------------------
id, backtest_id, timestamp
cash, market_value, total_value
daily_return, cumulative_return
created_at
```

## Backtest Metrics

```text
CAGR, Annualized Return, Volatility, Sharpe Ratio, Sortino Ratio,
Maximum Drawdown, Win Rate, Turnover, Beta, Alpha
```

All formulas MUST be implemented in a versioned metrics module.

## Transaction Assumptions (MVP)

```text
commission = 0
slippage   = 0
execution  = next trading day's open
```

These assumptions MUST appear in backtest results.

## Benchmark

Initial: S&P 500. Must specify symbol, source, and return methodology (price return vs. total return).

---

# 31. Portfolio Engine

```text
portfolios
-------------------------
id, name, base_currency, created_at, updated_at

portfolio_positions
-------------------------
id, portfolio_id, security_id
quantity, average_cost
opened_at, updated_at

portfolio_transactions
-------------------------
id, portfolio_id, security_id
timestamp, transaction_type, quantity, price
fees, notes

portfolio_snapshots
-------------------------
id, portfolio_id, timestamp
cash, market_value, total_value, daily_return
```

Deterministic analytics:

```text
Cost Basis, Market Value, Return, Allocation
Sector Exposure, Industry Exposure, Concentration
Volatility, Maximum Drawdown, Beta, Correlation, Risk Contribution
```

AI may explain portfolio characteristics but MUST NOT override deterministic calculations.

---

# 32. Background Jobs

Use `APScheduler`.

```text
market_data_update
sec_filings_update
sec_facts_update
news_update
technical_indicator_update
financial_metric_update
quant_score_update
recommendation_evaluation
```

AI research generation should be on-demand in MVP rather than automatically generated for every security.

Every job must be: idempotent, incremental, restartable, logged.

```text
data_ingestion_runs
-------------------------
id, provider, dataset, entity
started_at, completed_at, status
requested_from, requested_to
records_seen, records_inserted, records_updated, records_failed
error_message
```

## Incremental Ingestion

Only request data since the last known record (with overlap). Database uniqueness constraints prevent duplicates. SEC ingestion uses latest submission metadata to detect new filings.

## Caching

Cache keys:
```text
Yahoo:    ticker + date range + interval
SEC:      CIK + endpoint
Filing:   accession number
RSS:      canonical URL
Gemini:   not automatically cached unless configured
```

---

# 33. API Endpoints

Base: `/api/v1`

```text
GET  /api/v1/stocks
GET  /api/v1/stocks/{ticker}
GET  /api/v1/stocks/{ticker}/prices
GET  /api/v1/stocks/{ticker}/financials
GET  /api/v1/stocks/{ticker}/metrics
GET  /api/v1/stocks/{ticker}/technicals
GET  /api/v1/stocks/{ticker}/quant
GET  /api/v1/stocks/{ticker}/research
POST /api/v1/stocks/{ticker}/research
GET  /api/v1/stocks/{ticker}/recommendations

GET  /api/v1/filings
GET  /api/v1/filings/{id}
GET  /api/v1/filings/{id}/chunks

GET  /api/v1/news
GET  /api/v1/news/{id}

GET  /api/v1/recommendations
GET  /api/v1/recommendations/{id}
GET  /api/v1/recommendations/{id}/performance

GET  /api/v1/portfolio
GET  /api/v1/portfolio/positions
GET  /api/v1/portfolio/analytics
POST /api/v1/portfolio/transactions

POST /api/v1/backtests
GET  /api/v1/backtests
GET  /api/v1/backtests/{id}
GET  /api/v1/backtests/{id}/trades
GET  /api/v1/backtests/{id}/snapshots
```

## Research API

Research generation is asynchronous.

```http
POST /api/v1/stocks/{ticker}/research
→ { "research_run_id": "uuid", "status": "queued" }

GET /api/v1/research/{id}
```

Statuses: `queued`, `running`, `completed`, `failed`. Frontend SHOULD poll or use Server-Sent Events.

## API Error Format

```json
{
  "error": {
    "code": "SEC_PROVIDER_UNAVAILABLE",
    "message": "SEC data is temporarily unavailable.",
    "request_id": "..."
  }
}
```

Do not expose stack traces in production responses.

---

# 34. Frontend Pages

```text
/dashboard    — Market overview, top opportunities, watchlist, portfolio summary,
                recent research, recent recommendation changes
/screener     — Filter by sector, market cap, metrics, quant score; results table
/stocks/[ticker] — Company, price chart, fundamentals, metrics, valuation, growth,
                   quality, technicals, risk, quant score, AI research, bull/bear cases,
                   catalysts, risks, SEC filings, news, recommendation history, data sources
/portfolio    — Holdings, cost basis, returns, allocation, risk metrics
/research     — History of all AI research runs
/backtests    — Strategy config, performance metrics, equity curve
/settings     — AI provider toggle, API keys, weights config
```

The UI should make it possible to inspect the underlying evidence behind AI claims.

Screener columns: Ticker, Company, Price, Quant Score, Growth, Quality, Valuation, Momentum, Risk, Data Coverage, Classification.

---

# 35. Security

FastAPI MUST bind to `127.0.0.1` by default. Do not expose on `0.0.0.0`.

No authentication required for localhost MVP. If exposed to LAN or internet later, authentication becomes mandatory.

---

# 36. Secrets and Configuration

```env
GEMINI_API_KEY=
FRED_API_KEY=

SEC_USER_AGENT=

AI_PROVIDER=gemini
GEMINI_MODEL=

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=
```

`.env` MUST be in `.gitignore`. `.env.example` MUST contain names but no secrets.

The frontend MUST never receive `GEMINI_API_KEY`, `FRED_API_KEY`, or any other provider credential.

Use `pydantic-settings` with a single typed settings object:

```text
ApplicationSettings, DatabaseSettings, SECSettings
MarketDataSettings, FREDSettings, GeminiSettings
OllamaSettings, SchedulerSettings
```

Do not scatter `os.getenv()` calls throughout the codebase.

---

# 37. Architecture Patterns

## Dependency Direction

```text
API
 ↓
Application Services
 ↓
Domain Logic
 ↓
Repositories / Provider Interfaces
 ↓
Implementations
```

Providers MUST NOT import application services. Quant functions MUST NOT import database code. Domain calculations MUST NOT perform network requests.

## Repository Pattern

```text
CompanyRepository       SecurityRepository      PriceRepository
FinancialFactRepository FinancialMetricRepository
FilingRepository        NewsRepository
QuantScoreRepository    ResearchRepository
RecommendationRepository BacktestRepository      PortfolioRepository
```

Repositories handle persistence only — no financial formulas.

## Service Layer

```text
MarketDataService       SECIngestionService
FinancialNormalizationService  FinancialMetricsService
TechnicalIndicatorService      QuantScoringService
ResearchService         RecommendationService
BacktestService         PortfolioService
```

## Data Source Hierarchy

```text
U.S. fundamentals:   1. SEC XBRL  2. Investor relations  3. Yahoo  4. News
Market price:        1. Yahoo Finance
Macro:               1. FRED
Qualitative:         1. SEC filings  2. Company disclosures  3. News
```

AI must not silently replace authoritative deterministic data with a lower-tier source.

---

# 38. Data Quality

Track per-security:

```text
data_quality_score
```

Components: price completeness, financial completeness, SEC freshness, metric coverage, technical history length.

Display as:
```text
Quant Score: 87     Data Quality: 94%     Research Confidence: 62%
```

The platform MUST keep these three concepts separate:
- **Quant Score** = quantitative characteristics
- **Data Quality** = completeness/reliability of inputs
- **Research Confidence** = confidence in qualitative interpretation

Do not represent data confidence as investment confidence.

---

# 39. Logging

Use Python structured logging.

Log fields: `timestamp`, `level`, `component`, `operation`, `request_id`, `job_id`, `security_id`, `duration_ms`, `error`.

Log for: SEC ingestion, Yahoo ingestion, FRED ingestion, AI requests, research runs, backtests, scheduled jobs.

Never log: API keys, secrets, full user credentials.

---

# 40. Testing

## Unit Tests

Quant calculations MUST use deterministic fixtures. No network access.

```text
calculate_roic(), calculate_roe(), calculate_growth()
calculate_rsi(), calculate_momentum()
calculate_factor_score(), calculate_quant_score()
```

## Provider Tests

Mock: SEC responses, Yahoo responses, FRED responses, RSS responses, Gemini responses, Ollama responses.

## Integration Tests

Use a temporary SQLite database.

```text
ingestion → normalization → metrics → scoring
```

## Point-in-Time Tests

Mandatory.

```text
Filing accepted:       2025-05-10
Backtest decision:     2025-05-01  → filing unavailable
Backtest decision:     2025-05-11  → filing available
```

## AI Tests

Validate: LLM output → Pydantic schema → Evidence validation.

Malformed AI responses MUST be rejected.

---

# 41. Versioning

Use independent versions:

```text
data_version            metric_version
indicator_version       factor_version
scoring_version         strategy_version
prompt_version          research_version
```

Do not use a single generic `model_version`.

A recommendation is reproducible only if the system can reconstruct: data snapshot, metric version, indicator version, factor version, scoring version, prompt version, AI provider, AI model, AI parameters, input context, output, and timestamp.

---

# 42. RAG Strategy

## MVP (FTS5)

```text
SEC filing → HTML extraction → section detection → chunking → SQLite FTS5 → keyword retrieval
```

## Later (Vector)

```text
chunk → embedding → local vector index → semantic retrieval
```

Ollama's Python API supports embeddings, enabling local embeddings without a paid embedding API.

---

# 43. AI Agent Strategy

Do not start with an autonomous agent.

First: `ResearchService` with a fixed workflow.

Later: `ResearchAgent` with controlled tools (`search_stocks`, `get_financials`, `get_quant_score`, `get_filings`, `get_filing`, `get_news`, `compare_companies`, `run_backtest`).

---

# 44. Initial Python Dependencies

```toml
# pyproject.toml
fastapi
uvicorn[standard]
pydantic
pydantic-settings
sqlalchemy
alembic
httpx
feedparser
yfinance
numpy
pandas
scipy
scikit-learn
google-genai
ollama
apscheduler
pytest
pytest-asyncio
ruff
mypy
```

Exact versions MUST be pinned after compatibility testing.

---

# 45. Startup

```bash
# Backend
uvicorn app.backend.main:app --host 127.0.0.1 --port 8000

# Frontend
cd app/frontend && npm run dev
```

Application: `http://localhost:3000`
API: `http://127.0.0.1:8000`

```bash
# Initial setup
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cd app/frontend && npm install
alembic upgrade head
```

---

# 46. MVP — AI + Quantitative Investment Research

> **This section defines what to actually build first.** The rest of the spec describes the full target architecture. The MVP is a deliberately narrow vertical slice — one stock, end-to-end, quant + AI together.

## MVP Goal

Prove the complete investment-research workflow for a single stock:

```text
User enters ticker
        |
        v
Fetch/update market + SEC data
        |
        v
     SQLite
      |       |
      v       v
Quant      SEC Filing
Engine     Extraction
      |       |
      v       v
Quant      Relevant
Score      Evidence
      |       |
      +-> AI Research
              |
              v
        Research Report
              |
              v
        Save to SQLite
              |
              v
        Stock Detail UI
```

The MVP is NOT a screener, portfolio manager, backtesting platform, or multi-agent system. It proves that quantitative and qualitative analysis work together end-to-end.

---

## What to BUILD in MVP

### Backend
```text
FastAPI, SQLAlchemy, Alembic, SQLite, Pydantic, .env config
```

### Frontend
```text
Next.js, React, TypeScript, Tailwind, shadcn/ui

Only build:
  /stocks          — ticker search list
  /stocks/[ticker] — full stock detail + AI research

No dashboard, screener, portfolio, settings, or backtests yet.
```

---

## MVP Market Data

Use **Yahoo Finance** (`yfinance`) only.

Ingest:
```text
daily OHLCV (1 year of history)
current/latest price
basic company information (name, sector, industry, description)
```

Do NOT ingest: intraday, dividends, splits, options, analyst estimates.

---

## MVP SEC Data

Use SEC EDGAR directly via `httpx`.

Per company, retrieve only:
```text
company metadata (submissions endpoint)
latest 10-K
latest 10-Q
company facts (XBRL)
```

---

## MVP XBRL Normalization

Do NOT attempt to map every possible XBRL tag.

Implement `XBRLNormalizer` with a small explicit priority-ordered mapping for these concepts only:

```text
Revenue         Net Income      EPS
Total Assets    Total Liabilities  Equity
Cash            Operating Cash Flow
CapEx           Operating Income
```

Revenue example (try in order, use first non-null):
```python
"revenue": [
    "us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax",
    "us-gaap/Revenues",
    "us-gaap/SalesRevenueNet",
]
```

Unknown concepts: log and skip. Do not block ingestion.

---

## MVP Financial Metrics

Implement only what the quant score needs (~10 metrics):

```text
Revenue
Revenue Growth (YoY TTM)
Net Income
EPS
Free Cash Flow  (Operating Cash Flow - CapEx)
FCF Growth (YoY TTM)
ROIC
Operating Margin
Debt / Equity
Cash
P/E             (from market price)
FCF Yield       (from market price)
```

TTM rule: sum of latest 4 available fiscal quarters for flow items; latest quarter end for balance sheet items.

---

## MVP Technical Indicators

Implement only:

```text
SMA20, SMA50, SMA200
RSI14
Momentum50D     (price / price_50d_ago - 1)
Maximum Drawdown (trailing 1 year)
```

Do NOT implement: MACD, beta, volatility, Bollinger Bands, ATR.

---

## MVP Quant Score

Five factors. Heuristic threshold scoring (NOT cross-sectional percentile — that requires a universe).

```text
Growth           25%
Quality          25%
Financial Health 20%
Valuation        20%
Momentum         10%
```

Factor inputs:

```text
Growth           Revenue Growth, FCF Growth
Quality          ROIC, Operating Margin
Financial Health Debt/Equity
Valuation        P/E, FCF Yield
Momentum         Momentum50D, Price vs SMA200
```

Scoring method — explicit thresholds per metric. Example:

```text
ROIC > 20%    → 100
ROIC 15–20%   → 80
ROIC 10–15%   → 60
ROIC 5–10%    → 40
ROIC < 5%     → 20
```

The score MUST be labelled `scoring_version = "mvp_heuristic_v1"`.

It MUST NOT be presented as an optimised investment strategy. Percentile normalisation and weight optimisation belong in the post-MVP backtesting phase.

```text
quant_scores
-------------------------
id
security_id
as_of_date
growth_score
quality_score
financial_health_score
valuation_score
momentum_score
composite_score
data_coverage
scoring_version
created_at
```

---

## MVP Database Schema

Only implement these tables:

```text
companies
securities
daily_prices

financial_facts      (raw SEC XBRL facts)
financial_metrics    (derived: revenue, ROIC, P/E, etc.)

filings
filing_chunks        (FTS5 indexed)

quant_scores

research_runs
research_reports
research_evidence
```

Do NOT implement yet:
```text
news / news_securities
intraday_prices
corporate_actions
recommendations / recommendation_evaluations
portfolios / portfolio_positions / portfolio_transactions
backtests / backtest_trades / backtest_snapshots
universes
data_ingestion_runs
prompt_templates
analysis_snapshots
metric_definitions
```

These are post-MVP. The schema is designed to add them without breaking changes.

---

## MVP Filing Extraction

Only process: latest 10-K and latest 10-Q.

Pipeline:
```text
SEC HTML → BeautifulSoup + lxml → extract text
       → detect major sections (Item 1, 1A, 7, 7A)
       → chunk (~1000 tokens, ~120 token overlap)
       → SQLite FTS5
```

Add `beautifulsoup4` and `lxml` to dependencies.

Priority sections:
```text
10-K:  Item 1 (Business), Item 1A (Risk Factors), Item 7 (MD&A)
10-Q:  Item 1 (Financial Statements), Item 2 (MD&A)
```

---

## MVP AI

Implement **GeminiProvider only**. Do NOT implement Ollama yet — the `AIProvider` abstraction makes it easy to add later.

Default model: `gemini-1.5-flash` (configurable via `GEMINI_MODEL=`).

No AI agents. No function calling. No autonomous research loops.

One `ResearchContextBuilder` assembles:
```text
company info
current price
quant score + factor breakdown
financial metrics
technical indicators
latest 10-K evidence (top FTS5 chunks)
latest 10-Q evidence (top FTS5 chunks)
```

Sends to Gemini. Returns structured `ResearchReport`.

---

## MVP AI Output Schema

`confidence` is NOT part of the AI output. The AI returns qualitative `uncertainty` reasoning; confidence is calculated deterministically by the application after the response is received (see §24a).

```python
class ResearchEvidenceItem(BaseModel):
    filing_id: int
    chunk_id: int
    claim: str

class ResearchReport(BaseModel):
    thesis: str
    bull_case: list[str]
    bear_case: list[str]
    risks: list[str]
    catalysts: list[str]
    financial_assessment: str
    quant_assessment: str
    uncertainty: list[str]   # qualitative uncertainty reasoning only
    evidence: list[ResearchEvidenceItem]
```

Prompt rule (mandatory):
```text
Use supplied quantitative values as authoritative. Do not recalculate them.
Do not invent financial numbers not provided.
Every filing-derived claim must reference a supplied evidence chunk.
If information is unavailable, say so explicitly.
Do not produce a confidence score — confidence is calculated by the application.
```

---

## MVP Research Storage

When research is generated, save:

```text
research_runs
-------------------------
id
security_id
requested_at
completed_at
provider
model
prompt_version
status
error_message

research_reports
-------------------------
id
research_run_id
ticker
price_at_time
quant_score
structured_output            (full JSON)
raw_output

evidence_quality_score       (0–100)
evidence_coverage_score      (0–100)
source_quality_score         (0–100)
data_freshness_score         (0–100)
analysis_consistency_score   (0–100)
research_confidence          (0.0–1.0)

created_at

research_evidence
-------------------------
id
research_run_id
filing_id
chunk_id
claim
created_at
```

This is enough to establish research history and inspect previous reports. The full recommendation-performance system comes post-MVP.

---

## MVP API Endpoints

```text
GET  /api/v1/stocks
GET  /api/v1/stocks/{ticker}
GET  /api/v1/stocks/{ticker}/prices
GET  /api/v1/stocks/{ticker}/metrics
GET  /api/v1/stocks/{ticker}/technicals
GET  /api/v1/stocks/{ticker}/quant
GET  /api/v1/stocks/{ticker}/filings
GET  /api/v1/stocks/{ticker}/research
POST /api/v1/stocks/{ticker}/research

GET  /api/v1/research/{id}
```

Research generation is asynchronous:
```http
POST /api/v1/stocks/{ticker}/research
→ { "research_run_id": "uuid", "status": "queued" }
```
Frontend polls `GET /api/v1/research/{id}` until `status = completed`.

---

## MVP Frontend — /stocks/[ticker]

The stock detail page is the entire MVP UI. It shows:

```text
AAPL — Apple Inc.
$185.42

Quant Score: 87  (mvp_heuristic_v1)

Growth:           82
Quality:          91
Financial Health: 88
Valuation:        76
Momentum:         84

─────────────────────────────
Price Chart (1 year)

Financial Metrics
  Revenue, Revenue Growth, Net Income, EPS,
  FCF, FCF Growth, ROIC, Op Margin, D/E, Cash,
  P/E, FCF Yield

Technical Indicators
  SMA20/50/200, RSI14, Momentum50D, Max Drawdown

Latest SEC Filings
  10-K filed YYYY-MM-DD
  10-Q filed YYYY-MM-DD

─────────────────────────────
[Generate AI Research]

AI Research Report
  Investment Thesis
  Bull Case
  Bear Case
  Risks
  Catalysts
  Financial Assessment
  Quantitative Assessment
  Evidence (linked to filing chunks)
```

---

## MVP Work Estimate

| Work | Days |
|---|---|
| Project scaffolding + DB + config | 1 |
| Yahoo Finance ingestion | 1 |
| SEC ingestion + XBRL normalization | 2 |
| Financial metrics calculation | 1 |
| Technical indicators | 1 |
| Quant scoring (heuristic) | 1 |
| Filing extraction + chunking + FTS5 | 1–2 |
| GeminiProvider + ResearchContextBuilder | 1 |
| Structured output + evidence storage | 1 |
| Stock detail UI + price chart | 2 |
| Research UI + evidence display | 1 |
| Integration / testing / fixes | 1–2 |
| **Total** | **13–16 days** |

---

## MVP Explicitly Defers

```text
Full stock screener          Dashboard
Portfolio                    Backtesting
News ingestion               Ollama
AI agents / tool calling     Multi-agent research
Advanced XBRL coverage       20+ financial metrics
Advanced technical indicators Intraday data
Recommendation performance   Portfolio risk
FRED / macro integration     Automatic AI research jobs
Percentile factor scoring    Strategy optimisation
```

---

## Post-MVP Milestones

**MVP-2A** — Screener + more metrics + XBRL coverage + news/RSS + Ollama

**MVP-2B** — Recommendation history + backtesting + point-in-time data + factor optimisation

**MVP-3** — Portfolio + risk engine + AI agent/tool calling + automated research jobs + FRED/macro

---

# 47. Definition of Done — MVP

The MVP is complete when a user can:

```text
1.  Start the application locally.
2.  Enter a ticker (e.g. AAPL).
3.  Application fetches market data from Yahoo Finance.
4.  Application fetches SEC submissions, company facts, latest 10-K and 10-Q.
5.  Application calculates financial metrics (revenue, ROIC, P/E, FCF yield, etc.).
6.  Application calculates technical indicators (SMA, RSI, momentum, drawdown).
7.  Application calculates a deterministic Quant Score with visible factor breakdown.
8.  Application extracts and chunks 10-K/10-Q into FTS5-indexed filing chunks.
9.  User clicks "Generate Research".
10. Gemini receives company data, quant metrics, and SEC evidence.
11. Gemini produces thesis, bull/bear cases, risks, catalysts, and assessments.
12. Every AI filing claim links back to a specific filing chunk.
13. Research report is saved to SQLite.
14. User can return to the stock page and see the previous report.
15. Application restarts without losing any data.
```

---

# 48. Non-Goals

MVP does NOT include:

```text
Automated trading          Broker integration         Options trading
High-frequency trading     Real-time tick trading     Cloud infrastructure
Multi-user authentication  Autonomous portfolio mgmt  AI-controlled trade execution
Paid financial-data APIs   Paid news APIs             Distributed workers
Kubernetes                 Redis                      PostgreSQL
```

---

# 49. Critical Design Rules

1. **AI is not the calculator.** Financial metrics are calculated by deterministic code.
2. **SEC data is the primary source for U.S. fundamental facts.**
3. **Yahoo is primarily a market-data provider.**
4. **Every historical calculation must support point-in-time reconstruction.**
5. **Quant functions must be deterministic and side-effect free.**
6. **External SDKs stay inside provider implementations.**
7. **AI never gets unrestricted database access.**
8. **AI numerical claims must be grounded in application data where possible.**
9. **Every recommendation is an immutable snapshot.**
10. **Every research run stores its input context, prompt version, model, provider, and output.**
11. **Every backtest stores its complete configuration.**
12. **Missing data is NULL, never silently zero.**
13. **Provider failures must not corrupt canonical data.**
14. **Ingestion must be idempotent.**
15. **The system never executes trades.**

---

# 50. Development Roadmap

## Phase 1
```text
Project scaffolding, SQLite, SQLAlchemy, Alembic, FastAPI, Next.js
```

## Phase 2
```text
Yahoo Finance integration, SEC integration
Company database, price database, financial database
```

## Phase 3
```text
Quant Engine, technical indicators, factor calculations, stock scoring
```

## Phase 4
```text
Dashboard, screener, stock detail page, charts
```

## Phase 5
```text
Gemini integration, AI research, SEC filing analysis, news analysis, investment thesis
```

## Phase 6
```text
Recommendation history, backtesting, performance evaluation
```

## Phase 7
```text
Portfolio, risk analysis, AI portfolio research
```

## Phase 8
```text
AI Agent, tool calling, multi-step research, local Ollama support
```
