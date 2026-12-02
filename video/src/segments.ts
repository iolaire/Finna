/**
 * Edit list for the demo. Each segment is a cut from a raw recording in
 * public/footage/. Times are seconds in the SOURCE file. Segments play
 * back to back in the order listed; reorder or delete freely.
 *
 * Example:
 *   {id: 'upload', src: 'footage/demo.mp4', start: 0, end: 12.5,
 *    caption: 'Upload an itinerary', speed: 1}
 */
export type Segment = {
  id: string;
  /** Path relative to public/, e.g. 'footage/demo.mp4' */
  src: string;
  /** Source in-point, seconds */
  start: number;
  /** Source out-point, seconds */
  end: number;
  /** Editing note, not rendered */
  note?: string;
  /** Optional lower-third caption shown on screen */
  caption?: string;
  /** Playback speed, default 1 */
  speed?: number;
  /** Mute the source audio (e.g. when a voiceover is used) */
  muted?: boolean;
};

export const segments: Segment[] = [
  {id: 'intro', src: 'footage/demo-proxy.mp4', start: 3.7, end: 17.5, note: "What Finna is"},
  {id: 'email', src: 'footage/demo-proxy.mp4', start: 59.1, end: 63.2, note: "The messy input: a Travelzoo email"},
  {id: 'paste-china', src: 'footage/demo-proxy.mp4', start: 118.6, end: 140.7, note: "Paste into Finna; Muse Ember extracts"},
  {id: 'china-discard', src: 'footage/demo-proxy.mp4', start: 170.4, end: 177.9, note: "Discards chatter, returns the itinerary"},
  {id: 'china-format', src: 'footage/demo-proxy.mp4', start: 178.4, end: 187.1, note: "JSON / Overpass output"},
  {id: 'china-legs', src: 'footage/demo-proxy.mp4', start: 187.7, end: 203.7, note: "Stays, legs, points of interest"},
  {id: 'china-cost', src: 'footage/demo-proxy.mp4', start: 204.6, end: 208.45, note: "Cost: 0.4 cent"},
  {id: 'why-ember', src: 'footage/demo-proxy.mp4', start: 218.0, end: 238.7, note: "Why Ember: structured data for another product"},
  {id: 'egypt-cached', src: 'footage/demo-proxy.mp4', start: 292.1, end: 302.3, note: "Egypt trip, cache hit"},
  {id: 'pipe-inputs', src: 'footage/demo-proxy.mp4', start: 346.0, end: 351.8, note: "Pipeline: inputs"},
  {id: 'pipe-sanitize', src: 'footage/demo-proxy.mp4', start: 388.9, end: 404.5, note: "Pipeline: local sanitizing"},
  {id: 'pipe-call', src: 'footage/demo-proxy.mp4', start: 418.1, end: 425.4, note: "Pipeline: one extraction call"},
  {id: 'close-ember', src: 'footage/demo-proxy.mp4', start: 648.5, end: 664.3, note: "Ember for messy data"},
  {id: 'close-reuse', src: 'footage/demo-proxy.mp4', start: 680.8, end: 684.5, note: "Reusable by others"},
];

export const INTRO_SECONDS = 3;
export const OUTRO_SECONDS = 3;
export const TITLE = 'Finna';
export const TAGLINE = 'Muse Ember Hackathon demo';
