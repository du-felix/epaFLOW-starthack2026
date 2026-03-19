// Scene 1 — The Problem Hook
// Dark background, words slam in one by one, chaos visual
import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
} from "remotion";
import { Bg, Glow } from "../ui/Bg";
import { COLORS, FONT } from "../ui/tokens";
import { COPY } from "../config";

const LINES = COPY.hook.lines;
const LINE_GAP = 42; // frames between each line entering

// Floating messy CSV-style header chips (visual chaos)
const CHAOS_CHIPS = [
  { text: "GebDat", x: 80, y: 140, rot: -8, delay: 5 },
  { text: "FallID", x: 1700, y: 200, rot: 6, delay: 12 },
  { text: "Na_mmol/L", x: 120, y: 820, rot: 12, delay: 20 },
  { text: "Einschätzungstyp", x: 1450, y: 860, rot: -10, delay: 8 },
  { text: "coPatientId", x: 260, y: 520, rot: -5, delay: 15 },
  { text: "CASE-0135", x: 1600, y: 560, rot: 7, delay: 22 },
  { text: "00_14_70", x: 600, y: 160, rot: -12, delay: 18 },
  { text: "unknow", x: 1280, y: 140, rot: 9, delay: 25 },
  { text: "32.13.1987", x: 960, y: 900, rot: -7, delay: 10 },
  { text: "E2_I_222", x: 480, y: 860, rot: 5, delay: 28 },
];

const ChaosChip: React.FC<{
  text: string;
  x: number;
  y: number;
  rot: number;
  delay: number;
}> = ({ text, x, y, rot, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 12, stiffness: 100 },
  });

  // Slowly drift and fade out near end
  const exitOpacity = interpolate(frame, [180, 220], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        fontFamily: "'SF Mono', 'Fira Code', 'Consolas', monospace",
        fontSize: 13,
        padding: "4px 10px",
        borderRadius: 6,
        background: "rgba(255,255,255,0.04)",
        border: "1px solid rgba(255,255,255,0.08)",
        color: "#8b949e",
        transform: `rotate(${rot}deg) scale(${enter})`,
        opacity: enter * exitOpacity,
        whiteSpace: "nowrap",
      }}
    >
      {text}
    </div>
  );
};

const HookLine: React.FC<{ text: string; delay: number; isPunchline?: boolean }> = ({
  text,
  delay,
  isPunchline = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 25,
  });

  const opacity = interpolate(enter, [0, 1], [0, 1]);
  const y = interpolate(enter, [0, 1], [40, 0]);

  return (
    <div
      style={{
        opacity,
        transform: `translateY(${y}px)`,
        fontFamily: FONT,
        fontSize: isPunchline ? 52 : 72,
        fontWeight: isPunchline ? 500 : 800,
        color: isPunchline ? COLORS.text2 : COLORS.text,
        letterSpacing: isPunchline ? 0.5 : -2,
        lineHeight: 1.1,
        textShadow: isPunchline ? "none" : "0 2px 20px rgba(0,0,0,0.5)",
      }}
    >
      {text}
    </div>
  );
};

export const HookScene: React.FC = () => {
  const frame = useCurrentFrame();

  // Line delays: each 42 frames apart
  const lineDelays = [10, 10 + LINE_GAP, 10 + 2 * LINE_GAP, 10 + 3 * LINE_GAP];
  const punchlineDelay = 10 + 4 * LINE_GAP;

  // Red accent glow appears mid-scene
  const glowOpacity = interpolate(frame, [60, 100], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill>
      <Bg variant="dark" />

      {/* Ambient red/orange glow — "danger/chaos" feel */}
      <div style={{ opacity: glowOpacity }}>
        <Glow x={0.15} y={0.4} color="#d93025" size={500} opacity={0.12} />
        <Glow x={0.85} y={0.6} color="#e8710a" size={400} opacity={0.1} />
      </div>

      {/* Floating chaos chips */}
      {CHAOS_CHIPS.map((chip) => (
        <ChaosChip key={chip.text} {...chip} />
      ))}

      {/* Central text stack */}
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "50%",
          transform: "translate(-50%, -50%)",
          textAlign: "center",
          display: "flex",
          flexDirection: "column",
          gap: 8,
          minWidth: 800,
        }}
      >
        {LINES.map((line, i) => (
          <HookLine key={line} text={line} delay={lineDelays[i]} />
        ))}

        <div style={{ height: 20 }} />

        <HookLine
          text={COPY.hook.punchline}
          delay={punchlineDelay}
          isPunchline
        />
      </div>
    </AbsoluteFill>
  );
};
