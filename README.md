# SignalSift

**An end-to-end AI + data engineering demo for finding unusual patterns in operational telemetry.** SignalSift takes daily site readings from CSV through validation and SQL feature engineering, then uses an unsupervised Isolation Forest model to rank anomalies.

## What it demonstrates

- A reproducible, local-first pipeline with a small synthetic source dataset
- Input contract checks, duplicate detection, and data quality metrics
- Typed staging and seven-day rolling features with DuckDB SQL
- Unsupervised anomaly scoring with scikit-learn
- Compressed Parquet outputs and a human-readable Markdown report
- A command-line interface suitable for a scheduled job or container

## Quick start

Requires Python 3.10 or newer.

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e .
signalsift run --input data/sample/telemetry.csv --output artifacts
```

You can also run it without installing the console script:

```bash
PYTHONPATH=src python -m signalsift.cli run --input data/sample/telemetry.csv --output artifacts
```

The command prints a compact summary. It writes:

| File | Contents |
| --- | --- |
| `artifacts/features.parquet` | Validated records and rolling features |
| `artifacts/anomaly_scores.parquet` | Features, anomaly score, and predicted label |
| `artifacts/anomaly_scores.csv` | Portable scored output for inspection |
| `artifacts/run_summary.json` | Machine-readable counts and run parameters |
| `artifacts/report.md` | Run summary and highest-scoring records |

Generated artifacts are ignored by Git so each run stays local.

## Run options

```text
signalsift run --input PATH --output DIR [--contamination 0.04]
```

`--contamination` is the expected proportion of anomalies, from 0.001 to 0.5. It guides Isolation Forest's decision threshold; it is not a measured accuracy or a guarantee that exactly that share of records is truly anomalous.

## Pipeline

```text
CSV source
  -> schema + quality checks
  -> DuckDB typed staging and rolling features
  -> Isolation Forest scoring
  -> Parquet / CSV / JSON / Markdown outputs
```

The sample file contains 180 daily records across three fictional facilities. It is generated deterministically by `scripts/generate_sample_data.py`; a few unusual readings are injected to make the demo inspectable. The model does not receive an anomaly label.

## Data contract

| Column | Type | Rule |
| --- | --- | --- |
| `observed_at` | ISO date | Required |
| `site_id` | string | Required |
| `load_kwh` | decimal | Positive |
| `temperature_c` | decimal | Between -60 and 70 |
| `humidity_pct` | decimal | Between 0 and 100 |

Rows must be unique by `(site_id, observed_at)`. Invalid data fails the run with a useful error rather than silently entering model features.

## Project layout



```text
.
├── data/sample/telemetry.csv      # deterministic demo input
├── scripts/generate_sample_data.py
├── src/signalsift/
│   ├── __init__.py
│   ├── cli.py                     # command-line interface
│   ├── pipeline.py                # orchestration, validation, outputs
│   └── report.py                  # Markdown report rendering
├── artifacts/.gitkeep             # output directory placeholder
├── LICENSE
├── pyproject.toml
└── README.md
```

## Modeling notes

Isolation Forest is a compact unsupervised baseline, not a substitute for operational alert policy. Its scores are relative to the input batch and can change as the data distribution changes. Tune the contamination parameter against labeled historical events before using this pattern for real decisions. This demo uses entirely synthetic data and makes no claims about real-world performance.
## Git practice
I'm using this repository to learn GitHub.

