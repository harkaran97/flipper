/*
 * Flipper web app. Plain JS, no build step, served by the backend at /app/.
 * Screens: Deals (#/), Saved (#/saved), Projects (#/projects), Car (#/car/<id>).
 * Every number shown comes from the API — nothing money-related is computed here
 * except splitting fix cost into parts and labour for the breakdown.
 */
(function () {
  "use strict";

  const API = "/api/v1";
  const HIDDEN_KEY = "flipper:hidden";
  const screen = document.getElementById("screen");
  // One persistent container per screen. Switching tabs only shows/hides them,
  // and a container is rewritten only when its HTML actually changes — so photos
  // are not torn down and re-created (which made them blink).
  const views = {};
  const viewHtml = {};
  ["feed", "saved", "projects", "car"].forEach((name) => {
    const el = document.createElement("section");
    el.hidden = true;
    screen.appendChild(el);
    views[name] = el;
  });
  function paint(name, html) {
    if (viewHtml[name] === html) return;
    viewHtml[name] = html;
    views[name].innerHTML = html;
  }

  const CLASSES = {
    strong: { label: "Great deal", cls: "great", why: "Big profit, fixes you can do yourself, and plenty of similar cars to compare with." },
    speculative: { label: "Worth checking", cls: "check", why: "Good profit, but less certain. Worth a closer look before you go and see it." },
    worth_a_look: { label: "Risky", cls: "risky", why: "Thin margin or a vague listing. Only worth it if you know this car well." },
  };
  const BEST_CASE_WHY = "The seller doesn't mention any faults, so this assumes nothing else is wrong. Check it in person.";
  const SEVERITY = {
    critical: ["Serious", "serious"], high: ["Serious", "serious"],
    medium: ["Medium", "medium"], low: ["Minor", "minor"],
  };

  const ICON_CAR = '<svg class="car" viewBox="0 0 140 62" aria-hidden="true"><path d="M10 44V35l12-5 16-15h46l20 15 24 4 4 10"/><path d="M6 46h128"/><circle cx="38" cy="46" r="8"/><circle cx="104" cy="46" r="8"/><path d="M40 30h62"/></svg>';
  const ICON_HEART = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.35-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.65-7 10-7 10z"/></svg>';
  const ICON_WRENCH = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-.5-.5-2.5z"/></svg>';
  const ICON_X = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  const ICON_BACK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>';
  const ICON_OUT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg>';
  const ICON_SEARCH = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>';

  const state = { feed: null, saved: null, builds: null, status: null, filter: "all", lastList: "#/" };

  // ---------- helpers ----------
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const money = (pence) => "£" + Math.round((pence || 0) / 100).toLocaleString("en-GB");
  const plural = (n, one, many) => (n === 1 ? one : many);

  function days(d) {
    if (!d) return "";
    const whole = Math.floor(d), half = d - whole >= 0.5;
    const txt = (whole ? String(whole) : "") + (half ? "½" : "");
    return `${txt || "0"} ${d <= 1 ? "day" : "days"}`;
  }

  function ago(iso) {
    if (!iso) return "";
    const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    if (mins < 60) return `Listed ${Math.max(mins, 1)} ${plural(mins, "minute", "minutes")} ago`;
    const hrs = Math.round(mins / 60);
    if (hrs < 24) return `Listed ${hrs} ${plural(hrs, "hour", "hours")} ago`;
    const d = Math.round(hrs / 24);
    return d === 1 ? "Listed yesterday" : `Listed ${d} days ago`;
  }

  function checkedText(iso) {
    if (!iso) return { text: "Not checked eBay yet", stale: true };
    const t = new Date(iso), now = new Date();
    const time = t.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
    const dayDiff = Math.round((new Date(now.toDateString()) - new Date(t.toDateString())) / 86400000);
    const when = dayDiff === 0 ? "today" : dayDiff === 1 ? "yesterday" : t.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
    return { text: `Checked eBay ${when} at ${time}`, stale: dayDiff > 1 };
  }

  function metaLine(c) {
    const parts = [];
    if (c.mileage) parts.push(`${c.mileage.toLocaleString("en-GB")} miles`);
    if (c.location) parts.push(c.location);
    if (c.distance_miles != null) parts.push(`${c.distance_miles} ${plural(c.distance_miles, "mile", "miles")} away`);
    return parts.join(" · ");
  }

  function needsLine(c) {
    const names = (c.fault_names || []).join(", ");
    const work = c.total_man_days ? `about ${days(c.total_man_days)} work` : "";
    if (!names) return "No faults mentioned by the seller";
    return work ? `Needs ${names} · ${work}` : `Needs ${names}`;
  }

  const classOf = (c) => CLASSES[c.opportunity_class] || CLASSES.worth_a_look;

  function photoHtml(c, extraClass) {
    const cls = classOf(c);
    const img = c.image_url ? `<img src="${esc(c.image_url)}" alt="" loading="lazy" onerror="this.parentNode.classList.remove('has-img');this.remove()">` : "";
    return `<div class="photo ${c.image_url ? "has-img" : ""} ${extraClass || ""}">
      ${extraClass === "no-chip" ? "" : `<span class="chip ${cls.cls}">${esc(cls.label)}</span>`}
      ${img}${ICON_CAR}<span class="make">${esc(c.make || "")}</span></div>`;
  }

  // ---------- hidden ("Not for me"), per device ----------
  function hiddenIds() {
    try { return new Set(JSON.parse(localStorage.getItem(HIDDEN_KEY) || "[]")); } catch (e) { return new Set(); }
  }
  function setHidden(ids) {
    try { localStorage.setItem(HIDDEN_KEY, JSON.stringify([...ids])); } catch (e) { /* private mode */ }
  }

  // ---------- API ----------
  async function api(path, opts) {
    const res = await fetch(API + path, opts);
    if (!res.ok) throw new Error(`${res.status} on ${path}`);
    return res.json();
  }
  const loadFeed = async () => (state.feed = (await api("/opportunities?limit=100")).opportunities);
  const loadSaved = async () => (state.saved = (await api("/opportunities/saved")).opportunities);
  const loadBuilds = async () => (state.builds = (await api("/opportunities/builds")).opportunities);
  const loadStatus = async () => { try { state.status = await api("/status"); } catch (e) { state.status = null; } };

  function patchEverywhere(id, fields) {
    for (const list of [state.feed, state.saved, state.builds, detail ? [detail] : []]) {
      (list || []).forEach((c) => { if (c.id === id) Object.assign(c, fields); });
    }
  }

  // After a targeted DOM edit, record what each screen's HTML now is, so the
  // next render() sees no change and leaves the photos alone.
  function syncCaches() {
    viewHtml.feed = renderFeed();
    viewHtml.saved = renderList("saved");
    viewHtml.projects = renderList("projects");
    if (detail) viewHtml.car = renderDetail(detail);
  }

  function showSaved(id, saved) {
    const sel = `[data-id="${CSS.escape(id)}"] [data-act="save"]:not(.remove)`;
    const btns = [...document.querySelectorAll(sel)];
    if (detail && detail.id === id) btns.push(...document.querySelectorAll('.topbar [data-act="save"]'));
    btns.forEach((b) => { b.classList.toggle("saved", saved); b.innerHTML = ICON_HEART + (saved ? "Saved" : "Save"); });
  }

  function showBought(id, bought) {
    const b = views.car.querySelector(`[data-id="${CSS.escape(id)}"] [data-act="bought"]`);
    if (b) { b.classList.toggle("on", bought); b.textContent = bought ? "Bought — it's in Projects" : "I bought this"; }
  }

  async function toggleSave(c) {
    const next = !c.saved;
    patchEverywhere(c.id, { saved: next });
    showSaved(c.id, next);
    syncCaches();
    toast(next ? "Saved. Find it in the Saved tab." : "Removed from Saved");
    try {
      await api(`/opportunities/${c.id}/${next ? "save" : "unsave"}`, { method: "POST" });
      await loadSaved();
      render();
    } catch (e) {
      patchEverywhere(c.id, { saved: !next });
      showSaved(c.id, !next);
      syncCaches();
      toast("Couldn't save — check your connection");
    }
  }

  async function toggleBought(c) {
    const next = !c.marked_as_build;
    patchEverywhere(c.id, { marked_as_build: next });
    showBought(c.id, next);
    syncCaches();
    toast(next ? "Added to Projects" : "Removed from Projects");
    try {
      await api(`/opportunities/${c.id}/${next ? "mark-build" : "unmark-build"}`, { method: "POST" });
      await loadBuilds();
      render();
    } catch (e) {
      patchEverywhere(c.id, { marked_as_build: !next });
      showBought(c.id, !next);
      syncCaches();
      toast("Couldn't update — check your connection");
    }
  }

  function hide(c) {
    const ids = hiddenIds(); ids.add(c.id); setHidden(ids);
    const card = views.feed.querySelector(`.card[data-id="${CSS.escape(c.id)}"]`);
    const visible = (state.feed || []).filter((x) => !ids.has(x.id));
    const shown = state.filter === "great" ? visible.filter((x) => x.opportunity_class === "strong") : visible;
    if (card && shown.length) {
      card.remove();
      const seg = views.feed.querySelector(".segment");
      if (seg) seg.outerHTML = segmentHtml(visible.length, visible.filter((x) => x.opportunity_class === "strong").length);
      syncCaches();
    } else {
      render();
    }
    toast("Hidden from your deals", () => { const s = hiddenIds(); s.delete(c.id); setHidden(s); render(); });
  }

  // ---------- toast ----------
  let toastTimer;
  function toast(text, undo) {
    const el = document.getElementById("toast"), btn = document.getElementById("toast-undo");
    document.getElementById("toast-text").textContent = text;
    btn.hidden = !undo;
    btn.onclick = () => { el.hidden = true; undo && undo(); };
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 3500);
  }

  // ---------- screens ----------
  function emptyHtml(icon, title, body, action) {
    return `<div class="empty">${icon}<h2>${esc(title)}</h2><p>${esc(body)}</p>${action || ""}</div>`;
  }

  function cardHtml(c) {
    return `<article class="card" data-id="${esc(c.id)}">
      <button class="open" data-act="open" aria-label="Open ${esc(c.vehicle_name)}">
        ${photoHtml(c)}
        <div class="body">
          <h2>${esc(c.vehicle_name)}</h2>
          <p class="meta">${esc(metaLine(c))}</p>
          <div class="profit"><span class="num">${money(c.true_profit_pence)}</span><span class="lbl">profit</span></div>
          ${c.profit_is_best_case ? '<p class="best-case">Best case — no faults mentioned</p>' : ""}
          <div class="numbers">
            <div><span>Buy for</span><strong>${money(c.listing_price_pence)}</strong></div>
            <div><span>Fix for</span><strong>${money(c.fix_cost_pence)}</strong></div>
            <div><span>Sell for</span><strong>${money(c.market_value_pence)}</strong></div>
          </div>
          <div class="needs">${ICON_WRENCH}<span>${esc(needsLine(c))}</span></div>
        </div>
      </button>
      <div class="actions">
        <button class="btn ${c.saved ? "saved" : ""}" data-act="save">${ICON_HEART}${c.saved ? "Saved" : "Save"}</button>
        <button class="btn quiet" data-act="hide">Not for me</button>
      </div>
    </article>`;
  }

  function segmentHtml(nAll, nGreat) {
    return `<div class="segment" role="group" aria-label="Show">
      <button data-filter="all" aria-pressed="${state.filter === "all"}">All deals (${nAll})</button>
      <button data-filter="great" aria-pressed="${state.filter === "great"}">Great deals (${nGreat})</button></div>`;
  }

  function renderFeed() {
    const st = checkedText(state.status && state.status.last_checked_at);
    const header = `<header class="header"><h1>Deals</h1><p class="status ${st.stale ? "stale" : ""}"><span class="dot"></span>${esc(st.text)}</p></header>`;
    if (state.feed === null) return header + '<div class="skeleton"></div><div class="skeleton"></div>';
    const hidden = hiddenIds();
    const visible = state.feed.filter((c) => !hidden.has(c.id));
    const great = visible.filter((c) => c.opportunity_class === "strong");
    const shown = state.filter === "great" ? great : visible;
    const seg = segmentHtml(visible.length, great.length);
    let body;
    if (!shown.length) {
      const anyHidden = state.feed.length > visible.length;
      body = state.filter === "great" && visible.length
        ? emptyHtml(ICON_SEARCH, "No great deals right now", "There are other deals worth a look. New cars arrive after the 9am check.", '<button class="btn dark" data-filter="all">Show all deals</button>')
        : emptyHtml(ICON_SEARCH, "No deals right now", anyHidden ? "You've hidden everything. New cars arrive after the 9am check each morning." : "Nothing worth flipping turned up in the last check. New cars arrive after the 9am check each morning.", anyHidden ? '<button class="btn dark" data-act="unhide-all">Show hidden cars</button>' : "");
    } else {
      body = shown.map(cardHtml).join("");
    }
    return header + seg + body;
  }

  function rowHtml(c, kind) {
    const right = kind === "saved" ? `<button class="remove" data-act="save" aria-label="Remove ${esc(c.vehicle_name)} from Saved">${ICON_X}</button>` : "";
    const sub = kind === "saved" ? `Buy ${money(c.listing_price_pence)} · fix ${money(c.fix_cost_pence)}` : esc(needsLine(c));
    return `<div class="row" data-id="${esc(c.id)}">
      <button class="open" data-act="open" aria-label="Open ${esc(c.vehicle_name)}">
        ${photoHtml(c, "no-chip")}
        <span class="txt">${kind === "projects" ? '<span class="fixing">Fixing</span>' : ""}<b>${esc(c.vehicle_name)}</b>
          <span class="p">${money(c.true_profit_pence)}</span><small>${sub}</small></span>
      </button>${right}</div>`;
  }

  function renderList(kind) {
    const list = kind === "saved" ? state.saved : state.builds;
    const title = kind === "saved" ? "Saved" : "Projects";
    const sub = kind === "saved" ? "Cars you want to come back to." : "Cars you have bought and are fixing.";
    let body;
    if (list === null) body = '<div class="skeleton" style="height:104px"></div>';
    else if (!list.length) body = kind === "saved"
      ? emptyHtml(ICON_HEART.replace("<svg", '<svg width="44" height="44"'), "Nothing saved yet", "Tap Save on any deal and it will wait for you here.", '<a class="btn dark" href="#/">Browse deals</a>')
      : emptyHtml(ICON_WRENCH.replace("<svg", '<svg width="44" height="44"'), "No projects yet", "When you buy a car, open it and tap “I bought this”. It will show here with its to-do list.");
    else body = list.map((c) => rowHtml(c, kind)).join("");
    return `<header class="header"><h1>${title}</h1><p>${sub}</p></header>${body}`;
  }

  // "What it will sell for" — the headline plus the cars it's made of, with sources.
  function sellPanelHtml(d) {
    const v = d.valuation;
    if (!v || !v.used || !v.used.length) {
      const links = (d.sold_comp_urls || []).map((u, i) => `<a href="${esc(u)}" target="_blank" rel="noopener"><span>Similar car ${i + 1}</span><b>${ICON_OUT.replace("<svg", '<svg width="18" height="18" style="fill:none;stroke:currentColor;stroke-width:2.25"')}</b></a>`).join("");
      return `<section class="panel"><h2>What it will sell for</h2>
        <p class="big">about ${money(d.market_value_pence)}</p>
        ${links ? `<details><summary>See similar cars for sale</summary><div class="list">${links}</div></details>` : ""}</section>`;
    }
    const n = v.used.length;
    const pct = Math.round((1 - v.factor) * 100);
    const curve = v.widening_step === "model curve";
    // Sold / mixed price basis: the API's sentence says it all (sales, not asking prices)
    const soldBasis = v.price_basis === "sold" || v.price_basis === "mixed";
    const askingSentence = v.price_sentence
      || (pct > 0 ? `Cars usually sell for about ${pct}% less than they're advertised for, so we expect about ${money(d.market_value_pence)}.` : "");
    const explain = soldBasis && v.price_sentence
      ? v.price_sentence
      : (curve
        ? `We expect a car like this to be advertised for about ${money(v.median_asking_pence)}.`
        : `The middle asking price of ${n} similar ${plural(n, "car", "cars")} for sale is ${money(v.median_asking_pence)}.`)
        + (askingSentence ? ` ${askingSentence}` : "");
    // used[] is sorted by price; mark the middle one (two for an even count)
    // (no middle for a model-curve or sold/mixed estimate: its value isn't the middle price)
    const mids = curve || soldBasis ? [] : n % 2 ? [Math.floor(n / 2)] : [n / 2 - 1, n / 2];
    const SOLD_TAG = { sold: "Sold", ended_probably_sold: "Probably sold", asking: "For sale" };
    const rows = v.used.map((c, i) => {
      // Spec line from the API, e.g. "Mk6 · GT · 2.0 diesel · manual · 2010 · 78,000 miles"
      const meta = [soldBasis ? SOLD_TAG[c.end_reason] : null, c.spec_line
        || [c.year, c.mileage ? `${c.mileage.toLocaleString("en-GB")} miles` : null].filter(Boolean).join(" · ")]
        .filter(Boolean).join(" · ");
      return `<a class="comp ${mids.includes(i) ? "mid" : ""}" href="${esc(c.url)}" target="_blank" rel="noopener">
        <span><span class="src">${esc(c.source_label)}</span>${esc(c.title)}${meta ? `<small class="spec">${esc(meta)}</small>` : ""}${mids.includes(i) ? '<small class="mid-label">middle price</small>' : ""}</span>
        <b>${money(c.price_pence)}</b></a>`;
    }).join("");
    const ignoredEntries = Object.entries(v.ignored || {});
    const ignoredTotal = ignoredEntries.reduce((t, [, k]) => t + k, 0);
    const ignored = ignoredTotal
      ? `<p class="ignored">We ignored ${ignoredTotal} ${plural(ignoredTotal, "other", "others")}: ${ignoredEntries.map(([why, k]) => `${k} ${why}`).join(", ")}.</p>` : "";
    const widened = {
      close: "Too few exact matches, so we included very similar cars: up to 2 years apart, a slightly different engine or gearbox, or a neighbouring trim level.",
      loose: "Too few close matches, so we included the nearest versions of this model: up to 3 years apart or a different trim level.",
      "model curve": `Too few cars like this for sale, so we estimated from ${n} ${plural(n, "car", "cars")} of the same model across different years and mileages.`,
    }[v.widening_step];
    const widenedHtml = widened ? `<p class="ignored">${esc(widened)}</p>` : "";
    return `<section class="panel"><h2>What it will sell for</h2>
      <p class="big">about ${money(d.market_value_pence)}</p>
      <p>${esc(explain)}</p>
      <details><summary>See the ${n} ${plural(n, "car", "cars")}</summary><div class="list comps">${rows}</div>${widenedHtml}${ignored}</details>
    </section>`;
  }

  function renderDetail(d) {
    const cls = classOf(d);
    const why = d.profit_is_best_case ? BEST_CASE_WHY : cls.why;
    const partsMid = Math.max((d.fix_cost_pence || 0) - (d.effort_cost_pence || 0), 0);
    const imgs = d.image_urls && d.image_urls.length ? d.image_urls : [null];
    const gallery = imgs.map((u) => photoHtml(Object.assign({}, d, { image_url: u }), "no-chip")).join("");

    const faults = (d.faults || []).length
      ? d.faults.map((f) => {
          const [word, sevCls] = SEVERITY[f.severity] || SEVERITY.medium;
          const text = f.explanation || f.description || "";
          return `<div class="fault"><div class="fault-head"><h3>${esc(f.display_name || f.fault_type)}</h3><span class="sev ${sevCls}">${word}</span></div>
            ${text ? `<p>${esc(text)}</p>` : ""}${f.seller_quote ? `<p class="quote">Seller says: “${esc(f.seller_quote)}”</p>` : ""}
            <p>About ${days(f.labour_days)} to fix</p></div>`;
        }).join("")
      : '<p>The seller doesn\'t mention any faults. Ask them why it\'s being sold as spares or repair.</p>';

    const parts = [];
    (d.parts_breakdown || []).forEach((fp) => (fp.parts || []).forEach((p) => {
      const best = (p.suppliers || []).slice().sort((a, b) => a.total_cost_pence - b.total_cost_pence)[0];
      parts.push(best && best.url
        ? `<a href="${esc(best.url)}" target="_blank" rel="noopener"><span>${esc(p.part_name)}<small>${esc(best.supplier)}</small></span><b>${money(best.total_cost_pence)}</b></a>`
        : `<div><span>${esc(p.part_name)}<small>${best ? esc(best.supplier) : "No price found yet"}</small></span><b>${best ? money(best.total_cost_pence) : "—"}</b></div>`);
    }));

    return `<div class="topbar">
        <a class="back" href="${esc(state.lastList)}">${ICON_BACK}${state.lastList === "#/saved" ? "Saved" : state.lastList === "#/projects" ? "Projects" : "Deals"}</a>
        <button class="btn ${d.saved ? "saved" : ""}" data-act="save">${ICON_HEART}${d.saved ? "Saved" : "Save"}</button>
      </div>
      <div class="detail" data-id="${esc(d.id)}">
        <div class="gallery">${gallery}</div>
        ${imgs.length > 1 ? `<p class="gallery-count">${imgs.length} photos — swipe to see more</p>` : ""}
        <div class="title-block"><span class="chip ${cls.cls}">${esc(cls.label)}</span>
          <h1 style="margin-top:8px">${esc(d.vehicle_name)}</h1>
          <p class="meta">${esc(metaLine(d))}</p><p class="meta">${esc(ago(d.listed_at))}</p></div>

        <section class="panel">
          <p class="hero-lbl">You could make</p>
          <p class="hero-num">${money(d.true_profit_pence)}</p>
          <div class="why ${cls.cls}"><strong>${esc(cls.label)}.</strong> ${esc(why)}</div>
          <div class="sum">
            <div><span>Sells for (similar cars)</span><span>${money(d.market_value_pence)}</span></div>
            <div><span>Asking price</span><span>− ${money(d.listing_price_pence)}</span></div>
            <div><span>Parts</span><span>− ${money(partsMid)}</span></div>
            <div><span>Your time (${days(d.total_man_days) || "none"})</span><span>− ${money(d.effort_cost_pence)}</span></div>
            <div class="total"><span>Your profit</span><span>${money(d.true_profit_pence)}</span></div>
          </div>
        </section>

        <section class="panel"><h2>What's wrong with it</h2>${faults}</section>

        ${sellPanelHtml(d)}

        <section class="panel"><h2>Parts you will need</h2>
          <p>${parts.length ? `${parts.length} ${plural(parts.length, "part", "parts")}, about ${money(partsMid)} in total.` : "No parts priced for this car yet."}</p>
          ${parts.length ? `<details><summary>See the parts and where to buy</summary><div class="list">${parts.join("")}</div></details>` : ""}
        </section>

        <button class="btn bought ${d.marked_as_build ? "on" : ""}" data-act="bought">${d.marked_as_build ? "Bought — it's in Projects" : "I bought this"}</button>
      </div>
      <div class="cta"><a href="${esc(d.listing_url)}" target="_blank" rel="noopener">View on eBay ${ICON_OUT}</a></div>`;
  }

  // ---------- routing ----------
  let detail = null;
  let lastScreen = null;

  function route() {
    const h = location.hash || "#/";
    if (h.startsWith("#/car/")) return { name: "car", id: decodeURIComponent(h.slice(6)) };
    if (h === "#/saved") return { name: "saved" };
    if (h === "#/projects") return { name: "projects" };
    return { name: "feed" };
  }

  function updateSavedTab() {
    const n = (state.saved || []).length;
    document.getElementById("saved-tab-label").textContent = n ? `Saved (${n})` : "Saved";
  }

  function carHtml(r) {
    if (detail && detail.id === r.id) return renderDetail(detail);
    return '<div class="detail"><div class="skeleton" style="margin:0"></div></div>';
  }

  function render() {
    const r = route();
    document.body.classList.toggle("detail-open", r.name === "car");
    document.querySelectorAll(".tabs a").forEach((a) => {
      if (a.dataset.tab === r.name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    paint("feed", renderFeed());
    paint("saved", renderList("saved"));
    paint("projects", renderList("projects"));
    if (r.name === "car") paint("car", carHtml(r));
    Object.keys(views).forEach((name) => { views[name].hidden = name !== r.name; });
    updateSavedTab();
  }

  async function onRoute() {
    const r = route();
    if (r.name !== "car") state.lastList = location.hash || "#/";
    const changedScreen = r.name !== lastScreen || r.name === "car";
    lastScreen = r.name;
    render();
    if (changedScreen) window.scrollTo(0, 0);
    try {
      if (r.name === "feed") { await Promise.all([loadFeed(), loadStatus()]); }
      else if (r.name === "saved") { await loadSaved(); }
      else if (r.name === "projects") { await loadBuilds(); }
      else {
        const d = await api(`/opportunities/${encodeURIComponent(r.id)}`);
        if (route().id !== r.id) return;
        detail = d;
      }
      render();
    } catch (e) {
      paint(r.name, (r.name === "car" ? `<div class="topbar"><a class="back" href="${esc(state.lastList)}">${ICON_BACK}Back</a></div>` : "")
        + emptyHtml(ICON_SEARCH, "Couldn't load", "Flipper's server didn't answer. Check your connection and try again.", '<button class="btn dark" data-act="retry">Try again</button>'));
      Object.keys(views).forEach((name) => { views[name].hidden = name !== r.name; });
    }
  }

  function findCar(id) {
    if (detail && detail.id === id) return detail;
    for (const list of [state.feed, state.saved, state.builds]) {
      const c = (list || []).find((x) => x.id === id);
      if (c) return c;
    }
    return null;
  }

  // ---------- events ----------
  screen.addEventListener("click", (ev) => {
    const filterBtn = ev.target.closest("[data-filter]");
    if (filterBtn) { state.filter = filterBtn.dataset.filter; render(); return; }
    const btn = ev.target.closest("[data-act]");
    if (!btn) return;
    const holder = btn.closest("[data-id]") || document.querySelector(".detail[data-id]");
    const act = btn.dataset.act;
    if (act === "retry") { onRoute(); return; }
    if (act === "unhide-all") { setHidden(new Set()); render(); return; }
    const c = holder && findCar(holder.dataset.id);
    if (!c) return;
    if (act === "open") location.hash = `#/car/${encodeURIComponent(c.id)}`;
    else if (act === "save") toggleSave(c);
    else if (act === "hide") hide(c);
    else if (act === "bought") toggleBought(c);
  });

  window.addEventListener("hashchange", onRoute);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && route().name !== "car") onRoute();
  });

  loadSaved().then(updateSavedTab).catch(() => {});
  onRoute();
})();
