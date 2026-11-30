#!/usr/bin/env bash
set -e
uv run --locked python scripts/gen_nav.py
uv run --locked python scripts/gen_maintenance_pdfs.py
uv run --locked python scripts/gen_parallel_units_pdf.py
uv run --locked python scripts/gen_page_pdfs.py
uv run --locked zensical serve -a 0.0.0.0:8000
