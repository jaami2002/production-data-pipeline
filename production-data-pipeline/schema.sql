CREATE TABLE IF NOT EXISTS dim_material (
    material_code TEXT PRIMARY KEY,
    description   TEXT NOT NULL,
    material_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_production (
    order_id      TEXT PRIMARY KEY,
    material_code TEXT NOT NULL REFERENCES dim_material(material_code),
    order_date    TEXT NOT NULL,
    planned_qty   INTEGER NOT NULL CHECK (planned_qty > 0),
    produced_qty  INTEGER NOT NULL CHECK (produced_qty >= 0),
    plant         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_production_date ON fact_production(order_date);
CREATE INDEX IF NOT EXISTS ix_production_material ON fact_production(material_code);

CREATE TABLE IF NOT EXISTS run_log (
    run_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at    TEXT NOT NULL,
    rows_loaded   INTEGER,
    rows_rejected INTEGER,
    seconds       REAL
);

CREATE TABLE IF NOT EXISTS rejected_rows (
    run_id      INTEGER NOT NULL REFERENCES run_log(run_id),
    source_file TEXT NOT NULL,
    line_no     INTEGER NOT NULL,
    reason      TEXT NOT NULL,
    raw_row     TEXT NOT NULL
);

CREATE VIEW IF NOT EXISTS v_monthly_yield AS
SELECT substr(order_date, 1, 7) AS month,
       plant,
       COUNT(*) AS orders,
       SUM(planned_qty) AS planned_qty,
       SUM(produced_qty) AS produced_qty,
       ROUND(100.0 * SUM(produced_qty) / SUM(planned_qty), 2) AS yield_pct
FROM fact_production
GROUP BY month, plant
ORDER BY month, plant;

CREATE VIEW IF NOT EXISTS v_material_shortfall AS
SELECT m.material_code,
       m.description,
       SUM(f.planned_qty - f.produced_qty) AS shortfall_qty
FROM fact_production f
JOIN dim_material m USING (material_code)
GROUP BY m.material_code, m.description
ORDER BY shortfall_qty DESC
LIMIT 10;

CREATE VIEW IF NOT EXISTS v_quality_summary AS
SELECT reason, COUNT(*) AS rows_rejected
FROM rejected_rows
WHERE run_id = (SELECT MAX(run_id) FROM run_log)
GROUP BY reason
ORDER BY rows_rejected DESC;
