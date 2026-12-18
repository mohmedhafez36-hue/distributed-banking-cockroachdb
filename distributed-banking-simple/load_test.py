"""
Owner: Abdelrahman Abdelmoez (load/stress tests & report)

Load + stress test, exactly the cases in the spec:
  Phase 1: multiple insertions at the same time (concurrent accounts)
  Phase 2: many concurrent transfers (serialization conflicts must be
           absorbed by the retry logic, not shown as errors)
  Phase 3: the same transfer sent 20 times at once with one
           idempotency key -> money must move exactly once
  Check:   total money before == total money after, no negative balance

Node-failure case: run this, then in another terminal do
    docker compose stop roach2
and run the transfer commands / this test again -- it still works.
Then: docker compose start roach2

    python load_test.py
"""

import random
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal

import bank


def run_phase(name, jobs, workers=20):
    start = time.perf_counter()
    latencies, results, errors = [], [], []
    def timed(job):
        t0 = time.perf_counter()
        try:
            return job(), (time.perf_counter() - t0) * 1000, None
        except Exception as exc:
            return None, (time.perf_counter() - t0) * 1000, str(exc)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in as_completed([pool.submit(timed, job) for job in jobs]):
            result, ms, error = fut.result()
            latencies.append(ms)
            if error:
                errors.append(error)
            else:
                results.append(result)
    elapsed = time.perf_counter() - start
    lat = sorted(latencies)
    print(f"\n{name}")
    print(f"  succeeded : {len(results)}   failed: {len(errors)}")
    for e in errors[:5]:
        print(f"  error: {e}")
    print(f"  throughput: {len(results) / elapsed:.1f} ops/s   "
          f"avg latency: {statistics.mean(lat):.1f} ms   "
          f"p95: {lat[int(len(lat) * 0.95) - 1]:.1f} ms")
    return results, errors


def main():
    # Phase 1: concurrent insertions
    accounts, errors = run_phase(
        "Phase 1: 50 concurrent account insertions",
        [lambda i=i: bank.create_account(f"Customer {i}", Decimal("1000"))
         for i in range(50)])
    assert not errors
    ids = [str(a["id"]) for a in accounts]
    total_before = Decimal("1000") * len(ids)

    # Phase 2: concurrent transfers
    def make_transfer():
        src, dst = random.sample(ids, 2)
        return bank.transfer(src, dst, Decimal("1.00"), str(uuid.uuid4()))

    _, errors = run_phase("Phase 2: 500 concurrent transfers (20 workers)",
                          [make_transfer for _ in range(500)])
    assert not errors

    # Phase 3: duplicate sends, same idempotency key
    before = bank.get_account(ids[0])["balance"]
    key = f"duplicate-test-{uuid.uuid4()}"
    results, errors = run_phase(
        "Phase 3: 20 concurrent sends, same idempotency key",
        [lambda: bank.transfer(ids[0], ids[1], Decimal("5.00"), key)
         for _ in range(20)])
    assert not errors
    distinct = {str(r["id"]) for r in results}
    moved = before - bank.get_account(ids[0])["balance"]
    print(f"  distinct transfers created: {len(distinct)} (expected 1)")
    print(f"  money actually moved      : {moved} (expected 5.00)")
    assert len(distinct) == 1 and moved == Decimal("5.00")

    # Money conservation
    ours = [a for a in bank.list_accounts() if str(a["id"]) in set(ids)]
    total_after = sum(a["balance"] for a in ours)
    print(f"\nMoney conservation: before={total_before} after={total_after}")
    assert total_after == total_before
    assert all(a["balance"] >= 0 for a in ours)
    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
