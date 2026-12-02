// Finna map UI: one in-flight compile at a time; layers from validated GeoJSON.
var map = new maplibregl.Map({
  container: "map",
  style: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
  center: [10, 50], zoom: 3
});
map.addControl(new maplibregl.NavigationControl());

var goBtn = document.getElementById("go");
var statusEl = document.getElementById("status");
var costEl = document.getElementById("cost");
var chatterEl = document.getElementById("chatter");

function setBusy(b, msg) {
  goBtn.disabled = b;
  document.getElementById("demo-pl").disabled = b;
  document.getElementById("demo-cr").disabled = b;
  statusEl.textContent = msg || "";
}

var sessSpend = 0, sessCalls = 0;
function trackSession(cost) {
  sessCalls += 1;
  sessSpend += (cost || 0);
  document.getElementById("sess").textContent = "$" + sessSpend.toFixed(4);
  document.getElementById("sesscalls").textContent = sessCalls;
}
var STAGES = ["san", "emb", "prb", "ren"];
function setStage(id, state, label) {
  var el = document.getElementById("st-" + id);
  el.className = state;
  var glyph = state === "done" ? "●" : state === "active" ? "●" : state === "err" ? "●" : "○";
  el.textContent = glyph + " " + (label || el.textContent.slice(2));
}
function resetFlow() { STAGES.forEach(function (s) { setStage(s, "", null); }); }
function refreshSpend() {
  fetch("/spend").then(function (r) { return r.json(); }).then(function (s) {
    document.getElementById("spent").textContent = "$" + s.spent_usd.toFixed(4);
    document.getElementById("calls").textContent = s.calls;
    document.getElementById("spendfill").style.width = Math.min(100, s.spent_usd / s.budget_usd * 100) + "%";
  }).catch(function () {});
}
refreshSpend();
setInterval(refreshSpend, 30000);

function popupHtml(p) {
  var h = "<b>" + (p.kind || "") + "</b>";
  if (p.city) h += " — " + p.city;
  if (p.seq) h += " #" + p.seq;
  if (p.nights) h += " (" + p.nights + "n)";
  if (p.place) h += "<br>" + p.place;
  if (p.address) h += "<br><small>" + p.address + "</small>";
  if (p.name) h += "<br>" + p.name;
  if (p.mode) h += "<br>mode: " + p.mode;
  if (p.note) h += "<br><i>" + p.note + "</i>";
  if (p.fallback) h += '<br><span class="badge fallback">fallback: ' + p.fallback_reason + "</span>";
  if (p.mode && p.mode.indexOf("inferred") !== -1) h += '<br><span class="badge inferred">inferred</span>';
  if (p.matched) h += "<br>matched OSM: " + p.matched;
  if (p.source) h += "<br><small>source: " + p.source + "</small>";
  return h;
}

var layerIds = [];
function clearLayers() {
  layerIds.forEach(function (id) {
    if (map.getLayer(id)) map.removeLayer(id);
    if (map.getSource(id)) map.removeSource(id);
  });
  layerIds = [];
  document.querySelectorAll(".maplibregl-popup").forEach(function (e) { e.remove(); });
}

var LAYER_DEFS = [
  { id: "lyr-stay", filter: function (f) { return f.properties.kind === "stay"; },
    paint: { "circle-radius": 9, "circle-color": "#1a73e8", "circle-stroke-width": 2, "circle-stroke-color": "#fff" }, type: "circle" },
  { id: "lyr-poi", filter: function (f) { return f.properties.kind === "poi"; },
    paint: { "circle-radius": 6, "circle-color": "#e8710a", "circle-stroke-width": 2, "circle-stroke-color": "#fff" }, type: "circle" },
  { id: "lyr-leg-ground", filter: function (f) { return f.properties.kind === "leg" && f.properties.mode !== "flight"; },
    paint: { "line-color": "#1a73e8", "line-width": 2 }, type: "line" },
  { id: "lyr-leg-flight", filter: function (f) { return f.properties.kind === "leg" && f.properties.mode === "flight"; },
    paint: { "line-color": "#d93025", "line-width": 2, "line-dasharray": [2, 2] }, type: "line" }
];
function showGeoJSON(fc, meta, refit) {
  if (refit !== false) { clearLayers(); }
  var bounds = new maplibregl.LngLatBounds();
  fc.features.forEach(function (f) {
    if (f.geometry.type === "Point") bounds.extend(f.geometry.coordinates);
    else f.geometry.coordinates.forEach(function (c) { bounds.extend(c); });
  });
  function addLayer(def) {
    var id = def.id;
    var data = { type: "FeatureCollection", features: fc.features.filter(def.filter) };
    if (map.getSource(id)) { map.getSource(id).setData(data); return; }
    map.addSource(id, { type: "geojson", data: data });
    var spec = { id: id, type: def.type, source: id };
    if (def.type === "line") { spec.paint = def.paint; spec.layout = { "line-join": "round", "line-cap": "round" }; }
    else spec.paint = def.paint;
    map.addLayer(spec);
    layerIds.push(id);
    map.on("click", id, function (e) {
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(popupHtml(e.features[0].properties)).addTo(map);
    });
    map.on("mouseenter", id, function () { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", id, function () { map.getCanvas().style.cursor = ""; });
  }
  LAYER_DEFS.forEach(addLayer);
  if (refit !== false && !bounds.isEmpty()) map.fitBounds(bounds, { padding: 60 });
  var extra = "";
  if (fc.omitted && fc.omitted.length) extra = " · OMITTED (no coordinates): " + fc.omitted.join("; ");
  var fb = fc.features.filter(function (f) { return f.properties.fallback; }).length;
  if (fb) extra += " · " + fb + " fallback pin(s)";
  if (!fc.features.length) extra += " · NO PINS — probe found nothing and no fallback coordinates";
  costEl.textContent = (meta || "") + extra;
  refreshSpend();
}

function compilePayload(formData, label) {
  setBusy(true, "Compiling " + label + "… (one at a time)");
  resetFlow(); setStage("san", "done"); setStage("emb", "active");
  costEl.textContent = ""; chatterEl.textContent = "";
  var priv = document.getElementById("private").checked;
  fetch("/compile" + (priv ? "?date_offset=true" : ""), { method: "POST", body: formData })
    .then(function (r) { return r.json().then(function (b) { return { status: r.status, body: b }; }); })
    .then(function (res) {
      if (res.status !== 200) { setBusy(false); setStage("emb", "err"); statusEl.textContent = "Error: " + JSON.stringify(res.body).slice(0, 200); return; }
      setStage("emb", "done"); setStage("prb", "active");
      var b = res.body;
      statusEl.textContent = (b.cache_hit ? "[cache] " : "[live] ") + b.itinerary.trip.title +
        " — " + b.itinerary.stays.length + " stays, " + b.overpass.length + " queries";
      var u = b.usage || {};
      trackSession(b.cost_usd);
      costEl.textContent = "tokens in/out " + (u.prompt_tokens || "?") + "/" + (u.completion_tokens || "?") +
        " · cost $" + b.cost_usd + " · " + b.latency_ms + "ms" +
        (b.pdf_route ? " · pdf: " + b.pdf_route.route : "") +
        (b.redactions ? " · redacted " + JSON.stringify(b.redactions) : "");
      var chat = (b.itinerary.discarded_chatter || []).slice(0, 3).join(" / ");
      if (chat) chatterEl.textContent = "discarded chatter: " + chat;
      var it = b.itinerary;
      var kept = [];
      kept.push((it.stays || []).length + " stays" + ((it.trip && it.trip.total_nights) ? " (" + it.trip.total_nights + "n)" : ""));
      kept.push((it.legs || []).length + " legs");
      kept.push((it.pois || []).length + " named POIs");
      kept.push((it.budget_terms || []).length + " budget terms isolated");
      kept.push((it.discarded_chatter || []).length + " chatter fragments dropped");
      var red = b.redactions || {};
      var redn = (red.confirmations || 0) + (red.etickets || 0) + (red.emails || 0) + (red.phones || 0);
      if (redn) kept.push(redn + " PII items redacted pre-call");
      if (b.offset_days) kept.push("dates shifted " + b.offset_days + "d (Private mode)");
      document.getElementById("kept").textContent = "kept: " + kept.join(" · ");
      document.getElementById("itjson").textContent = JSON.stringify(it, null, 1);
      var nq = b.overpass.length;
      var t0 = Date.now();
      var tiers = [];
      function drawLive(note) {
        return fetch("/geojson", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ compiled_itinerary: b.itinerary, overpass: b.overpass, tiers: tiers }),
        }).then(function (r) {
          if (!r.ok) throw new Error("geojson HTTP " + r.status);
          return r.json();
        }).then(function (fc) {
          showGeoJSON(fc, costEl.textContent, tiers.length === 0);
          setStage("ren", "done");
        });
      }
      setStage("prb", "active");
      return drawLive().then(function () {
        statusEl.textContent = "Local pins drawn from offline data — now probing " + nq + " Overpass queries to refine them (cached probes are instant).";
        var chain = Promise.resolve();
        b.overpass.forEach(function (block, i) {
          chain = chain.then(function () {
            statusEl.textContent = "Probing " + (i + 1) + "/" + nq + " (" + block.id + ")… " + Math.round((Date.now() - t0) / 1000) + "s elapsed";
            return fetch("/probe", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify(block)
            }).then(function (r) {
              if (!r.ok) throw new Error("probe HTTP " + r.status);
              return r.json();
            }).then(function (t) {
              tiers.push(t);
              return drawLive();
            }).catch(function (e) {
              statusEl.textContent = "Probe " + block.id + " failed (" + e + ") — keeping local pin, continuing.";
            });
          });
        });
        return chain.then(function () {
          setBusy(false); setStage("prb", "done");
          var cached = tiers.filter(function (t) { return t.cached; }).length;
          statusEl.textContent = "Map complete: " + nq + " probes (" + cached + " cached) — pins refined where Overpass answered, local pins elsewhere.";
        });
      }).catch(function (e) {
        setBusy(false); setStage("prb", "err");
        statusEl.textContent = "Render failed: " + e + " — the compile above succeeded; retry to reuse cached probes.";
      });
    })
    .catch(function (e) { setBusy(false); setStage("emb", "err"); statusEl.textContent = "Failed: " + e; });
}

goBtn.onclick = function () {
  var pdf = document.getElementById("pdf").files[0];
  var fd = new FormData();
  if (pdf) { fd.append("file", pdf); compilePayload(fd, "PDF"); }
  else {
    var t = document.getElementById("paste").value.trim();
    if (!t) { statusEl.textContent = "Paste text or choose a PDF."; return; }
    fd.append("text", t); compilePayload(fd, "trip");
  }
};

function loadDemo(name, title) {
  setBusy(true, "Loading seeded demo: " + title + "…");
  resetFlow();
  fetch("/demo/" + name).then(function (r) { return r.json(); }).then(function (fc) {
    setBusy(false); setStage("ren", "done");
    statusEl.textContent = "[seeded demo] " + title + " — " + fc.features.length + " features (cached, $0)";
    document.getElementById("kept").textContent = "seeded demo — pre-rendered GeoJSON, no live extraction (compile your own trip above to see the cleanup)";
    document.getElementById("itjson").textContent = "";
    showGeoJSON(fc, "seeded from /demo/" + name);
  }).catch(function (e) { setBusy(false); statusEl.textContent = "Demo load failed: " + e; });
}
document.getElementById("demo-pl").onclick = function () { loadDemo("poland.geojson", "September Poland trip"); };
document.getElementById("demo-cr").onclick = function () { loadDemo("costa-rica.geojson", "Costa Rica vendor quote"); };
