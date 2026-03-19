// Reusable dark gradient background with subtle grid
import React from "react";
import { AbsoluteFill } from "remotion";
import { COLORS } from "./tokens";

interface BgProps {
  variant?: "default" | "blue" | "dark";
}

export const Bg: React.FC<BgProps> = ({ variant = "default" }) => {
  const gradients: Record<string, string> = {
    default:
      "radial-gradient(ellipse 120% 80% at 50% -10%, #0f2040 0%, #0a0f1a 60%)",
    blue: "radial-gradient(ellipse 120% 80% at 50% -10%, #0a2850 0%, #0a0f1a 60%)",
    dark: "radial-gradient(ellipse 120% 80% at 50% 50%, #111827 0%, #060810 100%)",
  };

  return (
    <AbsoluteFill style={{ background: gradients[variant] }}>
      {/* Subtle dot grid */}
      <AbsoluteFill
        style={{
          backgroundImage: `radial-gradient(circle, rgba(255,255,255,0.04) 1px, transparent 1px)`,
          backgroundSize: "48px 48px",
          backgroundPosition: "24px 24px",
        }}
      />
      {/* Vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 100% 100% at 50% 50%, transparent 40%, rgba(0,0,0,0.6) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

// Accent glow blob — use as decorative element
interface GlowProps {
  x?: number; // 0–1
  y?: number; // 0–1
  color?: string;
  size?: number; // px
  opacity?: number;
}

export const Glow: React.FC<GlowProps> = ({
  x = 0.5,
  y = 0.3,
  color = COLORS.primary,
  size = 600,
  opacity = 0.15,
}) => {
  return (
    <div
      style={{
        position: "absolute",
        left: `${x * 100}%`,
        top: `${y * 100}%`,
        width: size,
        height: size,
        transform: "translate(-50%, -50%)",
        borderRadius: "50%",
        background: color,
        filter: `blur(${size * 0.35}px)`,
        opacity,
        pointerEvents: "none",
      }}
    />
  );
};
