"""Generate the TypeScript wire types from the API's OpenAPI schema.

Run with `PYTHONPATH=src .venv/bin/python scripts/generate_client.py`.
`tests/test_client_types.py` fails when the committed file is stale, so the
frontend cannot silently drift from the response models.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from broadway_charts.web.app import create_app  # noqa: E402

HEADER = """// Generated from the FastAPI OpenAPI schema by scripts/generate_client.py.
// Do not edit by hand: change src/broadway_charts/web/schemas.py and regenerate.

"""


def _ts_type(schema: dict) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in schema:
        parts = [part for part in schema["anyOf"] if part.get("type") != "null"]
        rendered = [_ts_type(part) for part in parts]
        text = " | ".join(dict.fromkeys(rendered)) or "unknown"
        if any(part.get("type") == "null" for part in schema["anyOf"]):
            text += " | null"
        return text
    kind = schema.get("type")
    if kind == "string":
        return "string"
    if kind in {"integer", "number"}:
        return "number"
    if kind == "boolean":
        return "boolean"
    if kind == "null":
        return "null"
    if kind == "array":
        return f"{_ts_type(schema.get('items', {}))}[]"
    if kind == "object" or "properties" in schema:
        properties = schema.get("properties", {})
        if not properties:
            return "Record<string, unknown>"
        body = " ".join(f"{name}: {_ts_type(prop)};" for name, prop in properties.items())
        return "{ " + body + " }"
    return "unknown"


def _interface(name: str, schema: dict) -> str:
    lines = [f"export interface {name} {{"]
    for field, prop in schema.get("properties", {}).items():
        optional = "" if field in schema.get("required", []) else "?"
        lines.append(f"  {field}{optional}: {_ts_type(prop)};")
    lines.append("}")
    return "\n".join(lines)


def generate() -> str:
    app = create_app("sqlite://")
    schemas = app.openapi()["components"]["schemas"]
    blocks = [_interface(name, schemas[name]) for name in sorted(schemas)]
    return HEADER + "\n\n".join(blocks) + "\n"


def main() -> int:
    target = ROOT / "web" / "lib" / "api-types.ts"
    text = generate()
    if "--check" in sys.argv:
        current = target.read_text() if target.exists() else ""
        if current != text:
            print(f"{target} is stale; rerun scripts/generate_client.py")
            return 1
        print(f"{target} is current")
        return 0
    target.write_text(text)
    print(f"wrote {target} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
