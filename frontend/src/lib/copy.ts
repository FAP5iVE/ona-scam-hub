import publicCopy from "../../../shared/public-copy.json";

export const copy = {
  name: "Ona Scam Hub",
  tagline: "Ona kaye usanatumize",
  skip: "Skip to main content",
  heading: "Before you send money",
  caution: publicCopy.caution,
  testing: "Use only synthetic details for testing.",
} as const;

export function demoNotice(mode: string | undefined) {
  return mode === "demo" ? publicCopy.demo_notice : null;
}
