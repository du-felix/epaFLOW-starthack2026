import "./index.css";
import { Composition } from "remotion";
import { EpaCCIntro } from "./EpaCCIntro";
import { VIDEO } from "./config";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="EpaCCIntro"
        component={EpaCCIntro}
        durationInFrames={VIDEO.durationInFrames}
        fps={VIDEO.fps}
        width={VIDEO.width}
        height={VIDEO.height}
      />
    </>
  );
};
