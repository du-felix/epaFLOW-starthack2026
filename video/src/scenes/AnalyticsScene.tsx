// Scene 6 — Full Visibility (Analytics Dashboard)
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

const KPIS = COPY.analytics.kpis;

// KPI card with counting number
const KpiCard: React.FC<{
  label: string;
  value: string;
  delta: string;
  color: string;
  delay: number;
}> = ({ label, value, delta, color, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 25,
  });

  return (
    <div
      style={{
        opacity: enter,
        transform: `translateY(${(1 - enter) * 20}px)`,
        background: "#fff",
        border: `1px solid #e8eaed`,
        borderTop: `3px solid ${color}`,
        borderRadius: 10,
        padding: "18px 20px",
        flex: 1,
        fontFamily: FONT,
        boxShadow: "0 1px 4px rgba(0,0,0,0.07)",
      }}
    >
      <div style={{ fontSize: 11, color: "#9aa0a6", textTransform: "uppercase", letterSpacing: 0.8, marginBottom: 6 }}>
        {label}
      </div>
      <div style={{ fontSize: 36, fontWeight: 800, color: "#1a1d21", lineHeight: 1 }}>
        {value}
      </div>
      <div style={{ fontSize: 12, color: color, marginTop: 6, fontWeight: 500 }}>
        {delta}
      </div>
    </div>
  );
};

// Quality bar row
const QualityBar: React.FC<{
  label: string;
  pct: number;
  color: string;
  delay: number;
}> = ({ label, pct, color, delay }) => {
  const frame = useCurrentFrame();

  const enter = interpolate(frame, [delay, delay + 10], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const barW = interpolate(frame, [delay + 5, delay + 50], [0, pct], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  return (
    <div style={{ opacity: enter, marginBottom: 12, fontFamily: FONT }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4, fontSize: 12, color: "#5f6368" }}>
        <span>{label}</span>
        <span style={{ fontWeight: 700, color }}>{pct}%</span>
      </div>
      <div style={{ height: 6, background: "#e8eaed", borderRadius: 3 }}>
        <div
          style={{
            height: "100%",
            width: `${barW}%`,
            background: color,
            borderRadius: 3,
          }}
        />
      </div>
    </div>
  );
};

// Import jobs table row
const JobRow: React.FC<{
  file: string;
  table: string;
  rows: number;
  status: "success" | "warning" | "error";
  delay: number;
}> = ({ file, table, rows, status, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 18,
  });

  const statusCfg = {
    success: { bg: "#e6f4ea", color: "#1e8e3e", label: "Success" },
    warning: { bg: "#fef7e0", color: "#e8710a", label: "Warning" },
    error: { bg: "#fce8e6", color: "#d93025", label: "Error" },
  }[status];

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
        fontFamily: FONT,
      }}
    >
      <span style={{ flex: 1.5, color: "#1a1d21", fontWeight: 500 }}>{file}</span>
      <span
        style={{
          fontFamily: "'SF Mono', monospace",
          fontSize: 11,
          color: "#1a73e8",
          background: "#e8f0fe",
          padding: "1px 6px",
          borderRadius: 3,
          flexShrink: 0,
        }}
      >
        {table}
      </span>
      <span style={{ width: 70, textAlign: "right", color: "#5f6368", fontSize: 12, flexShrink: 0 }}>
        {rows.toLocaleString()} rows
      </span>
      <span
        style={{
          fontSize: 11,
          fontWeight: 600,
          padding: "2px 8px",
          borderRadius: 4,
          background: statusCfg.bg,
          color: statusCfg.color,
          flexShrink: 0,
          width: 64,
          textAlign: "center",
        }}
      >
        {statusCfg.label}
      </span>
    </div>
  );
};

const JOBS = [
  { file: "clinic_1_labs.csv", table: "Labs Data", rows: 1247, status: "success" as const },
  { file: "epaAC-Data-2.csv", table: "epaAC Assessment", rows: 607, status: "success" as const },
  { file: "medication_inpatient.csv", table: "Medication", rows: 3840, status: "warning" as const },
  { file: "device_motion_fall.csv", table: "Device Motion", rows: 24000, status: "success" as const },
];

const QUALITY_BARS = [
  { label: "Lab Results", pct: 99.1, color: "#1e8e3e" },
  { label: "epaAC Assessments", pct: 97.4, color: "#1a73e8" },
  { label: "Medication Orders", pct: 95.8, color: "#e8710a" },
  { label: "Device Motion", pct: 100, color: "#1e8e3e" },
];

export const AnalyticsScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const shellEnter = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 25 });

  return (
    <AbsoluteFill>
      <Bg variant="default" />
      <Glow x={0.1} y={0.5} color={COLORS.primary} size={450} opacity={0.09} />
      <Glow x={0.9} y={0.3} color={COLORS.green} size={350} opacity={0.07} />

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
          {COPY.analytics.heading}
        </div>
        <div style={{ fontFamily: FONT, fontSize: 20, color: COLORS.text2, marginTop: 6 }}>
          {COPY.analytics.sub}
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
        <AppShell activeTab="Dashboard">
          <div style={{ padding: "20px 24px", fontFamily: FONT, height: "100%", display: "flex", gap: 20 }}>

            {/* Left column */}
            <div style={{ flex: 1.4, display: "flex", flexDirection: "column", gap: 16 }}>
              {/* KPI strip */}
              <div style={{ display: "flex", gap: 12 }}>
                {KPIS.map((kpi, i) => (
                  <KpiCard
                    key={kpi.label}
                    {...kpi}
                    delay={15 + i * 18}
                  />
                ))}
              </div>

              {/* Import jobs */}
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 13, fontWeight: 700, color: "#1a1d21", marginBottom: 10 }}>
                  Recent Imports
                </div>
                <div
                  style={{
                    background: "#fff",
                    border: "1px solid #e8eaed",
                    borderRadius: 8,
                    overflow: "hidden",
                  }}
                >
                  {/* Table header */}
                  <div
                    style={{
                      display: "flex",
                      padding: "7px 14px",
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
                    <span style={{ flex: 1.5 }}>File</span>
                    <span>Table</span>
                    <span style={{ width: 70, textAlign: "right" }}>Rows</span>
                    <span style={{ width: 64, textAlign: "center" }}>Status</span>
                  </div>
                  {JOBS.map((job, i) => (
                    <JobRow key={job.file} {...job} delay={80 + i * 18} />
                  ))}
                </div>
              </div>
            </div>

            {/* Right column: quality bars */}
            <div style={{ flex: 0.6 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: "#1a1d21", marginBottom: 14 }}>
                Data Completeness
              </div>
              {QUALITY_BARS.map((bar, i) => (
                <QualityBar key={bar.label} {...bar} delay={60 + i * 20} />
              ))}

              {/* Overall quality ring (simple) */}
              <div
                style={{
                  marginTop: 20,
                  padding: "14px 16px",
                  background: "#f0fdf4",
                  border: "1px solid #bbf7d0",
                  borderRadius: 10,
                  opacity: interpolate(frame, [100, 120], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
                  fontFamily: FONT,
                }}
              >
                <div style={{ fontSize: 11, color: "#16a34a", textTransform: "uppercase", letterSpacing: 0.8, marginBottom: 4 }}>
                  Overall Quality Score
                </div>
                <div style={{ fontSize: 40, fontWeight: 800, color: "#15803d", lineHeight: 1 }}>
                  98.2%
                </div>
                <div style={{ fontSize: 12, color: "#4ade80", marginTop: 4 }}>
                  ↑ 1.4 pts from last import
                </div>
              </div>
            </div>

          </div>
        </AppShell>
      </div>
    </AbsoluteFill>
  );
};
