// Scene 7 — Call to Action / Outro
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

export const CTAScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Wordmark
  const logoSpring = spring({
    frame: frame - 5,
    fps,
    config: { damping: 18, stiffness: 110, mass: 1.1 },
    durationInFrames: 40,
  });

  // Headline
  const headlineEnter = spring({
    frame: frame - 35,
    fps,
    config: { damping: 200 },
    durationInFrames: 30,
  });

  // Sub
  const subEnter = spring({
    frame: frame - 55,
    fps,
    config: { damping: 200 },
    durationInFrames: 25,
  });

  // Pill badges
  const pillsEnter = interpolate(frame, [75, 95], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Footer
  const footerEnter = interpolate(frame, [95, 115], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Divider bar width
  const barWidth = interpolate(frame, [40, 90], [0, 420], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.exp),
  });

  // Glow pulse
  const glowPulse = interpolate(
    Math.sin((frame / fps) * Math.PI * 1.4),
    [-1, 1],
    [0.14, 0.26]
  );

  const PILLS = [
    "Offline-first",
    "Multi-clinic",
    "7 data types",
    "LLM-powered",
    "epaCC Standard",
  ];

  return (
    <AbsoluteFill>
      <Bg variant="blue" />
      <Glow x={0.5} y={0.42} color={COLORS.primary} size={750} opacity={glowPulse} />
      <Glow x={0.2} y={0.75} color="#58a6ff" size={320} opacity={0.07} />
      <Glow x={0.8} y={0.2} color={COLORS.green} size={280} opacity={0.06} />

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
            fontSize: 110,
            fontWeight: 800,
            letterSpacing: -4,
            lineHeight: 1,
            userSelect: "none",
          }}
        >
          <span style={{ color: "#c9d1d9" }}>epa</span>
          <span style={{ color: "#58a6ff" }}>CC</span>
        </div>

        {/* Animated divider */}
        <div
          style={{
            width: barWidth,
            height: 3,
            background: `linear-gradient(90deg, ${COLORS.primary}, #58a6ff)`,
            borderRadius: 2,
            marginTop: 18,
            marginBottom: 28,
            boxShadow: `0 0 24px ${COLORS.primary}`,
          }}
        />

        {/* Headline */}
        <div
          style={{
            fontFamily: FONT,
            fontSize: 62,
            fontWeight: 800,
            color: COLORS.text,
            letterSpacing: -2,
            lineHeight: 1.1,
            textAlign: "center",
            opacity: headlineEnter,
            transform: `translateY(${(1 - headlineEnter) * 24}px)`,
            maxWidth: 900,
          }}
        >
          {COPY.cta.headline}
        </div>

        {/* Sub */}
        <div
          style={{
            fontFamily: FONT,
            fontSize: 26,
            fontWeight: 400,
            color: COLORS.text2,
            letterSpacing: 0.3,
            marginTop: 14,
            textAlign: "center",
            opacity: subEnter,
            transform: `translateY(${(1 - subEnter) * 18}px)`,
          }}
        >
          {COPY.cta.sub}
        </div>

        {/* Pills */}
        <div
          style={{
            display: "flex",
            gap: 10,
            marginTop: 40,
            opacity: pillsEnter,
            flexWrap: "wrap",
            justifyContent: "center",
          }}
        >
          {PILLS.map((pill, i) => (
            <div
              key={pill}
              style={{
                fontFamily: FONT,
                fontSize: 14,
                padding: "7px 16px",
                borderRadius: 20,
                background: "rgba(88,166,255,0.12)",
                border: "1px solid rgba(88,166,255,0.22)",
                color: "#58a6ff",
                opacity: interpolate(frame, [75 + i * 7, 95 + i * 7], [0, 1], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                }),
                transform: `translateY(${interpolate(frame, [75 + i * 7, 95 + i * 7], [10, 0], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                })}px)`,
              }}
            >
              {pill}
            </div>
          ))}
        </div>

        {/* Footer */}
        <div
          style={{
            position: "absolute",
            bottom: 48,
            fontFamily: FONT,
            fontSize: 16,
            color: COLORS.text3,
            letterSpacing: 1.5,
            textTransform: "uppercase",
            opacity: footerEnter,
          }}
        >
          {COPY.cta.footer}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
