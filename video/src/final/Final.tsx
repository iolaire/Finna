import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  interpolate,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {Card} from '../Demo';
import {TAGLINE, TITLE} from '../segments';
import {
  ChipGroup,
  Clip,
  Label,
  Ring,
  Section,
  sectionSeconds,
  sections,
  SECTION_PAD,
  TITLE_SECONDS,
  Zoom,
} from './plan';
import {ScaleStats} from './ScaleStats';

export const finalFrames = (fps: number) =>
  Math.round(TITLE_SECONDS * fps) +
  sections.reduce((n, s) => n + Math.round(sectionSeconds(s) * fps), 0);

const font = 'system-ui, -apple-system, "Segoe UI", sans-serif';
const BAR = 56; // letterbox bar above and below the 1920x968 recording
const ACCENT = '#38bdf8';

const clampF = (f: number, s: number) => Math.min(100 - 50 / s, Math.max(50 / s, f));

const fade = (frame: number, total: number, edge = 8) =>
  interpolate(frame, [0, edge, total - edge, total], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

const RingView: React.FC<{ring: Ring}> = ({ring}) => {
  const {fps} = useVideoConfig();
  const frame = useCurrentFrame();
  const from = Math.round(ring.a * fps);
  const dur = Math.max(1, Math.round((ring.b - ring.a) * fps));
  const local = frame - from;
  if (local < 0 || local > dur) return null;
  const op = fade(local, dur, 6);
  const pulse = 1 + 0.015 * Math.sin(local / 5);
  return (
    <div
      style={{
        position: 'absolute',
        left: `${ring.x}%`,
        top: `${ring.y}%`,
        width: `${ring.w}%`,
        height: `${ring.h}%`,
        border: `3px solid ${ACCENT}`,
        borderRadius: 10,
        boxShadow: `0 0 0 3px rgba(15,23,42,0.35), 0 0 18px ${ACCENT}`,
        opacity: op,
        transform: `scale(${pulse})`,
      }}
    />
  );
};

const ClipView: React.FC<{clip: Clip; last: boolean; end: number}> = ({clip, last, end}) => {
  const {fps} = useVideoConfig();
  const frame = useCurrentFrame();
  const t = frame / fps;
  const z = clip.zoom;
  let tf = 'none';
  let origin = '50% 50%';
  if (z) {
    const from: Zoom = z.from ?? {fx: 50, fy: 50, s: 1};
    const p = interpolate(t, [z.delay ?? 0, (z.delay ?? 0) + (z.ease ?? 1)], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: Easing.inOut(Easing.cubic),
    });
    const s = from.s + (z.to.s - from.s) * p;
    const fx = clampF(from.fx + (z.to.fx - from.fx) * p, s);
    const fy = clampF(from.fy + (z.to.fy - from.fy) * p, s);
    tf = `translate(${50 - fx}%, ${50 - fy}%) scale(${s})`;
    origin = `${fx}% ${fy}%`;
  }
  const media = clip.still ? (
    <Img src={staticFile(clip.still)} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
  ) : (
    <OffthreadVideo
      src={staticFile(clip.src as string)}
      startFrom={Math.round((clip.s ?? 0) * fps)}
      playbackRate={clip.speed ?? 1}
      muted
      style={{width: '100%', height: '100%', objectFit: 'cover'}}
    />
  );
  void last;
  void end;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        top: BAR,
        width: 1920,
        height: 968,
        overflow: 'hidden',
        background: '#000',
      }}
    >
      <div style={{position: 'absolute', inset: 0, transform: tf, transformOrigin: origin}}>
        {media}
        {(clip.rings ?? []).map((r, i) => (
          <RingView key={i} ring={r} />
        ))}
      </div>
      {clip.dim ? <AbsoluteFill style={{background: `rgba(11,18,32,${clip.dim})`}} /> : null}
    </div>
  );
};

const LabelView: React.FC<{label: Label}> = ({label}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const op = fade(frame, durationInFrames, 9);
  const slide = interpolate(frame, [0, 9], [14, 0], {extrapolateRight: 'clamp'});
  return (
    <div
      style={{
        position: 'absolute',
        left: 72,
        bottom: 74,
        maxWidth: 1250,
        padding: '16px 28px 16px 24px',
        borderRadius: 12,
        borderLeft: `7px solid ${ACCENT}`,
        background: 'rgba(11, 18, 32, 0.9)',
        color: 'white',
        fontFamily: font,
        opacity: op,
        transform: `translateY(${slide}px)`,
        boxShadow: '0 8px 28px rgba(0,0,0,0.35)',
      }}
    >
      <div style={{fontSize: 40, fontWeight: 650, lineHeight: 1.15}}>{label.title}</div>
      {label.sub ? (
        <div style={{fontSize: 28, marginTop: 6, opacity: 0.78, lineHeight: 1.2}}>{label.sub}</div>
      ) : null}
    </div>
  );
};

const ChipsView: React.FC<{group: ChipGroup}> = ({group}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const op = fade(frame, durationInFrames, 9);
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        top: `${group.y ?? 50}%`,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        gap: 18,
        fontFamily: font,
        opacity: op,
      }}
    >
      {group.items.map((it, i) => {
        const at = it.at * fps;
        const p = interpolate(frame, [at, at + 9], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
        return (
          <React.Fragment key={it.text}>
            {group.arrows && i > 0 ? (
              <div style={{color: ACCENT, fontSize: 44, opacity: p}}>{'\u2192'}</div>
            ) : null}
            <div
              style={{
                opacity: p,
                transform: `translateY(${(1 - p) * 18}px) scale(${0.94 + 0.06 * p})`,
                padding: '16px 34px',
                borderRadius: 999,
                background: 'rgba(11, 18, 32, 0.92)',
                border: `3px solid ${ACCENT}`,
                color: 'white',
                fontSize: 46,
                fontWeight: 650,
              }}
            >
              {it.text}
            </div>
          </React.Fragment>
        );
      })}
    </div>
  );
};

const SectionChip: React.FC<{section: Section}> = ({section}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const op = fade(frame, durationInFrames, 12);
  return (
    <div
      style={{
        position: 'absolute',
        left: 40,
        top: 10,
        height: 36,
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        fontFamily: font,
        color: 'white',
        fontSize: 22,
        opacity: op * 0.95,
      }}
    >
      <span
        style={{
          background: ACCENT,
          color: '#0b1220',
          borderRadius: 6,
          padding: '2px 10px',
          fontWeight: 700,
        }}
      >
        {section.num} / {sections.length}
      </span>
      <span style={{letterSpacing: 0.4}}>{section.name}</span>
    </div>
  );
};

const SectionView: React.FC<{section: Section}> = ({section}) => {
  const {fps} = useVideoConfig();
  const total = sectionSeconds(section);
  const frames = Math.round(total * fps);
  return (
    <AbsoluteFill style={{background: '#0b1220'}}>
      <Audio src={staticFile(section.audio)} />
      {section.stats ? (
        <ScaleStats />
      ) : (
        section.clips.map((c, i) => {
          const last = i === section.clips.length - 1;
          const b = last ? total : c.b;
          const from = Math.round(c.a * fps);
          const dur = Math.max(1, Math.round(b * fps) - from);
          return (
            <Sequence key={i} from={from} durationInFrames={dur} name={`${section.id}-clip${i + 1}`}>
              <ClipView clip={c} last={last} end={total} />
            </Sequence>
          );
        })
      )}
      {(section.chips ?? []).map((g, i) => (
        <Sequence
          key={`c${i}`}
          from={Math.round(g.a * fps)}
          durationInFrames={Math.round((g.b - g.a) * fps)}
          name={`${section.id}-chips${i + 1}`}
        >
          <ChipsView group={g} />
        </Sequence>
      ))}
      {section.labels.map((l, i) => (
        <Sequence
          key={`l${i}`}
          from={Math.round(l.a * fps)}
          durationInFrames={Math.max(1, Math.round((l.b - l.a) * fps))}
          name={`${section.id}-label${i + 1}`}
        >
          <LabelView label={l} />
        </Sequence>
      ))}
      <Sequence durationInFrames={frames} name={`${section.id}-chip`}>
        <SectionChip section={section} />
      </Sequence>
    </AbsoluteFill>
  );
};

/** Dip-to-dark between sections so hard cuts in the recordings do not jar. */
const SectionWithFade: React.FC<{section: Section}> = ({section}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const op = interpolate(frame, [0, 8, durationInFrames - 8, durationInFrames], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill style={{background: '#0b1220'}}>
      <AbsoluteFill style={{opacity: op}}>
        <SectionView section={section} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Final: React.FC = () => {
  const {fps} = useVideoConfig();
  const titleFrames = Math.round(TITLE_SECONDS * fps);
  let cursor = titleFrames;
  void SECTION_PAD;
  return (
    <AbsoluteFill style={{background: '#0b1220'}}>
      <Sequence durationInFrames={titleFrames} name="title">
        <Card title={TITLE} subtitle={TAGLINE} />
      </Sequence>
      {sections.map((s) => {
        const from = cursor;
        const dur = Math.round(sectionSeconds(s) * fps);
        cursor += dur;
        return (
          <Sequence key={s.id} from={from} durationInFrames={dur} name={`${s.num}-${s.id}`}>
            <SectionWithFade section={s} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
