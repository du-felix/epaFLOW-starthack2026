// Scene 5 — AI-Powered Insights (LLM nursing note analysis)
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
import { AppShell } from "../ui/AppShell";
import { COLORS, FONT } from "../ui/tokens";
import { COPY } from "../config";

const NOTE = COPY.ai.note;
const EXTRACTED = COPY.ai.extracted;

// AI "scanning" glow that sweeps through the nursing note text
const ScanGlow: React.FC = () => {
  const frame = useCurrentFrame();

  const x = interpolate(frame, [20, 180], [-10, 110], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity = interpolate(frame, [15, 30, 160, 180], [0, 0.8, 0.8, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        bottom: 0,
        left: `${x}%`,
        width: "12%",
        background: `linear-gradient(90deg, transparent, rgba(26,115,232,0.25), transparent)`,
        opacity,
        pointerEvents: "none",
      }}
    />
  );
};

// Extracted data card
const ExtractCard: React.FC<{
  label: string;
  value: string;
  color: string;
  delay: number;
}> = ({ label, value, color, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 22,
  });

  return (
    <div
      style={{
        opacity: enter,
        transform: `translateX(${(1 - enter) * 24}px)`,
        padding: "10px 14px",
        background: "#fff",
        border: `1px solid #e8eaed`,
        borderLeft: `3px solid ${color}`,
        borderRadius: 8,
        boxShadow: "0 1px 3px rgba(0,0,0,0.06)",
        marginBottom: 8,
        fontFamily: FONT,
      }}
    >
      <div style={{ fontSize: 10, color: "#9aa0a6", textTransform: "uppercase", letterSpacing: 0.8, marginBottom: 2 }}>
        {label}
      </div>
      <div style={{ fontSize: 14, fontWeight: 700, color: "#1a1d21" }}>
        {value}
      </div>
    </div>
  );
};

export const AIScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const shellEnter = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 25 });

  // Note text appears letter by letter (typewriter), stops partway through
  const noteChars = Math.round(
    interpolate(frame, [20, 100], [0, NOTE.length], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.quad),
    })
  );

  // Badge appears at start
  const badgeEnter = spring({ frame: frame - 5, fps, config: { damping: 200 }, durationInFrames: 20 });

  // Extraction rate counter
  const extractRate = Math.round(
    interpolate(frame, [85, 200], [0, 94], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );

  return (
    <AbsoluteFill>
      <Bg variant="blue" />
      <Glow x={0.15} y={0.5} color={COLORS.primary} size={500} opacity={0.14} />
      <Glow x={0.85} y={0.4} color="#9f7aea" size={350} opacity={0.09} />

      {/* Scene headline */}
      <div
        style={{
          position: "absolute",
          top: 52,
          left: "50%",
          transform: "translateX(-50%)",
          textAlign: "center",
          opacity: interpolate(frame, [0, 20], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
          zIndex: 20,
        }}
      >
        <div style={{ fontFamily: FONT, fontSize: 48, fontWeight: 800, color: COLORS.text, letterSpacing: -1.5 }}>
          {COPY.ai.heading}
        </div>
        <div style={{ fontFamily: FONT, fontSize: 20, color: COLORS.text2, marginTop: 6 }}>
          {COPY.ai.sub}
        </div>
      </div>

      {/* App shell */}
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "54%",
          transform: `translate(-50%, -50%) scale(${0.55 + 0.45 * shellEnter})`,
          opacity: shellEnter,
          width: 1420,
          height: 660,
        }}
      >
        <AppShell activeTab="LLM Insights">
          <div style={{ padding: "20px 24px", fontFamily: FONT, height: "100%", display: "flex", gap: 20 }}>

            {/* Left: Input nursing note */}
            <div style={{ flex: 1.2 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
                <div style={{ fontSize: 13, fontWeight: 700, color: "#1a1d21" }}>
                  Nursing Note
                </div>
                {/* DeepSeek badge */}
                <div
                  style={{
                    fontSize: 11,
                    padding: "2px 8px",
                    borderRadius: 4,
                    background: "#f3e8ff",
                    color: "#7c3aed",
                    fontWeight: 600,
                    opacity: badgeEnter,
                  }}
                >
                  ✧ {COPY.ai.badge}
                </div>
              </div>

              {/* Note text box */}
              <div
                style={{
                  background: "#fff",
                  border: "1px solid #e8eaed",
                  borderRadius: 8,
                  padding: 16,
                  fontSize: 13,
                  lineHeight: 1.7,
                  color: "#1a1d21",
                  minHeight: 200,
                  position: "relative",
                  overflow: "hidden",
                }}
              >
                <ScanGlow />
                {NOTE.slice(0, noteChars)}
                {noteChars < NOTE.length && (
                  <span
                    style={{
                      display: "inline-block",
                      width: 2,
                      height: 14,
                      background: COLORS.primary,
                      verticalAlign: "middle",
                      opacity: Math.round(frame / 8) % 2 === 0 ? 1 : 0,
                    }}
                  />
                )}
              </div>

              {/* Extraction rate bar */}
              {frame > 80 && (
                <div style={{ marginTop: 14 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4, fontSize: 12, color: "#5f6368" }}>
                    <span>Extraction rate</span>
                    <span style={{ fontWeight: 700, color: "#1e8e3e" }}>{extractRate}%</span>
                  </div>
                  <div style={{ height: 6, background: "#e8eaed", borderRadius: 3 }}>
                    <div
                      style={{
                        height: "100%",
                        width: `${interpolate(frame, [85, 200], [0, 94], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}%`,
                        background: "linear-gradient(90deg, #1a73e8, #1e8e3e)",
                        borderRadius: 3,
                      }}
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Right: Extracted structured data */}
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: "#1a1d21", marginBottom: 12 }}>
                Extracted Data
              </div>

              {EXTRACTED.map((item, i) => (
                <ExtractCard
                  key={item.label}
                  label={item.label}
                  value={item.value}
                  color={item.color}
                  delay={90 + i * 22}
                />
              ))}
            </div>
          </div>
        </AppShell>
      </div>
    </AbsoluteFill>
  );
};
