import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

/**
 * Section 5 has no screen recording: the numbers come from the README and the telemetry log.
 * Beats follow the narration (seconds on the section clock):
 *   0.0  100-trip benchmark corpus
 *   7.0  compiled in 192 s, 100% schema conformance
 *  14.6  total $0.32, $0.0032 per trip
 *  19.0  476 calls, $1.02 of the $10 budget (see README for final numbers)
 *  28.8  every call logged in the committed telemetry traces
 *  33.8  closing title
 */
const font = 'system-ui, -apple-system, "Segoe UI", sans-serif';
const ACCENT = '#38bdf8';
const GOOD = '#34d399';
const BACKDROP = 'radial-gradient(circle at 50% 40%, #16233f 0%, #0b1220 70%)';

type Beat = {a: number; b: number};
const BEATS: Record<string, Beat> = {
  corpus: {a: 0.0, b: 7.0},
  speed: {a: 7.0, b: 14.6},
  cost: {a: 14.6, b: 19.0},
  budget: {a: 19.0, b: 28.8},
  trace: {a: 28.8, b: 33.8},
  close: {a: 33.8, b: 40},
};

const useBeat = (beat: Beat) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const inP = interpolate(t, [beat.a, beat.a + 0.45], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const outP = interpolate(t, [beat.b - 0.35, beat.b], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return {t, opacity: Math.min(inP, outP), lift: (1 - inP) * 24, active: t >= beat.a && t < beat.b};
};

const Big: React.FC<{text: string; sub?: string; color?: string}> = ({text, sub, color}) => (
  <div style={{textAlign: 'center'}}>
    <div style={{fontSize: 220, fontWeight: 800, color: color ?? 'white', lineHeight: 1}}>{text}</div>
    {sub ? <div style={{fontSize: 48, marginTop: 20, opacity: 0.8}}>{sub}</div> : null}
  </div>
);

const Stage: React.FC<{beat: Beat; children: React.ReactNode}> = ({beat, children}) => {
  const {opacity, lift, active} = useBeat(beat);
  if (!active) return null;
  return (
    <AbsoluteFill
      style={{
        justifyContent: 'center',
        alignItems: 'center',
        opacity,
        transform: `translateY(${lift}px)`,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

const Eyebrow: React.FC<{text: string}> = ({text}) => (
  <div
    style={{
      fontSize: 30,
      letterSpacing: 6,
      textTransform: 'uppercase',
      color: ACCENT,
      marginBottom: 30,
      textAlign: 'center',
    }}
  >
    {text}
  </div>
);

const ClosingContent: React.FC = () => (
  <div style={{textAlign: 'center'}}>
    <div style={{fontSize: 190, fontWeight: 800}}>Finna</div>
    <div style={{fontSize: 50, marginTop: 8, opacity: 0.9}}>
      Zero-bloat, deterministic, spatial compilation
    </div>
    <div style={{fontSize: 40, marginTop: 30, color: ACCENT}}>Powered by Muse Ember</div>
  </div>
);

/** The closing screen, reused as the opening title: fully visible from frame 0, fades out at the end. */
export const ClosingScreen: React.FC = () => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const op = interpolate(frame, [durationInFrames - 10, durationInFrames], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill
      style={{
        fontFamily: font,
        color: 'white',
        background: BACKDROP,
        justifyContent: 'center',
        alignItems: 'center',
        opacity: op,
      }}
    >
      <ClosingContent />
    </AbsoluteFill>
  );
};

export const ScaleStats: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const budgetFill = interpolate(t, [20.5, 23.5], [0, 1.02 / 10], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const noteOp = interpolate(t, [21.5, 22.2, 28.2, 28.8], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const count = (to: number, a: number, dur: number) =>
    Math.round(
      interpolate(t, [a, a + dur], [0, to], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
        easing: Easing.out(Easing.cubic),
      }),
    );
  return (
    <AbsoluteFill style={{fontFamily: font, color: 'white', background: BACKDROP}}>
      <Stage beat={BEATS.corpus}>
        <div>
          <Eyebrow text="Unit economics at scale" />
          <Big text={`${count(100, 0.3, 1.6)} trips`} sub="One diverse benchmark corpus, compiled cold" />
        </div>
      </Stage>
      <Stage beat={BEATS.speed}>
        <div style={{display: 'flex', gap: 140}}>
          <Big text="192 s" sub="all 100 trips" />
          <Big text="100%" sub="schema conformance" color={GOOD} />
        </div>
      </Stage>
      <Stage beat={BEATS.cost}>
        <div style={{display: 'flex', gap: 140}}>
          <Big text="$0.32" sub="total, 100 trips" color={GOOD} />
          <Big text="$0.0032" sub="per trip" />
        </div>
      </Stage>
      <Stage beat={BEATS.budget}>
        <div style={{width: 1300}}>
          <Eyebrow text="Whole build, traced" />
          <div style={{display: 'flex', justifyContent: 'center', gap: 120}}>
            <Big text={`${count(476, 19.4, 1.8)}`} sub="Ember calls" />
            <Big text={`$${(count(102, 19.4, 1.8) / 100).toFixed(2)}`} sub="of the $10 budget" color={GOOD} />
          </div>
          <div
            style={{
              marginTop: 56,
              height: 26,
              borderRadius: 13,
              background: 'rgba(255,255,255,0.14)',
              overflow: 'hidden',
            }}
          >
            <div style={{width: `${budgetFill * 100}%`, height: '100%', background: GOOD}} />
          </div>
        </div>
      </Stage>
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: 90,
          display: 'flex',
          justifyContent: 'center',
          opacity: noteOp,
        }}
      >
        <div
          style={{
            padding: '14px 30px',
            borderRadius: 12,
            border: `2px solid ${ACCENT}`,
            background: 'rgba(11,18,32,0.9)',
            fontSize: 34,
          }}
        >
          Totals keep growing as work continues. See the README for the final numbers.
        </div>
      </div>
      <Stage beat={BEATS.trace}>
        <div style={{textAlign: 'center'}}>
          <Eyebrow text="Every call logged" />
          <div
            style={{
              fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
              fontSize: 52,
              padding: '26px 44px',
              borderRadius: 14,
              background: 'rgba(255,255,255,0.08)',
              border: '2px solid rgba(255,255,255,0.2)',
            }}
          >
            telemetry/muse_ember_traces.jsonl
          </div>
          <div style={{fontSize: 38, marginTop: 28, opacity: 0.8}}>Committed with the repository</div>
        </div>
      </Stage>
      <Stage beat={BEATS.close}>
        <ClosingContent />
      </Stage>
    </AbsoluteFill>
  );
};
