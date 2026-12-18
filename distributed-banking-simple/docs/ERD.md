# ERD — Simple Banking Transfer System

Owner: Mohamed Hafez Mohamed Ibrahim. Diagram image: `ERD.png`.

```mermaid
erDiagram
    ACCOUNTS ||--o{ TRANSFERS : "sends (from_account_id)"
    ACCOUNTS ||--o{ TRANSFERS : "receives (to_account_id)"

    ACCOUNTS {
        UUID id PK "gen_random_uuid()"
        STRING owner_name
        DECIMAL balance "CHECK >= 0"
        TIMESTAMPTZ created_at
    }
    TRANSFERS {
        UUID id PK "gen_random_uuid()"
        STRING idempotency_key UK "makes sends idempotent"
        UUID from_account_id FK
        UUID to_account_id FK
        DECIMAL amount "CHECK > 0"
        TIMESTAMPTZ created_at
    }
```

One account sends many transfers and receives many transfers.
