# Example fixture — Douro River cruise (Lisbon → Porto, GCT export)

> Fourth canonical demo for Finna: long brochure itinerary in, strict sequenced Overpass + GeoJSON out.
> Paste the Input into Finna; compare against Expected JSON. Ember should extract the day-by-day port sequence, ship overnights, and key POIs while discarding meal plans, marketing prose, and API junk — marking flights and transfers inferred where the source is silent.

## Input (GCT website export, verbatim messy)

```
Day 1 Depart U.S. Depart today on your flight to Lisbon, Portugal. Please refer to your individual air itinerary for exact departure and arrival times.
Day 2 Arrive Lisbon, Portugal Destination: Lisbon Alt Text from API Lisbon, Portugal Morning: Arrive in the capital of Lisbon, Portugal, where you'll be met at the airport and transferred to your hotel. You'll also be joined by your fellow travelers—including those who took our optional Portugal: Cascais & Tomar pre-trip extension. Lunch: On your own—ask your Program Director for local restaurant recommendations. Afternoon: Enjoy time to relax after your flight or set off to explore on your own. Later, your Program Director will lead an orientation walk around the vicinity of your hotel. Dinner: On your own. Evening: Free to explore.
Day 3 Explore Lisbon Destination: Lisbon Meals included: Breakfast and Dinner Alt Text from API Belém Tower, Lisbon Breakfast: At the hotel. Morning: Belém, the historic neighborhood overlooking the harbor that's home to the 16th-century Belém Tower, a UNESCO World Heritage Site. You'll also see the Monument to the Discoveries. Lunch: On your own. Perhaps you'll try bacalhau. Afternoon: explore by historic trams, or Alfama district topped by a stone castle. Dinner: At a local restaurant.
Day 4 Transfer to Gaia • Wine Experience Museum • Embark ship Destination: Gaia Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API MS Gil Eanes, Portugal Activity Note: Your cruise takes place aboard a locally chartered vessel specially designed for the Douro River. Due to the river's navigation requirements, sailing occurs only during daylight hours. Changes in water-level depths, weather, or other nautical conditions may require adjustments to your itinerary while onboard the ship. Breakfast: At the hotel. Morning: Depart for Quebrantoes, Gaia. Lunch: At a local restaurant. Afternoon: visit a wine museum, discover winemaking in the Douro Valley with wine tasting. Then embark your ship in Quebrantoes, Gaia. Dinner: Onboard.
Day 5 Explore Guimarães Destination: Guimarães Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API Ducal Palace, Guimarães Breakfast: Onboard. Morning: drive to Guimarães, well-preserved medieval buildings like the 10th-century Guimarães Castle. Battle of São Mamede, 1128, catalyst for Portugal's independence. Lunch: Onboard. Afternoon: Sun Deck. Port Talk before dinner. Dinner: Welcome Dinner onboard. Ship docks in Regua overnight.
Day 6 Discover Régua • Home Hosted Visit Destination: Régua Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API Douro Valley Breakfast: Onboard. Morning: riverside town of Peso da Régua guided walk, then visit with local community—Exclusive Discovery Series event. Lunch: Onboard. Afternoon: leisure aboard before Port Talk.
Day 7 Barca d'Alva • Explore Salamanca, Spain Destination: Barca d'Alva Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API University of Salamanca, Spain Breakfast: Onboard. Morning: Drive across the border of Spain to Salamanca, Plateresque-style architecture, University of Salamanca, UNESCO-listed old town, 18th-century Plaza Mayor, old cathedral early 12th century. Lunch: At a local restaurant in Salamanca. Afternoon: free time, Roman Bridge over Tormes River. Return to ship for Port Talk.
Day 8 Pinhão • Visit local quinta Destination: Pinhão Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API Douro River Breakfast: Onboard. Morning: sail from Barca D'Alva to Pinhão Pier, explore city center, iconic tiles of Pinhão's train station. Visit a local quinta (wine farm), Port wine from terraced vineyards alongside the Douro River. Lunch: At the wine farm. Afternoon: tour cellars, port wine cocktails, traditional snacks. Port Talk + dinner.
Day 9 Explore Porto • Cork Factory Destination: Gaia Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API Breakfast: Onboard. Morning: cruise back to Quebrantoes, Gaia. Afternoon: dock in Quebrantoes, excursion to cork factory, Portugal world's leading cork producer. Then drive to Porto, Portus Cale ninth century, Age of Discovery 14th-15th century. Walk D.Luiz I Bridge. Dinner: Onboard.
Day 10 Gaia • Afurada Destination: Porto Meals included: Breakfast, Lunch and Dinner Accommodations: MS Gil Eanes Alt Text from API Porto Breakfast: Onboard. Morning: coastal village of Afurada, former fishing town. Drive north to explore Porto panoramic tour, Palacio da Bolsa Palace, city cascading down cliffs to Douro River. Lunch: Onboard. Afternoon: explore Porto on your own. Port Talk. Dinner: Farewell Dinner onboard.
Day 11 Porto • Return to U.S. Meals included: Breakfast Breakfast: Onboard. Morning: disembark, transfer to airport for flight home. Or continue on Traditions of Iberia: Santiago de Compostela & Braga post-trip extension. Most return flights depart 6:00-9:00 AM; for 6:00 am departures leave ship before 3:00 AM.
```

## Expected JSON (Ember output, before local validation)

```json
{
  "trip": {
    "title": "Douro River cruise — Lisbon to Porto",
    "source": "GCT website export",
    "ship": "MS Gil Eanes",
    "days": 11,
    "total_nights": 9
  },
  "stays": [
    { "seq": 1, "place": "Lisbon hotel", "city": "Lisbon", "country": "PT", "nights": 2, "days": "Day 2–3" },
    { "seq": 2, "place": "MS Gil Eanes (Douro)", "route": "Gaia → Porto", "nights": 7, "days": "Day 4–10", "note": "daylight sailing only; water-level/weather changes may adjust itinerary" }
  ],
  "stops": [
    { "day": 2, "port": "Lisbon", "country": "PT" },
    { "day": 3, "port": "Lisbon", "country": "PT", "pois": ["Belém Tower", "Monument to the Discoveries", "Alfama"], "note": "UNESCO Belém Tower; bacalhau; trams" },
    { "day": 4, "port": "Gaia (Quebrantoes)", "country": "PT", "pois": ["Wine Experience Museum"], "transfer": "Lisbon → Quebrantoes, Gaia; embark ship", "meals": "B/L/D" },
    { "day": 5, "port": "Guimarães", "country": "PT", "pois": ["Guimarães Castle", "Ducal Palace"], "note": "Battle of São Mamede 1128; Welcome Dinner; dock Regua overnight" },
    { "day": 6, "port": "Régua (Peso da Régua)", "country": "PT", "events": ["Home Hosted Visit / Exclusive Discovery Series"] },
    { "day": 7, "port": "Barca d'Alva", "country": "PT", "excursion": "Salamanca, Spain", "pois": ["Plaza Mayor", "University of Salamanca", "Old Cathedral", "Roman Bridge"] },
    { "day": 8, "port": "Pinhão", "country": "PT", "pois": ["Pinhão train station tiles", "local quinta (wine farm)"], "note": "sail Barca d'Alva → Pinhão Pier" },
    { "day": 9, "port": "Gaia (Quebrantoes) / Porto", "country": "PT", "pois": ["cork factory", "D.Luiz I Bridge"], "note": "cruise back to Quebrantoes; Porto = Portus Cale, Age of Discovery" },
    { "day": 10, "port": "Afurada + Porto", "country": "PT", "pois": ["Afurada waterfront", "Palacio da Bolsa"], "events": ["Farewell Dinner"] },
    { "day": 11, "port": "Porto", "country": "PT", "transfer": "Disembark, airport transfer; optional Santiago de Compostela & Braga extension" }
  ],
  "legs": [
    { "seq": 1, "from": "U.S.", "to": "Lisbon", "mode": "flight (inferred — Day 1→2)" },
    { "seq": 2, "from": "Lisbon", "to": "Quebrantoes, Gaia", "mode": "ground (inferred — Day 4 transfer)" },
    { "seq": 3, "from": "Gaia", "to": "Régua", "mode": "river", "date": "Day 4–6" },
    { "seq": 4, "from": "Régua", "to": "Barca d'Alva", "mode": "river", "date": "Day 6–7" },
    { "seq": 5, "from": "Barca d'Alva", "to": "Pinhão", "mode": "river", "via": "sail to Pinhão Pier", "date": "Day 8" },
    { "seq": 6, "from": "Pinhão", "to": "Quebrantoes, Gaia", "mode": "river", "date": "Day 9" },
    { "seq": 7, "from": "Porto", "to": "U.S.", "mode": "flight (inferred — Day 11)" }
  ],
  "pois": [
    { "name": "Belém Tower", "city": "Lisbon", "tags": { "tourism": "attraction", "heritage": "unesco", "name": "Torre de Belém" } },
    { "name": "Monument to the Discoveries", "city": "Lisbon", "tags": { "tourism": "attraction", "name": "Padrão dos Descobrimentos" } },
    { "name": "Guimarães Castle", "city": "Guimarães", "tags": { "historic": "castle", "name": "Castelo de Guimarães" } },
    { "name": "University of Salamanca", "city": "Salamanca", "tags": { "amenity": "university", "name": "Universidad de Salamanca" } },
    { "name": "D. Luiz I Bridge", "city": "Porto", "tags": { "bridge": "yes", "name": "Ponte de D. Luís I" } },
    { "name": "Palacio da Bolsa", "city": "Porto", "tags": { "tourism": "attraction", "name": "Palácio da Bolsa" } }
  ],
  "discarded_chatter": [
    "Alt Text from API",
    "Meals included: Breakfast / Lunch / Dinner (kept only as day metadata)",
    "Ask your Program Director (restaurant advice, repeated)",
    "Port Talk (nightly briefing, kept once as cruise feature)",
    "On your own / free time prose"
  ]
}
```

## Expected Overpass QL (validated locally)

```overpass
// Lisbon — Belém Tower + Monument to the Discoveries
[out:json][timeout:25];
area["name"="Lisboa"]["admin_level"="8"]->.l;
(
  nwr(area.l)["tourism"="attraction"]["name"="Torre de Belém"];
  nwr(area.l)["tourism"="attraction"]["name"="Padrão dos Descobrimentos"];
);
out center;
```

```overpass
// Guimarães + Régua (Douro Valley)
[out:json][timeout:25];
(
  node["place"="city"]["name"="Guimarães"];
  node["place"="town"]["name"="Peso da Régua"];
  nwr["historic"="castle"]["name"="Castelo de Guimarães"];
);
out center;
```

```overpass
// Salamanca, Spain — university + Plaza Mayor + Roman Bridge
[out:json][timeout:25];
area["name"="Salamanca"]["admin_level"="8"]->.s;
(
  nwr(area.s)["amenity"="university"]["name"="Universidad de Salamanca"];
  nwr(area.s)["tourism"="attraction"];
);
out center;
```

```overpass
// Porto / Gaia — bridge, Bolsa, cork, Afurada
[out:json][timeout:25];
area["name"="Porto"]["admin_level"="8"]->.p;
area["name"="Vila Nova de Gaia"]["admin_level"="8"]->.g;
(
  nwr(area.p)["tourism"="attraction"]["name"="Palácio da Bolsa"];
  nwr(area.g)["bridge"="yes"];
);
out center;
```

```overpass
// Douro River waterway
[out:json][timeout:25];
(
  relation["waterway"="river"]["name"="Douro"];
  relation["waterway"="river"]["name"="Duero"];
);
out center;
```

## Expected GeoJSON (sequenced route, coordinates approximate)

```json
{
  "type": "FeatureCollection",
  "features": [
    { "type": "Feature", "properties": { "day": 2, "kind": "stay", "city": "Lisbon", "nights": 2 }, "geometry": { "type": "Point", "coordinates": [-9.1393, 38.7223] } },
    { "type": "Feature", "properties": { "day": 3, "kind": "poi", "name": "Belém Tower", "city": "Lisbon" }, "geometry": { "type": "Point", "coordinates": [-9.2160, 38.6916] } },
    { "type": "Feature", "properties": { "day": 5, "kind": "port", "city": "Guimarães" }, "geometry": { "type": "Point", "coordinates": [-8.2923, 41.4425] } },
    { "type": "Feature", "properties": { "day": 6, "kind": "port", "city": "Régua" }, "geometry": { "type": "Point", "coordinates": [-7.7865, 41.1619] } },
    { "type": "Feature", "properties": { "day": 7, "kind": "port", "city": "Barca d'Alva", "excursion": "Salamanca" }, "geometry": { "type": "Point", "coordinates": [-7.0000, 41.0300] } },
    { "type": "Feature", "properties": { "day": 7, "kind": "poi", "name": "Salamanca", "country": "ES" }, "geometry": { "type": "Point", "coordinates": [-5.6639, 40.9690] } },
    { "type": "Feature", "properties": { "day": 8, "kind": "port", "city": "Pinhão" }, "geometry": { "type": "Point", "coordinates": [-7.5475, 41.1919] } },
    { "type": "Feature", "properties": { "day": 10, "kind": "port", "city": "Afurada" }, "geometry": { "type": "Point", "coordinates": [-8.6500, 41.1400] } },
    { "type": "Feature", "properties": { "day": 10, "kind": "stay", "city": "Porto" }, "geometry": { "type": "Point", "coordinates": [-8.6291, 41.1579] } },
    { "type": "Feature", "properties": { "kind": "route", "mode": "river", "ship": "MS Gil Eanes", "from": "Gaia", "to": "Porto" }, "geometry": { "type": "LineString", "coordinates": [[-8.6176, 41.1333], [-7.7865, 41.1619], [-7.0000, 41.0300], [-7.5475, 41.1919], [-8.6291, 41.1579]] } }
  ]
}
```

## Validation checklist (local, deterministic)

- [ ] 9 nights total (Lisbon hotel 2 + ship 7), stops Day 2–11 in order.
- [ ] Ship constraint preserved: daylight sailing only; water-level/weather caveat kept once as cruise metadata, not per-stop.
- [ ] Salamanca correctly placed in Spain (excursion from Barca d'Alva), not Portugal.
- [ ] Meals collapsed to day metadata; restaurant/prose advice discarded, never tagged.
- [ ] Brochure noise discarded ("Alt Text from API", repeated Port Talk, marketing history).
- [ ] Every Overpass block parses and HTTP 200s; failures block render.
- [ ] GeoJSON valid FeatureCollection, no chatter in properties.
- [ ] Single Ember call, cost logged to `telemetry/muse_ember_traces.jsonl` (target: fractions of a cent).
