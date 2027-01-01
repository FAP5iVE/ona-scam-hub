# Wave 6 accessibility

1 Jan 2027. Checked the production Next.js build with Playwright 1.66.1 and its pinned Chromium. The route groups exercise public pages, reporter and merchant pages, and moderator and admin pages. They open protected pages with the corresponding account and check the expected heading before scanning.

| Check | Walkthrough |
| --- | --- |
| Layout and axe | Check 19 routes, including signed-out and signed-in appeal states. At 320, 360, 640 and 1,024 CSS pixels, check that the document fits the viewport. Run axe at 360 and 1,024 CSS pixels. The 640 CSS pixel viewport reproduces the layout width of a 1,280 pixel browser at 200% zoom. |
| Lookup | At 320 CSS pixels, use Tab and Enter to skip to the main content, tab to the phone field, type a seeded identifier, tab to Check and submit with Enter. Verify a single status announcement and the caution. |
| Report | At 360 CSS pixels, sign in with a seeded reporter. From the report page, use the skip link and Tab to reach the identifier field, Space to select a tag, arrow keys to choose a channel, and Enter to submit. Verify a single receipt. |
| Network and motion | Use Chromium network throttling at 400 kb/s each way with 2 seconds of added latency for lookup and report. Emulate the reduced-motion preference and verify visible controls and status elements have no running animations or transitions. |

Run the focused fixture checks from `frontend` with:

```sh
npm exec --offline -- playwright test e2e/wave-five/ui.spec.ts e2e/wave-five/accessibility.spec.ts
```

For real-stack checks, use the [disposable PostgreSQL and FastAPI runner](wave-5-integration.md), with a UTF-8 database and the pinned browser. It runs the named accessibility groups independently and includes the two keyboard journeys in the first browser group.

## Result

All five checks passed against both the fixture API and the real stack. The real runs used FastAPI and PostgreSQL 18.7 with the synthetic seed and isolated databases for the four browser groups. No scanned state had a serious or critical axe violation or document overflow. Both keyboard journeys completed under throttling with reduced motion enabled.

The first real run exposed an SQL_ASCII database initialization error through failed merchant and feed requests. The checks passed after rebuilding the disposable cluster with explicit UTF-8 encoding.

## Native browser zoom

A separate run used the production Next.js build with the fixture API and Playwright Firefox 162.0.1. A disposable Firefox profile enabled full-page zoom and set its `browser.content.full-zoom` site preference to `2` for `127.0.0.1`. The 1,280 × 900 headless window had a 640 × 407 CSS pixel inner viewport, device pixel ratio `2`, visual viewport scale `1`, and document CSS zoom `1`. These readings confirm browser layout zoom at 200%.

All 19 routes, including both appeal states, opened at the expected heading without horizontal document overflow. The expanded privacy notice and its complaint link were visible. A synthetic lookup displayed its status and a signed-in reporter received the report confirmation. The run verified that each submission button's visible centre hit the intended control in the DOM and activated it with Enter.
