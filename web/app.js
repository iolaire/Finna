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
  var picked = typeof p.source === "string" && p.source.indexOf("ember-pick:") === 0;
  if (picked) h += '<br><span class="badge pick">chosen by Ember among local candidates</span>';
  if (p.matched) h += "<br>" + (picked ? "picked: " : "matched OSM: ") + p.matched;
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
var lastFc = null;
function saveBlob(blob, name) {
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
}
document.getElementById("dl-gj").onclick = function () {
  if (lastFc) saveBlob(new Blob([JSON.stringify(lastFc, null, 1)], { type: "application/geo+json" }), "finna-trip.geojson");
};
document.getElementById("dl-gpx").onclick = function () {
  if (!lastFc) return;
  fetch("/gpx", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(lastFc) })
    .then(function (r) { if (!r.ok) throw new Error("gpx HTTP " + r.status); return r.blob(); })
    .then(function (b) { saveBlob(b, "finna-trip.gpx"); })
    .catch(function (e) { costEl.textContent = "GPX export failed: " + e.message; });
};
function showGeoJSON(fc, meta, refit) {
  lastFc = fc;
  document.getElementById("dl-gj").disabled = !fc.features.length;
  document.getElementById("dl-gpx").disabled = !fc.features.length;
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

function kb(n) { return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.round(n / 1024) + " KB"; }
function imageRouteText(r) {
  var t = r.src_width ? r.src_width + "x" + r.src_height : r.src_mime;
  if (r.resized) t += " → " + r.out_width + "x" + r.out_height;
  return t + ", " + kb(r.src_bytes) + (r.out_bytes !== r.src_bytes ? " → " + kb(r.out_bytes) : "");
}
function audioRouteText(r) {
  return r.src_seconds + "s" + (r.out_seconds !== r.src_seconds ? " → " + r.out_seconds + "s" : "") + ", " +
    kb(r.src_bytes) + " → " + kb(r.out_bytes) + " MP3";
}
function compilePayload(formData, label) {
  setBusy(true, "Compiling " + label + "… (one at a time)");
  resetFlow(); setStage("san", "done"); setStage("emb", "active");
  costEl.textContent = ""; chatterEl.textContent = "";
  var priv = document.getElementById("private").checked;
  var nocache = document.getElementById("nocache").checked;
  var qs = [];
  if (priv) qs.push("date_offset=true");
  if (nocache) qs.push("force=true");
  fetch("/compile" + (qs.length ? "?" + qs.join("&") : ""), { method: "POST", body: formData })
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
        (b.image_route ? " · image: " + imageRouteText(b.image_route) : "") +
        (b.audio_route ? " · audio: " + audioRouteText(b.audio_route) : "") +
        (b.redactions ? " · redacted " + JSON.stringify(b.redactions) : "");
      var chat = (b.itinerary.discarded_chatter || []).slice(0, 3).join(" / ");
      if (chat) chatterEl.textContent = "discarded chatter: " + chat;
      var it = b.itinerary;
      lastOutput = { itinerary: it, body: b };
      document.getElementById("show-io").disabled = false;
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
      var picks = null;
      var disambigOut = document.getElementById("disambig-out");
      disambigOut.textContent = "";
      // Opt-in (checkbox, off by default): one extra Ember call that picks among LOCAL candidates. Coordinates never go to Ember.
      function runDisambiguation() {
        if (!document.getElementById("disambig").checked) return Promise.resolve();
        statusEl.textContent = "Resolving ambiguous places (one extra Ember call, only if any are ambiguous)…";
        return fetch("/disambiguate" + (nocache ? "?force=true" : ""), {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ itinerary: b.itinerary })
        }).then(function (r) {
          if (!r.ok) throw new Error("disambiguate HTTP " + r.status);
          return r.json();
        }).then(function (d) {
          var rep = d.report || {};
          picks = d.picks || null;
          if (rep.cost_usd) { sessSpend += rep.cost_usd; document.getElementById("sess").textContent = "$" + sessSpend.toFixed(4); }
          var popn = Object.keys(rep.population_picks || {}).map(function (k) { return rep.population_picks[k]; });
          var popLine = popn.length ? "\n  by population rule (no model, $0): " + popn.join(", ") : "";
          if (!rep.items) { disambigOut.textContent = "Disambiguation: nothing needed a model call, $0" + popLine; return; }
          var lines = ["Disambiguation: " + rep.items + " ambiguous · " + Object.keys(rep.choices || {}).filter(function (k) { return rep.choices[k]; }).length + " picked · " +
            (rep.cache_hit ? "cached, $0" : rep.calls + " extra call, $" + rep.cost_usd) + " · " + rep.latency_ms + "ms"];
          (rep.offered || []).forEach(function (it) {
            var pk = picks && picks[it.item];
            lines.push("  " + it.written_as + (it.city ? " (" + it.city + ")" : "") + " → " + (pk ? pk.label : "none, local pin kept") +
              "  [" + it.candidates.length + " candidates]");
          });
          disambigOut.textContent = lines.join("\n") + popLine;
        }).catch(function (e) {
          disambigOut.textContent = "Disambiguation skipped (" + e + "): local pins kept.";
        });
      }
      function drawLive(note) {
        return fetch("/geojson", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ compiled_itinerary: b.itinerary, overpass: b.overpass, tiers: tiers, picks: picks }),
        }).then(function (r) {
          if (!r.ok) throw new Error("geojson HTTP " + r.status);
          return r.json();
        }).then(function (fc) {
          showGeoJSON(fc, costEl.textContent, tiers.length === 0);
          setStage("ren", "done");
        });
      }
      setStage("prb", "active");
      return runDisambiguation().then(function () { setStage("prb", "active"); return drawLive(); }).then(function () {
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
  if (pdf) {
    if (pdf.type.indexOf("image/") === 0 && pdf.size > 8000000) { statusEl.textContent = "Image is larger than 8 MB."; return; }
    if (pdf.size > 60000000) { statusEl.textContent = "File is larger than 60 MB."; return; }
    var kind = pdf.type.indexOf("image/") === 0 ? "screenshot" : (pdf.type.indexOf("audio/") === 0 || /\.(aifc?|aif|m4a|mp3|wav|ogg|flac|webm)$/i.test(pdf.name)) ? "narration" : "PDF";
    fd.append("file", pdf); setLastInput({ kind: kind, file: pdf }); compilePayload(fd, kind);
  }
  else {
    var t = document.getElementById("paste").value.trim();
    if (!t) { statusEl.textContent = "Paste text, or choose a PDF, screenshot or audio narration."; return; }
    fd.append("text", t); setLastInput({ kind: "text", text: t }); compilePayload(fd, "trip");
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
    // Recorded input and Ember output for this demo, so the input -> output popup works here too.
    document.getElementById("show-io").disabled = true;
    fetch("/demo/" + name.replace(/\.geojson$/, ".io.json")).then(function (r) { return r.ok ? r.json() : null; }).then(function (io) {
      if (!io) return;
      setLastInput({ kind: io.input.kind, text: io.input.text });
      // Put the demo's input in the paste box (clear any chosen file so Compile trip uses the text).
      document.getElementById("paste").value = io.input.text;
      fileInput.value = "";
      showPreview();
      lastOutput = { itinerary: io.body.itinerary, body: io.body, recorded: true };
      document.getElementById("show-io").disabled = false;
    }).catch(function () {});
  }).catch(function (e) { setBusy(false); statusEl.textContent = "Demo load failed: " + e; });
}
document.getElementById("demo-pl").onclick = function () { loadDemo("poland.geojson", "September Poland trip"); };
document.getElementById("demo-cr").onclick = function () { loadDemo("costa-rica.geojson", "Costa Rica vendor quote"); };

// Image upload: preview, and accept screenshots pasted from the clipboard.
var fileInput = document.getElementById("pdf");
function isAudioFile(f) { return f && (f.type.indexOf("audio/") === 0 || /\.(aifc?|aif|m4a|mp3|wav|ogg|flac|webm)$/i.test(f.name)); }
function showPreview() {
  var f = fileInput.files[0], wrap = document.getElementById("imgwrap"), img = document.getElementById("imgprev");
  var awrap = document.getElementById("audwrap"), aud = document.getElementById("audprev");
  if (f && f.type.indexOf("image/") === 0) {
    if (img.src) URL.revokeObjectURL(img.src);
    img.src = URL.createObjectURL(f); wrap.style.display = "block";
  } else { wrap.style.display = "none"; }
  if (isAudioFile(f)) {
    if (aud.src) URL.revokeObjectURL(aud.src);
    aud.src = URL.createObjectURL(f); awrap.style.display = "block";
  } else { awrap.style.display = "none"; aud.removeAttribute("src"); }
}
fileInput.addEventListener("change", showPreview);
document.addEventListener("paste", function (e) {
  var items = (e.clipboardData && e.clipboardData.items) || [];
  for (var i = 0; i < items.length; i++) {
    if (items[i].kind === "file" && items[i].type.indexOf("image/") === 0) {
      var dt = new DataTransfer();
      dt.items.add(items[i].getAsFile());
      fileInput.files = dt.files;
      showPreview();
      statusEl.textContent = "Screenshot pasted. Press Compile trip.";
      e.preventDefault();
      return;
    }
  }
});

// Input -> output popup: shows what was sent and what Muse Ember returned, side by side.
var lastInput = null, lastOutput = null, inputUrl = null;
function setLastInput(inp) {
  if (inputUrl) { URL.revokeObjectURL(inputUrl); inputUrl = null; }
  if (inp.file) inputUrl = URL.createObjectURL(inp.file);
  lastInput = inp;
  lastOutput = null;
  document.getElementById("show-io").disabled = true;
}
function el(tag, text, cls) {
  var n = document.createElement(tag);
  if (text !== undefined && text !== null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function table(headers, rows) {
  var t = el("table"), h = el("tr");
  headers.forEach(function (x) { h.appendChild(el("th", x)); });
  t.appendChild(h);
  rows.forEach(function (r) {
    var tr = el("tr");
    r.forEach(function (c) { tr.appendChild(el("td", c === undefined || c === null ? "" : c)); });
    t.appendChild(tr);
  });
  return t;
}
function renderInput(box) {
  box.textContent = "";
  box.appendChild(el("h2", "Input" + (lastInput ? " (" + lastInput.kind + ")" : "")));
  if (!lastInput) { box.appendChild(el("div", "Compile a trip first.")); return; }
  var f = lastInput.file;
  if (!f) { box.appendChild(el("pre", lastInput.text)); return; }
  var info = f.name + " · " + kb(f.size);
  box.appendChild(el("div", info, "sum"));
  if (f.type.indexOf("image/") === 0) {
    var img = el("img"); img.src = inputUrl; img.alt = "uploaded screenshot"; box.appendChild(img);
  } else if (f.type.indexOf("video/") === 0) {
    var v = el("video"); v.src = inputUrl; v.controls = true; v.style.width = "100%"; box.appendChild(v);
  } else if (isAudioFile(f)) {
    var a = el("audio"); a.src = inputUrl; a.controls = true; a.style.width = "100%"; box.appendChild(a);
    var al = el("a", "Open audio in a new tab"); al.href = inputUrl; al.target = "_blank"; al.rel = "noopener";
    box.appendChild(el("div")).appendChild(al);
  } else {
    var pl = el("a", "Open PDF in a new tab"); pl.href = inputUrl; pl.target = "_blank"; pl.rel = "noopener";
    box.appendChild(el("div")).appendChild(pl);
    var fr = el("iframe"); fr.src = inputUrl; fr.style.cssText = "width:100%;height:70vh;border:1px solid #ddd;margin-top:8px"; box.appendChild(fr);
  }
}
function renderOutput(box) {
  box.textContent = "";
  box.appendChild(el("h2", "Muse Ember output (structured)"));
  if (!lastOutput) { box.appendChild(el("div", "No result yet.")); return; }
  var it = lastOutput.itinerary, b = lastOutput.body, trip = it.trip || {};
  box.appendChild(el("div", (trip.title || "(untitled)") + (trip.total_nights ? " · " + trip.total_nights + " nights" : ""), "sum"));
  if (lastOutput.recorded) box.appendChild(el("div", "Seeded demo: this is the recorded Muse Ember output for the input on the left.", "sum"));
  box.appendChild(el("div", (lastOutput.recorded ? "cost when recorded" : (b.cache_hit ? "from cache" : "live call")) + " · $" + b.cost_usd + (lastOutput.recorded ? "" : " · " + b.latency_ms + "ms") + " · tokens in/out " +
    ((b.usage || {}).prompt_tokens || "?") + "/" + ((b.usage || {}).completion_tokens || "?")));
  box.appendChild(el("h3", "Stays (" + (it.stays || []).length + ")"));
  box.appendChild(table(["#", "As written", "Resolved city", "Country", "Nights", "Note"],
    (it.stays || []).map(function (x) { return [x.seq, x.input_label, x.canonical_city, x.country, x.nights, x.note]; })));
  box.appendChild(el("h3", "Legs (" + (it.legs || []).length + ")"));
  box.appendChild(table(["#", "From", "To", "Mode"],
    (it.legs || []).map(function (x) { return [x.seq, x.from, x.to, x.mode]; })));
  box.appendChild(el("h3", "Points of interest (" + (it.pois || []).length + ")"));
  box.appendChild(table(["Name", "City"], (it.pois || []).map(function (x) { return [x.name, x.city]; })));
  if ((it.budget_terms || []).length) {
    box.appendChild(el("h3", "Budget terms (" + it.budget_terms.length + ")"));
    box.appendChild(table(["Label", "Amount"], it.budget_terms.map(function (x) { return [x.label, x.amount]; })));
  }
  var ch = it.discarded_chatter || [];
  box.appendChild(el("h3", "Discarded chatter (" + ch.length + ")"));
  ch.forEach(function (c) { box.appendChild(el("div", c, "drop")); });
  var d = el("details"); d.style.marginTop = "14px";
  d.appendChild(el("summary", "Raw JSON"));
  d.appendChild(el("pre", JSON.stringify(it, null, 1)));
  box.appendChild(d);
}
var modal = document.getElementById("modal");
function closeModal() { modal.classList.remove("open"); }
document.getElementById("show-io").onclick = function () {
  renderInput(document.getElementById("min"));
  renderOutput(document.getElementById("mout"));
  modal.classList.add("open");
};
document.getElementById("mclose").onclick = closeModal;
modal.addEventListener("click", function (e) { if (e.target === modal) closeModal(); });
document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
