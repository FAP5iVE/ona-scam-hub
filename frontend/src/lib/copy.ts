import publicCopy from "../../../shared/public-copy.json";

export { publicCopy };

export const copy = {
  name: "Ona Scam Hub",
  tagline: "Ona kaye usanatumize",
  skip: "Skip to main content",
  heading: "Before you send money",
  caution: publicCopy.caution,
  howItWorks: "How this works",
  appeal: "Is this your number?",
  lastFlagged: "Last flagged",
  possibleCarrier: "Possible network",
  testing: "Use only synthetic details for testing.",
  legal: "© Ona Scam Hub",
  home: "Home",
  top: "Back to top",
  menu: "Menu",
  loading: "Loading",
  more: "Load more",
  end: "You have reached the end.",
  reference: "Request ID",
  error: publicCopy.generic_error,
  cold: publicCopy.cold_start,
} as const;

export function demoNotice(mode: string | undefined) {
  return mode === "demo" ? publicCopy.demo_notice : null;
}

export const kit = {
  title: "Component review",
  intro: "Try the controls with synthetic details. Nothing leaves this page.",
  state: "Field state",
  states: {
    ready: "Editable",
    invalid: "With errors",
    disabled: "Disabled",
    pending: "Loading",
  },
  fields: "Report fields",
  channel: "Payment method",
  choose: "Choose a method",
  mobile: "Mobile money",
  bank: "Bank transfer",
  subject: "Message subject",
  detail: "What happened?",
  hint: "Leave out names and contact details.",
  check: "Check fields",
  required: "Complete this field.",
  invalid: "Check the highlighted fields and try again.",
  valid: "All three fields are complete.",
  notices: "Notices",
  verified: "Phone verified",
  unverified: "Unverified",
  waiting: "Waiting for a response",
  request: "test-01",
  list: "Recent flags",
  empty: "There are no recent flags. Check again later.",
  icons: "Icons",
  symbols: {
    warning: "Warning",
    info: "Information",
    clock: "Clock",
    check: "Check mark",
    flag: "Flag",
    search: "Search",
    external: "External link",
    chevron: "Chevron",
  },
} as const;

export const lookup = {
  type: "What do you want to check?",
  check: "Check",
  retryIn: (seconds: number) =>
    `Try again in ${seconds} ${seconds === 1 ? "second" : "seconds"}.`,
  invalid: "Check the highlighted field and try again.",
  phone: {
    label: "Phone number",
    hint: "Start with 0, +265 or 00265.",
    error: "Enter a Malawi mobile number with the correct prefix.",
  },
  email: {
    label: "Email address",
    hint: "Use the full address without a display name.",
    error: "Enter an email address with a name and a domain.",
  },
  social: {
    label: "Social account",
    hint: "Use the platform and handle, such as x:@fixture.",
    error:
      "Use facebook, instagram, tiktok, whatsapp or x, followed by a colon and a handle.",
  },
  website: {
    label: "Website",
    hint: "Use a domain or a full web address.",
    error: "Enter a domain or a web address starting with http:// or https://.",
  },
} as const;

export const pages = {
  feed: {
    title: "Recent flags",
    note: "Published warnings will show a masked identifier, the report tags and the last flagged date.",
  },
  login: {
    title: "Log in",
    note: "Use your account to submit a report or see the reports you filed.",
  },
  register: {
    title: "Create an account",
    note: "An account lets you submit a report. Use only synthetic details in the demo.",
  },
  verifyPhone: {
    title: "Verify your phone",
    note: "Phone verification is required before you can file a report that counts toward a warning.",
  },
  report: {
    title: "Report a suspected scam",
    note: "A verified account can report an attempt. Leave out names, transaction receipts and account credentials.",
  },
  account: {
    title: "Your account",
    note: "Your reports will appear here with masked identifiers. You can retract a report you submitted.",
  },
  appeal: {
    title: "Appeal a listing",
    note: "You must prove control of the listed phone number before starting an appeal.",
  },
  merchantOnboard: {
    title: "Create a merchant profile",
    note: "Create a profile to share public business information with customers.",
  },
  merchantDashboard: {
    title: "Merchant dashboard",
    note: "Manage your public profile and see its verification status.",
  },
  merchantVerification: {
    title: "Merchant verification",
    note: "A verification check covers a phone or business. It does not change a warning for an identifier.",
  },
  moderation: {
    title: "Moderation queue",
    note: "Authorized moderators will find cases awaiting review here.",
  },
  admin: {
    title: "Administration",
    note: "Authorized administrators will find account and service controls here.",
  },
  audit: {
    title: "Audit history",
    note: "Authorized administrators can review recorded decisions and role changes.",
  },
  unavailable: "This feature is still being built.",
  retry: "Try again",
  notFound: "Page not found",
  notFoundNote: "Check the address or return to the home page.",
  draft: "Draft, pending review by a Malawian lawyer",
  how: {
    title: "How this works",
    sections: [
      {
        title: "What a warning shows",
        text: "Several independent, eligible reports can lead to a high-risk warning. Staff can also apply a high-risk warning after review. Published warnings may show report tags and dates. Reports under review do not show those details.",
      },
      { title: "Before paying", text: publicCopy.caution },
      {
        title: "If a listing is about your number",
        text: "You can appeal after proving you control the phone number. An open appeal is shown while it is reviewed.",
      },
      {
        title: "Merchant verification",
        text: "Verification means a phone or business check was performed. It does not change warnings or guarantee a transaction.",
      },
    ],
  },
  privacy: {
    title: "Privacy",
    sections: [
      {
        title: "This demo is for fictional data",
        text: "Use synthetic test accounts and fictional details. Do not enter anyone’s real name, phone number, email address, payment details, or evidence. This notice describes the demo. Use with real personal data requires a separate review and an updated notice.",
      },
      {
        title: "What the demo uses",
        text: "The demo processes the value you check to return a risk status. It uses synthetic account and verification details to sign you in, and the details you submit to run reports, appeals, merchant verification and reviews. Session cookies keep you signed in. Request and audit records help maintain the service and track staff actions.",
      },
      {
        title: "What is shown publicly",
        text: "Lookup results omit the value you entered. The recent flags feed masks identifiers. High-risk results can show report counts, tags and dates. Reporter identities, contact details and report descriptions are private. Merchant profiles and published reviews are public. A review comment stays private until approved.",
      },
      {
        title: "How a status is decided",
        text: "The demo applies rules to eligible independent reports to determine a risk status. Moderators can review cases and change a status. You can retract a report you filed or appeal a listing after showing that you control the phone number. A risk status is a warning to check further before paying.",
      },
      {
        title: "Hosting and retention",
        text: "The hosted demo uses Vercel, Render and Neon. Hosting and technical processing may occur outside Malawi. Before any real-data launch, the operator must establish the purposes and legal bases for processing, the retention and deletion rules, the safeguards for transfers, and how to contact the person or organisation responsible for the data.",
      },
      {
        title: "Privacy rights and complaints",
        text: "Malawi’s Data Protection Act provides rights over personal data, including access and, where applicable, correction, erasure and objection. You can raise a complaint with Malawi’s Data Protection Authority. The retraction and appeal features cover reports and warnings within the demo.",
      },
    ],
  },
  terms: {
    title: "Terms",
    sections: [
      { title: "Payment decisions", text: publicCopy.caution },
      {
        title: "Using the demo",
        text: "Use fictional information and reports only. Do not submit anyone’s personal details, transaction receipts or account credentials.",
      },
      {
        title: "Reports and disputes",
        text: "Reports are subject to review. You must not report your own identifier. If you control a listed phone number, you can appeal the listing.",
      },
    ],
  },
} as const;

export const authCopy = {
  logout: "Log out",
  phone: "Phone number",
  password: "Password",
  code: "Verification code",
  loginFailed: "Log in failed. Check your details and try again.",
  registerFailed:
    "Could not create an account. Check your details and try again.",
  phoneInvalid: "Enter your phone number.",
  codeInvalid: "Enter the six-digit code.",
  request: "Send code",
  resend: "Send a new code",
  verify: "Verify phone",
  sent: "If the phone number is registered, a verification code was requested.",
  retryIn: (seconds: number) =>
    `Wait ${seconds} ${seconds === 1 ? "second" : "seconds"} before requesting another code.`,
  requestFailed: "Could not request a code. Try again.",
  verified: "Your phone is verified.",
  otp_wrong: "That code did not match.",
  otp_expired: "That code expired. Request a new code.",
  otp_locked: "No attempts remain. Request a new code.",
} as const;

export const feedCopy = {
  empty: "There are no recent flags. Check again later.",
  restart: "Start from the first page",
} as const;

export const reportCopy = {
  identifierType: "Identifier type",
  identifier: "Identifier",
  tags: "Report tags",
  channel: "How they contacted you",
  chooseChannel: "Choose a channel",
  channels: {
    mobile_money: "Mobile money",
    call: "Phone call",
    sms: "SMS",
    social: "Social media",
    website: "Website",
    other: "Other",
  },
  brand: "Brand (optional)",
  noBrand: "No brand",
  description: "Description (optional)",
  descriptionHint: "Leave out names, receipts and account credentials.",
  count: (length: number) => length + " of 1,000 characters",
  tooLong: "Use 1,000 characters or fewer.",
  invalidIdentifier: "Enter a valid identifier.",
  invalidTags: "Choose at least one report tag.",
  invalidChannel: "Choose a contact channel.",
  invalidBrand: "Choose an available brand.",
  loadFailed: "Could not load report tags and brands.",
  loading: "Loading report tags and brands.",
  submit: "Send report",
  sendAnother: "Send another report",
  errors: {
    self_report:
      "To challenge a report about your own identifier, go to Appeals.",
    daily_limit: "You have reached the daily limit. Try again tomorrow.",
    duplicate_report: "You already have an active report for this identifier.",
    unverified_phone: "Verify your phone before sending a report.",
  },
} as const;

export const accountReportsCopy = {
  loading: "Loading your reports.",
  empty: "You have not sent any reports.",
  retract: "Retract",
  confirm: "Retract this report?",
  cancel: "Keep report",
  failed: "Could not retract this report. Try again.",
  states: {
    open: "Under review",
    accepted: "Accepted",
    rejected: "Rejected",
    retracted: "Retracted",
    superseded: "Closed",
  },
} as const;

export const healthCopy = {
  title: "Service status",
  ready: (version: number) =>
    "The API and database are ready. Schema version " + version + ".",
  unavailable: "The API or database is unavailable.",
} as const;

export const appealCopy = {
  signIn: "Log in to start an appeal",
  unavailableRole: "Use a reporter or merchant account to appeal a listing.",
  request: "Send appeal code",
  code: "Enter appeal code",
  next: "Enter reason",
  reason: "Why should this listing be reviewed?",
  reasonHint: "Leave out names and account credentials.",
  reasonError: "Enter a reason of up to 1,000 characters.",
  submit: "Send appeal",
  restart: "Start another appeal",
  changePhone: "Change phone number",
  sent: "A code was requested for the listed phone.",
  submitted: "Appeal received. We will review it.",
  history: "Your appeals",
  loading: "Loading your appeals.",
  empty: "You have not sent any appeals.",
  withdraw: "Withdraw appeal",
  cancel: "Keep appeal",
  confirm: "Withdraw this appeal?",
  states: {
    open: "Under review",
    accepted: "Accepted",
    rejected: "Rejected",
    withdrawn: "Withdrawn",
  },
  errors: {
    not_listed: "This phone number has no public warning to appeal.",
    appeal_open: "An appeal for this phone number is already open.",
    appeal_cooldown: "You must wait before appealing this listing again.",
    otp_wrong: authCopy.otp_wrong,
    otp_expired: authCopy.otp_expired,
    otp_locked: authCopy.otp_locked,
    rate_limited: publicCopy.rate_limit,
  },
} as const;

export const moderationCopy = {
  counts: "Available cases",
  fields: {
    identifier: "Identifier",
    identifierType: "Identifier type",
    channel: "Channel",
    tags: "Tags",
    description: "Description",
    brand: "Brand",
    submitted: "Submitted",
    priorStatus: "Prior status",
    appealReason: "Appeal reason",
    merchant: "Merchant",
    profileSlug: "Profile slug",
    verificationNote: "Verification note",
    rating: "Rating",
    comment: "Comment",
  },
  notProvided: "Not provided",
  ratingOutOfFive: (rating: number) => String(rating) + " / 5",
  decisionError: "Choose accept or reject.",
  noteError: "Enter a nonblank note of up to 1,000 characters.",
  kinds: {
    report: "Reports",
    appeal: "Appeals",
    merchant_verification: "Merchant verifications",
    review_comment: "Review comments",
  },
  cases: {
    report: "Review report",
    appeal: "Review appeal",
    merchant_verification: "Review merchant verification",
    review_comment: "Review comment",
  },
  claim: "Claim next case",
  review: "Claimed case",
  choose: "Choose a queue",
  empty:
    "No case is available in this queue. Choose another queue or check again.",
  expiry: "Claim expires",
  expired: "Your claim expired. Claim another case before making a decision.",
  conflict: "This case is no longer assigned to you. Claim another case.",
  release: "Release claim",
  released: "Claim released.",
  decision: "Decision",
  accept: "Accept",
  reject: "Reject",
  note: "Private decision note",
  noteHint: "Explain the decision. Use up to 1,000 characters.",
  invalid: "Choose a decision and enter a note of up to 1,000 characters.",
  save: "Record decision",
  saved: "Decision recorded.",
  loading: "Loading queue counts.",
} as const;

export const adminCopy = {
  totals: "Current totals",
  reports: "Reports",
  high_risk: "High-risk identifiers",
  open_appeals: "Open appeals",
  merchants: "Merchants",
  bars: "Compare current totals",
  tableLink: "View seven-day activity",
  totalCaption:
    "Daily reports and currently high-risk identifiers by last flag date (UTC)",
  trendDate: "Date (UTC)",
  trendReports: "Reports filed",
  trendHighRisk: "Currently high risk",
  count: "Count",
  measure: "Measure",
  emptySummary: "There is no recorded activity yet. Check again later.",
  auditLink: "View audit history",
  summaryLink: "View administration",
  auditCaption: "Audit events (Malawi time)",
  auditRegion: "Audit events table",
  filters: "Filter audit history",
  action: "Action",
  targetType: "Record type",
  actor: "Actor ID",
  actorHint: "Use a recorded account ID, not a phone number.",
  auditId: "Event ID",
  targetId: "Record ID",
  requestId: "Request ID",
  occurred: "Recorded at",
  all: "All",
  actions: { insert: "Insert", update: "Update", delete: "Delete" },
  targets: {
    users: "Accounts",
    identifiers: "Identifiers",
    identifier_claims: "Ownership claims",
    reports: "Reports",
    merchants: "Merchants",
    merchant_verifications: "Merchant verifications",
    appeals: "Appeals",
    reviews: "Reviews",
    evidence_files: "Evidence files",
  },
  notRecorded: "Not recorded",
  apply: "Apply filters",
  clear: "Clear filters",
  noAudit:
    "No audit events match these filters. Clear the filters to check again.",
  invalidCursor: "This page reference is invalid. Start from the first page.",
  administratorOnly: "You do not have access to administration.",
  roleTitle: "Change account role",
  userId: "Account ID",
  userHint: "Enter the account ID, not a phone number or email address.",
  role: "New role",
  roleOptions: {
    reporter: "Reporter",
    merchant: "Merchant",
    moderator: "Moderator",
    admin: "Administrator",
  },
  chooseRole: "Choose a role",
  badId: "Enter a valid positive account ID.",
  badRole: "Choose the new role.",
  invalidFields: "Check the highlighted fields and try again.",
  reviewRole: "Review role change",
  confirmTitle: "Confirm account role",
  confirm: (id: string, role: string) =>
    "Change account " + id + " to " + role + "?",
  confirmRole: "Confirm role change",
  cancelRole: "Keep current role",
  roleChanged: "Account role changed.",
  roleConflict:
    "This role change conflicts with the current account state. Check the account and try again.",
  missingAccount: "We could not find that account.",
  invalidRequest: "Check your input and try again.",
} as const;

export const merchantCopy = {
  profile: "Business profile",
  stepProfile: "Step 1 of 3: Business profile",
  stepPhone: "Step 2 of 3: Verify business phone",
  stepVerification: "Step 3 of 3: Business verification",
  name: "Business name",
  slug: "Profile address",
  slugHint:
    "Use 3 to 48 lowercase letters, numbers and single hyphens. Do not use me.",
  description: "Business description (optional)",
  descriptionHint:
    "Up to 500 characters. This appears on your public profile. Do not include personal information.",
  nameError: "Enter a business name up to 120 characters.",
  slugError: "Enter a valid profile address.",
  descriptionError: "Use no more than 500 characters.",
  invalidFields: "Check the highlighted fields and try again.",
  create: "Create profile",
  save: "Save profile",
  saved: "Profile saved.",
  publicPage: "View public profile",
  slugTaken: "That profile address is already used. Choose another one.",
  profileConflict: "A profile already exists. Open your dashboard to check it.",
  accountPhone: "Verify your account phone before creating a merchant profile.",
  noProfile: "You do not have a merchant profile yet. Create one to start.",
  onboard: "Set up merchant profile",
  dashboard: "View merchant dashboard",
  verifyBusinessPhone: "Verify business phone",
  phoneHint:
    "Use the business phone number you can receive a code on. The number is not shown on your public profile.",
  sendCode: "Send business code",
  codeSent: "A verification code was sent. Enter the six-digit code.",
  resendCode: "Request a new code",
  enterPhoneAgain: "Enter a different phone number",
  verifyCode: "Verify business code",
  phoneVerified: "Business phone verified.",
  phoneRequired:
    "Verify your business phone before requesting business verification.",
  phoneConflict:
    "This phone cannot be verified for your profile. Check the number or contact support.",
  verification: "Business verification",
  verificationNote: "Verification note",
  verificationHint:
    "Explain what you want the reviewer to check. Use up to 1,000 characters and do not include personal information.",
  verificationNoteError: "Enter a verification note up to 1,000 characters.",
  submitVerification: "Request business verification",
  verificationPending: "Your business verification is pending review.",
  verificationRejected:
    "Your business verification was not accepted. You may send a new request.",
  verificationAccepted: "Your business verification was accepted.",
  verificationNone: "You have not requested business verification.",
  skipVerification: "Request verification later",
  badge: {
    none: "Not verified",
    phone_verified: "Phone verified",
    business_verified: "Business verified",
    trusted: "Trusted merchant",
  },
  badgeCaution: "Verification does not change the warning for a phone number.",
  reviewLink: "View verification status",
  phoneStatus: "Business phone status",
  missing: "Merchant profile not found. Open your dashboard to check it.",
  retry: "Try again",
} as const;

export const merchantPublicCopy = {
  missing: "Merchant profile not found.",
  unavailable: "Could not load this merchant profile.",
  metaDescription:
    "View this merchant profile, verification and public feedback on Ona Scam Hub. Check before you send money.",
  copyLink: "Copy profile link",
  copied: "Profile link copied.",
  copyFailed: "Could not copy the profile link. Select and copy it below.",
  linkLabel: "Profile link",
  reviews: "Customer reviews",
  rating: "Rating",
  ratingValue: (value: string) => value + " out of 5",
  ratingCount: (count: number) =>
    count === 1 ? "1 published review" : count + " published reviews",
  noReviews: "There are no public reviews yet.",
  reviewError: "Could not load reviews. Check again.",
  reviewReply: "Merchant reply",
  restartReviews: "Reload reviews",
} as const;

export const reviewCopy = {
  heading: "Write a merchant review",
  rating: "Rating out of 5",
  ratingOption: (rating: number) => String(rating) + " out of 5",
  tags: "Review tags",
  comment: "Comment (optional)",
  commentHint:
    "Describe your experience without names or contact details. Comments are reviewed before publication.",
  count: (length: number) => length + " of 280 characters",
  ratingError: "Choose a rating from 1 to 5.",
  tagError: "Choose at least one available review tag.",
  commentError: "Use no more than 280 characters.",
  invalid: "Check the highlighted fields and try again.",
  send: "Send review",
  received: "Review received.",
  pendingComment: "Your comment will appear only if approved.",
  duplicate: "You have already reviewed this merchant.",
  ownShop: "You cannot review your own business.",
  tagsEmpty: "No review tags are available. Try again later.",
  tagsError: "Could not load review tags. Try again.",
  reply: "Reply to review",
  replyLabel: "Your reply",
  replyHint: "Use up to 280 characters. Your reply will be public.",
  replyError: "Enter a reply up to 280 characters.",
  sendReply: "Send reply",
  cancelReply: "Cancel reply",
  replySent: "Reply published.",
  replyConflict:
    "This review already has a reply. Reload the reviews to check.",
  signIn: "Log in to review a merchant",
} as const;
