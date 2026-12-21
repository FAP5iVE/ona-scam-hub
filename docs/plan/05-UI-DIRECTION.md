# 05 · UI direction

The functional spec for the frontend is `09-FRONTEND-SPEC.md` and stays in force. This file decides how it looks and reads, so that independent agents produce one coherent, human-looking product and not a template. Where this file and `09` §7 overlap, this file is the detailed version.

## 1. What this product is, visually

A scam check is used by someone standing in a shop or on a phone call, about to send money, on a mid-range Android phone with limited data. They need one clear answer and an honest explanation of what it does and does not mean. The look is a **public notice**: plain paper, dark ink, ruled borders, one decisive element per screen. It is calm and exact. It is not a startup landing page, a dashboard template or a security-product ad.

Consequences:
- The lookup form is the home page. No hero, no marketing sections.
- Content is left-aligned and reads top to bottom in one column at 360 px. Wider screens add margin, not new content.
- The result is the loudest thing on screen. Everything else is quiet.
- Real Malawian context in examples (mobile money, Airtel Money, TNM Mpamba, bank names as impersonation targets). Institution names are fine as data; people are never named.

## 2. Tokens

All colours and sizes are defined once as CSS variables and exposed to Tailwind through the theme. No hex value appears outside the tokens file (guard). Contrast ratios below were computed with the WCAG 2.x formula on 10 Dec 2026; agents re-check them in the token test.

### 2.1 Colour

| Token | Value | Use | Contrast |
|---|---|---|---|
| `bg` | `#FAF8F3` | page | – |
| `surface` | `#FFFFFF` | cards, inputs | – |
| `text` | `#1C1B18` | body | 16.2 on `bg` |
| `muted` | `#5A5750` | secondary text | 6.8 on `bg`, 7.2 on `surface` |
| `border` | `#8C877B` | input and card borders | 3.4 on `bg` (UI minimum 3.0) |
| `rule` | `#D9D4C7` | decorative dividers only, never the only boundary of a control | – |
| `link` | `#124E93` | links, focus ring | 7.8 on `bg` |
| `ink` | `#1C1B18` | primary button fill (text on it is `bg`, 16.2) | – |
| `risk` / `risk-bg` / `risk-line` | `#8F1D18` / `#FBECEA` / `#B3261E` | HIGH_RISK text, fill, border | 7.8 text on fill; 6.2 border on `bg` |
| `review` / `review-bg` / `review-line` | `#6B4200` / `#FFF2D9` / `#A86A00` | PENDING_REVIEW | 7.9 text on fill; 4.2 border on `bg` |
| `unknown` / `unknown-bg` / `unknown-line` | `#40484F` / `#EDF0F2` / `#6B747C` | UNKNOWN | 8.1 text on fill; 4.5 border on `bg` |
| `appeal` / `appeal-bg` / `appeal-line` | `#1F4673` / `#E7EEF7` / `#3A6AA5` | UNDER_APPEAL | 8.2 text on fill; 5.2 border on `bg` |
| `verified` / `verified-bg` / `verified-line` | `#0B4F4D` / `#E3F2F0` / `#1B7A76` | merchant badge | 8.1 text on fill; 4.8 border on `bg` |

Rules: UNKNOWN is never green (`03` §4). The verified badge is teal and is never shown on a lookup result. There is no dark mode in v1 (decision DX-4); if added later it is a second token set, not new components.

### 2.2 Type

System fonts only. Two stacks: `ui-sans-serif, system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif` and `ui-monospace, "SF Mono", "Cascadia Mono", Consolas, monospace` (masked identifiers and codes only, with `font-variant-numeric: tabular-nums`).

Scale (rem at 16 px base): `13/0.8125` captions and legal, `15/0.9375` secondary, `16/1` body, `18/1.125` lead and inputs, `22/1.375` section headings, `30/1.875` page title (`h1`). Weights 400 and 600 only. Line height 1.5 for body, 1.25 for headings. Inputs are 18 px so mobile browsers do not zoom. Text columns cap at 66 characters (`max-w-[66ch]` expressed as a token, `measure`).

### 2.3 Space, shape, depth

- Spacing scale 4, 8, 12, 16, 24, 32, 48 px. Page gutter 16 px at 360 px, 24 px from `sm`.
- Radius: 4 px on controls and cards. Nothing rounder except the focus ring offset. No pills, no circles around icons.
- Depth: none. Borders carry structure (1 px `border`, or 2 px status line for results). No shadows, no blur, no gradients.
- Focus: 3 px `link` outline with 2 px offset on every interactive element, never removed.
- Tap targets 44 by 44 px minimum.
- Motion: colour transitions at most 120 ms on hover and focus. Nothing moves otherwise. `prefers-reduced-motion` removes the transitions.

### 2.4 Icons

Inline SVG written in the repo, 24 px grid, 2 px stroke, `currentColor`, `aria-hidden` when next to text. The set is closed: warning triangle, info circle, clock, check, flag, search, external link, chevron. No icon library. Icons never appear inside text inputs except the clear control and the password visibility toggle.

## 3. Layout patterns

| Pattern | Rule |
|---|---|
| Page shell | header (wordmark left, nav right, collapses to a button menu under `sm`), `main` with one `h1`, footer with plain links and the legal line |
| Wordmark | the text "Ona Scam Hub" in 600 weight, with the tagline "Ona kaye usanatumize" beneath it at caption size on the home page only. No logo mark until the owner supplies one |
| Lookup | type selector, one input, one primary button "Check". Result appears directly under, replacing nothing |
| Result card | 2 px status line border, status icon and bold status text first, then the caution, then tags and last-flagged date only for HIGH_RISK, then the two links ("How this works", "Is this your number?") |
| Form | label above field, hint under label, error under field with icon and text, one primary button per form, secondary action as a text link |
| Lists | feed and reports are bordered rows (`border-t`), not cards. Masked value in monospace, carrier and date as secondary text |
| Tables | real `<table>` with caption, header cells and a scrollable wrapper under `md`. Admin only |
| Empty state | one sentence saying what is missing and one sentence or link saying what to do. No illustration |
| Loading | text skeleton blocks at the final size. The cold start shows: "The server is waking up. This can take up to a minute." after 4 seconds of waiting |
| Errors | the pinned generic message with the request id; field errors in place; never a stack trace |
| Demo notice | a slim bar above the header when `APP_ENV=demo`: "Demo with synthetic data. No real reports." |

## 4. Voice and copy

- Second person, present tense, short sentences, active voice. Say what happened and what to do next.
- Numbers and units are exact: "Wait 30 seconds", "up to 1,000 characters".
- Button labels are verb and object: "Check number", "Send report", "Log in", "Request code". Never "Submit", "Get started", "Learn more", "Click here", "Continue" without a noun.
- Identifier type labels: "Phone number", "Email address", "Social account", "Website".
- No exclamation marks, no emoji, no "Oops", no "Sorry for the inconvenience", no "Please note that", no humour in error states.
- The em dash appears only inside the pinned strings in `shared/public-copy.json`. Elsewhere use a full stop or a comma.
- Never write "scammer", "fraudster", "criminal" or "is a scam". Write what the data supports: "reported by several accounts".
- Every string lives in `lib/copy.ts`. Pinned strings are imported from `shared/public-copy.json` and a test compares them. New strings are added to `copy.ts` before use.
- Dates as `12 Dec 2026`. Group phone numbers like `+265 00 000 0123` (synthetic example).

Banned vocabulary anywhere in UI text and comments (guard checks `copy.ts`, pages and components): seamless, seamlessly, effortless, effortlessly, unlock, empower, leverage, supercharge, revolutionary, revolutionize, cutting-edge, next-generation, robust, delve, elevate, streamline, game-changing, "peace of mind", "in today's digital world", "your trusted", "journey", "Welcome to", "Get started", "Learn more", "Oops", "Whoops", "Something magical".

## 5. Things that make an interface look generated, all forbidden

- A centred hero with a large headline, a subheading and two buttons, followed by a row of three icon cards.
- Gradients of any kind, gradient text, glow, aurora or mesh backgrounds, glass or blur panels.
- Purple, indigo or violet as a brand colour; a default blue-to-purple look.
- Shadows on every card, large rounded corners everywhere, icons inside coloured circles or squares.
- Emoji used as icons or bullets.
- Fake social proof: user counts, testimonials, "trusted by" logos, star ratings for the product itself, security badges that were not earned.
- Stock photos, cartoon people, floating abstract shapes, blob backgrounds.
- Pill-shaped wrappers on static metadata (dates, counts, carriers). Chips exist only for tags and filters, and tags are bordered rectangles.
- Decorative icons on every input, on every heading, or on every list item.
- Lorem ipsum or placeholder names. Use seeded synthetic content.
- Arbitrary one-off values in classes (`w-[347px]`, `mt-[13px]`, `text-[#...]`). Use tokens.
- Identical card grids used to avoid deciding what matters. Each page has a visible first thing to read.

## 6. Accessibility floor

`09` §8 stands (WCAG 2.2 AA). In addition: status is always icon plus text plus colour; `h1` per page; error summaries receive focus after a failed submit; the live region announces lookup results once; forms work with the keyboard alone; layouts hold at 200 percent zoom and at 320 px width.

## 7. UI consistency protocol (applies to every task that changes what the user sees)

The risk with many agents is not ugly pages but pages that drift from each other. This protocol is how drift is prevented.

1. **Registry.** `docs/ui/patterns.md` lists every component and pattern: name, purpose, props, where it is used, the tokens it uses. Task FP-02 creates it. It is the only place components are discovered.
2. **Find before building.** Before writing a page, the agent reads the registry and the nearest existing page of the same kind (a form page follows the login page; a list page follows the feed; a multi-step flow follows the appeal flow). The review record names the page it followed and the components it reused.
3. **New component rule.** A new component needs a line in the review record saying why no registered component fits, and an entry in the registry. Extracting code into a shared component is a change request when it touches more than one lane's pages.
4. **One decision, one place.** A value that two pages share (a message, a spacing, a label) moves to `copy.ts`, tokens or a component the second time it appears.
5. **Task cards carry the checklist.** Section 8 is pasted into every UI task's brief; "see the preamble" is not allowed because each agent needs its own acceptance criteria.
6. **Independent check.** The reviewer is an agent that did not write the page. It opens the page at 360 px and 1024 px, tabs through it, reads it with the checklist, and reports differences from the reference page by role (heading, field, button, error, empty state).
7. **Calibrate once.** At wave 2, before the first feature page is checked, the reviewer is tested: take a finished page, plant one deliberate difference (a different button label pattern, a raw hex, a pill), and confirm the reviewer reports it. If it does not, the reviewer brief is fixed first.

## 8. UI checklist (paste into each UI task and its review record)

```
Reference page followed:  <path>            Components reused: <names>
[ ] One h1. Landmarks present. Skip link works.
[ ] Every colour, size and space comes from tokens. No hex, no arbitrary values.
[ ] All text comes from copy.ts. Pinned strings untouched. No banned words (05 §4).
[ ] Button labels are verb + object. One primary button per view.
[ ] Loading, empty and error states exist and read in plain language.
[ ] Status shown with icon + text + colour, never colour alone.
[ ] No forbidden pattern from 05 §5.
[ ] Keyboard only: every control reachable, focus visible, order matches visual order.
[ ] 360 px and 1024 px screenshots attached. No horizontal scroll at 320 px. 200% zoom holds.
[ ] No identifier in any URL. No token in storage.
[ ] axe scan on the page: zero serious or critical.
[ ] docs/ui/patterns.md updated if a component or pattern was added.
```
