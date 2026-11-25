# Example fixture — Costa Rica tour quote (Exoticca PDF)

> Fifth canonical demo for Finna: vendor tour-quote PDF in, strict sequenced Overpass + GeoJSON out.
> Source PDF: `examples/costa-rica-quote.pdf` (8 pages, Exoticca Trip Quote #24571322, created 11/25/2026).
> Paste the Input into Finna; compare against Expected JSON. Ember should extract the day-by-day itinerary, flights, hotels, included vs. optional activities (with prices), and budget metadata — discarding sales footers and brochure prose.

## Input (PDF text, condensed from 8 pages)

```
Trip Quote #24571322 — Costa Rica in 8 Days - 7 Nights — Tropical Breeze & All Inclusive in Jaco — Price: $3,396 — Category Charm
02/16/2027: US - San José — flight to San José, transfer to hotel. Overnight San José. Accommodation: Homewood Suites by Hilton Cariari San José. Optional: Early check-in San José.
02/17/2027: San José - Arenal — Breakfast. Head to Arenal Volcano region. Guided hike of Arenal Volcano (included). Optional Paradise Hot Springs Experience (dinner included). Overnight Arenal. Accommodation: Eco Arenal Hotel.
02/18/2027: Arenal — Peñas Blancas River inflatable-raft excursion (included, bilingual guide). Optional sloth observation ('Lazy Territory') and guided night walk (Cerro Chato Biological Corridor, La Fortuna, ~800m). Overnight Arenal.
02/19/2027: Arenal — Free day. Optional hanging bridges / Cloud Forests Excursion. Overnight Arenal.
02/20/2027: Arenal - Jacó — Leave for Jaco Beach (Central Pacific Coast, surfing/sunsets/nightlife). All-inclusive hotel. Optional horseback riding (Herradura pools/waterfalls) or canopy zip-line (Los Sueños, 15 platforms, 14 cables, 2.5 miles). Overnight Jaco Beach. Accommodation: Best Western Jaco Beach All Inclusive Resort.
02/21/2027: Jacó — Leisure / water sports. Optional full-day Manuel Antonio National Park excursion (monkeys, sloths, beach swim). Overnight Jaco Beach.
02/22/2027: Jacó - San José — Transfer to capital. Optional VIP San José City Bus Tour incl. dinner (National Theater, Art Museum, Metropolitan Cathedral, Central Market). Overnight San José. Accommodation: Homewood Suites by Hilton Cariari.
02/23/2027: San José - US — shared shuttle to airport, flight home.
Flights: IAD→SJO 02/16 3:00am→8:50am (1 layover, Economy); SJO→IAD 02/23 4:15pm→12:15am+1 (1 technical stop, Economy). Baggage: 2× personal item, 2 cabin bags, no checked bag.
Included: departures from main US airports; intl flights US-SJO-US; 7 nights Charm hotels; 7 breakfasts; all transfers; visits/entrance as indicated; air taxes + fuel; all-inclusive in Jacó; bilingual EN/ES guide; 1 double room; Arenal Volcano hike; Peñas Blancas River Adventure.
Optional ($/person): Flex Light $99, Optima $149, Total $249; Early check-in $86; Hot Springs $124; Sloth $111; Night Walk $97; Cloud Forests $129; Horseback $138; Canopy $150; Manuel Antonio $121; SJ Bus Tour $125.
Not included: drinks, tips, unlisted services. Valid until 11/25/2026; pay 60% today, rest in installments. Cancellation coverage only for departures 60+ days out; coverage cost non-refundable.
(Footers discarded: "Call us anytime 24/7: 1-888-488-0592", "Trip quote number: 24571322 | Creation: 11/25/2026", "Visit https://www.exoticca.com".)
```

## Expected JSON (Ember output, before local validation)

```json
{
  "trip": {
    "title": "Costa Rica in 8 Days",
    "vendor": "Exoticca",
    "quote_number": "24571322",
    "quote_created": "11/25/2026",
    "price_usd": 3396,
    "category": "Charm",
    "dates": "02/16/2027 – 02/23/2027",
    "total_nights": 7,
    "room": "1 double room"
  },
  "stays": [
    { "seq": 1, "place": "Homewood Suites by Hilton Cariari San José", "city": "San José", "country": "CR", "nights": 1, "date": "02/16/2027", "note": "early check-in optional" },
    { "seq": 2, "place": "Eco Arenal Hotel", "city": "Arenal / La Fortuna", "country": "CR", "nights": 3, "dates": "02/17–02/19/2027" },
    { "seq": 3, "place": "Best Western Jaco Beach All Inclusive Resort", "city": "Jacó", "country": "CR", "nights": 2, "dates": "02/20–02/21/2027", "note": "all-inclusive" },
    { "seq": 4, "place": "Homewood Suites by Hilton Cariari San José", "city": "San José", "country": "CR", "nights": 1, "date": "02/22/2027" }
  ],
  "legs": [
    { "seq": 1, "from": "IAD", "to": "SJO", "mode": "flight", "date": "02/16/2027", "depart": "3:00am", "arrive": "8:50am", "stops": "1 layover", "cabin": "Economy" },
    { "seq": 2, "from": "San José", "to": "Arenal", "mode": "ground (inferred — vendor transfer)", "date": "02/17/2027" },
    { "seq": 3, "from": "Arenal", "to": "Jacó", "mode": "ground (inferred — vendor transfer)", "date": "02/20/2027" },
    { "seq": 4, "from": "Jacó", "to": "San José", "mode": "ground (inferred — vendor transfer)", "date": "02/22/2027" },
    { "seq": 5, "from": "SJO", "to": "IAD", "mode": "flight", "date": "02/23/2027", "depart": "4:15pm", "arrive": "12:15am+1", "stops": "1 technical stop", "cabin": "Economy", "transfer": "shared shuttle to SJO" }
  ],
  "activities_included": [
    { "name": "Guided Hike to the Arenal Volcano", "day": "02/17" },
    { "name": "Peñas Blancas River Adventure", "day": "02/18", "note": "inflatable rafts, bilingual naturalist guide" }
  ],
  "activities_optional": [
    { "name": "Early check-in San José", "price_usd": 86 },
    { "name": "Paradise Hot Springs Pass (incl. dinner)", "price_usd": 124, "day": "02/17" },
    { "name": "Sloth Observation Excursion ('Lazy Territory')", "price_usd": 111, "day": "02/18" },
    { "name": "Guided Night Walk (Cerro Chato, ~800m)", "price_usd": 97, "day": "02/18" },
    { "name": "Cloud Forests / Hanging Bridges Excursion", "price_usd": 129, "day": "02/19" },
    { "name": "Horseback Riding in Jacó (Herradura)", "price_usd": 138, "day": "02/20" },
    { "name": "Los Sueños Canopy Tour (15 platforms, 14 cables)", "price_usd": 150, "day": "02/20" },
    { "name": "Manuel Antonio National Park full-day", "price_usd": 121, "day": "02/21" },
    { "name": "San Jose City Bus Tour (incl. dinner)", "price_usd": 125, "day": "02/22" },
    { "name": "Flex Light cancellation coverage", "price_usd": 99 },
    { "name": "Flex Optima cancellation coverage", "price_usd": 149 },
    { "name": "Flex Total cancellation coverage", "price_usd": 249 }
  ],
  "pois": [
    { "name": "Arenal Volcano", "tags": { "natural": "volcano", "name": "Volcán Arenal" } },
    { "name": "Peñas Blancas River", "tags": { "waterway": "river", "name": "Río Peñas Blancas" } },
    { "name": "Manuel Antonio National Park", "tags": { "leisure": "nature_reserve", "name": "Parque Nacional Manuel Antonio" } },
    { "name": "National Theater (San José)", "tags": { "tourism": "attraction", "name": "Teatro Nacional de Costa Rica" } },
    { "name": "Metropolitan Cathedral (San José)", "tags": { "amenity": "place_of_worship", "name": "Catedral Metropolitana de San José" } },
    { "name": "Central Market (San José)", "tags": { "shop": "market", "name": "Mercado Central" } }
  ],
  "budget_terms": {
    "valid_until": "11/25/2026",
    "deposit": "60% today, rest in installments",
    "cancellation_note": "coverage only for departures 60+ days out; coverage cost non-refundable"
  },
  "discarded_chatter": [
    "Call us anytime 24/7: 1-888-488-0592",
    "Trip quote number / Creation footers",
    "Visit https://www.exoticca.com",
    "Marketing prose (vibrant landscapes, abundant treasures)"
  ]
}
```

## Expected Overpass QL (validated locally)

```overpass
// San José — hotels + theater + cathedral + market
[out:json][timeout:25];
area["name"="San José"]["admin_level"="8"]->.s;
(
  nwr(area.s)["tourism"="hotel"]["name"="Homewood Suites by Hilton Cariari San José"];
  nwr(area.s)["tourism"="attraction"]["name"="Teatro Nacional de Costa Rica"];
  nwr(area.s)["amenity"="place_of_worship"]["name"="Catedral Metropolitana de San José"];
  nwr(area.s)["shop"="market"];
);
out center;
```

```overpass
// Arenal — volcano + hot springs + hanging bridges
[out:json][timeout:25];
(
  node["natural"="volcano"]["name"="Volcán Arenal"];
  nwr["tourism"="hot_spring"]["name"~"Arenal",i];
  nwr["tourism"="attraction"]["name"~"hanging bridge",i];
  relation["waterway"="river"]["name"="Río Peñas Blancas"];
);
out center;
```

```overpass
// Jacó + Manuel Antonio National Park
[out:json][timeout:25];
area["name"="Jacó"]["admin_level"="9"]->.j;
(
  nwr(area.j)["tourism"="hotel"]["name"="Best Western Jaco Beach All Inclusive Resort"];
  nwr["leisure"="nature_reserve"]["name"="Parque Nacional Manuel Antonio"];
);
out center;
```

```overpass
// Airports — IAD + SJO
[out:json][timeout:25];
(
  node["aeroway"="aerodrome"]["iata"="IAD"];
  node["aeroway"="aerodrome"]["iata"="SJO"];
);
out center;
```

## Expected GeoJSON (sequenced route, coordinates approximate)

```json
{
  "type": "FeatureCollection",
  "features": [
    { "type": "Feature", "properties": { "seq": 1, "kind": "stay", "place": "Homewood Suites Cariari", "city": "San José", "nights": 1 }, "geometry": { "type": "Point", "coordinates": [-84.1980, 9.9980] } },
    { "type": "Feature", "properties": { "seq": 2, "kind": "stay", "place": "Eco Arenal Hotel", "city": "Arenal", "nights": 3 }, "geometry": { "type": "Point", "coordinates": [-84.6453, 10.4719] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Arenal Volcano" }, "geometry": { "type": "Point", "coordinates": [-84.7033, 10.4633] } },
    { "type": "Feature", "properties": { "seq": 3, "kind": "stay", "place": "Best Western Jaco Beach", "city": "Jacó", "nights": 2 }, "geometry": { "type": "Point", "coordinates": [-84.6333, 9.6167] } },
    { "type": "Feature", "properties": { "kind": "poi", "name": "Manuel Antonio National Park" }, "geometry": { "type": "Point", "coordinates": [-84.1366, 9.3925] } },
    { "type": "Feature", "properties": { "seq": 4, "kind": "stay", "place": "Homewood Suites Cariari", "city": "San José", "nights": 1 }, "geometry": { "type": "Point", "coordinates": [-84.1980, 9.9980] } },
    { "type": "Feature", "properties": { "seq": 1, "kind": "leg", "mode": "flight", "from": "IAD", "to": "SJO" }, "geometry": { "type": "LineString", "coordinates": [[-77.4565, 38.9531], [-84.2048, 9.9939]] } },
    { "type": "Feature", "properties": { "seq": 2, "kind": "leg", "mode": "ground", "from": "San José", "to": "Arenal" }, "geometry": { "type": "LineString", "coordinates": [[-84.1980, 9.9980], [-84.6453, 10.4719]] } },
    { "type": "Feature", "properties": { "seq": 3, "kind": "leg", "mode": "ground", "from": "Arenal", "to": "Jacó" }, "geometry": { "type": "LineString", "coordinates": [[-84.6453, 10.4719], [-84.6333, 9.6167]] } },
    { "type": "Feature", "properties": { "seq": 4, "kind": "leg", "mode": "ground", "from": "Jacó", "to": "San José" }, "geometry": { "type": "LineString", "coordinates": [[-84.6333, 9.6167], [-84.1980, 9.9980]] } },
    { "type": "Feature", "properties": { "seq": 5, "kind": "leg", "mode": "flight", "from": "SJO", "to": "IAD" }, "geometry": { "type": "LineString", "coordinates": [[-84.2048, 9.9939], [-77.4565, 38.9531]] } }
  ]
}
```

## Validation checklist (local, deterministic)

- [ ] 7 nights total (San José 1 + Arenal 3 + Jacó 2 + San José 1), dates 02/16–02/23/2027 in order.
- [ ] 2 flights with times/stops/cabin/baggage (IAD→SJO, SJO→IAD); 3 ground transfers explicitly marked inferred.
- [ ] Included vs. optional split exact: 2 included activities; 12 optional lines with prices preserved.
- [ ] Budget metadata kept ($3,396, Charm, quote #24571322, valid-until, 60% deposit, cancellation terms) — never emitted as map tags.
- [ ] Sales footers discarded (phone, quote-number footers, exoticca.com) — never tagged.
- [ ] Every Overpass block parses and HTTP 200s; failures degrade to city-centroid fallback with `fallback:true` + reason.
- [ ] GeoJSON valid FeatureCollection, no chatter in properties.
- [ ] Single Ember call, cost logged to `telemetry/muse_ember_traces.jsonl` (target: fractions of a cent).
