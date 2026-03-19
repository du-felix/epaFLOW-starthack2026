// epaCC Product Intro — Main Composition
// 7 scenes stitched with TransitionSeries cross-fades
import React from "react";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";

import { HookScene } from "./scenes/HookScene";
import { LogoScene } from "./scenes/LogoScene";
import { ImportScene } from "./scenes/ImportScene";
import { FlagScene } from "./scenes/FlagScene";
import { AIScene } from "./scenes/AIScene";
import { AnalyticsScene } from "./scenes/AnalyticsScene";
import { CTAScene } from "./scenes/CTAScene";

// Each scene's raw duration in frames (30 fps)
// Transitions overlap by OVERLAP frames, reducing total
const OVERLAP = 20;

const DURATIONS = {
  hook: 255,        // ~8.5 s
  logo: 210,        // ~7 s
  import: 390,      // ~13 s
  normalize: 345,   // ~11.5 s
  ai: 315,          // ~10.5 s
  analytics: 270,   // ~9 s
  cta: 285,         // ~9.5 s
};

// Total: 2070 raw − 6 × 20 overlap = 1950 frames (65 s)

const transition = linearTiming({ durationInFrames: OVERLAP });

export const EpaCCIntro: React.FC = () => {
  return (
    <TransitionSeries>
      <TransitionSeries.Sequence durationInFrames={DURATIONS.hook}>
        <HookScene />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition presentation={fade()} timing={transition} />

      <TransitionSeries.Sequence durationInFrames={DURATIONS.logo}>
        <LogoScene />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition presentation={fade()} timing={transition} />

      <TransitionSeries.Sequence durationInFrames={DURATIONS.import}>
        <ImportScene />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition presentation={fade()} timing={transition} />

      <TransitionSeries.Sequence durationInFrames={DURATIONS.normalize}>
        <FlagScene />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition presentation={fade()} timing={transition} />

      <TransitionSeries.Sequence durationInFrames={DURATIONS.ai}>
        <AIScene />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition presentation={fade()} timing={transition} />

      <TransitionSeries.Sequence durationInFrames={DURATIONS.analytics}>
        <AnalyticsScene />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition presentation={fade()} timing={transition} />

      <TransitionSeries.Sequence durationInFrames={DURATIONS.cta}>
        <CTAScene />
      </TransitionSeries.Sequence>
    </TransitionSeries>
  );
};
