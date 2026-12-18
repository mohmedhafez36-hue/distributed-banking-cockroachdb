"""
Owner: Youssef Fattouh (reliability: retry, idempotency support, failover)

The three required failure-handling behaviours live here / in bank.py:

1. Retry on failed serialization: CockroachDB is SERIALIZABLE, so when
   two concurrent transactions conflict, one is aborted with SQLSTATE
   40001. run_transaction() retries the whole transaction with
   exponential backoff + jitter.
2. Connection failover: the app connects to HAProxy (port 26260), which
   health-checks the 3 nodes and only routes to live ones, round-robin.
   If a connection dies, run_transaction() reconnects and retries.
3. Idempotent sends: implemented in bank.py using the UNIQUE
   idempotency_key; the retry here is what makes it safe.
"""

import os
import random
import time
from pathlib import Path

import psycopg
from psycopg import errors
from psycopg.rows import dict_row

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://root@localhost:26260/bank?sslmode=disable",  # via HAProxy
)


def connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    """Create the database and tables from schema.sql (safe to re-run)."""
    admin_url = DATABASE_URL.rsplit("/", 1)[0] + "/defaultdb"
    if "?" in DATABASE_URL:
        admin_url += "?" + DATABASE_URL.split("?", 1)[1]
    for attempt in range(30):
        try:
            with psycopg.connect(admin_url, autocommit=True) as conn:
                conn.execute("CREATE DATABASE IF NOT EXISTS bank")
            break
        except psycopg.OperationalError:
            if attempt == 29:
                raise
            time.sleep(2)  # cluster still starting

    lines = [l for l in Path("schema.sql").read_text().splitlines()
             if not l.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    with connect() as conn:
        for stmt in statements:
            if not stmt.upper().startswith(("CREATE DATABASE", "USE ")):
                conn.execute(stmt)
        conn.commit()


class BusinessError(Exception):
    """Domain error (e.g. insufficient funds) -- never retried."""


def run_transaction(fn, max_retries=10):
    """Run fn(conn) in one transaction; retry the whole thing on failure."""
    backoff = 0.05
    for attempt in range(1, max_retries + 1):
        try:
            with connect() as conn:
                with conn.transaction():
                    return fn(conn)
        except BusinessError:
            raise
        except (errors.SerializationFailure,      # 40001: conflict, retry
                errors.UniqueViolation,           # duplicate idempotent send raced us
                psycopg.OperationalError):        # node down / failover
            if attempt == max_retries:
                raise
            time.sleep(min(backoff, 2.0) + random.uniform(0, 0.05))
            backoff *= 2
