// Sunting title layer for Remotion: a transparent video with the titles and captions of one edit.
// Sunting writes the edit as props (see engines.py: spec) and overlays the result with ffmpeg.
import React from "react";
import {
  AbsoluteFill,
  Composition,
  Sequence,
  interpolate,
  registerRoot,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const sample = {
  width: 1080,
  height: 1920,
  fps: 25,
  seconds: 4,
  font: "Bahnschrift",
  color: "#FFFFFF",
  accent: "#F2B34A",
  titleSize: 1,
  titles: [{ at: 0.2, dur: 3.2, text: "SAMPLE TITLE", sub: "SUB LINE", card: false }],
  captions: [],
};

const shadow = "0 2px 4px rgba(0,0,0,0.55), 0 0 22px rgba(0,0,0,0.45)";

const Title = ({ item, spec, frames }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const unit = Math.min(width, height);
  const size = unit * 0.13 * spec.titleSize;
  const words = item.text.split(/\s+/).filter(Boolean);
  const leave = interpolate(frame, [frames - 6, frames - 1], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bar = spring({ frame: frame - 4, fps, config: { damping: 200 }, durationInFrames: 14 });
  const sub = interpolate(frame, [8, 16], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: leave }}>
      <div
        style={{
          position: "absolute",
          top: height * 0.46,
          transform: "translateY(-50%)",
          width: width * 0.86,
          textAlign: "center",
          fontFamily: spec.font + ", 'Segoe UI', sans-serif",
          fontWeight: 700,
          color: spec.color,
        }}
      >
        <div style={{ fontSize: size, lineHeight: 1.05, letterSpacing: "0.01em", textShadow: shadow }}>
          {words.map((word, index) => {
            const rise = spring({ frame: frame - index * 2, fps, config: { damping: 18, mass: 0.6 }, durationInFrames: 12 });
            return (
              <span key={index} style={{ display: "inline-block", overflow: "hidden", padding: "0 0.12em", verticalAlign: "top" }}>
                <span style={{ display: "inline-block", transform: `translateY(${(1 - rise) * 110}%)`, opacity: Math.min(1, rise * 2) }}>
                  {word}
                </span>
              </span>
            );
          })}
        </div>
        <div
          style={{
            height: Math.max(3, unit * 0.007),
            width: size * 1.6 * bar,
            background: spec.accent,
            margin: `${size * 0.16}px auto 0`,
            borderRadius: 99,
          }}
        />
        {item.sub ? (
          <div style={{ marginTop: size * 0.18, fontSize: unit * 0.042, color: spec.accent, letterSpacing: "0.12em", opacity: sub, textShadow: shadow }}>
            {item.sub}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

const Caption = ({ item, spec }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const unit = Math.min(width, height);
  const pop = spring({ frame, fps, config: { damping: 14, mass: 0.5 }, durationInFrames: 8 });
  return (
    <AbsoluteFill style={{ alignItems: "center" }}>
      <div
        style={{
          position: "absolute",
          bottom: height * (height > width ? 0.2 : 0.09),
          width: width * 0.86,
          textAlign: "center",
          fontFamily: spec.font + ", 'Segoe UI', sans-serif",
          fontWeight: 700,
          fontSize: unit * 0.068,
          color: spec.color,
          textShadow: shadow,
          transform: `scale(${0.9 + 0.1 * pop})`,
          opacity: Math.min(1, pop * 1.6),
        }}
      >
        {item.text}
      </div>
    </AbsoluteFill>
  );
};

const Overlay = (spec) => {
  const { fps } = useVideoConfig();
  const span = (item) => Math.max(2, Math.round(item.dur * fps));
  return (
    <AbsoluteFill>
      {spec.captions.map((item, index) => (
        <Sequence key={"c" + index} from={Math.round(item.at * fps)} durationInFrames={span(item)}>
          <Caption item={item} spec={spec} />
        </Sequence>
      ))}
      {spec.titles.map((item, index) => (
        <Sequence key={"t" + index} from={Math.round(item.at * fps)} durationInFrames={span(item)}>
          <Title item={item} spec={spec} frames={span(item)} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

const Root = () => (
  <Composition
    id="Overlay"
    component={Overlay}
    width={sample.width}
    height={sample.height}
    fps={sample.fps}
    durationInFrames={100}
    defaultProps={sample}
    calculateMetadata={({ props }) => ({
      width: props.width,
      height: props.height,
      fps: props.fps,
      durationInFrames: Math.max(1, Math.round(props.seconds * props.fps)),
    })}
  />
);

registerRoot(Root);
