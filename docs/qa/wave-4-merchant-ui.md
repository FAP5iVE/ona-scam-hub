# Wave 4 merchant UI verification

31 Dec 2026. The merchant flow checks used a production Next.js build, a local fixture API, synthetic accounts and headless Chromium. The browser exercised the normal application pages and same-origin API proxy.

| Task | Scenarios checked |
| --- | --- |
| FA-03 | Profile creation, invalid input focus, duplicate slug, reload after profile creation, phone OTP mismatch and retry, verification submission, restored pending/rejected/accepted states after reload, and merchant dashboard navigation. No phone or OTP remained in browser storage or the URL. |
| FA-04 | An unknown slug returned HTTP 404. The public profile HTML included title, description and Open Graph metadata. Clipboard copy used the canonical profile path. The phone risk warning displayed alongside the Trusted badge. The published count and average stayed stable while loading another review page. |
| FA-05 | A reporter used arrow keys to choose a rating, Tab and Space to select a review tag, and Enter to submit. The receipt identified the comment as pending moderation and the text stayed out of the public list. The owner opened and submitted the reply by keyboard and saw a publication confirmation. |

All scenarios were exercised at 320, 360 and 1,024 CSS pixels. The merchant dashboard and public profile also passed an overflow check at 200% zoom. The checked views had no axe violations and no horizontal page overflow. The public page skip link focused the main content.

The [merchant workspace tests](../../frontend/tests/merchant-workspace.test.tsx), [public merchant tests](../../frontend/tests/public-merchant.test.tsx) and [review form tests](../../frontend/tests/merchant-review.test.tsx) cover API errors, validation and the privacy boundaries.

Lighthouse mobile on the public merchant fixture scored 87 performance, 100 accessibility, 96 best practices and 100 SEO. These are local fixture-build measurements.
