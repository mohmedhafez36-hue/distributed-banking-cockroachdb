# Simple Banking Transfer System

**Course:** Distributed Database Systems — Fall 2026 (Dr. Hatem)
**Team:** Mohamed Hafez Mohamed Ibrahim (23011468), Mahmoud Samy Yehia (23011516),
Youssef Fattouh (23011649), Abdelrahman Abdelmoez (23011320)
**Deadline:** 21 December

A simple banking transfer CLI on a **3-node CockroachDB v23.1** cluster.
Nothing extra — only what the project spec requires:

| Spec requirement | Where it is |
|---|---|
| Distributed DB, 2–4 nodes | 3 CockroachDB v23.1 nodes in `docker-compose.yml` |
| Schema suited for distributed DB | `schema.sql` (UUID keys, UNIQUE idempotency key, CHECKs) |
| CLI or REST API, no UI | CLI in `bank.py` |
| Retry on failed serialization | `db.py` — retries SQLSTATE `40001` with backoff |
| Idempotent sends | `bank.py` — `idempotency_key` checked in the transaction |
| Connection failover | HAProxy health checks + round-robin (`haproxy.cfg`), reconnect+retry in `db.py` |
| Load test, all nodes utilised | `load_test.py`; HAProxy round-robin + stats page |
| Stress: node down while running | `docker compose stop roach2`, app keeps working |
| Stress: multiple insertions at once | `load_test.py` Phase 1 |
| Deliverables: schema, ERD, repo, PDF report | `schema.sql`, `docs/ERD.png`, this repo, `docs/Report.pdf` |

## Run it

```bash
docker compose up -d            # 3 CockroachDB nodes + HAProxy
pip install -r requirements.txt
python bank.py init
python bank.py create-account Alice 500
python bank.py create-account Bob 0
python bank.py list-accounts
python bank.py transfer <ALICE_ID> <BOB_ID> 100 --key transfer-1
python bank.py transfer <ALICE_ID> <BOB_ID> 100 --key transfer-1   # same key: replay, no money moves
python bank.py balance <ALICE_ID>
```

## Stress tests

```bash
python load_test.py             # concurrent insertions + transfers + duplicate sends

docker compose stop roach2      # kill a node while the app runs
python bank.py health           # still OK
python bank.py transfer <ALICE_ID> <BOB_ID> 50 --key transfer-2   # still works
docker compose start roach2     # node rejoins and catches up
```

Admin UI: http://localhost:8080 · HAProxy stats: http://localhost:8404/stats

## Files

```
schema.sql          tables + why they suit a distributed DB   (Mohamed)
docker-compose.yml  3-node cluster + HAProxy                  (Mohamed)
bank.py             CLI: accounts + transfer                  (Mahmoud)
db.py               retry / failover / connection            (Youssef)
haproxy.cfg         health checks + round-robin               (Youssef)
load_test.py        load & stress test                        (Abdelrahman)
docs/ERD.png        entity-relationship diagram               (Mohamed)
docs/Report.pdf     project report                            (Abdelrahman)
TEAM_DIVISION.md    who explains what in the discussion
```
