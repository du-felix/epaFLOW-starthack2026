// Scene 4 — Normalize & Flag
// Data table with rows being scanned and flagged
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

const ROWS = COPY.normalize.rows;
const STATS = COPY.normalize.stats;

const STATUS_CONFIG = {
  clean: { bg: "#e6f4ea", color: "#1e8e3e", label: "Clean" },
  error: { bg: "#fce8e6", color: "#d93025", label: "Error" },
  warning: { bg: "#fef7e0", color: "#e8710a", label: "Warning" },
};

// Animated counter
const Counter: React.FC<{ target: number; start?: number; label: string; color: string; delay: number }> = ({
  target,
  label,
  color,
  delay,
}) => {
  const frame = useCurrentFrame();
  const val = Math.round(
    interpolate(frame, [delay, delay + 45], [0, target], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.quad),
    })
  );

  const enter = interpolate(frame, [delay - 5, delay + 5], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        textAlign: "center",
        opacity: enter,
        fontFamily: FONT,
      }}
    >
      <div style={{ fontSize: 34, fontWeight: 800, color, lineHeight: 1 }}>
        {val.toLocaleString()}
      </div>
      <div style={{ fontSize: 11, color: "#9aa0a6", marginTop: 3, textTransform: "uppercase", letterSpacing: 0.8 }}>
        {label}
      </div>
    </div>
  );
};

// Single data row in the QA table
const DataRow: React.FC<{
  id: string;
  field: string;
  val: string;
  status: "clean" | "error" | "warning";
  note?: string;
  delay: number;
  scanFrame: number; // frame when scan line hits this row
}> = ({ id, field, val, status, note, delay, scanFrame }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 18,
  });

  // Row highlight when scanned
  const cfg = STATUS_CONFIG[status];
  const scanHighlight = interpolate(
    frame,
    [scanFrame, scanFrame + 8, scanFrame + 30],
    [0, 0.6, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const rowBg = status !== "clean"
    ? `rgba(${status === "error" ? "217,48,37" : "232,113,10"},${0.04 + 0.06 * scanHighlight})`
    : "transparent";

  return (
    <div
      style={{
        opacity: enter,
        display: "flex",
        alignItems: "center",
        padding: "8px 14px",
        borderBottom: "1px solid #f1f3f5",
        gap: 12,
        fontSize: 13,
        background: rowBg,
        transition: "none",
      }}
    >
      {/* Case ID */}
      <span
        style={{
          fontFamily: "'SF Mono', monospace",
          fontSize: 11,
          color: "#5f6368",
          width: 100,
          flexShrink: 0,
        }}
      >
        {id}
      </span>

      {/* Field */}
      <span
        style={{
          fontFamily: "'SF Mono', monospace",
          fontSize: 11,
          color: "#1a73e8",
          background: "#e8f0fe",
          padding: "1px 6px",
          borderRadius: 3,
          width: 160,
          flexShrink: 0,
        }}
      >
        {field}
      </span>

      {/* Value */}
      <span style={{ flex: 1, color: "#1a1d21", fontFamily: "'SF Mono', monospace", fontSize: 12 }}>
        {val}
      </span>

      {/* Note */}
      {note && (
        <span style={{ fontSize: 11, color: cfg.color, marginRight: 6 }}>
          {note}
        </span>
      )}

      {/* Status badge */}
      <span
        style={{
          fontSize: 11,
          fontWeight: 600,
          padding: "2px 8px",
          borderRadius: 4,
          background: cfg.bg,
          color: cfg.color,
          flexShrink: 0,
          opacity: scanHighlight,
        }}
      >
        {cfg.label}
      </span>
    </div>
  );
};

export const FlagScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const shellEnter = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 25 });

  // Scan line moves down the table
  const scanY = interpolate(frame, [30, 200], [48, 380], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.quad),
  });
  const scanOpacity = interpolate(frame, [180, 220], [0.6, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill>
      <Bg variant="default" />
      <Glow x={0.2} y={0.3} color={COLORS.green} size={400} opacity={0.08} />
      <Glow x={0.8} y={0.7} color={COLORS.red} size={350} opacity={0.07} />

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
          {COPY.normalize.heading}
        </div>
        <div style={{ fontFamily: FONT, fontSize: 20, color: COLORS.text2, marginTop: 6 }}>
          {COPY.normalize.sub}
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
        <AppShell activeTab="Normalize & Flag">
          <div style={{ padding: "20px 24px", fontFamily: FONT, height: "100%" }}>

            {/* Stats strip */}
            <div style={{ display: "flex", gap: 20, marginBottom: 18 }}>
              <Counter target={STATS.total} label="Total" color="#1a1d21" delay={15} />
              <Counter target={STATS.clean} label="Clean" color="#1e8e3e" delay={20} />
              <Counter target={STATS.errors} label="Errors" color="#d93025" delay={25} />
              <Counter target={STATS.warnings} label="Warnings" color="#e8710a" delay={30} />

              {/* Filter tabs */}
              <div style={{ marginLeft: "auto", display: "flex", gap: 4 }}>
                {["All", "Flagged", "Clean"].map((tab, i) => (
                  <div
                    key={tab}
                    style={{
                      fontSize: 12,
                      padding: "4px 12px",
                      borderRadius: 6,
                      background: i === 1 ? "#fce8e6" : "#f8f9fb",
                      color: i === 1 ? "#d93025" : "#5f6368",
                      border: i === 1 ? "1px solid #f5c6c3" : "1px solid #e8eaed",
                      fontWeight: i === 1 ? 600 : 400,
                    }}
                  >
                    {tab}
                  </div>
                ))}
              </div>
            </div>

            {/* Data table */}
            <div
              style={{
                background: "#fff",
                border: "1px solid #e8eaed",
                borderRadius: 8,
                overflow: "hidden",
                position: "relative",
              }}
            >
              {/* Table header */}
              <div
                style={{
                  display: "flex",
                  padding: "8px 14px",
                  background: "#f8f9fb",
                  borderBottom: "1px solid #e8eaed",
                  fontSize: 11,
                  fontWeight: 600,
                  color: "#9aa0a6",
                  textTransform: "uppercase",
                  letterSpacing: 0.5,
                  gap: 12,
                }}
              >
                <span style={{ width: 100 }}>Case ID</span>
                <span style={{ width: 160 }}>Field</span>
                <span style={{ flex: 1 }}>Value</span>
                <span style={{ width: 100, textAlign: "right" }}>Status</span>
              </div>

              {/* Scan line */}
              <div
                style={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  top: scanY,
                  height: 2,
                  background: `linear-gradient(90deg, transparent, ${COLORS.primary}, transparent)`,
                  opacity: scanOpacity,
                  pointerEvents: "none",
                  zIndex: 5,
                  boxShadow: `0 0 12px ${COLORS.primary}`,
                }}
              />

              {/* Data rows */}
              {ROWS.map((row, i) => (
                <DataRow
                  key={row.id}
                  {...row}
                  status={row.status as "clean" | "error" | "warning"}
                  delay={20 + i * 15}
                  scanFrame={25 + i * 24}
                />
              ))}
            </div>
          </div>
        </AppShell>
      </div>
    </AbsoluteFill>
  );
};
