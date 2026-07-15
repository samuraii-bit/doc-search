"""Генерация docs.json (OpenAPI) из FastAPI-приложения."""

import json
from pathlib import Path

from app.main import app

OUTPUT = Path(__file__).resolve().parent.parent / "docs.json"


def main() -> None:
    schema = app.openapi()
    OUTPUT.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OpenAPI записан в {OUTPUT}")


if __name__ == "__main__":
    main()
