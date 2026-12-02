# Narration (cut from the recorded take)

Source: `public/footage/demo.mov` (11:25). Cuts land on sentence boundaries, so false starts and dead air are dropped. Times are source seconds. Transcript is Whisper `small.en`, so check spellings.

## intro  (3.7–17.5s, running 0:13)
FINA is a zero-bloat travel itinerary compiler that transforms free-form conversational trip narratives into structured, chronologically-sequenced OpenStreetMap overpass queries and GeoJSON layers.

## email  (59.1–63.2s, running 0:17)
In this example, I'm going to show you a travelzoo email from today.

## paste-china  (118.6–140.7s, running 0:40)
Paste that in. You'll see it's just a bunch of marketing copy. Nothing very useful to me text-wise, but FINA is going to send this out to Muse Ember and come up with a set of locations and really tell me where it's at so I can visualize it and figure out if I'm interested in the trip.

## china-discard  (170.4–177.9s, running 0:47)
It discarded a bunch of chatter there and it returned itinerary showing Beijing.

## china-format  (178.4–187.1s, running 0:56)
This is all JSON or Overpass formatted data so we can pass it over the map and actually render it.

## china-legs  (187.7–203.7s, running 1:12)
It kept the nine stays at ten legs. It named two points of information which is like a city park here and then in Beijing something that we viewed the Forbidden City.

## china-cost  (204.6–208.45s, running 1:16)
It only cost us four tenths of a cent.

## why-ember  (218.0–238.7s, running 1:36)
the whole point of using Ember and creating this AI infrastructure is we could then pass over the information to in this example a mapping product and it gets it in the data format that applications understand and it was fairly quick and exceedingly cheap.

## egypt-cached  (292.1–302.3s, running 1:47)
So this was cached so it came back pretty well instantaneous. You see the New York flight and then we can zoom in to the actual parsed out data for the for the Egypt component.

## pipe-inputs  (346.0–351.8s, running 1:52)
In our diagram here it allows inputs of spoken narratives.

## pipe-sanitize  (388.9–404.5s, running 2:08)
So for example if I take paste over data from a kayak trip that has confirmation numbers and people's names it'll extract that locally so the private information is removed before we send it over to Muse Ember.

## pipe-call  (418.1–425.4s, running 2:15)
If that's not a cache hit it sends it over to Muse Ember one extraction call and it returns a JSON output.

## close-ember  (648.5–664.3s, running 2:31)
it's great for these sorts of just data processing steps where we want to send it some really messy data it could be images videos text audio etc and get structured data back to use in another product so

## close-reuse  (680.8–684.5s, running 2:35)
I imagine other people could use it for their own projects as well
