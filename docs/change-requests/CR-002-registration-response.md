# CR-002 · Registration response on the backend

## Problem

The registration operation in HTTP contract §4 returns a session on success. Its OpenAPI response description agrees, but the response schema and synthetic success fixture represent only the user. A server that relied on the fixture would have no credentials for the verification step.

## Evidence

At `923ba00`, `POST /auth/register` describes 201 Session and references `#/components/schemas/User`. The successful registration fixture has only id, role and phone_verified. The login and refresh responses both reference Session. The browser contract still requires only the user summary.

## Options

1. Correct the OpenAPI reference and wrap the synthetic unverified user in a Session matching §4. Test the distinction between the backend response and the user summary.
2. Retain the User response and change the HTTP contract and account flow to require a separate login before verification. This would change user behavior and the FA-01 requirements.

## Recommendation

Choose the first option. The approved Markdown already specifies the intended behavior and remains unchanged. The browser receives no credentials in its response body.

## Affected work

ARC-07 covers `contracts/openapi.v1.yaml` and `contracts/fixtures/register/success.json`. FP-03 validates the wire formats and FP-06 serves fixtures locally. BA-01 and FA-01 later implement registration and the browser session boundary.

## Decision

The owner approved option 1 on 22 Dec 2026. The existing wording in HTTP contract §4 governs this correction.
