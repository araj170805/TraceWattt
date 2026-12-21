"""
Database initialization helper.
Random/synthetic seeding is disabled for PS-3. Real datasets must be ingested
explicitly via datapipe/ingest_ps3.py or /ingest/* endpoints.
"""

from .db import init_db


def seed_database(force: bool = False):
    init_db()
    return {"seeded": False, "message": "Random seeding disabled for PS-3. Use ingest_ps3.py to load CSV datasets."}
