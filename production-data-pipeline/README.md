# Production Data Pipeline

A batch ETL pipeline for manufacturing production orders, built with Python, SQL and SQLite.
All data is synthetic. It contains no company data.

## What it does

1. Extracts monthly CSV files of production orders and a material master file.
2. Cleans text and date formats.
3. Stops the run if a file lacks a column. Rejects bad rows and records the reason for each one.
4. Loads a star schema (`fact_production`, `dim_material`) in one transaction.
5. Logs every run and exports three reports: monthly yield, material shortfall and data quality.

Reruns update existing orders instead of duplicating them.

## Run it

Requires Python 3.9 or later. No extra packages.

    python generate_data.py
    python pipeline.py
    python -m unittest -v

## Sample result (seed 42)

| Measure | Value |
| --- | --- |
| Rows read | 6,062 |
| Rows loaded | 5,740 |
| Rows rejected, with reasons | 322 |

## Files

- `pipeline.py`: extract, validate, load, export
- `schema.sql`: tables, indexes and reporting views
- `generate_data.py`: synthetic data with deliberate defects
- `test_pipeline.py`: cleaning and rerun tests
