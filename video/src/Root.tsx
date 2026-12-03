import React from 'react';
import {Composition} from 'remotion';
import {FPS, HEIGHT, WIDTH} from './config';
import {Demo, totalFrames} from './Demo';
import {Segment, segments} from './segments';
import {introSegments} from './segmentsIntro';
import {Final, finalFrames} from './final/Final';

export const RemotionRoot: React.FC = () => {
  return (
    <>
    <Composition
      id="Demo"
      component={Demo}
      width={WIDTH}
      height={HEIGHT}
      fps={FPS}
      durationInFrames={totalFrames(segments, FPS)}
      defaultProps={{segments: segments as Segment[]}}
    />
    <Composition
      id="Intro"
      component={Demo}
      width={WIDTH}
      height={HEIGHT}
      fps={FPS}
      durationInFrames={totalFrames(introSegments, FPS, false)}
      defaultProps={{segments: introSegments as Segment[], cards: false}}
    />
    <Composition
      id="Final"
      component={Final}
      width={WIDTH}
      height={HEIGHT}
      fps={FPS}
      durationInFrames={finalFrames(FPS)}
    />
    </>
  );
};
