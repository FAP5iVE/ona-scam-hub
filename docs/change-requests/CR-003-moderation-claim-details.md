# CR-003 · Reviewable moderation cases and claim generations

## Problem

API contract §5 permits only a generic queue summary. FC-05 requires kind-specific evidence for staff to make an informed decision; the product rules §5 require stale decisions to fail. A moderator who reacquires the same row cannot distinguish an old claim from a new one. The lock/unlock request includes a mandatory note but DB specification §3.3 has no private note history.

## Evidence

The original QueueClaim has only kind, id, expiry and summary. Release and Decision have no claim generation. Existing claim columns identify the actor and time but not the particular lease presented by the client. The identifier row stores only its current lock actor and timestamp.

## Options

1. Retain the generic claim and actor-only validation; staff cannot see the relevant case facts, an obsolete client can affect a reacquired case, and lock explanations are lost.
2. Return a strictly shaped, staff-only detail object with each claim, require a fresh opaque generation token for release/decision, and persist lock/unlock explanations separately from public audit metadata.

## Decision

Owner approved option 2 on 31 Dec 2026. The details are limited to the claimed submission, not contact/account identity or lookup keys. Private data and lease tokens are never logged, cached persistently or made public. Lock/unlock explanations are retained in a restricted append-only history with actor/request context; the existing audit API remains metadata-only. Add a forward migration rather than changing applied files. For separate database runtime roles, grant INSERT on the private lock-note table and USAGE on its identity sequence only; no direct read or mutation grants are needed. Optional evidence upload BM-05 remains closed.

## Touches

API contract §5, DB specification §§3.3–3.9, OpenAPI schemas and synthetic claim fixtures, BC-11, BC-12, BM-02, BM-03, FC-05, ARC-12.
