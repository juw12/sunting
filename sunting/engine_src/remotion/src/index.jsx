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
  titleDesign: "rise",
  captionDesign: "pop",
  ink: "#111111",
  titles: [{ at: 0.2, dur: 3.2, text: "SAMPLE TITLE", sub: "SUB LINE", card: false }],
  captions: [],
};

const shadow = "0 2px 4px rgba(0,0,0,0.55), 0 0 22px rgba(0,0,0,0.45)";
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" };

// "DAY 12" on a card is split so the number can roll up from the one before it (engines.py: counted)
const counted = (item) => {
  const found = item.card ? /^(.*\D)(\d{1,4})$/.exec(item.text) : null;
  return found && Number(found[2]) > 0 ? { lead: found[1].trim(), number: Number(found[2]) } : null;
};

// seconds per typed letter, the same rule as engines.py: type_step
const typeStep = (text) => Math.min(0.045, 0.9 / Math.max(1, text.length));

const Roll = ({ number, from }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const turn = spring({ frame: frame - from, fps, config: { damping: 16, mass: 0.7 }, durationInFrames: 14 });
  return (
    <span style={{ display: "inline-block", position: "relative", overflow: "hidden", verticalAlign: "top" }}>
      <span style={{ display: "inline-block", transform: `translateY(${(1 - turn) * 112}%)` }}>{number}</span>
      <span style={{ position: "absolute", left: 0, right: 0, top: 0, textAlign: "center", transform: `translateY(${-turn * 112}%)` }}>
        {number - 1}
      </span>
    </span>
  );
};

// The words of a title, each rising out of its own mask; on a card the last one is the rolling number.
const Words = ({ item, every }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const count = counted(item);
  const words = (count ? count.lead : item.text).split(/\s+/).filter(Boolean);
  const parts = count ? [...words, null] : words;
  return parts.map((word, index) => {
    const rise = spring({ frame: frame - index * every, fps, config: { damping: 18, mass: 0.6 }, durationInFrames: 12 });
    return (
      <span key={index} style={{ display: "inline-block", overflow: "hidden", padding: "0 0.12em", verticalAlign: "top" }}>
        <span style={{ display: "inline-block", transform: `translateY(${(1 - rise) * 110}%)`, opacity: Math.min(1, rise * 2) }}>
          {word === null ? <Roll number={count.number} from={index * every + 9} /> : word}
        </span>
      </span>
    );
  });
};

// Rise: the words come up one by one over a line of the accent colour.
const Rise = ({ item, spec, size, unit }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const bar = spring({ frame: frame - 4, fps, config: { damping: 200 }, durationInFrames: 14 });
  const sub = interpolate(frame, [8, 16], [0, 1], clamp);
  return (
    <>
      <div style={{ fontSize: size, lineHeight: 1.05, letterSpacing: "0.01em", textShadow: shadow }}>
        <Words item={item} every={2} />
      </div>
      <div style={{ height: Math.max(3, unit * 0.007), width: size * 1.6 * bar, background: spec.accent, margin: `${size * 0.16}px auto 0`, borderRadius: 99 }} />
      {item.sub ? (
        <div style={{ marginTop: size * 0.18, fontSize: unit * 0.042, color: spec.accent, letterSpacing: "0.12em", opacity: sub, textShadow: shadow }}>
          {item.sub}
        </div>
      ) : null}
    </>
  );
};

// Plate: a plate of the accent colour wipes in from the left, the words rise on it, the sub line follows as a dark tag.
const Plate = ({ item, spec, size, unit }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const wipe = spring({ frame, fps, config: { damping: 200 }, durationInFrames: 9 });
  const tag = spring({ frame: frame - 9, fps, config: { damping: 200 }, durationInFrames: 9 });
  return (
    <>
      <div style={{ display: "inline-block", position: "relative", padding: `${size * 0.14}px ${size * 0.2}px`, fontSize: size, lineHeight: 1.05 }}>
        <div style={{ position: "absolute", inset: 0, background: spec.accent, transformOrigin: "0 50%", transform: `scaleX(${wipe})` }} />
        <div style={{ position: "relative", color: spec.ink || "#111111" }}>
          <Words item={{ ...item }} every={2} />
        </div>
      </div>
      {item.sub ? (
        <div style={{ marginTop: size * 0.14 }}>
          <span
            style={{
              display: "inline-block",
              padding: `${unit * 0.012}px ${unit * 0.028}px`,
              background: "rgba(0,0,0,0.66)",
              fontSize: unit * 0.04,
              letterSpacing: "0.12em",
              clipPath: `inset(0 ${(1 - tag) * 100}% 0 0)`,
            }}
          >
            {item.sub}
          </span>
        </div>
      ) : null}
    </>
  );
};

// Typed: letter by letter with a cursor of the accent colour, which blinks once the line is written.
const Typed = ({ item, spec, size, unit }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const typed = Math.min(item.text.length, Math.floor(frame / fps / typeStep(item.text)) + 1);
  const doneAt = Math.ceil(item.text.length * typeStep(item.text) * fps);
  const lit = frame < doneAt || Math.floor(((frame - doneAt) / fps) * 2.5) % 2 === 0;
  const sub = interpolate(frame, [doneAt, doneAt + 7], [0, 1], clamp);
  return (
    <>
      <div style={{ fontSize: size, lineHeight: 1.05, letterSpacing: "0.01em", textShadow: shadow, whiteSpace: "pre-wrap" }}>
        {item.text.slice(0, typed)}
        <span style={{ display: "inline-block", width: size * 0.09, height: size * 0.8, marginLeft: size * 0.07, background: spec.accent, opacity: lit ? 1 : 0, transform: `translateY(${size * 0.1}px)` }} />
      </div>
      {item.sub ? (
        <div style={{ marginTop: size * 0.2, fontSize: unit * 0.042, color: spec.accent, letterSpacing: "0.12em", opacity: sub, textShadow: shadow }}>
          {item.sub}
        </div>
      ) : null}
    </>
  );
};

const DESIGNS = { rise: Rise, block: Plate, type: Typed };

const Title = ({ item, spec, frames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const unit = Math.min(width, height);
  const size = unit * 0.13 * spec.titleSize;
  const leave = interpolate(frame, [frames - 6, frames - 1], [1, 0], clamp);
  const Design = DESIGNS[spec.titleDesign] || Rise;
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
        <Design item={item} spec={spec} size={size} unit={unit} />
      </div>
    </AbsoluteFill>
  );
};

const Caption = ({ item, spec }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const unit = Math.min(width, height);
  const pop = spring({ frame, fps, config: { damping: 14, mass: 0.5 }, durationInFrames: 8 });
  // the word being said: the last one whose time has come (times are seconds from the caption's start)
  const words = spec.captionDesign === "word" && item.words && item.words.length > 1 ? item.words : null;
  const now = frame / fps + 1e-4;
  const said = words ? words.reduce((last, word, index) => (now >= word[0] ? index : last), 0) : -1;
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
        {words
          ? words.map((word, index) => {
              const lift = index === said ? spring({ frame: frame - Math.round(word[0] * fps), fps, config: { damping: 12, mass: 0.4 }, durationInFrames: 6 }) : 0;
              return (
                <span key={index} style={{ display: "inline-block", margin: "0 0.14em", color: index === said ? spec.accent : spec.color, transform: `scale(${1 + 0.08 * lift})` }}>
                  {word[1]}
                </span>
              );
            })
          : item.text}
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
