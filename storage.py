"""
Simple JSON file storage for the project.
One file per collection (users, teams, etc.) inside db/.
"""

import json
import os
from typing import Any

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db")


def _ensure_db_dir():
    os.makedirs(DB_DIR, exist_ok=True)


def _filepath(collection: str) -> str:
    _ensure_db_dir()
    return os.path.join(DB_DIR, f"{collection}.json")


def load(collection: str) -> list[dict[str, Any]]:
    """Load all records from a collection file. Returns [] if file missing."""
    path = _filepath(collection)
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        return json.load(f)


def save(collection: str, data: list[dict[str, Any]]) -> None:
    """Write data to collection file, overwriting whatever was there."""
    path = _filepath(collection)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
