<h1 align="center">
  <img src="static/images/ai-provenance-logo.png" alt="AI Provenance logo" width="58" />
  AI Provenance Assistant
</h1>

> A natural-language research assistant for exploring artwork provenance, restitution, transfer history, and archival records through validated read-only SQL.

## Objective

The [ERR Jeu de Paume advanced search catalog](https://www.errproject.org/jeudepaume/card_advanced_search.php) contains historically valuable provenance records, but its form-based search experience can make it difficult to discover patterns and extract insights across the collection.

AI Provenance Assistant adds an LLM-powered research layer over the collection database. Users can ask questions in natural language, review the generated SQL, and explore the resulting records without writing SQL themselves. The project is intended to make provenance research more accessible to nontechnical users while preserving a transparent, read-only query workflow for researchers who want to inspect how each result was produced.

The current interface is available through the [live AI Provenance Assistant](http://ec2-18-222-187-17.us-east-2.compute.amazonaws.com:8501/). The project is also featured in Santa Clara University's article, [“A Team From Santa Clara University’s Business School Is Working to Use AI to Uncover Nazi-Looted Art”](https://www.scu.edu/news-and-events/feature-stories/2026/stories/a-team-from-santa-clara-universitys-business-school-is-working-to-use-ai-to-uncover-nazi-looted-art.html).

## Interface

![AI Provenance Assistant interface](static/images/ui-preview.png)

The interface provides a clean research workspace with saved chat sessions, suggested questions, searchable database-field descriptions, and an explicit entry point to begin chatting with the provenance assistant.

## Key features

- **Natural-language research:** Ask about artists, collections, restitution, transfers, dates, archival sources, and missing information without writing SQL.
- **Transparent SQL:** Display the validated SQL used to produce each result.
- **Read-only safeguards:** Parse generated SQL, restrict access to approved tables, and permit only read-only `SELECT` queries.
- **MySQL execution:** Run validated queries against the provenance database.
- **Domain-aware matching:** Apply partial matching to text fields and normalize known collection-name variants.
- **Known and unknown semantics:** Interpret “known” as populated data and “unknown” as missing or blank data.
- **Conversation support:** Preserve multiple research chats and answer follow-up requests for previously executed SQL.
- **Paginated results:** Display 25, 50, or 100 records per page without sending database rows back to the LLM.
- **Streamed CSV exports:** Export the complete validated result set, up to the configured safety limit, in batches without holding the entire CSV in memory.
- **Model fallback:** Use Mistral Devstral as the primary SQL-generation model and Cohere North Mini Code as the OpenRouter fallback.

## Architecture

```mermaid
flowchart LR
    U["Researcher"] --> B["Web browser"]
    B --> F["Flask frontend"]
    F --> A["FastAPI backend"]
    A --> P["Prompt and schema context"]
    P --> L["OpenRouter<br/>Devstral primary<br/>Cohere fallback"]
    L --> V["SQLGlot validation<br/>and domain rules"]
    V --> M[("MySQL provenance database")]
    M --> R["Paginated results<br/>or streamed CSV"]
    R --> A
    A --> F
    F --> B
```

The LLM receives the database schema, the current question, and a bounded amount of text-only conversation history. Raw database result rows are never included in the model prompt.

## Technology stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend server | Flask | Serves the research interface and proxies API requests |
| User interface | HTML, CSS, JavaScript | Chat workspace, history, field guide, SQL display, and pagination |
| Backend API | FastAPI | Handles questions, pagination, exports, and application errors |
| Production server interface | Uvicorn | Runs the FastAPI application |
| Database | MySQL | Stores and queries provenance and artwork records |
| Offline data option | DuckDB and CSV | Supports local testing without MySQL |
| LLM gateway | OpenRouter | Routes requests to the primary and fallback models |
| Primary model | Mistral Devstral 2 2512 | Generates MySQL queries from natural-language questions |
| Fallback model | Cohere North Mini Code | Handles retryable primary-model provider failures |
| SQL validation | SQLGlot | Parses, normalizes, restricts, and paginates generated SQL |
| Testing | Pytest and HTTPX | Verifies API, service, SQL-policy, database, and frontend behavior |

## Local setup

### Prerequisites

- Python 3.11 or newer
- MySQL 8 or access to an existing MySQL database
- An OpenRouter API key

### 1. Clone and enter the repository

```bash
git clone https://github.com/reemikadas/SCU_AI-Provenance-Assistant.git
cd SCU_AI-Provenance-Assistant
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

### 4. Configure environment variables

Copy the example configuration:

```bash
cp .env.example .env
```

Update `.env` with your own values:

```dotenv
DATA_SOURCE=mysql

DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=your_database_name
DB_USER=your_read_only_user
DB_PASSWORD=your_database_password

LLM_API_KEY=your_openrouter_api_key
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=mistralai/devstral-2512
LLM_FALLBACK_MODEL=cohere/north-mini-code:free
LLM_MAX_TOKENS=1024

FRONTEND_URL=http://127.0.0.1:5000
BACKEND_URL=http://127.0.0.1:8000
```

Use a MySQL account with `SELECT` permission only. Never commit the local `.env` file or real credentials.

For offline CSV testing, set:

```dotenv
DATA_SOURCE=csv
DATA_DIR=./data
```

### 5. Start the backend

In the first terminal:

```bash
source .venv/bin/activate
python3 backend.py
```

The API will be available at `http://127.0.0.1:8000`.

### 6. Start the frontend

In a second terminal:

```bash
source .venv/bin/activate
python3 frontend.py
```

Open `http://127.0.0.1:5000` in your browser.

### 7. Run the tests

```bash
source .venv/bin/activate
python3 -m pytest -q
```

## Security note

The application validates generated SQL and restricts it to approved read-only queries. These controls reduce risk, but production deployments should also use a database account with `SELECT` privileges only, protect all credentials, apply network restrictions, and review logging and backup policies.

## Project status

The application is deployed on AWS EC2 and available through the [live research interface](http://ec2-18-222-187-17.us-east-2.compute.amazonaws.com:8501/). Development continues as the research project expands.
