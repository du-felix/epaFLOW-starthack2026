// Recreates the epaCC app shell (sidebar + content) for video scenes
import React from "react";
import { COLORS, FONT } from "./tokens";

const NAV_ITEMS = [
  { label: "Import Pipeline", icon: "⬆", active: false },
  { label: "Normalize & Flag", icon: "✦", active: false },
  { label: "Column Mapping", icon: "⇄", active: false },
  { label: "Pipeline & Tests", icon: "▷", active: false },
  { label: "Validation", icon: "✓", active: false },
  { label: "LLM Insights", icon: "✧", active: false },
  { label: "Analytics", icon: "◈", active: false },
];

interface AppShellProps {
  activeTab?: string;
  children?: React.ReactNode;
  opacity?: number;
}

export const AppShell: React.FC<AppShellProps> = ({
  activeTab,
  children,
  opacity = 1,
}) => {
  return (
    <div
      style={{
        display: "flex",
        width: "100%",
        height: "100%",
        fontFamily: FONT,
        opacity,
        borderRadius: 12,
        overflow: "hidden",
        boxShadow:
          "0 32px 80px rgba(0,0,0,0.6), 0 0 0 1px rgba(255,255,255,0.07)",
      }}
    >
      {/* ── Sidebar ─────────────────────────────────────────── */}
      <div
        style={{
          width: 220,
          flexShrink: 0,
          background: COLORS.sidebar,
          display: "flex",
          flexDirection: "column",
          padding: "20px 0",
          borderRight: `1px solid rgba(255,255,255,0.06)`,
        }}
      >
        {/* Brand */}
        <div style={{ padding: "0 18px 20px" }}>
          <div
            style={{
              fontSize: 22,
              fontWeight: 700,
              letterSpacing: -0.5,
              lineHeight: 1,
            }}
          >
            <span style={{ color: "#c9d1d9" }}>epa</span>
            <span style={{ color: "#58a6ff" }}>CC</span>
          </div>
          <div
            style={{
              fontSize: 10,
              color: "#8b949e",
              marginTop: 3,
              letterSpacing: 0.3,
            }}
          >
            Smart Health Data Mapping
          </div>
        </div>

        {/* Section label */}
        <div
          style={{
            fontSize: 10,
            color: "#444d56",
            fontWeight: 600,
            letterSpacing: 1,
            textTransform: "uppercase",
            padding: "0 18px 8px",
          }}
        >
          Workflow
        </div>

        {/* Nav items */}
        {NAV_ITEMS.map((item) => {
          const isActive = item.label === activeTab;
          return (
            <div
              key={item.label}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "7px 18px",
                fontSize: 13,
                color: isActive ? "#e6edf3" : "#8b949e",
                background: isActive
                  ? "rgba(88,166,255,0.12)"
                  : "transparent",
                borderLeft: isActive
                  ? `2px solid ${COLORS.accent}`
                  : "2px solid transparent",
                cursor: "pointer",
                userSelect: "none",
              }}
            >
              <span style={{ fontSize: 11, opacity: 0.8 }}>{item.icon}</span>
              {item.label}
            </div>
          );
        })}

        {/* Status dot */}
        <div
          style={{
            marginTop: "auto",
            padding: "12px 18px 0",
            display: "flex",
            alignItems: "center",
            gap: 6,
            fontSize: 11,
            color: "#3fb950",
          }}
        >
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              background: "#3fb950",
              display: "inline-block",
              boxShadow: "0 0 6px #3fb950",
            }}
          />
          Backend connected
        </div>
      </div>

      {/* ── Content ─────────────────────────────────────────── */}
      <div
        style={{
          flex: 1,
          background: "#f8f9fb",
          overflow: "hidden",
          position: "relative",
        }}
      >
        {children}
      </div>
    </div>
  );
};
