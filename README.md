# FBF API

Service that runs the studies of the FIRE Backtesting Framework in the background and stores their
results in PostgreSQL.

## Requirements

- Linux and Python 3.13 or later.
- Docker, for the database and for the tests.
- A checkout of `fbf-core` next to this repository, as `../fbf-core`.

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -e ../fbf-core
.venv/bin/pip install -e .
```

For the development tools add `.[dev]` instead of `.`. The quality gate is `tools/check.sh`; it starts
a temporary PostgreSQL server and removes it at the end.

## Database

`.env` holds the password and the port of the development database. `compose.yaml` runs PostgreSQL on
`127.0.0.1` only.

```bash
cp .env.example .env
# Edit .env and set FBF_API_DB_PASSWORD.
docker compose up -d --wait
```

Use that password in the database URL:

```bash
export FBF_API_DATABASE_URL="postgresql://fbf:your-password@127.0.0.1:5432/fbf"
```

## Settings

The server, the supervisor, and the workers read the same environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `FBF_API_DATABASE_URL` | required | PostgreSQL URL, with its password |
| `FBF_API_DATA_DIR` | required | Directory with the datasets of Core |
| `FBF_API_MEMORY_LIMIT_MB` | half of the physical memory | MiB for all the workers together |
| `FBF_API_MAX_WORKERS` | processors available to the process | Workers at one time |
| `FBF_API_PORT` | 8765 | Port of the server |

## Run

Start one supervisor to run the queued studies, and the server to answer HTTP:

```bash
export FBF_API_DATA_DIR="../fbf-core/data/inputs/ern"
.venv/bin/fbf-api work   # in one terminal
.venv/bin/fbf-api serve  # in another terminal
```

The server listens only on `127.0.0.1`, at `http://127.0.0.1:8765`, with its API documentation at
`/docs`. It has no authentication and only accepts requests with a local `Host`. The server keeps
working when PostgreSQL is stopped, and answers again when it returns. A study sent with no supervisor
running stays `queued`.

## Example

Make the study definition text with Core from a YAML study. Reading YAML needs PyYAML, which the
service does not:

```bash
.venv/bin/pip install pyyaml
.venv/bin/python - <<'PY'
from decimal import Decimal
from pathlib import Path
from fbf.core import StudyConfiguration, StudyDefinition
from fbf.core.domain import Currency, Money
from fbf.core.study import load_yaml

config = StudyConfiguration.from_yaml(
    load_yaml(Path("../fbf-core/examples/studies/ern_part49.yaml"))
)
definition = StudyDefinition(config, Money(Decimal("1000000"), Currency.EUR))
Path("study.json").write_text(definition.to_text(), encoding="utf-8")
PY
```

Send it, read the run, wait until it completes, and read its results, outcomes, and one trajectory:

```bash
uuid=$(curl -sS -X POST \
  -H 'Content-Type: application/json' \
  --data-binary @study.json \
  http://127.0.0.1:8765/runs |
  python3 -c 'import json, sys; print(json.load(sys.stdin)["uuid"])')

curl -sS "http://127.0.0.1:8765/runs/$uuid"
# Repeat until "state" is "completed".

curl -sS "http://127.0.0.1:8765/runs/$uuid/results"
curl -sS "http://127.0.0.1:8765/runs/$uuid/outcomes?limit=5"
curl -sS "http://127.0.0.1:8765/runs/$uuid/trajectories?configuration_index=0&first_cohort=0&cohorts=1"
```

Money and other decimal values are strings in JSON. Times are ISO 8601 with a time zone. To only see
the size and memory plan of a study, send the same body to `POST /estimates`.
