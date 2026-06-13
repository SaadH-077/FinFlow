"""FinFlow API — full-stack backend serving the warehouse to the 3D frontend.

A thin, dependency-light FastAPI service that exposes the data engineering
pipeline as a navigable graph plus live market data. It auto-detects its data
source: the live Postgres warehouse when the Docker stack is up, otherwise the
local SQLite demo database — so the experience runs end-to-end with or without
Docker.
"""
