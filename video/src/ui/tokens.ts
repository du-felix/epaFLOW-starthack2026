// Shared style helpers — keep all magic numbers in one place
export { COLORS, FONT } from "../config";

export const Z = {
  bg: 0,
  panels: 10,
  overlay: 20,
  text: 30,
};

// Easing helpers for interpolate()
export const ease = {
  outCubic: [0, 0, 0.58, 1] as const,
  outExpo: [0.16, 1, 0.3, 1] as const,
  inOutCubic: [0.65, 0, 0.35, 1] as const,
};
