"""Data validation, DuckDB feature engineering, and model scoring."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
from sklearn.ensemble import IsolationForest

from signalsift.report import render_report

REQUIRED_COLUMNS = {"observed_at", "site_id", "load_kwh", "temperature_c", "humidity_pct"}
FEATURE_COLUMNS = [
    "load_kwh", "temperature_c", "humidity_pct", "load_7d_mean", "load_7d_std", "load_delta_7d_pct"
]


def _validate_source(connection: duckdb.DuckDBPyConnection, input_path: Path) -> dict[str, int]:
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV does not exist: {input_path}")

    connection.execute("CREATE TEMP TABLE source AS SELECT * FROM read_csv_auto(?, header=true)", [str(input_path)])
    columns = {row[0] for row in connection.execute("DESCRIBE source").fetchall()}
    missing = REQUIRED_COLUMNS - columns
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    quality = connection.execute("""
        SELECT
            count(*) AS total_rows,
            count(*) FILTER (WHERE observed_at IS NULL OR site_id IS NULL OR trim(site_id) = '') AS missing_keys,
            count(*) FILTER (WHERE try_cast(load_kwh AS DOUBLE) IS NULL
                OR try_cast(temperature_c AS DOUBLE) IS NULL
                OR try_cast(humidity_pct AS DOUBLE) IS NULL) AS invalid_numbers,
            count(*) FILTER (WHERE try_cast(load_kwh AS DOUBLE) <= 0
                OR try_cast(temperature_c AS DOUBLE) NOT BETWEEN -60 AND 70
                OR try_cast(humidity_pct AS DOUBLE) NOT BETWEEN 0 AND 100) AS out_of_range,
            count(*) - count(DISTINCT (site_id, observed_at)) AS duplicate_keys
        FROM source
    """).fetchone()
    result = dict(zip(["total_rows", "missing_keys", "invalid_numbers", "out_of_range", "duplicate_keys"], quality))
    violations = {key: value for key, value in result.items() if key != "total_rows" and value}
    if not result["total_rows"]:
        raise ValueError("Input CSV has no data rows")
    if violations:
        details = ", ".join(f"{key}={value}" for key, value in violations.items())
        raise ValueError(f"Input data failed quality checks: {details}")
    return result


def run_pipeline(input_path: Path, output_dir: Path, contamination: float = 0.04) -> dict:
    """Validate source data, engineer features, score anomalies, and write artifacts."""
    input_path = Path(input_path).resolve()
    output_dir = Path(output_dir).resolve()
    if not 0.001 <= contamination <= 0.5:
        raise ValueError("contamination must be between 0.001 and 0.5")
    output_dir.mkdir(parents=True, exist_ok=True)

    connection = duckdb.connect(database=":memory:")
    try:
        quality = _validate_source(connection, input_path)
        connection.execute("""
            CREATE TEMP TABLE features AS
            WITH typed AS (
                SELECT
                    CAST(observed_at AS DATE) AS observed_at,
                    CAST(site_id AS VARCHAR) AS site_id,
                    CAST(load_kwh AS DOUBLE) AS load_kwh,
                    CAST(temperature_c AS DOUBLE) AS temperature_c,
                    CAST(humidity_pct AS DOUBLE) AS humidity_pct
                FROM source
            ), windows AS (
                SELECT *,
                    avg(load_kwh) OVER site_window AS load_7d_mean,
                    stddev_pop(load_kwh) OVER site_window AS load_7d_std,
                    count(*) OVER site_window AS window_days,
                    avg(load_kwh) OVER (
                        PARTITION BY site_id ORDER BY observed_at
                        ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
                    ) AS prior_7d_mean
                FROM typed
                WINDOW site_window AS (
                    PARTITION BY site_id ORDER BY observed_at
                    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
                )
            )
            SELECT observed_at, site_id, load_kwh, temperature_c, humidity_pct,
                load_7d_mean, load_7d_std,
                CASE WHEN prior_7d_mean IS NULL OR prior_7d_mean = 0 THEN 0.0
                     ELSE (load_kwh - prior_7d_mean) / prior_7d_mean END AS load_delta_7d_pct
            FROM windows
            WHERE window_days >= 7
            ORDER BY site_id, observed_at
        """)
        frame = connection.execute("SELECT * FROM features ORDER BY site_id, observed_at").df()
    finally:
        connection.close()

    if len(frame) < 20:
        raise ValueError("At least 20 rows with a full seven-day history are required for scoring")
    matrix = frame[FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    model = IsolationForest(n_estimators=200, contamination=contamination, random_state=42, n_jobs=-1)
    model.fit(matrix)
    frame["anomaly_score"] = -model.decision_function(matrix)
    frame["is_anomaly"] = model.predict(matrix) == -1
    frame = frame.sort_values(["anomaly_score", "observed_at"], ascending=[False, True])

    features_path = output_dir / "features.parquet"
    scores_path = output_dir / "anomaly_scores.parquet"
    csv_path = output_dir / "anomaly_scores.csv"
    summary_path = output_dir / "run_summary.json"
    report_path = output_dir / "report.md"
    connection = duckdb.connect(database=":memory:")
    try:
        connection.register("feature_frame", frame.drop(columns=["anomaly_score", "is_anomaly"]))
        connection.execute(f"COPY feature_frame TO '{features_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        connection.register("score_frame", frame)
        connection.execute(f"COPY score_frame TO '{scores_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    finally:
        connection.close()
    frame.to_csv(csv_path, index=False, float_format="%.6f")

    summary = {
        "project": "SignalSift",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_file": input_path.name,
        "rows_read": quality["total_rows"],
        "rows_scored": int(len(frame)),
        "rows_excluded_for_feature_warmup": int(quality["total_rows"] - len(frame)),
        "sites": int(frame["site_id"].nunique()),
        "anomalies_flagged": int(frame["is_anomaly"].sum()),
        "contamination": contamination,
        "quality_checks": quality,
        "model": "IsolationForest",
        "random_state": 42,
        "outputs": [features_path.name, scores_path.name, csv_path.name],
    }
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(render_report(summary, frame.head(10)), encoding="utf-8")
    return summary

