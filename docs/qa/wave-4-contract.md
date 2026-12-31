# Wave 4 contract verification

The runtime API and pinned OpenAPI document both identify version 1.0.0. The contract tests require exact route and method parity. They validate response fields and success fixtures without expected failures.

- [CR-003](../change-requests/CR-003-moderation-claim-details.md) records the staff-only queue case fixtures, claim generations and private lock notes.
- [CR-004](../change-requests/CR-004-merchant-decisions-and-admin-trends.md) records the owner-only merchant state, public rating summary, Trusted threshold, and seven-day admin activity fixture. The corresponding success fixtures illustrate the approved response fields.
- [Merchant UI verification](wave-4-merchant-ui.md) records browser, accessibility and Lighthouse checks. Staff queue browser checks exercised simultaneous claims, expired and stale leases, and keyboard navigation. Admin trend checks verified seven UTC rows, table headings and keyboard controls at 320, 360 and 1,024 pixels and at 200% zoom.
- The optional evidence-upload task was deferred in the [Wave 4 scope decision](../decisions.md#wave-4-scope-cut--bm-05).
