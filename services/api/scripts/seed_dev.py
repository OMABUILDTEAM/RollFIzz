"""Seed demo users and a demo college into the local database."""

from __future__ import annotations

import asyncio
import os

from scripts import dev_db


def main() -> None:
    url = os.getenv("DATABASE_URL")
    if not url:
        dev_db.start()
        url = dev_db.database_url()

    asyncio.run(dev_db.seed(url))
    print("Seeded demo data. Run `uv run python scripts/dev_db.py init` to mint tokens.")


if __name__ == "__main__":
    main()
