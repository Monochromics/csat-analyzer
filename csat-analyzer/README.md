# CSAT Analyzer

A tool for Canonical Support Engineering to generate manager-ready PDF analyses
of single closed cases. It combines SurveyMonkey responses, Salesforce case feed
items, and case history events with the Ubuntu Pro service description and a
locally hosted Gemma model, then renders the result as a Vanilla-styled PDF.

The tool runs as both a web app (file upload UI) and a CLI.

## Setup

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install Python dependencies
pip install -e .

# 3. Install WeasyPrint system libraries (Ubuntu 22.04+ / 24.04)
sudo apt install -y libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libcairo2

# 4. Vendor the Vanilla Framework CSS for the web UI
./scripts/fetch-vanilla.sh
# (or pin a specific version: ./scripts/fetch-vanilla.sh 4.18.0)

# 5. Point the tool at your service description (one-time)
export CSAT_SERVICE_DESCRIPTION="$PWD/../ubuntu-pro-service-description.txt"
```

## Configuration

All settings are environment variables. Defaults in parentheses.

| Variable                    | Default                          | Purpose                                                  |
| --------------------------- | -------------------------------- | -------------------------------------------------------- |
| `CSAT_LLM_BASE_URL`         | `http://localhost:8336/v1`       | OpenAI-compatible endpoint for the Gemma model           |
| `CSAT_LLM_MODEL`            | `gemma4`                         | Model name passed to the endpoint                        |
| `CSAT_LLM_TIMEOUT`          | `3600`                           | Per-request timeout, seconds                             |
| `CSAT_SERVICE_DESCRIPTION`  | `service-description.txt`        | Path to the raw text service description                 |
| `CSAT_OUTPUT_DIR`           | `./output`                       | Where generated PDFs are written                         |
| `CSAT_VANILLA_VERSION`      | `4.18.0`                         | Vanilla Framework version vendored by `fetch-vanilla.sh` |

## Running the web UI

```bash
csat-web
# or with custom bind: csat-web --host 0.0.0.0 --port 5000
```

Open `http://127.0.0.1:5000`, upload the three CSVs, and download the resulting
PDF from the results page.

## Running the CLI

```bash
csat-analyzer \
  --survey   ./survey-responses.csv \
  --feed     ./case-feed.csv \
  --history  ./case-history.csv
# omit --output to drop the PDF into $CSAT_OUTPUT_DIR with a generated filename
```

## Required CSV exports (single case per file)

The user is expected to export the three Salesforce reports already filtered to
one case. The tool validates the headers strictly and refuses to proceed if any
required column is missing.

### 1. SurveyMonkey Responses with Case

| Column                                  | Notes                                                    |
| --------------------------------------- | -------------------------------------------------------- |
| `Case: Case Number`                     | Case number                                              |
| `Case: Title`                           | Case title (read from the first row that has it)         |
| `Case: Description`                     | Original problem statement (read from the first row)     |
| `Question Name`                         | Survey question                                          |
| `Response`                              | Customer response (numeric or prose)                     |
| `SurveyMonkey Response: Created Date`   | When the response was submitted                          |

### 2. Cases with Case Feed Items

| Column                       | Notes                                  |
| ---------------------------- | -------------------------------------- |
| `Feed Item Type`             | e.g. "TextPost"                        |
| `Body`                       | Comment body                           |
| `Created By: Full Name`      | Author display name                    |
| `Created By: Role: Name`     | Role — e.g. "STS" for Support, account name for Customer |
| `Created Date`               | When the comment was created           |

### 3. Case History Report

| Column          | Notes                              |
| --------------- | ---------------------------------- |
| `Edited By`     | User or automation that made the change |
| `Field / Event` | Field that changed                 |
| `Old Value`     | Prior value                        |
| `New Value`     | New value                          |
| `Edit Date`     | Edit timestamp                     |

## PDF report sections

The PDF follows a standardized structure so a manager sees the same shape every time:

1. **Executive summary** — NPS badge (Detractor / Passive / Promoter), case metadata, LLM-written root-cause paragraph
2. **Survey responses** — numeric scores and verbatim free-form feedback
3. **Sentiment drivers** — bulleted observations from the conversation
4. **Waiting-state analysis** — durations from the case-status history with LLM observations on cadence
5. **Service alignment** — comparison against the Ubuntu Pro service description
6. **Case timeline** — chronological merge of feed comments and history events, color-coded by role
7. **Recommendations** — actionable engineering-practice suggestions
8. **For manager attention** — specific follow-up items

## Project layout

```
csat-analyzer/
├── csat_analyzer/
│   ├── core/                 CLI-callable logic
│   │   ├── loaders.py        CSV parsing with strict header validation
│   │   ├── nps.py            NPS bucket detection
│   │   ├── timeline.py       Feed + history → chronological events
│   │   ├── prompts.py        System + user prompt templates
│   │   ├── llm.py            OpenAI-compatible client
│   │   ├── render.py         Jinja2 + WeasyPrint
│   │   └── models.py         Pydantic schemas
│   ├── web/                  Flask app
│   │   ├── app.py            Flask factory + CLI entrypoint
│   │   ├── routes.py         Upload, status polling, PDF download
│   │   ├── jobs.py           In-memory background job registry
│   │   ├── static/           Vanilla CSS (vendored) + app.css
│   │   └── templates/        Vanilla-styled HTML templates
│   ├── assets/
│   │   └── pdf-report.html.j2  PDF template (print-tuned, aubergine accents)
│   ├── config.py
│   └── __main__.py           CLI entrypoint
├── scripts/
│   └── fetch-vanilla.sh
└── pyproject.toml
```

## Notes

- The PDF template uses Ubuntu Sans loaded from `assets.ubuntu.com`. WeasyPrint
  fetches these on first render; subsequent renders use its cache. If you need
  fully offline rendering, vendor the Ubuntu font files locally and update the
  `@font-face` references in `csat_analyzer/assets/pdf-report.html.j2`.
- The web UI uses an in-memory job registry. Jobs do not survive a server
  restart. For a single-user local deployment this is intentional.
- The tool never sends data outside `localhost` apart from optional asset
  fetches from `assets.ubuntu.com`. The case data goes only to the configured
  Gemma endpoint.
