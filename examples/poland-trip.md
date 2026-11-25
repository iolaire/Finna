# Example fixture — September Poland trip

> Canonical demo for Finna: messy memory in, strict sequenced Overpass + GeoJSON out.
> Paste the Input into Finna; compare against Expected JSON. Single-shot Ember extraction + local validation should canonicalize typos and drop opinions.

## Input (messy narrative, verbatim with typos)

```
Our September Poland trip was three nights in Warsaw, then we took a train to Lodz for a night for the murals nad the Manufaktura shopping center which was a bit of a letdown as it was like a US shopping center, then we proceeded to Ponzan for two nights, and then on to Warclaw for three nights where we enjoyed hunting the dwarves and ended in Krakow for three nights before flying home to DC.
```

## Expected JSON (Ember output, before local validation)

```json
{
  "trip": {
    "title": "September Poland trip",
    "travelers": "unknown",
    "start": "Warsaw",
    "end": "Krakow -> Washington, DC (flight home)",
    "total_nights": 12
  },
  "stays": [
    { "seq": 1, "input_label": "Warsaw", "canonical_city": "Warszawa", "country": "PL", "nights": 3 },
    { "seq": 2, "input_label": "Lodz", "canonical_city": "Łódź", "country": "PL", "nights": 1, "note": "murals + Manufaktura" },
    { "seq": 3, "input_label": "Ponzan", "canonical_city": "Poznań", "country": "PL", "nights": 2 },
    { "seq": 4, "input_label": "Warclaw", "canonical_city": "Wrocław", "country": "PL", "nights": 3, "note": "hunting the dwarves" },
    { "seq": 5, "input_label": "Krakow", "canonical_city": "Kraków", "country": "PL", "nights": 3 }
  ],
  "legs": [
    { "seq": 1, "from": "Warszawa", "to": "Łódź", "mode": "train" },
    { "seq": 2, "from": "Łódź", "to": "Poznań", "mode": "train (inferred)" },
    { "seq": 3, "from": "Poznań", "to": "Wrocław", "mode": "train (inferred)" },
    { "seq": 4, "from": "Wrocław", "to": "Kraków", "mode": "train (inferred)" },
    { "seq": 5, "from": "Kraków", "to": "Washington, DC", "mode": "flight" }
  ],
  "pois": [
    { "name": "Łódź murals / Urban Forms", "city": "Łódź", "tags": { "tourism": "artwork", "artwork_type": "mural" } },
    { "name": "Manufaktura", "city": "Łódź", "tags": { "shop": "mall", "name": "Manufaktura" }, "note": "sentiment discarded: 'letdown / like a US shopping center'" },
    { "name": "Wrocław dwarves (krasnale)", "city": "Wrocław", "tags": { "tourism": "artwork", "artwork_type": "statue", "name~": "krasnal" } }
  ],
  "discarded_chatter": [
    "which was a bit of a letdown",
    "as it was like a US shopping center"
  ]
}
```

## Expected Overpass QL (one query per stay, validated locally)

Template: area by Polish canonical name → POI / stay centroid. All queries must parse and return HTTP 200 before rendering.

```overpass
// 1 — Warszawa stays / attractions
[out:json][timeout:25];
area["name"="Warszawa"]["admin_level"="8"]->.w;
(
  nwr(area.w)["tourism"="attraction"];
  nwr(area.w)["tourism"="museum"];
);
out center;
```

```overpass
// 2 — Łódź: murals + Manufaktura
[out:json][timeout:25];
area["name"="Łódź"]["admin_level"="8"]->.l;
(
  nwr(area.l)["tourism"="artwork"]["artwork_type"="mural"];
  nwr(area.l)["shop"="mall"]["name"="Manufaktura"];
);
out center;
```

```overpass
// 3 — Poznań stays / attractions
[out:json][timeout:25];
area["name"="Poznań"]["admin_level"="8"]->.p;
(
  nwr(area.p)["tourism"="attraction"];
  nwr(area.p)["tourism"="museum"];
);
out center;
```

```overpass
// 4 — Wrocław: dwarves (krasnale statues)
[out:json][timeout:25];
area["name"="Wrocław"]["admin_level"="8"]->.w;
(
  nwr(area.w)["tourism"="artwork"]["name"~"krasnal",i];
  nwr(area.w)["tourism"="artwork"]["artwork_type"="statue"];
);
out center;
```

```overpass
// 5 — Kraków stays / attractions
[out:json][timeout:25];
area["name"="Kraków"]["admin_level"="8"]->.k;
(
  nwr(area.k)["tourism"="attraction"];
  nwr(area.k)["tourism"="museum"];
);
out center;
```

## Expected GeoJSON (sequenced layers, coordinates approximate)

```json
{
  "type": "FeatureCollection",
  "features": [
    { "type": "Feature", "properties": { "seq": 1, "kind": "stay", "city": "Warszawa", "nights": 3 }, "geometry": { "type": "Point", "coordinates": [21.0122, 52.2297] } },
    { "type": "Feature", "properties": { "seq": 2, "kind": "stay", "city": "Łódź", "nights": 1 }, "geometry": { "type": "Point", "coordinates": [19.4560, 51.7592] } },
    { "type": "Feature", "properties": { "seq": 3, "kind": "stay", "city": "Poznań", "nights": 2 }, "geometry": { "type": "Point", "coordinates": [16.9252, 52.4064] } },
    { "type": "Feature", "properties": { "seq": 4, "kind": "stay", "city": "Wrocław", "nights": 3 }, "geometry": { "type": "Point", "coordinates": [17.0385, 51.1079] } },
    { "type": "Feature", "properties": { "seq": 5, "kind": "stay", "city": "Kraków", "nights": 3 }, "geometry": { "type": "Point", "coordinates": [19.9450, 50.0647] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Manufaktura", "city": "Łódź" }, "geometry": { "type": "Point", "coordinates": [19.4476, 51.7819] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Wrocław dwarves (sample)", "city": "Wrocław" }, "geometry": { "type": "Point", "coordinates": [17.0318, 51.1101] } },
    { "type": "Feature", "properties": { "seq": 1, "kind": "leg", "mode": "train", "from": "Warszawa", "to": "Łódź" }, "geometry": { "type": "LineString", "coordinates": [[21.0122, 52.2297], [19.4560, 51.7592]] } },
    { "type": "Feature", "properties": { "seq": 2, "kind": "leg", "mode": "train", "from": "Łódź", "to": "Poznań" }, "geometry": { "type": "LineString", "coordinates": [[19.4560, 51.7592], [16.9252, 52.4064]] } },
    { "type": "Feature", "properties": { "seq": 3, "kind": "leg", "mode": "train", "from": "Poznań", "to": "Wrocław" }, "geometry": { "type": "LineString", "coordinates": [[16.9252, 52.4064], [17.0385, 51.1079]] } },
    { "type": "Feature", "properties": { "seq": 4, "kind": "leg", "mode": "train", "from": "Wrocław", "to": "Kraków" }, "geometry": { "type": "LineString", "coordinates": [[17.0385, 51.1079], [19.9450, 50.0647]] } }
  ]
}
```

## Validation checklist (local, deterministic)

- [ ] Stays sum to 12 nights, seq 1–5 chronological.
- [ ] `Ponzan` → `Poznań`, `Warclaw` → `Wrocław`, `Lodz` → `Łódź`, `Krakow` → `Kraków`.
- [ ] Transit modes isolated (train ×4 explicit/inferred, flight home ×1); opinions discarded, never emitted as tags.
- [ ] Every Overpass block parses and HTTP 200s; failures degrade to city-centroid fallback with `fallback:true` + reason.
- [ ] GeoJSON is a valid FeatureCollection (points + legs), no chatter in properties.
- [ ] Single Ember call, cost logged to `telemetry/muse_ember_traces.jsonl` (target: fractions of a cent).
