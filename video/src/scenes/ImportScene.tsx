// Scene 3 — Import Any Format
// Shows app shell, file upload, auto-detection, column mapping
import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  useVideoConfig,
  spring,
  interpolate,
  Sequence,
} from "remotion";
import { Bg, Glow } from "../ui/Bg";
import { AppShell } from "../ui/AppShell";
import { COLORS, FONT } from "../ui/tokens";
import { COPY } from "../config";

const FILES = COPY.import.files;
const PAIRS = COPY.import.mapping.pairs;

// File chip shown in upload area
const FileChip: React.FC<{
  name: string;
  table: string;
  clinic: string;
  rows: number;
  delay: number;
}> = ({ name, table, clinic, rows, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 20,
  });

  return (
    <div
      style={{
        opacity: enter,
        transform: `translateX(${(1 - enter) * -20}px)`,
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "8px 12px",
        background: "#fff",
        border: "1px solid #e8eaed",
        borderRadius: 8,
        boxShadow: "0 1px 3px rgba(0,0,0,0.06)",
        marginBottom: 6,
      }}
    >
      {/* File icon */}
      <div
        style={{
          width: 32,
          height: 32,
          borderRadius: 6,
          background: name.endsWith(".xlsx") ? "#e6f4ea" : "#e8f0fe",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 11,
          fontWeight: 700,
          color: name.endsWith(".xlsx") ? "#1e8e3e" : "#1a73e8",
          fontFamily: "'SF Mono', monospace",
          flexShrink: 0,
        }}
      >
        {name.endsWith(".xlsx") ? "XLS" : "CSV"}
      </div>

      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: 13, fontWeight: 600, color: "#1a1d21", lineHeight: 1.3 }}>
          {name}
        </div>
        <div style={{ fontSize: 11, color: "#5f6368" }}>{clinic}</div>
      </div>

      {/* Auto-detected table badge */}
      <div
        style={{
          fontSize: 11,
          padding: "2px 8px",
          borderRadius: 4,
          background: "#e8f0fe",
          color: "#1a73e8",
          fontWeight: 500,
          whiteSpace: "nowrap",
        }}
      >
        {table}
      </div>

      {/* Row count */}
      <div style={{ fontSize: 11, color: "#9aa0a6", whiteSpace: "nowrap" }}>
        {rows.toLocaleString()} rows
      </div>

      {/* Green tick */}
      <div
        style={{
          width: 18,
          height: 18,
          borderRadius: "50%",
          background: "#e6f4ea",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 10,
          color: "#1e8e3e",
          flexShrink: 0,
        }}
      >
        ✓
      </div>
    </div>
  );
};

// Column mapping row
const MappingRow: React.FC<{
  src: string;
  dst: string;
  conf: number;
  delay: number;
}> = ({ src, dst, conf, delay }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame: frame - delay,
    fps,
    config: { damping: 200 },
    durationInFrames: 18,
  });

  const barWidth = interpolate(frame, [delay + 10, delay + 35], [0, conf], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        opacity: enter,
        transform: `translateX(${(1 - enter) * 16}px)`,
        display: "flex",
        alignItems: "center",
        padding: "7px 12px",
        borderBottom: "1px solid #f1f3f5",
        gap: 8,
        fontSize: 13,
      }}
    >
      {/* Source column */}
      <span
        style={{
          fontFamily: "'SF Mono', monospace",
          fontSize: 12,
          color: "#5f6368",
          background: "#f8f9fb",
          padding: "2px 7px",
          borderRadius: 4,
          border: "1px solid #e8eaed",
          width: 160,
          flexShrink: 0,
        }}
      >
        {src}
      </span>

      {/* Arrow */}
      <span style={{ color: "#1a73e8", fontSize: 16, flexShrink: 0 }}>→</span>

      {/* Target field */}
      <span
        style={{
          fontFamily: "'SF Mono', monospace",
          fontSize: 12,
          color: "#1a73e8",
          background: "#e8f0fe",
          padding: "2px 7px",
          borderRadius: 4,
          width: 150,
          flexShrink: 0,
        }}
      >
        {dst}
      </span>

      {/* Confidence bar */}
      <div style={{ flex: 1, height: 4, background: "#f1f3f5", borderRadius: 2 }}>
        <div
          style={{
            width: `${barWidth}%`,
            height: "100%",
            background: conf >= 95 ? "#1e8e3e" : conf >= 85 ? "#1a73e8" : "#e8710a",
            borderRadius: 2,
            transition: "none",
          }}
        />
      </div>

      <span style={{ fontSize: 11, color: "#9aa0a6", width: 32, textAlign: "right" }}>
        {conf}%
      </span>
    </div>
  );
};

export const ImportScene: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Shell enters first
  const shellEnter = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 30 });

  // Step indicator progress (show step 1 → step 2 → step 3)
  const activeStep = frame < 100 ? 0 : frame < 220 ? 1 : 2;

  // Heading label
  const headingOpacity = interpolate(frame, [10, 30], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Show mapping view after files loaded
  const mappingOpacity = interpolate(frame, [210, 235], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const STEPS = ["Upload", "Review & Fix", "Column Mapping", "Export"];

  return (
    <AbsoluteFill>
      <Bg variant="default" />
      <Glow x={0.8} y={0.2} color={COLORS.primary} size={500} opacity={0.12} />

      {/* Scene headline (outside shell) */}
      <div
        style={{
          position: "absolute",
          top: 52,
          left: "50%",
          transform: "translateX(-50%)",
          textAlign: "center",
          opacity: headingOpacity,
          zIndex: 20,
        }}
      >
        <div style={{ fontFamily: FONT, fontSize: 15, color: COLORS.accent, fontWeight: 600, letterSpacing: 2, textTransform: "uppercase", marginBottom: 6 }}>
          {COPY.import.badge}
        </div>
        <div style={{ fontFamily: FONT, fontSize: 48, fontWeight: 800, color: COLORS.text, letterSpacing: -1.5 }}>
          {COPY.import.heading}
        </div>
        <div style={{ fontFamily: FONT, fontSize: 20, color: COLORS.text2, marginTop: 6 }}>
          {COPY.import.sub}
        </div>
      </div>

      {/* App shell */}
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "52%",
          transform: `translate(-50%, -50%) scale(${0.5 + 0.5 * shellEnter})`,
          opacity: shellEnter,
          width: 1420,
          height: 680,
        }}
      >
        <AppShell activeTab="Import Pipeline">
          {/* Content area */}
          <div style={{ padding: "20px 24px", fontFamily: FONT, height: "100%", overflowY: "hidden" }}>

            {/* Step breadcrumb */}
            <div style={{ display: "flex", alignItems: "center", gap: 0, marginBottom: 20 }}>
              {STEPS.map((step, i) => (
                <React.Fragment key={step}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 6,
                      fontSize: 13,
                      fontWeight: i === activeStep ? 600 : 400,
                      color:
                        i < activeStep ? "#1e8e3e" :
                        i === activeStep ? "#1a1d21" :
                        "#9aa0a6",
                      padding: "4px 10px",
                      borderRadius: 20,
                      background: i === activeStep ? "#e8f0fe" : "transparent",
                    }}
                  >
                    <span
                      style={{
                        width: 20,
                        height: 20,
                        borderRadius: "50%",
                        display: "inline-flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 11,
                        fontWeight: 700,
                        background:
                          i < activeStep ? "#1e8e3e" :
                          i === activeStep ? "#1a73e8" :
                          "#e8eaed",
                        color: i <= activeStep ? "#fff" : "#9aa0a6",
                      }}
                    >
                      {i < activeStep ? "✓" : i + 1}
                    </span>
                    {step}
                  </div>
                  {i < STEPS.length - 1 && (
                    <div style={{ width: 24, height: 1, background: "#e8eaed", flexShrink: 0 }} />
                  )}
                </React.Fragment>
              ))}
            </div>

            {/* Upload panel (shown first) */}
            {frame < 220 && (
              <div>
                {/* Drop zone */}
                {frame < 45 && (
                  <div
                    style={{
                      border: "2px dashed #d2e3fc",
                      borderRadius: 12,
                      padding: "32px 24px",
                      textAlign: "center",
                      background: "#f8fbff",
                      marginBottom: 16,
                    }}
                  >
                    <div style={{ fontSize: 32, marginBottom: 8 }}>☁</div>
                    <div style={{ fontSize: 14, fontWeight: 600, color: "#1a73e8" }}>
                      Drop files here or click to upload
                    </div>
                    <div style={{ fontSize: 12, color: "#9aa0a6", marginTop: 4 }}>
                      CSV, Excel, PDF — all supported
                    </div>
                  </div>
                )}

                {/* Detected files */}
                <div>
                  {FILES.map((file, i) => (
                    <FileChip key={file.name} {...file} delay={40 + i * 28} />
                  ))}
                </div>
              </div>
            )}

            {/* Mapping panel (shown later) */}
            <Sequence from={220} layout="none">
              <div style={{ opacity: mappingOpacity }}>
                <div
                  style={{
                    fontSize: 15,
                    fontWeight: 700,
                    color: "#1a1d21",
                    marginBottom: 4,
                  }}
                >
                  {COPY.import.mapping.heading}
                  <span style={{ fontSize: 12, color: "#5f6368", fontWeight: 400, marginLeft: 8 }}>
                    clinic_1_labs.csv → Labs Data
                  </span>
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
                      padding: "8px 12px",
                      background: "#f8f9fb",
                      borderBottom: "1px solid #e8eaed",
                      fontSize: 11,
                      fontWeight: 600,
                      color: "#9aa0a6",
                      textTransform: "uppercase",
                      letterSpacing: 0.5,
                      gap: 8,
                    }}
                  >
                    <span style={{ width: 160 }}>Source Column</span>
                    <span style={{ width: 16 }} />
                    <span style={{ width: 150 }}>Target Field</span>
                    <span style={{ flex: 1 }}>Confidence</span>
                  </div>

                  {PAIRS.map((pair, i) => (
                    <MappingRow key={pair.src} {...pair} delay={i * 18} />
                  ))}
                </div>
              </div>
            </Sequence>
          </div>
        </AppShell>
      </div>
    </AbsoluteFill>
  );
};
