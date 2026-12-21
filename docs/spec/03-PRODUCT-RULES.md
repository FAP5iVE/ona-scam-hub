# 03 · Product rules

Replacement specification authorized 20 Dec 2026. This is a new baseline drawn from the [task cards](../plan/03-IMPLEMENTATION-PLAN.md), [decisions](../decisions.md) and [UI direction](../plan/05-UI-DIRECTION.md), not a copy of the missing original. New defaults are noted below.

## 1. Scope

Ona Scam Hub lets a person in Malawi check an identifier before sending money or disclosing information, file a structured report, or appeal a public listing. A status is an advisory signal, not a finding about a person and not a guarantee that a transaction is safe. The demo uses synthetic data only. Do not launch with real data until legal review and explicit owner authorization.

## 2. Roles

Visitors can look up an identifier, read the masked feed and browse public merchant profiles. An active reporter can manage their own reports and appeals; submitting a report requires a verified phone. A merchant can also manage their own merchant profile, verification and replies. Moderators review claimed queue items and see only the private data their duties need. Admins manage roles, see audit metadata and read aggregates. Staff access is explicit in the API role matrix, not inherited from the ability to sign in. Staff cannot use moderation access to decide their own submission or appeal.

## 3. Identifier rules

Canonical identifier types are `phone`, `email`, `social`, and `website`. Trim outer whitespace, reject control characters and empty input, and limit input to 512 Unicode code points before parsing. Return a stable validation error and never echo the rejected value. The [shared cases](../../shared/normalization-cases.json) are the executable cross-language examples; add edge cases there before changing either runtime.

| Type | Canonicalization |
| --- | --- |
| `phone` | Use [D-PHONE-01](../decisions/phone-rules.md) for input and storage. Carrier hints do not control validity. The isolated, non-routable test namespace described there is fixture data, not a verified real phone range. |
| `email` | Accept exactly one ASCII `local@domain`; no display name, comment, quotes, internal whitespace, leading/trailing dot or adjacent dots in the local part. Use ASCII letters, digits and `.!#$%&'*+-/=?^_` plus backtick, braces, vertical bar and tilde in the local part. Lowercase both parts for lookup in v1; do not strip `+` aliases or dots. Local part length 1–64; total length at most 254. Domain rules match website host rules. |
| `social` | Require `platform:handle`, where platform is one of `facebook`, `instagram`, `tiktok`, `whatsapp`, `x`; remove one optional leading `@` from the handle, then lowercase both. The v1 handle is 1–64 ASCII letters, digits, periods or underscores and has at least one letter or digit. No profile URLs or display names. A WhatsApp telephone number belongs in `phone`, not `social`. |
| `website` | Accept a bare host or an absolute `http`/`https` URL; return only the lowercase ASCII host, removing one terminal dot. Discard path, query (including tracking parameters), fragment, and an explicit valid port. Reject user info, IP literals, single-label hosts, malformed ports and non-ASCII hostnames; use explicit ASCII Punycode if needed. Require dot-separated labels of 1–63 ASCII letters, digits or hyphens, with no leading/trailing hyphen, a final label of at least two characters containing a letter, and at most 253 characters overall. Do not fetch or resolve the host. |

The backend and database use the same HMAC-SHA256 input: the lowercase type, a colon, then the canonical value, encoded as UTF-8 (D4). Only the backend and seed runner receive the key. `normalized_value` is private and is not present in a public DTO, URL, cache key or application log.

## 4. Reports

A verified reporter files a report on one identifier using at least one report tag, an optional institution brand, a channel and an optional description of at most 1,000 characters. Do not ask for names, transaction receipts or account credentials. The server validates tag kind and brand. A reporter cannot report an identifier they own. One counting report per reporter, identifier and active cycle is permitted; accepted and open reports can count, but rejected, retracted and superseded reports cannot. Check the duplicate and daily caps transactionally. Only the reporter can retract their report; reevaluate status in the same transaction.

## 5. Independence and status

Count distinct eligible reporters in the active cycle. An eligible reporter is active, verified, not a verified owner of the identifier and at least `min_reporter_age_hours` old when submitting. Compare timestamps in UTC. Defaults are in [database settings](04-DB-SPEC.md); a verified and eligible count of three is the initial threshold. Accounts below the age threshold can file but do not count. Apply the configured new-account burst hold before HIGH_RISK. Reports from one account never contribute twice, including across days.

| Internal status | Rule | Public status |
| --- | --- | --- |
| `UNKNOWN` | No active counting report and no overriding lock or appeal. | `UNKNOWN` |
| `PENDING_REVIEW` | At least one active counting report below the threshold, or the anomaly hold applies. | `PENDING_REVIEW` |
| `HIGH_RISK` | Threshold met with no anomaly hold, or explicitly locked to high risk by authorized staff. | `HIGH_RISK` |
| `UNDER_APPEAL` | A proven claimant has an open appeal. | `UNDER_APPEAL` |
| `DELISTED` | A moderator accepted an appeal; all previous counting reports are superseded. | `UNKNOWN` |

An active appeal takes public precedence; reject or withdraw it and recompute from the current cycle and any staff lock. Accepting an appeal clears a lock and closes the old cycle. A later eligible submission starts a new cycle, not a revival of superseded reports. Status and audit changes commit atomically.

## 6. Moderation and appeals

Queue claims are exclusive, expire after 15 minutes and are released on decision. A decision requires the current claim and a note; stale or competing decisions must fail without applying side effects. Claim, decision, status and role changes are audited without raw identifiers or notes in public output. Appeals start with proof of control over the identifier's phone via the configured OTP sender; opening an appeal never reveals a private identifier. One open appeal per identifier. Rejecting an appeal starts the configured cooldown; withdrawing does not establish that the reports are true.

## 7. Public privacy and masking

Only HIGH_RISK can show report count, tags or dates. All other states show the approved status message and permitted actions, with no history or count hints. Public lookup never echoes the submitted value. The recent-flags feed includes only HIGH_RISK and uses server-side masking. Proposed masks: phone country code and final two digits, email domain with local part replaced by `***`, social platform with the handle replaced by `***`, and website a fixed `***` token. Keep the masks stable and never derive links from them. No raw identifier, lookup key, reporter identity, contact data or free text appears in the feed.

## 8. Merchants and reviews

Merchant verification means a phone or business check was performed; it does not change any lookup status. Only one verified claim per identifier. Published reviews have one rating from 1 to 5 and at least one review tag, with an optional moderated comment up to 280 characters. One review per reporter per merchant, no self-review, one published reply per review. Pending comments and reviewer identities are never public. Compute any `trusted` badge from published review aggregates only; set its numeric threshold before enabling the badge.

## 9. Data and release boundaries

Develop and test with synthetic data, `example.test` domains and non-routed phone simulation; never send fixture contact data to a real delivery service. Use role-limited views, strict public schemas, short-lived proof and session tokens, masked public displays and redacted logs. Preserve the individual's ability to appeal and retract. Keep terms and privacy text marked as draft until a Malawian lawyer reviews the purposes, retention periods and public presentation. Further retention deadlines and evidence upload are not approved by this baseline.
