import {Segment} from './segments';

/**
 * Take 2 (recorded 1.05 PM): the opening minute, Egypt example.
 * Cuts land inside the final take of each sentence; earlier restarts are dropped.
 * Times are seconds in demo2-proxy.mp4 (same timeline as demo2.mov).
 */
const SRC = 'footage/demo2-proxy.mp4';

export const introSegments: Segment[] = [
  {id: 'attribution', src: SRC, start: 0.0, end: 11.15, note: 'This is Finna... written during the Hackathon window'},
  {id: 'problem', src: SRC, start: 14.1, end: 18.2, note: 'Trip itineraries are usually trapped in messy natural language'},
  {id: 'transform', src: SRC, start: 30.5, end: 33.18, note: 'and Finna transforms that'},
  {id: 'transform-2', src: SRC, start: 33.5, end: 41.65, note: 'unstructured text into sequenced Overpass queries and GeoJSON'},
  {id: 'travelzoo', src: SRC, start: 58.3, end: 65.15, note: 'Here is a real Travelzoo website promoting a 999 eight-night trip to Egypt'},
  {id: 'pipeline-1', src: SRC, start: 84.2, end: 92.85, note: 'sanitized, single-turn structured tool call'},
  {id: 'pipeline-2', src: SRC, start: 93.65, end: 100.15, note: 'local privacy pass, strips PII, sends prompt'},
  {id: 'result', src: SRC, start: 143.5, end: 154.15, note: 'Ember discards the marketing copy and extracts 3 stays, 5 legs, 4 POIs, 6 budget terms'},
  {id: 'cost-a', src: SRC, start: 157.3, end: 159.65, note: 'And as we see here,'},
  {id: 'cost-b', src: SRC, start: 161.45, end: 162.55, note: 'it only cost'},
  {id: 'cost-c', src: SRC, start: 163.9, end: 165.7, note: 'just over three tenths of a cent.'},
];
