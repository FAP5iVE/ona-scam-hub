# D-PHONE-01 · Malawi phone rules

Status: The owner confirmed I-1 for synthetic development only. This replacement decision permits simulated identifiers and mock delivery. It does not authorize real reports, real subscriber data or message delivery.

## v1 scope

- Accept Malawi mobile numbers written with a national `0` prefix or an explicit `+265` or `00265` international prefix. Store the canonical form as `+265` followed by the nine-digit national number, without the national prefix. Do not infer a country for a bare national number or convert an international form that still includes the national `0`.
- Normalize Unicode decimal digits to ASCII and ignore ordinary grouping spaces, hyphens and balanced parentheses. Reject extensions, letters, short codes, non-Malawi numbers and input that does not reduce to one number. This is an application input policy, not a claim that every shape-valid number is assigned.
- Use a listed mobile prefix as a display hint, not proof of a carrier, an active line or ownership. A shape-valid number whose prefix is missing from the reference data may still be accepted without a carrier hint. Mark source-backed observations with their source and date; leave unsourced allocations unverified.
- Keep geographic, VoIP and premium-rate numbers outside the mobile-only scope. A real-form candidate must have a nine-digit national part starting with `7`, `8` or `9`, excluding the premium range beginning `900`. This is a deliberately broad shape check, not a claim of allocation.

## Regulatory source and synthetic data

The [MACRA Malawi National Numbering Plan (2021)](https://macra.mw/download/28/numbering/250971/numbering-plan-revised.pdf#page=4) describes the national and international prefixes in §4.1 and lists subscriber ranges in §4.3, Table 3. The table includes the national `088` and `099` mobile ranges. Those entries describe published allocations, not current ownership of an individual number.

The previous example pattern, `+265 999 000 xxx`, falls under the published `099` allocation. The source does not establish that this subrange is reserved for fictional use. Do not create complete fixtures in that range.

Use `+265 000 000 xxx` as an internal simulation namespace instead. The leading zero after the country code is a trunk-prefix position, not a public Malawi subscriber number. Only this explicit exception is accepted by the shared synthetic parser; it never gets a carrier hint and is never sent to a network. Grouped national or international fixture forms must canonicalize to the same value. The demo uses the console sender and tests use a mock sender. A real delivery integration must reject the entire simulation namespace and is outside this baseline.
