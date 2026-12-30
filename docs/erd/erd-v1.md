# V1 database schema

Generated from the applied PostgreSQL schema by `python scripts/erd.py`.
Relationship labels read from the child foreign key to the parent key and show the deletion rule.

```mermaid
erDiagram
    app_settings {
        text key PK
        integer value
        text description
        timestamptz updated_at
    }
    appeals {
        bigint id PK
        bigint identifier_id FK
        bigint claim_id FK
        bigint claimant_id FK
        text prior_status
        text status
        text reason
        bigint claimed_by FK
        timestamptz claimed_at
        timestamptz claim_expires_at
        bigint reviewed_by FK
        timestamptz reviewed_at
        text review_note
        timestamptz created_at
    }
    audit_log {
        bigint id PK
        bigint actor_id
        text request_id
        text action
        text target_type
        bigint target_id
        timestamptz occurred_at
    }
    brands {
        bigint id PK
        text name
        text kind
        boolean active
    }
    evidence_files {
        bigint id PK
        bigint report_id FK
        bigint uploader_id FK
        text storage_key
        text mime_type
        bigint size_bytes
        timestamptz created_at
    }
    identifier_claims {
        bigint id PK
        bigint identifier_id FK
        bigint user_id FK
        text status
        timestamptz verified_at
        timestamptz revoked_at
        timestamptz created_at
        timestamptz updated_at
    }
    identifiers {
        bigint id PK
        text type
        text normalized_value
        bytea lookup_key
        text status
        integer cycle
        integer report_count
        boolean anomaly_hold
        timestamptz last_flagged_at
        timestamptz status_changed_at
        bigint locked_by FK
        timestamptz locked_at
        timestamptz created_at
        timestamptz updated_at
    }
    merchant_verifications {
        bigint id PK
        bigint merchant_id FK
        text status
        timestamptz submitted_at
        text note
        bigint claimed_by FK
        timestamptz claimed_at
        timestamptz claim_expires_at
        bigint reviewed_by FK
        timestamptz reviewed_at
        text review_note
    }
    merchants {
        bigint id PK
        bigint owner_id FK
        text slug
        text name
        text description
        bigint identifier_id FK
        timestamptz phone_verified_at
        text verification_status
        text badge
        timestamptz created_at
        timestamptz updated_at
    }
    otp_codes {
        bigint id PK
        bigint user_id FK
        text scope
        bytea subject_key
        bytea code_hash
        integer attempts
        timestamptz created_at
        timestamptz expires_at
        timestamptz closed_at
        text closed_reason
    }
    phone_prefixes {
        text prefix PK
        text carrier
        text confidence
        text source_note
    }
    rate_limit_counters {
        text group_key PK
        bytea subject_key PK
        timestamptz window_start PK
        bigint count
    }
    refresh_tokens {
        bigint id PK
        bigint user_id FK
        uuid family_id
        bytea token_hash
        timestamptz issued_at
        timestamptz expires_at
        timestamptz rotated_at
        timestamptz revoked_at
        bigint replacement_id FK
    }
    report_tags {
        bigint report_id PK, FK
        bigint tag_id PK, FK
        text kind FK
    }
    reports {
        bigint id PK
        bigint reporter_id FK
        bigint identifier_id FK
        bigint brand_id FK
        integer cycle
        text channel
        text description
        text status
        bigint claimed_by FK
        timestamptz claimed_at
        timestamptz claim_expires_at
        bigint reviewed_by FK
        timestamptz reviewed_at
        text review_note
        timestamptz created_at
        timestamptz updated_at
    }
    review_replies {
        bigint review_id PK, FK
        bigint merchant_id FK
        text text
        timestamptz created_at
    }
    review_tags {
        bigint review_id PK, FK
        bigint tag_id PK, FK
        text kind FK
    }
    reviews {
        bigint id PK
        bigint merchant_id FK
        bigint reviewer_id FK
        integer rating
        text comment
        text comment_status
        boolean published
        bigint claimed_by FK
        timestamptz claimed_at
        timestamptz claim_expires_at
        bigint reviewed_by FK
        timestamptz reviewed_at
        text review_note
        timestamptz created_at
        timestamptz updated_at
    }
    schema_migrations {
        integer version PK
        text filename
        text sha256
        timestamptz applied_at
    }
    tags {
        bigint id PK
        text kind
        text code
        text label
        boolean active
    }
    users {
        bigint id PK
        text role
        text phone_normalized
        text password_hash
        timestamptz phone_verified_at
        boolean is_active
        timestamptz deleted_at
        timestamptz created_at
        timestamptz updated_at
    }
    identifier_claims ||--o{ appeals : "claim_id to id, ON DELETE RESTRICT"
    users ||--o{ appeals : "claimant_id to id, ON DELETE RESTRICT"
    users |o--o{ appeals : "claimed_by to id, ON DELETE RESTRICT"
    identifiers ||--o{ appeals : "identifier_id to id, ON DELETE RESTRICT"
    users |o--o{ appeals : "reviewed_by to id, ON DELETE RESTRICT"
    reports ||--o{ evidence_files : "report_id to id, ON DELETE RESTRICT"
    users ||--o{ evidence_files : "uploader_id to id, ON DELETE RESTRICT"
    identifiers ||--o{ identifier_claims : "identifier_id to id, ON DELETE RESTRICT"
    users ||--o{ identifier_claims : "user_id to id, ON DELETE RESTRICT"
    users |o--o{ identifiers : "locked_by to id, ON DELETE RESTRICT"
    users |o--o{ merchant_verifications : "claimed_by to id, ON DELETE RESTRICT"
    merchants ||--o{ merchant_verifications : "merchant_id to id, ON DELETE RESTRICT"
    users |o--o{ merchant_verifications : "reviewed_by to id, ON DELETE RESTRICT"
    identifiers |o--o{ merchants : "identifier_id to id, ON DELETE RESTRICT"
    users ||--o| merchants : "owner_id to id, ON DELETE RESTRICT"
    users ||--o{ otp_codes : "user_id to id, ON DELETE RESTRICT"
    refresh_tokens |o--o{ refresh_tokens : "replacement_id to id, ON DELETE RESTRICT"
    users ||--o{ refresh_tokens : "user_id to id, ON DELETE RESTRICT"
    reports ||--o{ report_tags : "report_id to id, ON DELETE CASCADE"
    tags ||--o{ report_tags : "tag_id, kind to id, kind, ON DELETE RESTRICT"
    brands |o--o{ reports : "brand_id to id, ON DELETE RESTRICT"
    users |o--o{ reports : "claimed_by to id, ON DELETE RESTRICT"
    identifiers ||--o{ reports : "identifier_id to id, ON DELETE RESTRICT"
    users ||--o{ reports : "reporter_id to id, ON DELETE RESTRICT"
    users |o--o{ reports : "reviewed_by to id, ON DELETE RESTRICT"
    merchants ||--o{ review_replies : "merchant_id to id, ON DELETE RESTRICT"
    reviews ||--o| review_replies : "review_id to id, ON DELETE RESTRICT"
    reviews ||--o{ review_tags : "review_id to id, ON DELETE CASCADE"
    tags ||--o{ review_tags : "tag_id, kind to id, kind, ON DELETE RESTRICT"
    users |o--o{ reviews : "claimed_by to id, ON DELETE RESTRICT"
    merchants ||--o{ reviews : "merchant_id to id, ON DELETE RESTRICT"
    users |o--o{ reviews : "reviewed_by to id, ON DELETE RESTRICT"
    users ||--o{ reviews : "reviewer_id to id, ON DELETE RESTRICT"
```
