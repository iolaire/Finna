# Example fixture — Mérida / Valladolid trip (Kayak export)

> Second canonical demo for Finna: structured booking export in, strict sequenced Overpass + GeoJSON out.
> Paste the Input into Finna; compare against Expected JSON. Ember should extract stays, flights, and addresses while discarding UI chatter ("Slider image", "View booking details", logos, copy buttons).

## Input (Kayak Trips export, verbatim messy)

```
Fri, Feb 19
Washington, D.C., DC
View booking details
DCA - MIA
Booked
6:00 am Depart Washington, D.C., DC (DCA)
American Airlines logoAmerican Airlines AA 1232 Duration 2h 59m
Confirmation XXXXXX Copy
8:59 am Arrive Miami, FL (MIA)
1h 5m layover in Miami, FL
View booking details
MIA - MID
Booked
10:04 am Depart Miami, FL (MIA)
American Airlines logoAmerican Airlines AA 2132 Duration 2h 29m
Confirmation XXXXXX Copy
11:33 am Arrive Mérida, YU, Mexico (MID)
Mérida, YU, Mexico
View booking details
Hotel María Jose
Night 1 of 3
Booked
Slider image 0 Slider image 1 Slider image 2
3:00 pm Check-in Hotel María Jose
Calle 64 No 456 Entre 53 Y 55, Mérida, Yucatan
Confirmation 0000000000 Copy
Sat, Feb 20 – Sun, Feb 21
Hotel María Jose
Nights 2 - 3
View booking details
Mon, Feb 22
View booking details
Hotel María Jose Check-out
Booked
12:00 pm Check-out Hotel María Jose
Calle 64 No 456 Entre 53 Y 55, Mérida, Yucatan
Confirmation 0000000000 Copy
Valladolid, YU, Mexico
View booking details
Hostel Casa Xtakay
Night 1 of 2
Booked
Slider image 0 Slider image 1 Slider image 2
3:00 pm Check-in Hostel Casa Xtakay
Calle 43 199, Entre 38 y 40, Valladolid, Yucatan
Tue, Feb 23
Hostel Casa Xtakay Night 2
View booking details
Wed, Feb 24
View booking details
Hostel Casa Xtakay Check-out
Booked
12:00 pm Check-out Hostel Casa Xtakay
Calle 43 199, Entre 38 y 40, Valladolid, Yucatan
Thu, Feb 25
Mérida, YU, Mexico
View booking details
MID - DFW
Booked
2:16 pm Depart Mérida, YU, Mexico (MID)
American Airlines logoAmerican Airlines AA 2929 Duration 2h 54m
Confirmation YYYYYY Copy
5:10 pm Arrive Dallas, TX (DFW)
3h 0m layover in Dallas, TX
View booking details
DFW - DCA
Booked
8:10 pm Depart Dallas, TX (DFW)
American Airlines logoAmerican Airlines AA 3008 Duration 2h 49m
Confirmation YYYYYY Copy
11:59 pm Arrive Washington, D.C., DC (DCA)
Washington, D.C., DC
```

## Expected JSON (Ember output, before local validation)

```json
{
  "trip": {
    "title": "Mérida / Valladolid trip",
    "source": "Kayak Trips export",
    "dates": "Feb 19 – Feb 25",
    "total_nights": 5
  },
  "stays": [
    {
      "seq": 1,
      "place": "Hotel María Jose",
      "city": "Mérida",
      "state": "Yucatán",
      "country": "MX",
      "address": "Calle 64 No 456 Entre 53 Y 55, Mérida, Yucatan",
      "check_in": "Feb 19 3:00 pm",
      "check_out": "Feb 22 12:00 pm",
      "nights": 3,
      "confirmation": "0000000000"
    },
    {
      "seq": 2,
      "place": "Hostel Casa Xtakay",
      "city": "Valladolid",
      "state": "Yucatán",
      "country": "MX",
      "address": "Calle 43 199, Entre 38 y 40, Valladolid, Yucatan",
      "check_in": "Feb 22 3:00 pm",
      "check_out": "Feb 24 12:00 pm",
      "nights": 2
    }
  ],
  "legs": [
    { "seq": 1, "from": "DCA", "to": "MIA", "mode": "flight", "carrier": "American Airlines", "flight": "AA 1232", "depart": "Feb 19 6:00 am", "arrive": "Feb 19 8:59 am", "confirmation": "XXXXXX" },
    { "seq": 2, "from": "MIA", "to": "MID", "mode": "flight", "carrier": "American Airlines", "flight": "AA 2132", "depart": "Feb 19 10:04 am", "arrive": "Feb 19 11:33 am", "confirmation": "XXXXXX", "layover_before": "1h 5m in MIA" },
    { "seq": 3, "from": "Mérida", "to": "Valladolid", "mode": "ground (inferred — ADO bus / taxi)", "date": "Feb 22" },
    { "seq": 4, "from": "Valladolid", "to": "Mérida (MID)", "mode": "ground (inferred — return for departure)", "date": "Feb 25" },
    { "seq": 5, "from": "MID", "to": "DFW", "mode": "flight", "carrier": "American Airlines", "flight": "AA 2929", "depart": "Feb 25 2:16 pm", "arrive": "Feb 25 5:10 pm", "confirmation": "YYYYYY" },
    { "seq": 6, "from": "DFW", "to": "DCA", "mode": "flight", "carrier": "American Airlines", "flight": "AA 3008", "depart": "Feb 25 8:10 pm", "arrive": "Feb 25 11:59 pm", "confirmation": "YYYYYY", "layover_before": "3h 0m in DFW" }
  ],
  "pois": [
    { "name": "Hotel María Jose", "city": "Mérida", "tags": { "tourism": "hotel", "name": "Hotel María Jose", "addr:street": "Calle 64", "addr:housenumber": "456" } },
    { "name": "Hostel Casa Xtakay", "city": "Valladolid", "tags": { "tourism": "hostel", "name": "Hostel Casa Xtakay", "addr:street": "Calle 43", "addr:housenumber": "199" } }
  ],
  "discarded_chatter": [
    "View booking details",
    "Slider image 0 / 1 / 2",
    "American Airlines logo",
    "Copy",
    "Booked"
  ]
}
```

## Expected Overpass QL (validated locally)

```overpass
// Mérida — Hotel María Jose + stay centroid
[out:json][timeout:25];
area["name"="Mérida"]["admin_level"="8"]->.m;
(
  nwr(area.m)["tourism"="hotel"]["name"="Hotel María Jose"];
  nwr(area.m)["tourism"="hotel"];
);
out center;
```

```overpass
// Valladolid — Hostel Casa Xtakay
[out:json][timeout:25];
area["name"="Valladolid"]["admin_level"="8"]->.v;
(
  nwr(area.v)["tourism"="hostel"]["name"="Hostel Casa Xtakay"];
  nwr(area.v)["tourism"="hostel"];
);
out center;
```

```overpass
// Airports — DCA / MIA / MID / DFW nodes
[out:json][timeout:25];
(
  node["aeroway"="aerodrome"]["iata"="DCA"];
  node["aeroway"="aerodrome"]["iata"="MIA"];
  node["aeroway"="aerodrome"]["iata"="MID"];
  node["aeroway"="aerodrome"]["iata"="DFW"];
);
out center;
```

## Expected GeoJSON (sequenced layers, coordinates approximate)

```json
{
  "type": "FeatureCollection",
  "features": [
    { "type": "Feature", "properties": { "seq": 1, "kind": "stay", "place": "Hotel María Jose", "city": "Mérida", "nights": 3 }, "geometry": { "type": "Point", "coordinates": [-89.6220, 20.9795] } },
    { "type": "Feature", "properties": { "seq": 2, "kind": "stay", "place": "Hostel Casa Xtakay", "city": "Valladolid", "nights": 2 }, "geometry": { "type": "Point", "coordinates": [-88.2020, 20.6905] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Hotel María Jose", "city": "Mérida" }, "geometry": { "type": "Point", "coordinates": [-89.6220, 20.9795] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Hostel Casa Xtakay", "city": "Valladolid" }, "geometry": { "type": "Point", "coordinates": [-88.2020, 20.6905] } },
    { "type": "Feature", "properties": { "seq": 1, "kind": "leg", "mode": "flight", "flight": "AA 1232", "from": "DCA", "to": "MIA" }, "geometry": { "type": "LineString", "coordinates": [[-77.0402, 38.8512], [-80.2870, 25.7959]] } },
    { "type": "Feature", "properties": { "seq": 2, "kind": "leg", "mode": "flight", "flight": "AA 2132", "from": "MIA", "to": "MID" }, "geometry": { "type": "LineString", "coordinates": [[-80.2870, 25.7959], [-89.6578, 20.9369]] } },
    { "type": "Feature", "properties": { "seq": 3, "kind": "leg", "mode": "ground", "from": "Mérida", "to": "Valladolid" }, "geometry": { "type": "LineString", "coordinates": [[-89.6220, 20.9795], [-88.2020, 20.6905]] } },
    { "type": "Feature", "properties": { "seq": 4, "kind": "leg", "mode": "ground", "from": "Valladolid", "to": "MID" }, "geometry": { "type": "LineString", "coordinates": [[-88.2020, 20.6905], [-89.6578, 20.9369]] } },
    { "type": "Feature", "properties": { "seq": 5, "kind": "leg", "mode": "flight", "flight": "AA 2929", "from": "MID", "to": "DFW" }, "geometry": { "type": "LineString", "coordinates": [[-89.6578, 20.9369], [-97.0403, 32.8998]] } },
    { "type": "Feature", "properties": { "seq": 6, "kind": "leg", "mode": "flight", "flight": "AA 3008", "from": "DFW", "to": "DCA" }, "geometry": { "type": "LineString", "coordinates": [[-97.0403, 32.8998], [-77.0402, 38.8512]] } }
  ]
}
```

## Validation checklist (local, deterministic)

- [ ] Stays sum to 5 nights (Mérida 3 + Valladolid 2), seq chronological Feb 19 → Feb 25.
- [ ] 4 flight segments with numbers/times/confirmations preserved (AA 1232, AA 2132 / XXXXXX; AA 2929, AA 3008 / YYYYYY); layovers kept as metadata, never as stays.
- [ ] Ground transfers Mérida↔Valladolid explicitly marked inferred (not in source).
- [ ] UI chatter discarded ("Slider image", "View booking details", logos, "Copy", "Booked") — never emitted as tags.
- [ ] Addresses preserved verbatim for validator (Calle 64 No 456 / Calle 43 199).
- [ ] Every Overpass block parses and HTTP 200s; failures block render.
- [ ] GeoJSON valid FeatureCollection, no chatter in properties.
- [ ] Single Ember call, cost logged to `telemetry/muse_ember_traces.jsonl` (target: fractions of a cent).
