import { SECOND_MS } from "./constants";

export function secondsRemaining(deadline: number, now: number) {
  return Math.max(0, Math.ceil((deadline - now) / SECOND_MS));
}
