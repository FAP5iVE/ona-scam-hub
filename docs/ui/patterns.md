# UI pattern registry

Use [UI direction](../plan/05-UI-DIRECTION.md) for appearance and [frontend spec](../spec/09-FRONTEND-SPEC.md) for behavior. Paths below start at `frontend/src/components/`. The reference page is [the public notice](../../frontend/src/app/(public)/page.tsx). View the controls at `/_kit` with `APP_ENV=dev`. Every other mode returns 404.

## Page shell

The [root layout](../../frontend/src/app/layout.tsx) owns the skip target, page width and gutters. Each page supplies one h1 in main. The wordmark stays on the left. At sm and above links appear inline on the right. The initial destinations are Home and Payment advice. FP-05 adds the public routes and role links.

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `layout/Shell.tsx` SkipLink | First element on every page, no props | Tab reveals the link. Enter focuses main. Uses link, target and the shared focus outline. |
| `layout/Header.tsx` Header | Every page. Pass the pinned demo notice or null as notice. | Wordmark uses semibold. Home alone shows the caption in muted. A rule separates the header from main. |
| `layout/Header.tsx` Nav | Header, no props | Under sm, Enter or Space opens Menu. Tab follows the links. Escape returns focus to Menu. Moving focus out closes it. Uses target, border and control radius. |
| `layout/Shell.tsx` Footer | Every page, no props | Home and Back to top use secondary, link and target. Legal text uses caption and muted. |

## Fields and actions

The [field preview](../../frontend/src/app/%255Fkit/FieldPreview.tsx) exercises these controls without a backend. Field state switches between editable, invalid, disabled and pending. Controlled values stay in the form. Validate on blur and submit, retaining invalid values. A failed submission focuses the summary before the first field.

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `ui/Fields.tsx` FormField | Wrap each control with id, label, optional hint and error. Spread the attributes passed to the child function onto the control. | Label above, hint before and warning icon with error below. Associates both descriptions and sets aria-invalid. Uses muted, secondary and risk. |
| `ui/Fields.tsx` Input | Subject field. Native input props including value, onChange and disabled. | Text keyboard, lead, surface, border, target and control radius. Invalid uses risk-line. Disabled uses muted on bg. |
| `ui/Fields.tsx` Select | Field state and payment method. Native select props and options. | Native keyboard selection, same field tokens and states as Input. |
| `ui/Fields.tsx` Textarea | Description. Native textarea props, three rows by default. | Enter adds a line. Same field tokens and states as Input. |
| `ui/Actions.tsx` Button | One primary action. Native button props and pending. Explicitly set type to submit for a form. | Enter or Space. Ink with bg text, link on hover. Disabled and pending block activation. Pending replaces the label with Spinner. |
| `ui/Actions.tsx` LoadMore | Recent flags preview. Supply state and onLoad. | Enter or Space in ready, disabled in loading, text in end. Use the empty message instead of this component for an empty list. Uses link, target and muted. |

## Feedback and icons

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `ui/Feedback.tsx` Card | Groups waiting content passed as children. | Static surface with border and control radius. Lists use ruled rows instead. |
| `ui/Feedback.tsx` Badge | Merchant verification label as children. Set verified only for verified merchants. | Unknown colors with info by default, verified colors with check when verified. Never use on lookup results. |
| `ui/Feedback.tsx` Alert | Notices and form summary. Pass children, optional error, safe requestId and focus ref. | Neutral info uses status and unknown colors. Error uses alert, warning triangle and risk colors. Request ID is a separate mono line. |
| `ui/Feedback.tsx` Spinner | Pending action or waiting state, no props. | Clock and loading text, static to respect the motion rule. Announces status. |
| `ui/Feedback.tsx` Skeleton | Waiting text block, no props. | Two static rule-colored lines hidden from assistive technology. Pair with a readable status. |
| `icons/Icon.tsx` Icon | Pair with visible text in navigation and feedback. Pass name from warning, info, clock, check, flag, search, external or chevron. | Inline size-6 SVG, currentColor, 2 px stroke, hidden from screen readers. |

The token matrix is in `tests/tokens.test.ts`. Use `tests/kit.test.tsx` for the route guard, field states and feedback, `tests/home.test.tsx` for shell copy and `e2e/{home,shell}.spec.ts` for keyboard, accessibility and route denial. FP-04 owns status and masking. FP-07 owns identifier selection and validation.
