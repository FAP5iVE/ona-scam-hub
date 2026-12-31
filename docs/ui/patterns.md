# UI pattern registry

Use [UI direction](../plan/05-UI-DIRECTION.md) for appearance and [frontend spec](../spec/09-FRONTEND-SPEC.md) for behavior. Paths below start at `frontend/src/components/`. The reference page is [the public notice](../../frontend/src/app/(public)/page.tsx). View the controls at `/_kit` with `APP_ENV=dev`. Every other mode returns 404.

## Page shell

The [root layout](../../frontend/src/app/layout.tsx) owns the skip target, page width and gutters. Each page supplies one h1 in main. The wordmark stays on the left. At sm and above links appear inline on the right. Visitors see Home, Recent flags, How this works and Log in. The footer links to Privacy and Terms.

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `layout/Shell.tsx` SkipLink | First element on every page, no props | Tab reveals the link. Enter focuses main. Uses link, target and the shared focus outline. |
| `layout/Header.tsx` Header | Every page. Pass the pinned demo notice or null as notice. | The supplied horizontal logo is 176 px wide from sm. On smaller screens the supplied icon sits beside the semibold wordmark. Both layouts expose one accessible name. Home alone shows the Chichewa caption in muted. |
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

The token matrix is in `tests/tokens.test.ts`. Use `tests/kit.test.tsx` for the route guard, field states and feedback, `tests/home.test.tsx` for shell copy and `e2e/{home,shell}.spec.ts` for keyboard, accessibility and route denial. Lookup components are listed below.

## Lookup feedback

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `status/StatusBanner.tsx` StatusBanner | Pass the parsed LookupResponse. | API wording and status icon, followed by pinned caution. Only high risk shows tags and the last flagged date, in Malawi time. A local appeal link requires an available appeal. |
| `status/TagChip.tsx` TagChip | Pass an API tag. | Label in a bordered rectangle using the control radius and secondary text. |
| `status/MaskedValue.tsx` MaskedValue | Pass the masked identifier supplied by the API. | Renders a validated mask in monospace. Invalid values produce no output. |
| `status/CarrierBadge.tsx` CarrierBadge | Pass a carrier hint or null. | Muted secondary text identifies a possible network. Empty hints produce no output. |

## Route states and public guides

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `layout/FoundationPage.tsx` FoundationPage | A route without working data or forms yet. Pass its title and next-step copy. | Announces the current scope, offers a route home, and avoids claiming an empty dataset. |
| `layout/FoundationPage.tsx` PageLoading | Route loading boundary. | Reuses Spinner and Skeleton for a readable and static waiting state. |
| `layout/FoundationPage.tsx` ReadingPage | How it works, privacy and terms. Pass sections and a draft flag for legal pages. | One h1 followed by short headed sections. Shows the draft notice above legal copy. |

The shell starts with visitor links. Nav accepts a role for the account, merchant, moderator and admin links. Route authorization follows the backend tasks. The global error boundary uses Alert and Button with the shared safe message and a retry action.

## Identifier check form

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `lookup/LookupForm.tsx` LookupForm | onCheck receives the canonical type and value. Supply pending while a check runs. | The native selector changes the label, hint and keyboard. Blur shows a linked error. Check focuses the error summary or passes the value to the caller. The form uses no network or storage. |

## Lookup interaction

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `lookup/LookupCheck.tsx` LookupCheck | Home-page client interaction. Reuses LookupForm and passes the outcome to LookupResult. | Posts the canonical input in the same-origin request body. Its mutation cache receives no identifier variables. Check is unavailable during a pending request or a valid cooldown. |
| `lookup/LookupResult.tsx` LookupResult | Parsed response, safe error, pending and wake state, and remaining retry seconds. | Reuses StatusBanner, Alert and Skeleton. The wake notice appears after four seconds. Missing or invalid retry timing shows the pinned rate-limit message without a countdown. |

## Account forms

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `auth/AccountForm.tsx` AccountForm | Log in or register. Pass the mode for the current page. | Uses FormField, Input and Button. Session credentials travel in HttpOnly cookies and the form receives only the user summary. A failed login uses one message. |
| `auth/VerifyPhoneForm.tsx` VerifyPhoneForm | Request a phone code or submit a six-digit code. | Uses FormField, Input and Button. Announces acceptance and verification, disables resend during cooldown, and shows distinct wrong, expired and locked messages. |

## Recent flags

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `feed/FlagFeed.tsx` FlagFeed | Receives the server's validated first page for the public feed. | Reuses MaskedValue, TagChip and LoadMore. Rows use border and secondary text tokens. Only an explicit request appends the next cursor page. |
| `feed/FeedError.tsx` FeedError | Shows pinned feed failure copy and the safe request reference when supplied. | Reuses Alert. Pagination failures preserve already rendered flags. |

## Report and account forms

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `report/ReportForm.tsx` ReportForm | Report a synthetic identifier. | Reuses FormField, Alert and Button. Tags and brands use the shared query keys. Success shows the pinned receipt and no status count. |
| `report/TagPicker.tsx` TagPicker | Choose one or more tags from the active scam vocabulary. | Uses native checkboxes inside a fieldset with a legend. Space toggles the focused tag. |
| `report/ChannelSelect.tsx` ChannelSelect | Choose the contact channel. | Uses the shared Select and associates validation copy with the field. |
| `account/MyReports.tsx` MyReports | Show the caller's masked records and confirm a retraction. | Reuses MaskedValue, Badge and LoadMore. Failed retraction restores the row while the same session remains active. |
| `appeal/AppealForm.tsx` AppealForm | Request phone proof, enter code and private reason, then receive an appeal receipt. | Follows VerifyPhoneForm; reuses FormField, Input, Textarea, Button and Alert. |
| `appeal/MyAppeals.tsx` MyAppeals | Show masked own appeal history and confirm a withdrawal. | Follows MyReports; reuses MaskedValue, Badge, Button, LoadMore and Alert. |


| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `moderation/ModerationQueue.tsx` ModerationQueue | Staff queue counts, polling, claim, expiry and release. | Follows MyReports, uses FormField, Select, Button, Alert and Skeleton. Keeps claim details out of cached query data. |
| `moderation/ClaimPanel.tsx` ClaimPanel and DecisionForm | Review a kind-specific private case and record a decision with a private note. | Follows ReportForm, reuses Button, FormField, Textarea and Alert; native radio controls; private details and claim token remain in ephemeral component state. |

## Administrator views (FA-06)

Reference: the account page for protected forms and the feed page for loading and cursor pagination.

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `admin/AdminDashboard.tsx` AdminDashboard | Administration page, no props | Current totals, audit link and role-change form. Hides private content after session expiry. |
| `admin/AdminSummary.tsx` AdminSummary | Reads the authorized Analytics response | Waiting, empty, failure and retry states. Uses Card, Alert, Button, Spinner and the aggregate components. |
| `admin/SummaryCards.tsx` SummaryCards | Pass the parsed analytics summary | Ruled definition list; the four contracted counts in a single Card. |
| `admin/BarList.tsx` BarList | Pass the parsed analytics summary | Native CSS meter bars share a maximum count and show the exact numeric value as text. Uses ink, rule, border and spacing tokens; no inline styles. |
| `admin/TrendTable.tsx` TrendTable | Pass the parsed analytics summary | Accessible disclosure with a caption and headings. The contract contains snapshot totals only, not a time series, so the table explicitly displays current totals. |
| `admin/RoleChangeForm.tsx` RoleChangeForm | Pass an onChanged callback | Validates account ID and role, requires confirmation, clears query state after an accepted change and refreshes the session guard. Reuses FormField, Input, Select, Alert and Button. |
| `admin/AdminAudit.tsx` AdminAudit | Admin audit page, no props | Allow-listed filters, optional numeric actor ID, clear action and protected list. Filters remain in local form state. |
| `admin/AuditResults.tsx` AuditQueryResults, ActorAuditResults | Pass the applied filters | Explicit keyset load-more, empty/error/loading states. Actor-filtered pages stay in component state and never enter a shared query key. |
| `admin/AuditTable.tsx` AuditTable | Pass parsed audit events | Metadata-only table with caption, column headings and a keyboard-scrollable region. Dates use Malawi time. |
| `admin/AdminFeedback.tsx` AdminError, AdminWaiting | Pass a failure and optional retry countdown or render while waiting | Safe error code wording, validated request ID, server-supplied retry interval, and the pinned wake notice. Reuses Alert, Spinner and Skeleton. |

No existing table or role-change confirmation pattern covered administration, so these components keep the data-specific layout separate and reuse the shared fields, actions and feedback primitives.

## Merchant setup and verification

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `merchant/MerchantWorkspace.tsx` MerchantWorkspace | Onboarding, dashboard and verification pages. Pass view. | Chooses the next step from private profile data; keeps OTP and note out of caches and URLs. Uses the account form and phone verification pages as references. |
| `merchant/ProfileForm.tsx` ProfileForm | Create or patch a profile; pass optional profile and onSaved. | Uses FormField, Input, Textarea, Alert and Button. Highlights invalid fields and slug conflicts; preserves edits for retry. |
| `merchant/MerchantPhoneForm.tsx` MerchantPhoneForm | Request or confirm a business phone code; pass onVerified. | Uses the same OTP fields and feedback as the account phone page. Resend starts with the phone field and clears old code. |
| `merchant/VerificationForm.tsx` VerificationForm | Request business review; pass onSubmitted. | Uses FormField, Textarea, Alert and Button. Note stays in component state. |
| `merchant/MerchantFeedback.tsx` MerchantWaiting, MerchantFailure | Waiting and API error states. | Reuse Spinner, Skeleton and Alert. Shows safe request reference and retry timing. |
| `merchant/MerchantStatus.tsx` BadgeLabel, MerchantPhoneStatus | Verification badge and independent phone warning. | Reuses Badge and status banner tokens. Neither a badge nor review suppresses the pinned phone wording or caution. |

## Public merchant profiles

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `merchant/MerchantCard.tsx` MerchantCard | Public profile response. | Provides the page heading and public description, keeps phone warning independent of BadgeLabel. Reuses Card. |
| `merchant/CopyProfileLink.tsx` CopyProfileLink | Profile slug. | Copies the canonical same-origin profile link, confirms visibly or offers selectable text if unavailable. |
| `review/ReviewList.tsx` ReviewList | Slug and optional first server page. | Follows the feed list and explicit keyset LoadMore. Shows only contract public review fields. |
| `review/RatingSummary.tsx` RatingSummary | Published review aggregate from the public profile response. | Displays a textual average and total published count independently of cursor pagination. |

## Public merchant review and reply forms

| Component | Use and props | Behavior and tokens |
| --- | --- | --- |
| `review/ReviewForm.tsx` ReviewForm | Authorized reporter or non-owner merchant. Pass slug. | Reuses TagPicker with the review vocabulary, accessible radio group, FormField, Textarea and Button. Shows character count and distinguishes pending comment from receipt. |
| `review/ReplyForm.tsx` ReplyForm | Own merchant review without a reply. Pass slug, review ID and callbacks. | Uses FormField and Button, one reply request at a time; successful reply reloads public reviews without optimistic unpublished text. |
| `review/ReviewFeedback.tsx` ReviewFailure | Stable error response for a review or reply. | Reuses Alert; maps known duplicate, own-shop and reply conflict errors; shows safe request reference. |
