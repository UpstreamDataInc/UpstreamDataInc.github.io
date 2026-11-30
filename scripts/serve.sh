#!/usr/bin/env bash
set -e
poetry run python scripts/gen_nav.py
poetry run python scripts/gen_maintenance_pdfs.py
poetry run python scripts/gen_parallel_units_pdf.py
poetry run python scripts/gen_page_pdfs.py
poetry run zensical serve -a 0.0.0.0:8000
