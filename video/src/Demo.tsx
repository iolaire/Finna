import React from 'react';
import {
  AbsoluteFill,
  interpolate,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {
  INTRO_SECONDS,
  OUTRO_SECONDS,
  Segment,
  TAGLINE,
  TITLE,
} from './segments';

export const segmentFrames = (s: Segment, fps: number) =>
  Math.max(1, Math.round(((s.end - s.start) * fps) / (s.speed ?? 1)));

export const totalFrames = (segs: Segment[], fps: number, cards = true) =>
  (cards ? Math.round((INTRO_SECONDS + OUTRO_SECONDS) * fps) : 0) +
  segs.reduce((n, s) => n + segmentFrames(s, fps), 0);

const font = 'system-ui, -apple-system, "Segoe UI", sans-serif';

export const Card: React.FC<{title: string; subtitle?: string}> = ({title, subtitle}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const opacity = interpolate(
    frame,
    [0, 10, durationInFrames - 10, durationInFrames],
    [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );
  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#0f172a',
        color: 'white',
        fontFamily: font,
        justifyContent: 'center',
        alignItems: 'center',
        opacity,
      }}
    >
      <div style={{fontSize: 140, fontWeight: 700}}>{title}</div>
      {subtitle ? (
        <div style={{fontSize: 48, marginTop: 16, opacity: 0.75}}>{subtitle}</div>
      ) : null}
    </AbsoluteFill>
  );
};

const Caption: React.FC<{text: string}> = ({text}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 8], [0, 1], {extrapolateRight: 'clamp'});
  return (
    <div
      style={{
        position: 'absolute',
        left: 80,
        bottom: 70,
        padding: '14px 28px',
        borderRadius: 12,
        background: 'rgba(15, 23, 42, 0.85)',
        color: 'white',
        fontFamily: font,
        fontSize: 44,
        opacity,
      }}
    >
      {text}
    </div>
  );
};

const SegmentClip: React.FC<{segment: Segment}> = ({segment}) => {
  const {fps} = useVideoConfig();
  const total = segmentFrames(segment, fps);
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <OffthreadVideo
        src={staticFile(segment.src)}
        startFrom={Math.round(segment.start * fps)}
        endAt={Math.round(segment.end * fps)}
        playbackRate={segment.speed ?? 1}
        muted={segment.muted}
        volume={(f) =>
          interpolate(f, [0, 3, total - 3, total], [0, 1, 1, 0], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          })
        }
        style={{width: '100%', height: '100%', objectFit: 'contain'}}
      />
      {segment.caption ? <Caption text={segment.caption} /> : null}
    </AbsoluteFill>
  );
};

export const Demo: React.FC<{segments: Segment[]; cards?: boolean}> = ({
  segments,
  cards = true,
}) => {
  const {fps} = useVideoConfig();
  const intro = cards ? Math.round(INTRO_SECONDS * fps) : 0;
  const outro = cards ? Math.round(OUTRO_SECONDS * fps) : 0;

  let cursor = intro;
  const clips = segments.map((s) => {
    const from = cursor;
    const duration = segmentFrames(s, fps);
    cursor += duration;
    return (
      <Sequence key={s.id} from={from} durationInFrames={duration} name={s.id}>
        <SegmentClip segment={s} />
      </Sequence>
    );
  });

  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      {cards ? (
        <Sequence durationInFrames={intro} name="intro">
          <Card title={TITLE} subtitle={TAGLINE} />
        </Sequence>
      ) : null}
      {clips}
      {cards ? (
        <Sequence from={cursor} durationInFrames={outro} name="outro">
          <Card title={TITLE} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};
