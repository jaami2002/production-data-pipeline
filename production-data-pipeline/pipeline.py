"""Extract CSV files, validate rows, load a SQLite star schema and export reports."""
import argparse
import csv
import json
import logging
import sqlite3
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y")
ORDER_COLUMNS = {"order_id", "material_code", "order_date", "planned_qty", "produced_qty", "plant"}
log = logging.getLogger("pipeline")


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        yield from csv.DictReader(handle)


def check_columns(path):
    """Stop the run if a file lacks a column, instead of rejecting every row."""
    with Path(path).open(newline="", encoding="utf-8") as handle:
        header = next(csv.reader(handle), [])
    missing = ORDER_COLUMNS - set(header)
    if missing:
        raise ValueError(f"{Path(path).name} is missing columns: {', '.join(sorted(missing))}")


def parse_date(value):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("invalid_date")


def clean_row(row, materials):
    """Return a clean tuple or raise ValueError with the rejection reason."""
    order_id = (row.get("order_id") or "").strip()
    material = (row.get("material_code") or "").strip().upper()
    if not order_id:
        raise ValueError("missing_order_id")
    if not material:
        raise ValueError("missing_material")
    if material not in materials:
        raise ValueError("unknown_material")
    order_date = parse_date(row.get("order_date") or "")
    try:
        planned = int(row["planned_qty"])
        produced = int(row["produced_qty"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("invalid_quantity")
    if planned <= 0 or produced < 0:
        raise ValueError("invalid_quantity")
    plant = (row.get("plant") or "").strip().upper()
    if not plant:
        raise ValueError("missing_plant")
    return order_id, material, order_date, planned, produced, plant


def load_materials(db, path):
    rows = [(r["material_code"].strip().upper(), r["description"], r["material_type"]) for r in read_csv(path)]
    db.executemany(
        "INSERT INTO dim_material VALUES (?,?,?) ON CONFLICT(material_code) DO UPDATE SET "
        "description=excluded.description, material_type=excluded.material_type", rows)
    return {r[0] for r in rows}


def load_orders(db, path, materials, run_id):
    seen, good, bad = set(), [], []
    for line_no, row in enumerate(read_csv(path), start=2):
        try:
            record = clean_row(row, materials)
            if record[0] in seen:
                raise ValueError("duplicate_order")
            seen.add(record[0])
            good.append(record)
        except ValueError as error:
            bad.append((run_id, path.name, line_no, str(error), json.dumps(row)))
    db.executemany(
        "INSERT INTO fact_production VALUES (?,?,?,?,?,?) ON CONFLICT(order_id) DO UPDATE SET "
        "material_code=excluded.material_code, order_date=excluded.order_date, "
        "planned_qty=excluded.planned_qty, produced_qty=excluded.produced_qty, plant=excluded.plant", good)
    db.executemany("INSERT INTO rejected_rows VALUES (?,?,?,?,?)", bad)
    log.info("%s: %d loaded, %d rejected", path.name, len(good), len(bad))
    return len(good), len(bad)


def export_reports(db, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    for view in ("v_monthly_yield", "v_material_shortfall", "v_quality_summary"):
        cursor = db.execute(f"SELECT * FROM {view}")
        with (out_dir / f"{view[2:]}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow([column[0] for column in cursor.description])
            writer.writerows(cursor)


def run(raw_dir, db_path, out_dir):
    started = time.perf_counter()
    raw_dir, db_path, out_dir = Path(raw_dir), Path(db_path), Path(out_dir)
    files = sorted(raw_dir.glob("production_orders_*.csv"))
    if not files:
        raise FileNotFoundError(f"No order files in {raw_dir}. Run generate_data.py first.")
    for path in files:
        check_columns(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        with db:  # one transaction: a failed run leaves no partial load
            run_id = db.execute("INSERT INTO run_log (started_at) VALUES (?)",
                                (datetime.now().isoformat(timespec="seconds"),)).lastrowid
            materials = load_materials(db, raw_dir / "materials.csv")
            totals = [load_orders(db, path, materials, run_id) for path in files]
            loaded = sum(t[0] for t in totals)
            rejected = sum(t[1] for t in totals)
            db.execute("UPDATE run_log SET rows_loaded=?, rows_rejected=?, seconds=? WHERE run_id=?",
                       (loaded, rejected, round(time.perf_counter() - started, 3), run_id))
        export_reports(db, out_dir)
    finally:
        db.close()
    return {"loaded": loaded, "rejected": rejected, "seconds": round(time.perf_counter() - started, 3)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", default=ROOT / "data" / "raw")
    parser.add_argument("--db", default=ROOT / "data" / "warehouse.db")
    parser.add_argument("--out", default=ROOT / "reports")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log.info("Run finished: %s", run(args.raw, args.db, args.out))
