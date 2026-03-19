// Generic fade + slide-up reveal driven by frame offset
import React from "react";
import { useCurrentFrame, interpolate, Easing } from "remotion";

interface FadeInProps {
  delay?: number; // frames to wait before starting
  duration?: number; // frames for the fade
  translateY?: number; // initial offset px (slides up to 0)
  children: React.ReactNode;
  style?: React.CSSProperties;
}

export const FadeIn: React.FC<FadeInProps> = ({
  delay = 0,
  duration = 20,
  translateY = 24,
  children,
  style,
}) => {
  const frame = useCurrentFrame();

  const progress = interpolate(frame, [delay, delay + duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  return (
    <div
      style={{
        opacity: progress,
        transform: `translateY(${(1 - progress) * translateY}px)`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

// Scale-in entrance
interface ScaleInProps {
  delay?: number;
  duration?: number;
  children: React.ReactNode;
  style?: React.CSSProperties;
}

export const ScaleIn: React.FC<ScaleInProps> = ({
  delay = 0,
  duration = 20,
  children,
  style,
}) => {
  const frame = useCurrentFrame();

  const progress = interpolate(frame, [delay, delay + duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.back(1.4)),
  });

  return (
    <div
      style={{
        opacity: progress,
        transform: `scale(${0.85 + 0.15 * progress})`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};
