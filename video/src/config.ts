// ─────────────────────────────────────────────────────────────────────────────
// epaCC Product Intro — Video Configuration
// Edit scene copy, timing, and demo data here without touching scene code.
// ─────────────────────────────────────────────────────────────────────────────

export const VIDEO = {
  fps: 55,
  width: 1920,
  height: 1080,
  durationInFrames: 1565, // ~28 seconds at 55fps
};

// ── Scene timing (start frame) ───────────────────────────────────────────────
export const SCENES = {
  hook: { start: 0, duration: 240 }, // 0–8 s
  logo: { start: 240, duration: 195 }, // 8–14.5 s
  import: { start: 435, duration: 375 }, // 14.5–27 s
  normalize: { start: 810, duration: 330 }, // 27–38 s
  ai: { start: 1140, duration: 300 }, // 38–48 s
  analytics: { start: 1440, duration: 255 }, // 48–56.5 s
  cta: { start: 1695, duration: 255 }, // 56.5–65 s
};

// ── Brand colors (mirrored from App.css) ─────────────────────────────────────
export const COLORS = {
  bg: "#0a0f1a",
  bgAlt: "#0d1520",
  sidebar: "#1b1f23",
  primary: "#1a73e8",
  primaryLight: "#4a8fef",
  green: "#1e8e3e",
  greenLight: "#34a853",
  red: "#d93025",
  orange: "#e8710a",
  surface: "rgba(255,255,255,0.05)",
  surfaceBright: "rgba(255,255,255,0.08)",
  border: "rgba(255,255,255,0.09)",
  text: "#ffffff",
  text2: "#c9d1d9",
  text3: "#8b949e",
  accent: "#58a6ff",
};

// ── Typography ────────────────────────────────────────────────────────────────
export const FONT =
  "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif";

// ── Scene copy ────────────────────────────────────────────────────────────────
export const COPY = {
  hook: {
    lines: [
      "Every clinic.",
      "Different formats.",
      "Inconsistent columns.",
      "Manual cleanup. Every time.",
    ],
    punchline: "There has to be a better way.",
  },
  logo: {
    wordmark: "epaCC",
    tagline: "Smart Health Data Mapping",
    sub: "Intelligent ETL for the epaCC standard",
  },
  import: {
    heading: "Import Any Format",
    sub: "Drop CSV, Excel, or PDF — epaCC detects the rest",
    badge: "Auto-detection",
    files: [
      { name: "clinic_1_labs.csv", table: "Labs Data", clinic: "Clinic 1", rows: 1247 },
      { name: "epaAC-Data-2.csv", table: "epaAC Assessment", clinic: "Clinic 2", rows: 607 },
      { name: "medication_inpatient.csv", table: "Medication", clinic: "Clinic 3", rows: 3840 },
      { name: "device_motion_fall.csv", table: "Device Motion", clinic: "Clinic 4", rows: 24000 },
    ],
    mapping: {
      heading: "Column Mapping",
      pairs: [
        { src: "FallID", dst: "case_id", conf: 100 },
        { src: "GebDat", dst: "birth_date", conf: 98 },
        { src: "Na_mmol/L", dst: "sodium_mmol_l", conf: 97 },
        { src: "Einschätzungstyp", dst: "e0i001", conf: 94 },
        { src: "Körpergewicht", dst: "e0i014", conf: 99 },
      ],
    },
  },
  normalize: {
    heading: "Normalize & Flag",
    sub: "847 rows processed — 23 issues auto-detected and flagged",
    rows: [
      { id: "CASE-0198", field: "sodium_mmol_l", val: "142", status: "clean" },
      { id: "CASE-0199", field: "birth_date", val: "32.13.1987", status: "error", note: "Invalid date" },
      { id: "CASE-0200", field: "creatinine_mg_dl", val: "-0.3", status: "error", note: "Negative lab value" },
      { id: "CASE-0201", field: "case_id", val: "CASE-0201", status: "clean" },
      { id: "CASE-0202", field: "hemoglobin_g_dl", val: "12.4", status: "clean" },
      { id: "CASE-0203", field: "discharge_date", val: "unknow", status: "warning", note: "Null-like value" },
      { id: "CASE-0204", field: "sodium_mmol_l", val: "138", status: "clean" },
    ],
    stats: { total: 847, clean: 824, errors: 18, warnings: 5 },
  },
  ai: {
    heading: "AI-Powered Insights",
    sub: "Local LLM extracts structured data from free-text nursing notes",
    note: "Patient klagte über Schmerzen (NRS 6/10). Mobilisation mit Rollator möglich. Bewusstsein klar, orientiert. RR 135/85 mmHg, Puls 78/min, SpO₂ 97 %. Sturzereignis gestern Abend dokumentiert.",
    extracted: [
      { label: "Pain Score", value: "6 / 10 NRS", color: "#e8710a" },
      { label: "Mobility", value: "Rollator-assisted", color: "#1a73e8" },
      { label: "Consciousness", value: "Alert, oriented", color: "#1e8e3e" },
      { label: "Vitals", value: "RR 135/85 · HR 78 · SpO₂ 97%", color: "#1a73e8" },
      { label: "Fall Risk", value: "HIGH — recent fall", color: "#d93025" },
    ],
    badge: "DeepSeek R1 · Runs fully offline",
  },
  analytics: {
    heading: "Full Visibility",
    sub: "Every import tracked. Every clinic visible.",
    kpis: [
      { label: "Total Cases", value: "1,247", delta: "+12% this week", color: "#1a73e8" },
      { label: "Clean Rate", value: "98.2%", delta: "↑ 1.4 pts", color: "#1e8e3e" },
      { label: "Clinics Connected", value: "4", delta: "All active", color: "#58a6ff" },
      { label: "Data Types", value: "7", delta: "Labs · AC · Med · Device…", color: "#e8710a" },
    ],
  },
  cta: {
    headline: "From chaos to clean data.",
    sub: "One platform. Every clinic. Zero guesswork.",
    wordmark: "epaCC",
    tagline: "Smart Health Data Mapping",
    footer: "START Hack 2026  ·  epaCC Challenge",
  },
};

// ── Demo data for animated counters ──────────────────────────────────────────
export const DEMO = {
  totalCases: 1247,
  cleanRate: 98.2,
  clinics: 4,
  dataTypes: 7,
};
