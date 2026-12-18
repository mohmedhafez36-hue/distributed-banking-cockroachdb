# Team Division — 4 Students

Project: **Simple Banking Transfer System** on CockroachDB v23.1 (3 nodes)
Deadline: **21 December**

---

## محمد حافظ محمد ابراهيم — 23011468 — Schema & Cluster

**Owns:** `schema.sql`, `docker-compose.yml`, `docs/ERD.png`, `docs/ERD.md`

**Explain:** the 2 tables and their relationship; why UUID keys instead of
SERIAL (sequential keys = hotspot on one node); ranges, replication factor
3, Raft, quorum 2/3; why the app still works with 1 node down.

**Demo:** `docker compose up -d`, open http://localhost:8080, show 3 live
nodes; run `SHOW RANGES FROM TABLE accounts;` and point at replicas `{1,2,3}`.

**Likely question:** "What if a node dies?" → every range has 3 replicas,
the remaining 2 form a quorum, reads/writes continue.

---

## محمود سامى يحيي — 23011516 — CLI App & Banking Logic

**Owns:** `bank.py`

**Explain:** the commands; the transfer steps (check idempotency key →
lock both accounts in id order → check balance → move money + record
transfer in one transaction); why money is DECIMAL not float.

**Demo:** create Alice (500) and Bob (0), transfer 100, show balances;
try transferring more than the balance → `Error: insufficient funds`.

**Likely question:** "Where is the atomicity?" → both balance updates and
the transfer insert commit or roll back together in one transaction.

---

## يوسف فتوح — 23011649 — Reliability: Retry, Idempotency, Failover

**Owns:** `db.py`, `haproxy.cfg`, idempotency logic in `bank.py`

**Explain:** CockroachDB is SERIALIZABLE, so conflicting concurrent
transactions abort with `40001` and the client must retry the whole
transaction (backoff + jitter); the UNIQUE `idempotency_key` makes a
duplicated send return the original transfer; HAProxy health-checks
nodes (`/health?ready=1`) and routes round-robin to live nodes only.

**Demo:** send the same transfer twice with the same `--key` → second
time prints "idempotent replay, no money moved", balances unchanged.

**Likely question:** "Same key, different amount?" → rejected with an
error; the key belongs to the original transfer.

---

## عبدالرحمن عبدالمعز — 23011320 — Load/Stress Tests & Report

**Owns:** `load_test.py`, `docs/Report.pdf`

**Explain:** the 3 load-test phases (concurrent insertions, concurrent
transfers, duplicate sends) and the money-conservation check; how we know
all nodes are utilised (HAProxy round-robin + stats page at
http://localhost:8404/stats, Admin UI metrics).

**Demo:** run `python load_test.py`; then `docker compose stop roach2`
and run a transfer live — it still succeeds; `docker compose start roach2`.

**Likely question:** "What breaks first under more load?" → contention on
hot accounts → more `40001` retries and higher latency.

---

## Before submitting

- [x] Names + IDs in the report (Name | ID | Responsibility)
- [ ] Create the GitHub repo (public), add the 3 teammates as collaborators
- [ ] Each student commits their own files from their own account
- [ ] Fresh-clone test: `docker compose up -d`, `pip install -r requirements.txt`,
      `python bank.py init`, `python load_test.py`
- [ ] Fill the submission form: team members + repo link, before 21 December
