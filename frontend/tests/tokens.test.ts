import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

const css = readFileSync("src/app/globals.css", "utf8");

function luminance(name: string) {
  const hex = css.match(
    new RegExp("--color-" + name + ":\\s*#([a-fA-F0-9]{6});"),
  )?.[1];
  if (!hex) throw new Error("Missing color token " + name);
  return [0.2126, 0.7152, 0.0722].reduce((sum, weight, i) => {
    const channel = parseInt(hex.slice(i * 2, i * 2 + 2), 16) / 255;
    const linear =
      channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
    return sum + weight * linear;
  }, 0);
}

it.each<[string, string, number]>([
  ["text", "bg", 16.2],
  ["muted", "bg", 6.8],
  ["muted", "surface", 7.2],
  ["border", "bg", 3.4],
  ["link", "bg", 7.8],
  ["bg", "ink", 16.2],
  ["risk", "risk-bg", 7.8],
  ["risk-line", "bg", 6.2],
  ["review", "review-bg", 7.9],
  ["review-line", "bg", 4.2],
  ["unknown", "unknown-bg", 8.1],
  ["unknown-line", "bg", 4.5],
  ["appeal", "appeal-bg", 8.2],
  ["appeal-line", "bg", 5.2],
  ["verified", "verified-bg", 8.1],
  ["verified-line", "bg", 4.8],
])(
  "%s on %s meets WCAG and the published %s contrast",
  (ink, paper, minimum) => {
    const a = luminance(ink),
      b = luminance(paper);
    const contrast = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const line = ink === "border" || ink.endsWith("-line");
    expect(contrast).toBeGreaterThanOrEqual(line ? 3 : 4.5);
    expect(Number(contrast.toFixed(1))).toBeGreaterThanOrEqual(minimum);
  },
);
