"""
Owner: Mahmoud Samy Yehia (CLI app & banking logic)
       + Youssef Fattouh (idempotency logic in transfer())

Simple Banking Transfer System -- command line app (no UI required).

    python bank.py init
    python bank.py create-account Alice 500
    python bank.py create-account Bob 0
    python bank.py list-accounts
    python bank.py transfer <from_id> <to_id> 100 --key my-transfer-1
    python bank.py balance <account_id>
    python bank.py health
"""

import argparse
import sys
import uuid
from decimal import Decimal

from db import BusinessError, init_db, run_transaction


def create_account(owner_name, initial_balance):
    def _create(conn):
        return conn.execute(
            "INSERT INTO accounts (owner_name, balance) VALUES (%s, %s) RETURNING *",
            (owner_name, initial_balance),
        ).fetchone()
    return run_transaction(_create)


def list_accounts():
    return run_transaction(
        lambda conn: conn.execute(
            "SELECT * FROM accounts ORDER BY created_at").fetchall())


def get_account(account_id):
    def _get(conn):
        row = conn.execute("SELECT * FROM accounts WHERE id = %s",
                           (account_id,)).fetchone()
        if row is None:
            raise BusinessError("account not found")
        return row
    return run_transaction(_get)


def transfer(from_id, to_id, amount, idempotency_key):
    """Move money once, even if the same request is sent many times."""
    if from_id == to_id:
        raise BusinessError("cannot transfer to the same account")
    if amount <= 0:
        raise BusinessError("amount must be positive")

    def _transfer(conn):
        # 1) Idempotency: already done with this key? Return the original.
        existing = conn.execute(
            "SELECT * FROM transfers WHERE idempotency_key = %s",
            (idempotency_key,)).fetchone()
        if existing is not None:
            same = (str(existing["from_account_id"]) == str(from_id)
                    and str(existing["to_account_id"]) == str(to_id)
                    and existing["amount"] == amount)
            if not same:
                raise BusinessError(
                    "idempotency_key already used for a different transfer")
            existing["idempotent_replay"] = True
            return existing

        # 2) Lock both accounts in a fixed order (by id) to avoid deadlocks.
        first, second = sorted([str(from_id), str(to_id)])
        rows = conn.execute(
            "SELECT * FROM accounts WHERE id IN (%s, %s) FOR UPDATE",
            (first, second)).fetchall()
        accounts = {str(r["id"]): r for r in rows}
        if str(from_id) not in accounts or str(to_id) not in accounts:
            raise BusinessError("sender or receiver account not found")
        if accounts[str(from_id)]["balance"] < amount:
            raise BusinessError("insufficient funds")

        # 3) Move the money and record the transfer, atomically.
        conn.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s",
                     (amount, from_id))
        conn.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s",
                     (amount, to_id))
        row = conn.execute(
            "INSERT INTO transfers "
            "(idempotency_key, from_account_id, to_account_id, amount) "
            "VALUES (%s, %s, %s, %s) RETURNING *",
            (idempotency_key, from_id, to_id, amount)).fetchone()
        row["idempotent_replay"] = False
        return row

    return run_transaction(_transfer)


def main():
    parser = argparse.ArgumentParser(description="Simple Banking Transfer System")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("health")
    sub.add_parser("list-accounts")
    p = sub.add_parser("create-account")
    p.add_argument("owner_name")
    p.add_argument("initial_balance", type=Decimal, nargs="?", default=Decimal("0"))
    p = sub.add_parser("balance")
    p.add_argument("account_id")
    p = sub.add_parser("transfer")
    p.add_argument("from_account_id")
    p.add_argument("to_account_id")
    p.add_argument("amount", type=Decimal)
    p.add_argument("--key", default=None,
                   help="idempotency key (default: random UUID)")

    args = parser.parse_args()
    try:
        if args.command == "init":
            init_db()
            print("Database and tables are ready.")
        elif args.command == "health":
            row = run_transaction(lambda conn: conn.execute(
                "SELECT version() AS v, (SELECT count(*) FROM accounts) AS n"
            ).fetchone())
            print(f"OK - {row['v']} - accounts: {row['n']}")
        elif args.command == "create-account":
            a = create_account(args.owner_name, args.initial_balance)
            print(f"Created account {a['id']}  {a['owner_name']}  balance={a['balance']}")
        elif args.command == "list-accounts":
            for a in list_accounts():
                print(f"{a['id']}  {a['owner_name']}  balance={a['balance']}")
        elif args.command == "balance":
            a = get_account(args.account_id)
            print(f"{a['owner_name']}  balance={a['balance']}")
        elif args.command == "transfer":
            t = transfer(args.from_account_id, args.to_account_id,
                         args.amount, args.key or str(uuid.uuid4()))
            note = " (idempotent replay, no money moved)" if t["idempotent_replay"] else ""
            print(f"Transfer {t['id']}  amount={t['amount']}  "
                  f"key={t['idempotency_key']}{note}")
    except BusinessError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
