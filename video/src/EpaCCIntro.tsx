// epaCC Product Intro — Main Composition
import React from "react";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";

import { HookScene } from "./scenes/HookScene";
import { LogoScene } from "./scenes/LogoScene";
import { ImportScene } from "./scenes/ImportScene";
import { FlagScene } from "./scenes/FlagScene";
import { AnalyticsScene } from "./scenes/AnalyticsScene";
import { CTAScene } from "./scenes/CTAScene";

const OVERLAP = 20;

const DURATIONS = {
  hook: 255,
  logo: 120,   // trimmed — was 210
  import: 390,
  normalize: 345,
  analytics: 270,
  cta: 285,
};

// Total: 1665 raw − 5 × 20 overlap = 1565 frames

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
