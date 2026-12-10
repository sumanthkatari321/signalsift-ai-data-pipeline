"""Human-readable run report generation."""

from __future__ import annotations


def render_report(summary: dict, top_rows) -> str:
    lines = [
        "# SignalSift pipeline report", "",
        f"Generated: `{summary['generated_at_utc']}`", "",
        "## Run summary", "",
        f"- Input rows: **{summary['rows_read']}**",
        f"- Rows scored: **{summary['rows_scored']}**",
        f"- Rows skipped for seven-day feature warmup: **{summary['rows_excluded_for_feature_warmup']}**",
        f"- Sites: **{summary['sites']}**",
        f"- Anomalies flagged: **{summary['anomalies_flagged']}**",
        f"- Model: **{summary['model']}** (contamination `{summary['contamination']}`)", "",
        "## Highest anomaly scores", "",
        "Scores are relative within this run; larger values indicate records the model considers more unusual.", "",
        "| Date | Site | Load (kWh) | Temp (°C) | Score | Flagged |",
        "| --- | --- | ---: | ---: | ---: | :---: |",
    ]
    for row in top_rows.itertuples(index=False):
        lines.append(
            f"| {row.observed_at} | {row.site_id} | {row.load_kwh:.1f} | "
            f"{row.temperature_c:.1f} | {row.anomaly_score:.5f} | {'yes' if row.is_anomaly else 'no'} |"
        )
    lines.extend(["", "> Synthetic demo only. Review and tune an anomaly model against labeled events before using it for operational alerts.", ""])
    return "\n".join(lines)
