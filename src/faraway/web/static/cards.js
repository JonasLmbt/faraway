"use strict";
// Drawing cards for the table view.
//
// Card layout (all sizes scale with the CSS variable --cw = card width):
//
//   ┌──────────────┐
//   │██████████████│  thick band in the region's color – at the TOP, so it
//   ├──────────────┤  stays visible when the hand is cut off at the bottom
//   │ 41      ◆ ◎  │  sky: number + icons; dark sky = night card, light sky = day card
//   ├──────────────┤
//   │  needs ◆◆✦   │  requirement (if any)
//   │   4 × ☾      │  scoring
//   └──────────────┘

const Cards = (() => {
  // Small hand-drawn SVG icons (24×24). Each has a light round badge behind it,
  // so it is readable on both the night and the day sky.
  const SVG = {
    stone: `<path d="M7.5 21 6.8 10.5C6.6 5.5 8.8 3 12 3s5.5 2.5 5.2 7.5L16.5 21Z" fill="#8f9ba8" stroke="#3e4852" stroke-width="1.4" stroke-linejoin="round"/>
            <path d="M9.5 8.5l3 1.5M10 13.5l4 .8M9.8 17.5l2.5-.6" stroke="#4f5a66" stroke-width="1.1" stroke-linecap="round"/>`,
    chimera: `<path d="M7 3.5 8.6 9M17 3.5 15.4 9" stroke="#5b2a7a" stroke-width="2" stroke-linecap="round"/>
              <path d="M12 21c-4.3 0-7-3-7-6.6S7.7 7.8 12 7.8s7 2.9 7 6.6S16.3 21 12 21Z" fill="#9a55c6" stroke="#4d2266" stroke-width="1.3"/>
              <path d="M8.6 13.2 10.6 14M15.4 13.2 13.4 14" stroke="#ffe45c" stroke-width="1.8" stroke-linecap="round"/>
              <path d="M9.3 17.4c1.8 1.1 3.6 1.1 5.4 0" stroke="#2c0f3d" stroke-width="1.2" fill="none" stroke-linecap="round"/>`,
    thistle: `<path d="M12 22.5V12.5" stroke="#2f7a34" stroke-width="2" stroke-linecap="round"/>
              <path d="M12 17.5 7.8 15M12 19.5l4.2-2.6" stroke="#2f7a34" stroke-width="1.7" stroke-linecap="round"/>
              <path d="M7.5 10.5c1.2 3 7.8 3 9 0Z" fill="#3e9a43" stroke="#21622a" stroke-width="1"/>
              <path d="M7.8 10.6 6.2 4l3 3.3L12 2l2.8 5.3 3-3.3-1.6 6.6Z" fill="#c45bd6" stroke="#7a2b8a" stroke-width="1" stroke-linejoin="round"/>`,
    clue: `<circle cx="10" cy="10" r="5.8" fill="#fff8dc" stroke="#9c6b12" stroke-width="2.4"/>
           <path d="M14.3 14.3 20 20" stroke="#9c6b12" stroke-width="3.2" stroke-linecap="round"/>
           <path d="M7.6 8.6a3 3 0 0 1 2.4-1.9" stroke="#d8b25a" stroke-width="1.3" fill="none" stroke-linecap="round"/>`,
    night: `<path d="M15.5 3.2A9 9 0 1 0 20.8 16 7.2 7.2 0 1 1 15.5 3.2Z" fill="#f4d35e" stroke="#9a7a1c" stroke-width="1.3" stroke-linejoin="round"/>`,
  };
  const ICON_ORDER = ["stone", "chimera", "thistle", "clue", "night"];
  const COLORS = ["red", "green", "blue", "yellow"];

  function icon(name) {
    return `<span class="ico" title="${t(name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${SVG[name]}</svg></span>`;
  }

  function swatch(color) {
    return `<span class="swatch c-${color}" title="${t(color)}"></span>`;
  }

  /** All icons of an {icon: count} object, repeated count times. */
  function icons(obj, skip = []) {
    let out = "";
    for (const name of ICON_ORDER) {
      if (skip.includes(name)) continue;
      for (let i = 0; i < ((obj && obj[name]) || 0); i++) out += icon(name);
    }
    return out;
  }

  function target(name) { return SVG[name] ? icon(name) : swatch(name); }

  function scoring(s) {
    if (!s) return "";
    if (s.type === "flat") return `<span class="pts-big">${s.points}</span>`;
    if (s.type === "per") return `<span class="pts-big">${s.points}</span><span class="x">×</span>${s.targets.map(target).join("")}`;
    return `<span class="pts-big">${s.points}</span><span class="x">×</span><span class="set" title="${t("set_long")}">${COLORS.map(swatch).join("")}</span>`;
  }

  /**
   * One card as HTML.
   * opts: size ("s" | "m" | "l"), clickable, chosen, points (number shown after scoring), hint (sanctuary hint)
   */
  function face(card, opts = {}) {
    const night = card.icons && card.icons.night > 0;
    const classes = ["card", `size-${opts.size || "m"}`, night ? "night" : "day", `c-${card.color || "none"}`];
    if (card.kind === "sanctuary") classes.push("sanct");
    if (opts.clickable) classes.push("clickable");
    if (opts.chosen) classes.push("chosen");
    const num = card.kind === "sanctuary" ? `<small>S</small>${card.id}` : card.id;
    const req = card.requirement && Object.keys(card.requirement).length
      ? `<div class="req" title="${t("needs")}">${icons(card.requirement)}</div>` : "";
    const pts = opts.points !== undefined ? `<span class="earned ${opts.points ? "" : "zero"}">${opts.points}</span>` : "";
    const hint = opts.hint ? `<span class="hint" title="${t("to_sanct")}">✦</span>` : "";
    return `<div class="${classes.join(" ")}" data-card="${card.id}" ${opts.style ? `style="${opts.style}"` : ""}>
        <div class="band" title="${card.color ? t(card.color) : ""}"></div>
        <div class="sky"><span class="num">${num}</span><span class="icons">${icons(card.icons, ["night"])}</span></div>
        <div class="mid">${req}<div class="score">${scoring(card.scoring)}</div></div>${pts}${hint}
      </div>`;
  }

  /** The back of a card (hidden market, decks, other players' hands). */
  function back(kind = "region", opts = {}) {
    return `<div class="card back ${kind === "sanctuary" ? "back-sanct" : ""} size-${opts.size || "m"}" ${opts.style ? `style="${opts.style}"` : ""}></div>`;
  }

  /** A small colored number chip for the log. */
  function chip(card) {
    const num = card.kind === "sanctuary" ? `S${card.id}` : card.id;
    return `<span class="chip c-${card.color || "none"}">${num}</span>`;
  }

  // One decision of a bot: every option, best first, with the parts of its
  // value and the points it brings to the cards of the tableau.
  function decision(e, { title = true, clickable = false } = {}) {
    return `
      <div class="why-entry">
        ${title ? `<h3>${t("round")} ${e.round} · ${t("j_" + e.kind)}</h3>` : ""}
        <p class="why-verdict">${verdict(e, chip)}</p>
        ${e.options.map((o) => `
          <div class="why-option ${o.card.id === e.chosen ? "chosen" : ""} ${clickable ? "pick" : ""}" data-pick="${o.card.id}">
            ${face(o.card, { size: "s" })}
            <div class="why-total">${o.card.id === e.chosen ? "▶ " : ""}${num(o.total)}</div>
            <ul class="why-parts">${optionLines(e.kind, o, chip).map((line) => `<li>${line}</li>`).join("")}</ul>
          </div>`).join("")}
      </div>`;
  }

  // All decisions of one bot in a window: seat = {name, journal}; round = null shows every round.
  function whyHTML(seat, round) {
    const rounds = [...new Set(seat.journal.map((e) => e.round))];
    const tabs = [null, ...rounds].map((r) =>
      `<button class="small ${r === round ? "" : "ghost"}" data-why-round="${r ?? ""}">${r ?? t("why_all")}</button>`).join("");
    const entries = seat.journal.filter((e) => round === null || e.round === round).map((e) => decision(e)).join("");
    return `<div class="overlay" id="why"><div class="sheet why">
        <div class="row"><h2 style="margin:0;flex:1">${esc(t("why_title", { who: seat.name }))}</h2>
          <button class="ghost small" id="closewhy" aria-label="close">✕</button></div>
        <p class="why-hint">${esc(t("why_hint"))}</p>
        <div class="why-tabs">${tabs}</div>
        ${entries}
      </div></div>`;
  }

  function showWhy(seat, round = null) {
    document.getElementById("why")?.remove();
    document.body.insertAdjacentHTML("beforeend", whyHTML(seat, round));
    const el = document.getElementById("why");
    el.onclick = (e) => { if (e.target === el) el.remove(); };
    document.getElementById("closewhy").onclick = () => el.remove();
    el.querySelectorAll("[data-why-round]").forEach((b) =>
      (b.onclick = () => showWhy(seat, b.dataset.whyRound ? Number(b.dataset.whyRound) : null)));
  }

  /** Show a small card big, until the next tap (phones). */
  function zoom(card) {
    const overlay = document.createElement("div");
    overlay.className = "zoom";
    overlay.append(card.cloneNode(true));
    overlay.onclick = () => overlay.remove();
    document.body.append(overlay);
  }

  return { face, back, chip, icon, swatch, decision, showWhy, zoom };
})();
