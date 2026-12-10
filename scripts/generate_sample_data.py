"""Regenerate the deterministic synthetic telemetry used in the README demo."""

from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "sample" / "telemetry.csv"
SITES = {"north-plant": 1.00, "river-plant": 0.82, "hill-plant": 1.14}
START = date(2025, 1, 1)


def main() -> None:
    rng = random.Random(2025)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["observed_at", "site_id", "load_kwh", "temperature_c", "humidity_pct"])
        writer.writeheader()
        for day in range(60):
            observed = START + timedelta(days=day)
            seasonal = 8 * math.sin(2 * math.pi * day / 60)
            for site_index, (site, scale) in enumerate(SITES.items()):
                temperature = 18 + seasonal + site_index * 1.5 + rng.gauss(0, 1.8)
                humidity = min(95, max(20, 58 - seasonal * 1.1 + rng.gauss(0, 4)))
                load = scale * (920 + 9 * abs(temperature - 20) + 0.8 * humidity) + rng.gauss(0, 28)
                # Three synthetic incidents are intentionally injected without labels in the data.
                if (site == "north-plant" and day == 37) or (site == "river-plant" and day == 45):
                    load *= 2.0
                if site == "hill-plant" and day == 51:
                    temperature += 24
                writer.writerow({
                    "observed_at": observed.isoformat(),
                    "site_id": site,
                    "load_kwh": round(load, 2),
                    "temperature_c": round(temperature, 2),
                    "humidity_pct": round(humidity, 2),
                })
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
