# Wave 6 functional triage

QA-12 · 1 Jan 2027. The 108 focused frontend tests passed on Node 24.24.0. Baseline cases came from the existing suites. The lookup test now includes spaces around an email address, and the report test now checks a 5,000-character description through the form's normal entry point.

| Cases | Expected and observed result | Test file |
| --- | --- | --- |
| Email with surrounding spaces | Canonical email reaches the caller | `lookup-form.test.tsx` |
| Empty identifier, short phone, invalid email, missing social platform, unsupported website scheme | Submission is blocked with corrective feedback | `report.test.tsx` |
| Missing tag, missing channel, 5,000-character description | Submission is blocked and feedback is visible | `report.test.tsx` |
| Duplicate click while a report is saving | Only one submission is attempted | `report.test.tsx` |
| Offline lookup | A prompt error appears and reconnect does not repeat the lookup | `lookup-result-privacy.test.tsx` |
| Unlisted appeal, already-open appeal, cooldown | The page explains each response without upstream private text | `appeal.test.tsx` |
| Wrong, expired or locked verification code | The page shows the outcome and clears the submitted code | `appeal.test.tsx` |
| Anonymous admin access and reporter access to the admin API | Ordinary role checks refuse access before admin data is forwarded | `admin-proxy.test.ts` |
| Review comment above 280 characters | Validation rejects the comment | `merchant-review.test.tsx` |

No critical or high-severity issue was observed across these 20 functional scenarios. The scope is ordinary application input, permissions and recovery behavior on synthetic data.
