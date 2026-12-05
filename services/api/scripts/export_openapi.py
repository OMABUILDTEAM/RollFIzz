"""Generate the committed OpenAPI contract.

The output is deterministic so CI can fail when routes or schemas drift from
`openapi.json` without a matching commit.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import Settings
from app.factory import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "openapi.json"


def build_schema() -> dict[str, object]:
    # `test` skips runtime validation and avoids connecting to Postgres just to
    # render the schema.
    app = create_app(Settings(app_env="test"))
    return app.openapi()


def main() -> None:
    schema = build_schema()
    OUTPUT.write_text(
        json.dumps(schema, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
