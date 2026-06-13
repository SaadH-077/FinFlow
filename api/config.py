"""Runtime configuration for the API, sourced from the environment.

Defaults target a *local host* run (`uvicorn` on your machine talking to the
Docker-mapped Postgres on 5433). Inside Docker Compose these are overridden to
the in-network `postgres:5432`. If Postgres can't be reached at all, the data
layer falls back to the bundled SQLite demo database.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_DB_PATH = REPO_ROOT / "demo" / "finflow_demo.db"


@dataclass(frozen=True)
class Settings:
    pg_host: str = os.environ.get("POSTGRES_HOST", "localhost")
    # 5433 is the host-mapped port from docker-compose; 5432 inside the network.
    pg_port: str = os.environ.get("POSTGRES_PORT", "5433")
    pg_db: str = os.environ.get("POSTGRES_DB", "finflow")
    pg_user: str = os.environ.get("POSTGRES_USER", "finflow")
    pg_password: str = os.environ.get("POSTGRES_PASSWORD", "finflow_local_dev")
    pg_connect_timeout: int = int(os.environ.get("POSTGRES_CONNECT_TIMEOUT", "2"))

    # Force a source for local previews / tests: "auto" | "postgres" | "demo".
    data_source: str = os.environ.get("FINFLOW_DATA_SOURCE", "auto").lower()

    cors_origins: str = os.environ.get(
        "FINFLOW_CORS_ORIGINS", "http://localhost:5173,http://localhost:4173"
    )

    @property
    def pg_dsn(self) -> str:
        return (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_db} "
            f"user={self.pg_user} password={self.pg_password} "
            f"connect_timeout={self.pg_connect_timeout}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
