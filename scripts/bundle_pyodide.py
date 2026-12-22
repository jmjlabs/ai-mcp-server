"""Bundle pure-Python package files into dist/py_sources.json for Pyodide."""

from __future__ import annotations

import json
from pathlib import Path


def build_bundle() -> None:
    root = Path(__file__).resolve().parent.parent
    src_dir = root / "src" / "ai_mcp_server"
    dist_dir = root / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    sources: dict[str, str] = {}
    for py_file in sorted(src_dir.rglob("*.py")):
        rel = py_file.relative_to(root / "src").as_posix()
        sources[rel] = py_file.read_text(encoding="utf-8")

    out_path = dist_dir / "py_sources.json"
    out_path.write_text(json.dumps(sources, indent=2), encoding="utf-8")


if __name__ == "__main__":
    build_bundle()
