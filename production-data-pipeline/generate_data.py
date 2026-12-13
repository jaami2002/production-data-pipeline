"""Create synthetic manufacturing data with known defects. No company data is used."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

FIELDS = ["order_id", "material_code", "order_date", "planned_qty", "produced_qty", "plant"]
MATERIALS = [(f"MAT{i:03d}", f"Component {i:03d}", random.Random(i).choice(["Raw", "Semi", "Finished"]))
             for i in range(1, 41)]


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def generate(raw_dir, seed=42, rows_per_month=2000):
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    write_csv(raw_dir / "materials.csv", ["material_code", "description", "material_type"], MATERIALS)

    order_no = 100000
    for month in (9, 10, 11):
        rows = []
        for _ in range(rows_per_month):
            order_no += 1
            day = date(2026, month, 1) + timedelta(days=rng.randrange(28))
            planned = rng.randrange(50, 1000)
            row = [str(order_no), rng.choice(MATERIALS)[0], day.isoformat(), str(planned),
                   str(int(planned * rng.uniform(0.8, 1.02))), rng.choice(["P001", "P002"])]
            roll = rng.random()
            if roll < 0.01:
                row[1] = ""                        # missing material
            elif roll < 0.02:
                row[1] = "MAT999"                  # unknown material
            elif roll < 0.03:
                row[3] = "-5"                      # negative quantity
            elif roll < 0.04:
                row[2] = "31/31/2026"              # invalid date
            elif roll < 0.10:
                row[2] = day.strftime("%d/%m/%Y")  # second date format, valid
            elif roll < 0.13:
                row[1] = f" {row[1].lower()} "     # messy text, valid
            rows.append(row)
            if rng.random() < 0.01:
                rows.append(list(row))             # duplicate line
        write_csv(raw_dir / f"production_orders_2026_{month:02d}.csv", FIELDS, rows)


if __name__ == "__main__":
    generate(Path(__file__).parent / "data" / "raw")
    print("Sample data written to data/raw")
