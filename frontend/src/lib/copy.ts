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
  advice: "Payment advice",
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
