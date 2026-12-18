-- Owner: Mohamed Hafez Mohamed Ibrahim (schema & cluster)
-- Simple Banking Transfer System -- CockroachDB v23.1
--
-- Why this schema suits a distributed database:
--   * UUID primary keys instead of SERIAL: sequential keys send every
--     insert to the same range (one node = hotspot). Random UUIDs
--     spread inserts across ranges and nodes.
--   * idempotency_key is UNIQUE: the database itself guarantees a
--     duplicated send is never recorded twice.
--   * CHECK constraints keep balances/amounts valid on every replica.
-- With 3 nodes the default replication factor is 3, so every range is
-- on all 3 nodes and the cluster works with 1 node down (quorum = 2).

CREATE DATABASE IF NOT EXISTS bank;
USE bank;

CREATE TABLE IF NOT EXISTS accounts (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_name STRING NOT NULL,
    balance    DECIMAL(19, 2) NOT NULL DEFAULT 0 CHECK (balance >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS transfers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key STRING NOT NULL UNIQUE,
    from_account_id UUID NOT NULL REFERENCES accounts (id),
    to_account_id   UUID NOT NULL REFERENCES accounts (id),
    amount          DECIMAL(19, 2) NOT NULL CHECK (amount > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_account_id <> to_account_id)
);
