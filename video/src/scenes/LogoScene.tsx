// Scene 2 — epaCC Logo Reveal
import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  useVideoConfig,
  spring,
  interpolate,
  Easing,
} from "remotion";
import { Bg, Glow } from "../ui/Bg";
import { COLORS, FONT } from "../ui/tokens";
import { COPY } from "../config";

export const LogoScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Logo scale-in
  const logoSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 120, mass: 1.2 },
    durationInFrames: 45,
  });

  // Tagline slides up after logo
  const taglineEnter = spring({
    frame: frame - 25,
    fps,
    config: { damping: 200 },
    durationInFrames: 30,
  });

  // Sub-text
  const subEnter = spring({
    frame: frame - 45,
    fps,
    config: { damping: 200 },
    durationInFrames: 25,
  });

  // Blue accent bar width
  const barWidth = interpolate(frame, [30, 80], [0, 360], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.exp),
  });

  // Glow pulsation
  const glowPulse = interpolate(
    Math.sin((frame / fps) * Math.PI * 1.5),
    [-1, 1],
    [0.12, 0.22]
  );

  return (
    <AbsoluteFill>
      <Bg variant="blue" />

      {/* Background glows */}
      <Glow x={0.5} y={0.4} color={COLORS.primary} size={700} opacity={glowPulse} />
      <Glow x={0.25} y={0.7} color="#58a6ff" size={300} opacity={0.08} />
      <Glow x={0.75} y={0.25} color="#1e8e3e" size={250} opacity={0.07} />

      {/* Center content */}
      <AbsoluteFill
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 0,
        }}
      >
        {/* Wordmark */}
        <div
          style={{
            transform: `scale(${0.6 + 0.4 * logoSpring})`,
            opacity: logoSpring,
            fontFamily: FONT,
            fontSize: 120,
            fontWeight: 800,
            letterSpacing: -4,
            lineHeight: 1,
            userSelect: "none",
          }}
        >
          <span style={{ color: "#c9d1d9" }}>epa</span>
          <span style={{ color: "#58a6ff" }}>CC</span>
        </div>

        {/* Animated blue divider */}
        <div
          style={{
            width: barWidth,
            height: 3,
            background: `linear-gradient(90deg, ${COLORS.primary}, #58a6ff)`,
            borderRadius: 2,
            marginTop: 16,
            marginBottom: 20,
            boxShadow: `0 0 20px ${COLORS.primary}`,
          }}
        />

        {/* Tagline */}
        <div
          style={{
            fontFamily: FONT,
            fontSize: 36,
            fontWeight: 500,
            color: COLORS.text,
            letterSpacing: 1,
            opacity: taglineEnter,
            transform: `translateY(${(1 - taglineEnter) * 20}px)`,
          }}
        >
          {COPY.logo.tagline}
        </div>

        {/* Sub-text */}
        <div
          style={{
            fontFamily: FONT,
            fontSize: 20,
            fontWeight: 400,
            color: COLORS.text3,
            letterSpacing: 0.5,
            marginTop: 10,
            opacity: subEnter,
            transform: `translateY(${(1 - subEnter) * 16}px)`,
          }}
        >
          {COPY.logo.sub}
        </div>

        {/* Pill badges */}
        <div
          style={{
            display: "flex",
            gap: 12,
            marginTop: 36,
            opacity: interpolate(frame, [65, 85], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
          }}
        >
          {["CSV · Excel · PDF", "Auto-detection", "epaCC Standard", "SQLite Export"].map(
            (badge, i) => (
              <div
                key={badge}
                style={{
                  fontFamily: FONT,
                  fontSize: 13,
                  padding: "6px 14px",
                  borderRadius: 20,
                  background: "rgba(88,166,255,0.12)",
                  border: "1px solid rgba(88,166,255,0.2)",
                  color: "#58a6ff",
                  opacity: interpolate(frame, [65 + i * 8, 85 + i * 8], [0, 1], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  }),
                  transform: `translateY(${interpolate(frame, [65 + i * 8, 85 + i * 8], [12, 0], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  })}px)`,
                }}
              >
                {badge}
              </div>
            )
          )}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
