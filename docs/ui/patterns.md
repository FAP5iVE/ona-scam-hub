# UI pattern registry

The [UI direction](../plan/05-UI-DIRECTION.md) sets tokens and accessibility. The [frontend spec](../spec/09-FRONTEND-SPEC.md) sets routes, states and public wording. This is a registry skeleton; list a component as implemented only after its task passes.

| Pattern | Planned home | Acceptance owner |
| --- | --- | --- |
| Page shell, skip link and navigation | `frontend/src/components/layout/` | FP-02 |
| Buttons, fields and loading states | `frontend/src/components/ui/` | FP-02 |
| Status, tags and masked identifiers | `frontend/src/components/status/` | FP-04 |
| Identifier selection and validation | `frontend/src/components/lookup/` | FP-07 |

For each implemented component record variants, relevant keyboard behavior, state coverage and the test that verifies it. Use shared copy and tokens; do not add raw private identifiers to examples.
