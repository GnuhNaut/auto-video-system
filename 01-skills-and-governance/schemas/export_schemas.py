#!/usr/bin/env python3
"""Export static JSON Schema (.schema.json) files from Pydantic v2 models."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from models import SCHEMA_REGISTRY  # noqa: E402


def export_all(output_dir: Path | None = None) -> list[Path]:
    out = (output_dir or HERE).resolve()
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, model_cls in SCHEMA_REGISTRY.items():
        schema_data = model_cls.model_json_schema()
        target = out / f"{name}.schema.json"
        target.write_text(json.dumps(schema_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(target)
    return written


if __name__ == "__main__":
    files = export_all()
    for f in files:
        print(f"Exported: {f}")
