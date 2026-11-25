# Example fixture — Eastern Europe to Black Sea cruise (Bucharest → Budapest)

> Third canonical demo for Finna: day-by-day cruise itinerary in, strict sequenced Overpass + GeoJSON out.
> Paste the Input into Finna; compare against Expected JSON. Ember should extract the port sequence, optional tours, and talks while discarding brochure chatter — marking flights and overnights inferred where the source is silent.

## Input (itinerary export, verbatim)

```
Eastern Europe to Black Sea - Bucharest to Budapest
Bucharest
Budapest
Day 1 Depart U.S.
Day 2 Arrive in Bucharest, Romania
Day 3 Explore Bucharest
Day 4 Bucharest • Optional Palace of the Parliament tour • Constanta • Embark ship
Day 5 Explore Constanta • Danube-Black Sea Canal transit • Captain's Welcome Dinner
Day 6 Ruse, Bulgaria • Optional Veliko Tarnovo & Arbanassi tour
Day 7 Alt Text from API Explore Vidin, Bulgaria
Day 8 Iron Gates • Life Under Communism discussion
Day 9 Explore Belgrade, Serbia
Day 10 Explore Novi Sad • Serbia and the European Union discussion
Day 11 Vukovar, Croatia • Home-Hosted Lunch • Aljmas
Day 12 Explore Budapest, Hungary
Day 13 Budapest • Optional Hungarian Jewish Heritage tour • Captain's Farewell Dinner
Day 14 Budapest • Disembark ship • Return to U.S.
```

## Expected JSON (Ember output, before local validation)

```json
{
  "trip": {
    "title": "Eastern Europe to Black Sea — Bucharest to Budapest",
    "source": "cruise itinerary export",
    "days": 14,
    "total_nights": 12
  },
  "stays": [
    { "seq": 1, "place": "Bucharest hotel", "city": "Bucharest", "country": "RO", "nights": 2, "days": "Day 2–3" },
    { "seq": 2, "place": "River ship (Danube)", "route": "Constanta → Budapest", "nights": 10, "days": "Day 4–13" }
  ],
  "stops": [
    { "day": 2, "port": "Bucharest", "country": "RO" },
    { "day": 3, "port": "Bucharest", "country": "RO" },
    { "day": 4, "port": "Bucharest", "country": "RO", "tours": ["Optional Palace of the Parliament tour"], "transfer": "Bucharest → Constanta, embark ship" },
    { "day": 5, "port": "Constanta", "country": "RO", "transit": "Danube-Black Sea Canal", "events": ["Captain's Welcome Dinner"] },
    { "day": 6, "port": "Ruse", "country": "BG", "tours": ["Optional Veliko Tarnovo & Arbanassi tour"] },
    { "day": 7, "port": "Vidin", "country": "BG" },
    { "day": 8, "port": "Iron Gates", "country": "RS/RO", "events": ["Life Under Communism discussion"] },
    { "day": 9, "port": "Belgrade", "country": "RS" },
    { "day": 10, "port": "Novi Sad", "country": "RS", "events": ["Serbia and the European Union discussion"] },
    { "day": 11, "port": "Vukovar", "country": "HR", "events": ["Home-Hosted Lunch"], "nearby": ["Aljmas"] },
    { "day": 12, "port": "Budapest", "country": "HU" },
    { "day": 13, "port": "Budapest", "country": "HU", "tours": ["Optional Hungarian Jewish Heritage tour"], "events": ["Captain's Farewell Dinner"] },
    { "day": 14, "port": "Budapest", "country": "HU", "transfer": "Disembark ship, return to U.S." }
  ],
  "legs": [
    { "seq": 1, "from": "U.S.", "to": "Bucharest", "mode": "flight (inferred — Day 1→2)", "date": "Day 1–2" },
    { "seq": 2, "from": "Bucharest", "to": "Constanta", "mode": "ground (inferred — embark transfer)", "date": "Day 4" },
    { "seq": 3, "from": "Constanta", "to": "Ruse", "mode": "river", "via": "Danube-Black Sea Canal → Danube", "date": "Day 5–6" },
    { "seq": 4, "from": "Ruse", "to": "Vidin", "mode": "river", "date": "Day 6–7" },
    { "seq": 5, "from": "Vidin", "to": "Iron Gates", "mode": "river", "date": "Day 7–8" },
    { "seq": 6, "from": "Iron Gates", "to": "Belgrade", "mode": "river", "date": "Day 8–9" },
    { "seq": 7, "from": "Belgrade", "to": "Novi Sad", "mode": "river", "date": "Day 9–10" },
    { "seq": 8, "from": "Novi Sad", "to": "Vukovar", "mode": "river", "date": "Day 10–11" },
    { "seq": 9, "from": "Vukovar", "to": "Budapest", "mode": "river", "date": "Day 11–12" },
    { "seq": 10, "from": "Budapest", "to": "U.S.", "mode": "flight (inferred — Day 14)", "date": "Day 14" }
  ],
  "pois": [
    { "name": "Palace of the Parliament", "city": "Bucharest", "tags": { "tourism": "attraction", "name": "Palatul Parlamentului" } },
    { "name": "Veliko Tarnovo", "country": "BG", "tags": { "place": "town", "name": "Veliko Tarnovo" } },
    { "name": "Arbanassi", "country": "BG", "tags": { "place": "village", "name": "Arbanasi" } },
    { "name": "Iron Gates (Đerdap)", "tags": { "natural": "strait", "name": "Iron Gates" } },
    { "name": "Aljmas", "country": "HR", "tags": { "place": "village", "name": "Aljmaš" } }
  ],
  "discarded_chatter": [
    "Alt Text from API"
  ]
}
```

## Expected Overpass QL (validated locally)

```overpass
// Romania — Bucharest Palace of the Parliament + Constanta
[out:json][timeout:25];
area["name"="București"]["admin_level"="8"]->.b;
area["name"="Constanța"]["admin_level"="8"]->.c;
(
  nwr(area.b)["tourism"="attraction"]["name"="Palatul Parlamentului"];
  nwr(area.c)["tourism"="attraction"];
);
out center;
```

```overpass
// Bulgaria — Ruse + Vidin + Veliko Tarnovo
[out:json][timeout:25];
area["name"="Русе"]["admin_level"="8"]->.r;
area["name"="Видин"]["admin_level"="8"]->.v;
(
  nwr(area.r)["tourism"="attraction"];
  nwr(area.v)["tourism"="attraction"];
  node["place"="town"]["name"="Veliko Tarnovo"];
);
out center;
```

```overpass
// Serbia + Croatia — Belgrade, Novi Sad, Vukovar
[out:json][timeout:25];
area["name"="Београд"]["admin_level"="8"]->.b;
(
  nwr(area.b)["tourism"="attraction"];
  node["place"="city"]["name"="Novi Sad"];
  node["place"="town"]["name"="Vukovar"];
  node["place"="village"]["name"="Aljmaš"];
);
out center;
```

```overpass
// Hungary — Budapest + Danube waterway
[out:json][timeout:25];
area["name"="Budapest"]["admin_level"="8"]->.b;
(
  nwr(area.b)["tourism"="attraction"];
  relation["waterway"="river"]["name"="Danube"];
);
out center;
```

## Expected GeoJSON (sequenced route, coordinates approximate)

```json
{
  "type": "FeatureCollection",
  "features": [
    { "type": "Feature", "properties": { "day": 2, "kind": "stay", "city": "Bucharest", "nights": 2 }, "geometry": { "type": "Point", "coordinates": [26.1025, 44.4268] } },
    { "type": "Feature", "properties": { "day": 5, "kind": "port", "city": "Constanta" }, "geometry": { "type": "Point", "coordinates": [28.6348, 44.1598] } },
    { "type": "Feature", "properties": { "day": 6, "kind": "port", "city": "Ruse" }, "geometry": { "type": "Point", "coordinates": [25.9706, 43.8563] } },
    { "type": "Feature", "properties": { "day": 7, "kind": "port", "city": "Vidin" }, "geometry": { "type": "Point", "coordinates": [22.8679, 43.9965] } },
    { "type": "Feature", "properties": { "day": 8, "kind": "port", "place": "Iron Gates" }, "geometry": { "type": "Point", "coordinates": [22.5290, 44.6710] } },
    { "type": "Feature", "properties": { "day": 9, "kind": "port", "city": "Belgrade" }, "geometry": { "type": "Point", "coordinates": [20.4489, 44.7872] } },
    { "type": "Feature", "properties": { "day": 10, "kind": "port", "city": "Novi Sad" }, "geometry": { "type": "Point", "coordinates": [19.8335, 45.2671] } },
    { "type": "Feature", "properties": { "day": 11, "kind": "port", "city": "Vukovar" }, "geometry": { "type": "Point", "coordinates": [19.0015, 45.3476] } },
    { "type": "Feature", "properties": { "day": 12, "kind": "stay", "city": "Budapest" }, "geometry": { "type": "Point", "coordinates": [19.0402, 47.4979] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Palace of the Parliament", "city": "Bucharest" }, "geometry": { "type": "Point", "coordinates": [26.0875, 44.4275] } },
    { "type": "Feature", "properties": { "kind": "route", "mode": "river", "from": "Constanta", "to": "Budapest" }, "geometry": { "type": "LineString", "coordinates": [[28.6348, 44.1598], [25.9706, 43.8563], [22.8679, 43.9965], [22.5290, 44.6710], [20.4489, 44.7872], [19.8335, 45.2671], [19.0015, 45.3476], [19.0402, 47.4979]] } }
  ]
}
```

## Validation checklist (local, deterministic)

- [ ] 12 nights total (Bucharest hotel 2 + ship 10), stops Day 2–14 in order.
- [ ] 7 river legs Constanta → Budapest in sequence; 2 flights + 1 ground transfer explicitly marked inferred.
- [ ] Optional tours kept as tour metadata (Parliament, Veliko Tarnovo & Arbanassi, Jewish Heritage), never as required tags.
- [ ] Discussions kept as events (Life Under Communism, Serbia/EU) — never emitted as POI tags.
- [ ] Brochure noise discarded ("Alt Text from API").
- [ ] `Aljmas` → `Aljmaš`, `Constanta` → `Constanța` canonicalized.
- [ ] Every Overpass block parses and HTTP 200s; failures block render.
- [ ] GeoJSON valid FeatureCollection, no chatter in properties.
- [ ] Single Ember call, cost logged to `telemetry/muse_ember_traces.jsonl` (target: fractions of a cent).
