"""Path helpers for the FGLC client pack."""

from pathlib import Path

# app/clients/fglc/paths.py → parents[3] = backend/
BACKEND_ROOT = Path(__file__).resolve().parents[3]
REPO_ROOT = BACKEND_ROOT.parent
