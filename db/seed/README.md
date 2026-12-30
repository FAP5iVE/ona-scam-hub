# Synthetic development seed

Use `python scripts/dbtool.py rebuild --seed` on a disposable local database with the same `IDENTIFIER_HMAC_KEY` as the API. Use `python scripts/dbtool.py seed` to reapply the data without dropping the database. All fixtures use `+265000000xxx`, `example.test`, or fictional handles. The local fixture passphrase is `ona-synthetic-demo-only`. The 30 accounts end in `101` through `130`. Accounts `101` through `106` are merchants, `127` through `129` moderators, and `130` an admin.

The initial seed contains 189 business rows. Counts are 30 users, 37 identifiers, 41 reports and 41 report tags, six claims, four appeals, six merchants, 12 reviews and 12 review tags. The audit ledger adds rows for audited writes. The seed uses the configured key for lookups and leaves its HMAC and timing evidence to tests.

| Scenario | Synthetic identifier | Initial stored status |
| --- | --- | --- |
| No reports | `+265000000201` | UNKNOWN |
| One or two independent reports | `+265000000202`, `+265000000203` | PENDING_REVIEW |
| Three or four independent reports | `+265000000204`, `+265000000205` | HIGH_RISK |
| Duplicate would conflict with an open report; rejected report is excluded | `+265000000206` | PENDING_REVIEW |
| Three recently created eligible accounts submit in a burst | `+265000000207` | PENDING_REVIEW |
| Reporter subsequently becomes verified owner | `+265000000208` | UNKNOWN |
| Account too young at submission | `+265000000209` | UNKNOWN |
| Accepted appeal, old cycle closed | `+265000000210` | DELISTED |
| Accepted appeal, one admissible report in cycle two | `+265000000211` | PENDING_REVIEW |
| Rejected appeal and three eligible reports | `+265000000212` | HIGH_RISK |
| Open appeal over a staff lock | `+265000000213` | UNDER_APPEAL |
| Ten UTC-day submissions by account `+265000000111` | `+265000000214` through `+265000000223` | PENDING_REVIEW |
| Non-phone keys | `case024@example.test`, `x:synthetic_case025`, `case26.example.test` through `case37.example.test` | UNKNOWN |

The burst expires naturally. Read its initial state immediately after a clean seed. The public view maps DELISTED to UNKNOWN. The flagged merchant is `synthetic-shop-6`, whose phone corresponds to the three-reporter case.
