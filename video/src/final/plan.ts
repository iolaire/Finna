/**
 * Final cut plan: five narrated sections, each with its own master narration and screen recording.
 * All times in a section are seconds on the SECTION clock, which starts at the first narration sample.
 * Clip `s` is the in-point in the source file; `speed` > 1 fast-forwards, < 1 slows down.
 * The last clip of a section is stretched to the section end automatically.
 * Zoom focus (fx, fy) is a percentage of the frame, scale `s` is the magnification.
 * Ring and chip coordinates are percentages of the recording frame.
 */
export type Zoom = {fx: number; fy: number; s: number};
export type Ring = {a: number; b: number; x: number; y: number; w: number; h: number};
export type Clip = {
  a: number;
  b: number;
  /** Video file under public/ */
  src?: string;
  /** Still image under public/ (used instead of src) */
  still?: string;
  /** In-point in the source video, seconds */
  s?: number;
  speed?: number;
  zoom?: {from?: Zoom; to: Zoom; ease?: number; delay?: number};
  /** Rings, times relative to the clip start */
  rings?: Ring[];
  /** Dim the picture (used under chips) */
  dim?: number;
};
export type Label = {a: number; b: number; title: string; sub?: string};
export type ChipGroup = {
  a: number;
  b: number;
  items: {text: string; at: number}[];
  arrows?: boolean;
  /** Vertical placement as % of the frame */
  y?: number;
};
export type Section = {
  id: string;
  num: number;
  name: string;
  /** Narration file under public/ */
  audio: string;
  /** Narration length in seconds */
  narration: number;
  clips: Clip[];
  labels: Label[];
  chips?: ChipGroup[];
  /** Section renders a full-screen stat sequence instead of clips */
  stats?: boolean;
};

export const TITLE_SECONDS = 4;
export const SECTION_PAD = 0.5;

const S1 = 'footage/seg1.mp4';
const S2 = 'footage/seg2.mp4';
const S3 = 'footage/seg3.mp4';
const S45 = 'footage/seg45.mp4';
const README = 'footage/stills/readme-top.jpg';

export const sections: Section[] = [
  {
    id: 'intro',
    num: 1,
    name: 'Intro and attribution',
    audio: 'narration/1_intro-narration.mp3',
    narration: 26.48,
    clips: [
      {a: 0, b: 6.4, still: README, zoom: {to: {fx: 41, fy: 27, s: 1.9}, ease: 1.4}},
      {a: 6.4, b: 9.9, still: README, zoom: {from: {fx: 41, fy: 27, s: 1.9}, to: {fx: 41, fy: 72, s: 1.9}, ease: 1.2}},
      {a: 9.9, b: 17.0, still: README, dim: 0.55, zoom: {from: {fx: 41, fy: 72, s: 1.9}, to: {fx: 41, fy: 74, s: 1.9}, ease: 0.5}},
      {a: 17.0, b: 27, src: S1, s: 3.0},
    ],
    labels: [
      {a: 0.4, b: 6.2, title: 'Finna: an open-source travel itinerary compiler', sub: 'Built solo for the Muse Ember hackathon'},
      {a: 6.7, b: 9.7, title: 'All code written during the hackathon window'},
      {a: 17.4, b: 26.4, title: 'Messy text in, map layers out', sub: 'Sequenced Overpass queries + GeoJSON vector layers'},
    ],
    chips: [
      {
        a: 9.9,
        b: 17.0,
        y: 52,
        items: [
          {text: 'Marketing emails', at: 0.4},
          {text: 'Chat logs', at: 3.6},
          {text: 'Vendor PDFs', at: 5.4},
        ],
      },
    ],
  },
  {
    id: 'live',
    num: 2,
    name: 'Live compile and chatter discard',
    audio: 'narration/2_live-narration.mp3',
    narration: 33.74,
    clips: [
      {a: 0, b: 6.4, src: S2, s: 0},
      {a: 6.4, b: 9.0, src: S2, s: 6.6, speed: 2},
      {
        a: 9.0, b: 14.2, src: S2, s: 11.8,
        zoom: {from: {fx: 50, fy: 50, s: 1}, to: {fx: 14, fy: 65, s: 2.2}, ease: 1.2, delay: 2.6},
        rings: [{a: 3.0, b: 5.2, x: 0.6, y: 62.5, w: 15, h: 5}],
      },
      {a: 14.2, b: 20.9, src: S2, s: 17, speed: 1.34, zoom: {from: {fx: 14, fy: 65, s: 2.2}, to: {fx: 14, fy: 65, s: 2.2}}},
      {a: 20.9, b: 23.8, src: S2, s: 26},
      {a: 23.8, b: 30.7, src: S2, s: 36},
      {
        a: 30.7, b: 40, src: S2, s: 29,
        zoom: {to: {fx: 10, fy: 75, s: 2.4}, ease: 0.9},
        rings: [{a: 0.6, b: 3.5, x: 0.4, y: 73.2, w: 15, h: 3.8}],
      },
    ],
    labels: [
      {a: 0.4, b: 6.2, title: 'The input: a real Travelzoo promotion', sub: 'Marketing hype and unformatted stops'},
      {a: 6.6, b: 9.0, title: 'Paste it in and compile'},
      {a: 9.2, b: 12.3, title: 'One single-turn structured call to Muse Ember'},
      {a: 12.5, b: 14.2, title: 'The pipeline stepper', sub: 'Sanitize, Ember, Probe, Render'},
      {a: 14.4, b: 20.7, title: 'A local privacy pass strips PII first', sub: 'Then the prompt goes to Ember'},
      {a: 21.0, b: 23.7, title: 'Marketing copy discarded'},
      {a: 23.9, b: 30.5, title: 'Structured output: stays, legs, points of interest', sub: 'Chatter listed and struck through'},
      {a: 31.0, b: 34.2, title: 'Cost of this compile: $0.0039', sub: 'About four tenths of a cent'},
    ],
  },
  {
    id: 'safety',
    num: 3,
    name: 'Deterministic safety and provenance',
    audio: 'narration/3_safety-narration.mp3',
    narration: 29.38,
    clips: [
      {a: 0, b: 4.1, src: S3, s: 0},
      {a: 4.1, b: 10.9, src: S3, s: 4.1, speed: 0.8},
      {a: 10.9, b: 15.4, src: S3, s: 10.0},
      {
        a: 15.4, b: 17.9, src: S3, s: 15.0,
        zoom: {to: {fx: 38, fy: 86, s: 2.2}, ease: 0.8},
        rings: [{a: 0.8, b: 2.5, x: 32, y: 81, w: 11, h: 13}],
      },
      {a: 17.9, b: 23.3, src: S3, s: 20.0},
      {
        a: 23.3, b: 30, src: S3, s: 30.5,
        zoom: {to: {fx: 80, fy: 18, s: 2.0}, ease: 0.9},
        rings: [{a: 1.2, b: 5.0, x: 76, y: 8.5, w: 12.5, h: 10}],
      },
    ],
    labels: [
      {a: 0.3, b: 3.9, title: 'Ember never outputs coordinates', sub: 'Tags and place entities only'},
      {a: 4.3, b: 10.7, title: 'Small models hallucinate lat/lon', sub: 'So Ember extracts structure, not coordinates'},
      {a: 11.1, b: 15.3, title: 'A deterministic local compiler resolves places', sub: 'Overpass API and Overture Maps data'},
      {a: 15.5, b: 17.8, title: 'Matched against Overture Maps', sub: 'Source badge: overture-box'},
      {a: 18.1, b: 23.2, title: 'Obscure venues degrade gracefully', sub: 'The fallback cascade ends at the city centroid'},
      {a: 23.5, b: 29.8, title: 'Every feature is labeled with provenance', sub: 'Inspect any pin or leg, for example "inferred"'},
    ],
    chips: [
      {
        a: 18.1,
        b: 23.2,
        y: 40,
        arrows: true,
        items: [
          {text: 'exact', at: 0.3},
          {text: 'area', at: 1.5},
          {text: 'centroid', at: 2.7},
          {text: 'fallback', at: 3.9},
        ],
      },
    ],
  },
  {
    id: 'multimodal',
    num: 4,
    name: 'Multimodal input and export',
    audio: 'narration/4_multimodal-narration.mp3',
    narration: 27.38,
    clips: [
      {a: 0, b: 3.64, src: S45, s: 0},
      {
        a: 3.64, b: 9.44, src: S45, s: 3.64,
        zoom: {to: {fx: 10, fy: 34, s: 2.0}, ease: 1.0},
        rings: [{a: 0.6, b: 5.8, x: 0.6, y: 31.5, w: 17.5, h: 8}],
      },
      {a: 9.44, b: 14.7, src: S45, s: 9.4, zoom: {from: {fx: 10, fy: 34, s: 2.0}, to: {fx: 50, fy: 50, s: 1}, ease: 0.8}},
      {a: 14.7, b: 17.5, src: S45, s: 14.6, speed: 4.8},
      {a: 17.5, b: 19.8, src: S45, s: 28},
      {a: 19.8, b: 22.9, src: S45, s: 55},
      {
        a: 22.9, b: 28, src: S45, s: 37,
        zoom: {to: {fx: 10, fy: 62, s: 2.2}, ease: 0.9},
        rings: [{a: 1.0, b: 5.0, x: 0.7, y: 58.5, w: 14.5, h: 5}],
      },
    ],
    labels: [
      {a: 0.3, b: 3.6, title: 'Multimodal because Muse Ember is multimodal'},
      {a: 3.8, b: 9.3, title: 'Audio narrations, itinerary screenshots, multi-page PDFs'},
      {a: 9.6, b: 14.6, title: 'An eight-page Costa Rica quote (PDF)', sub: 'A smart router extracts the text locally'},
      {a: 14.8, b: 17.4, title: 'One extraction call', sub: 'About 89% fewer input tokens than sending the pages'},
      {a: 17.6, b: 19.7, title: 'Route pins drawn from the itinerary only'},
      {a: 19.9, b: 22.8, title: 'Payment schedules and optional excursions', sub: 'Isolated as budget terms, kept off the route pins'},
      {a: 23.1, b: 27.8, title: 'Export the trip as GeoJSON or GPX'},
    ],
  },
  {
    id: 'scale',
    num: 5,
    name: 'Scale and unit economics',
    audio: 'narration/5_scale-narration.mp3',
    narration: 39.38,
    clips: [],
    labels: [],
    stats: true,
  },
];

export const sectionSeconds = (s: Section) => s.narration + SECTION_PAD;
export const totalSeconds = () =>
  TITLE_SECONDS + sections.reduce((n, s) => n + sectionSeconds(s), 0);
