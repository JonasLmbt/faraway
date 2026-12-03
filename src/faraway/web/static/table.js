"use strict";
// Table view: you sit at a wooden table. The other players sit across from
// you, the market and the decks lie in the middle, your own row lies in front
// of you and your hand cards are held at the bottom edge of the screen.
//
// It renders the same Game.view as the terminal; render() redraws everything
// after each change (small enough to be fast). Card drawing lives in cards.js.

const TableView = (() => {
  let root;
  let chosenCard = null; // the card we just played, until the round moves on
  let lastRound = null;
  let lastPhase = null;
  let showFinal = true;
  let logOpen = load("logOpen") === "1";
  let lastKind = load("botKind") || "greedy"; // bot type last added in the lobby

  // ------------------------------------------------------------ pages

  function render() {
    if (!root) return;
    const v = Game.view;
    if (!v) return Game.code && !Game.hasSeat() ? renderJoin() : renderHome();
    if (v.you === null) return renderMessage(t("removed"));
    if (v.phase === "lobby") return renderLobby(v);
    return renderGame(v);
  }

  /** A sheet of paper lying on the table (start screen, lobby, messages). */
  function sheet(inner) {
    root.innerHTML = `<div class="room"><div class="tabletop tabletop-empty">
        <div class="sheet">${inner}</div>
        <div class="deco-cards">${Cards.back("region", { size: "l", style: "transform:rotate(-14deg)" })}
          ${Cards.back("sanctuary", { size: "l", style: "transform:rotate(9deg) translate(-40px, 10px)" })}</div>
      </div></div>`;
  }

  function renderMessage(text) {
    sheet(`<p>${esc(text)}</p><button id="home">${t("home")}</button>`);
    root.querySelector("#home").onclick = () => Game.leave();
  }

  // Start screen: your name, then create a room – or enter a code and join one.
  function nameForm(title, buttonText, onSubmit, { withJoin = false } = {}) {
    sheet(`
      <h1>${esc(title)}</h1>
      <form id="f" class="stack">
        <div><label for="name">${t("your_name")}</label>
        <input id="name" type="text" maxlength="20" autocomplete="nickname" required value="${esc(load("name") || "")}"></div>
        <div id="codefield" hidden><label for="code">${t("code_label")}</label>
        <input id="code" type="text" maxlength="5" autocomplete="off" autocapitalize="characters" spellcheck="false" class="code"></div>
        <div class="row">
          <button type="submit" id="go">${esc(buttonText)}</button>
          ${withJoin ? `<button type="button" class="ghost" id="tojoin">${t("join")}</button>` : ""}
        </div>
      </form>`);
    const input = root.querySelector("#name");
    const code = root.querySelector("#code");
    code.oninput = () => (code.value = code.value.toUpperCase().replace(/[^A-Z]/g, ""));
    let joining = false;
    const toJoin = root.querySelector("#tojoin");
    if (toJoin) toJoin.onclick = () => {
      // switch the form: the code field appears, the main button joins
      joining = !joining;
      root.querySelector("#codefield").hidden = !joining;
      code.required = joining;
      root.querySelector("#go").textContent = joining ? t("join_go") : buttonText;
      toJoin.textContent = joining ? t("create") : t("join");
      (joining ? code : input).focus();
    };
    root.querySelector("#f").onsubmit = async (e) => {
      e.preventDefault();
      const name = input.value.trim();
      if (!name) return;
      save("name", name);
      try {
        if (joining) await Game.join(code.value.trim(), name);
        else await onSubmit(name);
      } catch (err) { App.toast(t("error", { e: t(err.message) })); }
    };
  }

  function renderHome() { nameForm(t("title"), t("create"), (name) => Game.create(name), { withJoin: true }); }
  function renderJoin() { nameForm(t("join_title", { code: Game.code }), t("join_go"), (name) => Game.join(Game.code, name)); }

  function renderLobby(v) {
    const link = `${location.origin}/r/${v.code}`;
    const seats = v.seats.map((s, i) => `
      <li>
        <span class="dot ${s.connected ? "on" : ""}"></span>
        <span class="name">${esc(s.name)}</span>
        ${s.host ? `<span class="tag">${t("host")}</span>` : ""}
        ${s.bot ? `<span class="tag">${t("bot")}</span>` : ""}
        ${i === v.you ? `<span class="tag">${t("you")}</span>` : ""}
        ${v.is_host && !s.host ? `<button class="ghost small" data-remove="${i}">${t("remove")}</button>` : ""}
      </li>`).join("");
    const full = v.seats.length >= v.max_seats;
    sheet(`
      <div class="row"><h1 style="margin:0">${t("room")}</h1><span class="code">${v.code}</span></div>
      <div><label>${t("share")}</label>
        <div class="row"><input type="text" readonly value="${esc(link)}" id="link" style="flex:1">
        <button class="ghost" id="copy">${t("copy")}</button></div></div>
      <div><h3>${t("players")} (${v.seats.length}/${v.max_seats})</h3><ul class="seats">${seats}</ul></div>
      ${v.is_host ? `
        <div class="row">
          <select id="botkind" aria-label="${t("bot_kind")}" ${full ? "disabled" : ""}>
            ${(v.bot_kinds || ["random"]).map((k) => `<option value="${esc(k)}" ${k === lastKind ? "selected" : ""}>${esc(t("k_" + k) === "k_" + k ? k : t("k_" + k))}</option>`).join("")}
          </select>
          <button class="ghost" id="addbot" ${full ? "disabled" : ""}>${t("add_bot")}</button>
        </div>
        <div class="row"><button id="start" ${v.seats.length < 2 ? "disabled" : ""}>${t("start")}</button></div>
        ${v.seats.length < 2 ? `<p class="muted">${t("need_two")}</p>` : ""}`
      : `<p class="muted">${t("wait_host")}</p>`}
      <button class="ghost small" id="leave">${t("leave")}</button>`);
    root.querySelector("#copy").onclick = async () => {
      try { await navigator.clipboard.writeText(link); App.toast(t("copied")); }
      catch { root.querySelector("#link").select(); }
    };
    root.querySelector("#leave").onclick = () => Game.leave();
    if (v.is_host) {
      root.querySelector("#addbot").onclick = () => {
        lastKind = root.querySelector("#botkind").value;
        save("botKind", lastKind);
        Game.send({ action: "add_bot", kind: lastKind });
      };
      root.querySelector("#start").onclick = () => Game.send({ action: "start" });
      root.querySelectorAll("[data-remove]").forEach((b) =>
        (b.onclick = () => Game.send({ action: "remove_seat", seat: Number(b.dataset.remove) })));
    }
  }

  // ------------------------------------------------------------ the game table

  function row(cards, size, points) {
    if (!cards.length) return `<div class="row-cards empty"></div>`;
    return `<div class="row-cards">${cards.map((c, i) => Cards.face(c, { size, points: points ? points[i] : undefined })).join("")}</div>`;
  }

  function seatHTML(v, s, i, over) {
    const status = [
      s.bot ? `<span class="tag">${t("bot")}</span>` : "",
      !s.connected ? `<span class="tag warn">${t("offline")}</span>` : "",
      s.waiting ? `<span class="thinking" title="${t("waiting")}">…</span>` : "",
      v.is_host && !s.connected && !s.bot && !over
        ? `<button class="ghost small" data-takeover="${i}">${t("takeover")}</button>` : "",
      over && s.journal ? `<button class="ghost small" data-why="${i}">${t("why")}</button>` : "",
    ].join("");
    const backs = over ? "" : `<div class="held">${Array.from({ length: s.hand_size }, (_, k) =>
      Cards.back("region", { size: "s", style: `transform:rotate(${(k - (s.hand_size - 1) / 2) * 8}deg)` })).join("")}</div>`;
    return `<div class="seat">
        <div class="plaque"><span class="pname">${esc(s.name)}</span>${status}<span class="pscore">${s.score}</span>${backs}</div>
        <div class="mat">
          ${row(s.played, "s", over ? s.region_points : null)}
          ${s.sanctuaries.length ? `<div class="sanct-row">${row(s.sanctuaries, "s", over ? s.sanctuary_points : null)}</div>` : ""}
        </div>
      </div>`;
  }

  function promptText(v) {
    const d = v.decision;
    const waiting = v.seats.filter((s) => s.waiting).map((s) => esc(s.name));
    if (v.phase === "over") return { text: t("e_over"), active: false };
    if (d && d.kind === "play") return { text: t("p_play"), active: true };
    if (d && d.kind === "sanctuary") return { text: t("p_sanct"), active: true };
    if (d && d.kind === "market") return { text: t("p_market"), active: true };
    if (chosenCard && waiting.length) return { text: t("p_chosen", { card: chosenCard }), active: false };
    return { text: waiting.length ? t("waiting_for", { names: waiting.join(", ") }) : "…", active: false };
  }

  function eventHTML(v, e) {
    const who = e.seat !== undefined ? esc(v.seats[e.seat].name) : "";
    const card = e.card ? Cards.chip(e.card) : "";
    switch (e.kind) {
      case "round": return `<li class="rnd">${t("e_round", { r: e.round })}</li>`;
      case "played": return `<li>${t("e_played", { who })} ${card}</li>`;
      case "sanctuary": return `<li>${t("e_sanct", { who })} ${card}</li>`;
      case "market": return `<li>${t("e_market", { who })} ${card}</li>`;
      case "game_over": return `<li><b>${t("e_over")}</b></li>`;
      case "error": return `<li><b>${t("e_error")}</b></li>`;
    }
    return "";
  }

  function zoomCard(card) {
    const overlay = document.createElement("div");
    overlay.className = "zoom";
    overlay.append(card.cloneNode(true));
    overlay.onclick = () => overlay.remove();
    document.body.append(overlay);
  }

  function renderGame(v) {
    if (v.round !== lastRound) { chosenCard = null; lastRound = v.round; }
    if (lastPhase !== "over" && v.phase === "over") showFinal = true;
    lastPhase = v.phase;

    const me = v.seats[v.you];
    const over = v.phase === "over";
    const d = v.decision;

    // Opponents in seating order, starting with the player after you.
    const n = v.seats.length;
    const others = [];
    for (let k = 1; k < n; k++) others.push((v.you + k) % n);

    // Middle of the table: decks and market
    const marketCards = v.market === null
      ? Array.from({ length: v.market_size }, () => Cards.back("region", { size: "m" })).join("")
      : v.market.map((c) => Cards.face(c, { size: "m", clickable: d && d.kind === "market" })).join("");
    // Choosing a sanctuary happens right here in the middle (no overlay), so
    // your own row and hand stay fully visible; the market is still face down.
    const choosingSanctuary = d && d.kind === "sanctuary";
    const center = over ? "" : choosingSanctuary ? `
      <div class="center sanct-choice" style="--n:${d.options.length}">
        <div class="row-cards">${d.options.map((c) => Cards.face(c, { size: "l", clickable: true })).join("")}</div>
      </div>` : `
      <div class="center">
        <div class="pile">${Cards.back("region", { size: "m" })}<span class="count">${v.region_deck}</span></div>
        <div class="market ${v.market === null ? "hidden" : ""}" style="--n:${v.market_size}" title="${v.market === null ? t("market_hidden") : t("market")}">${marketCards}</div>
        <div class="pile">${Cards.back("sanctuary", { size: "m" })}<span class="count">${v.sanctuary_deck}</span></div>
      </div>`;

    // Your hand, fanned out at the bottom edge
    const lastPlayed = me.played.length ? me.played[me.played.length - 1].id : undefined;
    const handCount = v.hand.length;
    const hand = over ? "" : v.hand.map((c, k) => {
      const angle = (k - (handCount - 1) / 2) * 7;
      const lift = Math.abs(k - (handCount - 1) / 2) * 10;
      return Cards.face(c, {
        size: choosingSanctuary ? "m" : "l", clickable: d && d.kind === "play", chosen: chosenCard === c.id,
        hint: lastPlayed !== undefined && c.id > lastPlayed,
        style: `--rot:${angle}deg;--lift:${lift}px`,
      });
    }).join("");

    const p = promptText(v);
    const scrolled = root.querySelector(".opponents")?.scrollTop || 0; // phones: keep the place in the list
    root.innerHTML = `
      <div class="room playing">
        <div class="hud">${t("round")} <b>${v.round}/${v.rounds}</b> · ${t("room")} <b class="code-inline">${v.code}</b></div>
        <div class="tabletop">
          <div class="opponents n${others.length}">${others.map((i) => seatHTML(v, v.seats[i], i, over)).join("")}</div>
          ${center}
          <div class="seat me">
            <div class="plaque"><span class="pname">${esc(me.name)}</span><span class="pscore">${me.score}</span></div>
            <div class="mat">
              ${row(me.played, "m", over ? me.region_points : null)}
              ${me.sanctuaries.length ? `<div class="sanct-row">${row(me.sanctuaries, "m", over ? me.sanctuary_points : null)}</div>` : ""}
            </div>
            <aside class="log ${logOpen ? "open" : ""}">
              <button class="log-toggle" type="button">${t("log")}</button>
              <ul>${v.events.slice().reverse().map((e) => eventHTML(v, e)).join("")}</ul>
            </aside>
          </div>
          <div class="hand ${d && d.kind === "play" ? "active" : ""} ${choosingSanctuary ? "peek" : ""}">${hand}</div>
        </div>
        <div class="prompt ${p.active ? "active" : ""}">${p.text}</div>
      </div>
      ${over && showFinal ? finalHTML(v) : ""}`;
    root.querySelector(".opponents").scrollTop = scrolled;

    // Clicks
    if (d) {
      const ids = new Set(d.options.map((c) => c.id));
      const scope = d.kind === "sanctuary" ? root.querySelector(".sanct-choice") : root;
      scope.querySelectorAll(".card.clickable").forEach((el) => {
        const id = Number(el.dataset.card);
        if (!ids.has(id)) return;
        el.onclick = () => {
          if (d.kind === "play") chosenCard = id;
          Game.view.decision = null;
          Game.send({ action: "choose", card: id });
          render();
        };
      });
    }
    if (!d) document.getElementById("hint")?.remove(); // advice for a decision that is over
    root.querySelector(".log-toggle").onclick = () => {
      logOpen = !logOpen;
      save("logOpen", logOpen ? "1" : "0");
      root.querySelector(".log").classList.toggle("open", logOpen);
    };
    root.querySelectorAll("[data-takeover]").forEach((b) =>
      (b.onclick = () => Game.send({ action: "takeover", seat: Number(b.dataset.takeover) })));
    root.querySelectorAll("[data-why]").forEach((b) =>
      (b.onclick = () => showWhy(v.seats[Number(b.dataset.why)])));
    if (over) {
      // after closing the score sheet, clicking "Game over" opens it again
      const promptEl = root.querySelector(".prompt");
      promptEl.style.cursor = "pointer";
      promptEl.onclick = () => { showFinal = true; render(); };
    }
    const close = root.querySelector("#closefinal");
    if (close) close.onclick = () => { showFinal = false; render(); };
    const lobby = root.querySelector("#tolobby");
    if (lobby) lobby.onclick = () => Game.send({ action: "lobby" });
    const leave = root.querySelector("#leavefinal");
    if (leave) leave.onclick = () => Game.leave();
  }

  function finalHTML(v) {
    const ranking = v.seats.slice().sort((a, b) => b.score - a.score);
    return `<div class="overlay"><div class="sheet">
        <h2>${t("final")}</h2>
        ${v.seed !== undefined ? `<p class="why-hint">${esc(t("seed_line", { seed: v.seed }))}</p>` : ""}
        <ol class="ranking">${ranking.map((s, n) => `<li><span>${n + 1}.</span><span>${esc(s.name)}</span><span class="s">${s.score}</span></li>`).join("")}</ol>
        <div class="row">
          <button class="ghost" id="closefinal">${t("close")}</button>
          ${v.is_host ? `<button id="tolobby">${t("lobby")}</button>` : ""}
          <button class="ghost" id="leavefinal">${t("leave")}</button>
        </div>
      </div></div>`;
  }

  // ------------------------------------------------------------ why did the bot play like that?

  // One decision of a bot: every option, best first, with the parts of its
  // value and the points it brings to the cards of the tableau.
  function entryHTML(e, { title = true, clickable = false } = {}) {
    return `
      <div class="why-entry">
        ${title ? `<h3>${t("round")} ${e.round} · ${t("j_" + e.kind)}</h3>` : ""}
        <p class="why-verdict">${verdict(e, Cards.chip)}</p>
        ${e.options.map((o) => `
          <div class="why-option ${o.card.id === e.chosen ? "chosen" : ""} ${clickable ? "pick" : ""}" data-pick="${o.card.id}">
            ${Cards.face(o.card, { size: "s" })}
            <div class="why-total">${o.card.id === e.chosen ? "▶ " : ""}${num(o.total)}</div>
            <ul class="why-parts">${optionLines(e.kind, o, Cards.chip).map((line) => `<li>${line}</li>`).join("")}</ul>
          </div>`).join("")}
      </div>`;
  }

  function whyHTML(seat, round) {
    const rounds = [...new Set(seat.journal.map((e) => e.round))];
    const tabs = [null, ...rounds].map((r) =>
      `<button class="small ${r === round ? "" : "ghost"}" data-why-round="${r ?? ""}">${r ?? t("why_all")}</button>`).join("");
    const entries = seat.journal.filter((e) => round === null || e.round === round).map((e) => entryHTML(e)).join("");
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

  // ------------------------------------------------------------ hint: what would the bot do in my place?

  function requestHint() {
    if (!Game.view || !Game.view.decision) return App.toast(t("hint_none"));
    App.toast(t("hint_wait"));
    Game.hint();
  }

  function showHint(entry) {
    const d = Game.view && Game.view.decision;
    if (!d || d.kind !== entry.kind) return; // the decision is already over
    document.getElementById("hint")?.remove();
    document.body.insertAdjacentHTML("beforeend", `<div class="overlay" id="hint"><div class="sheet why">
        <div class="row"><h2 style="margin:0;flex:1">${t("hint_title")}</h2>
          <button class="ghost small" id="closehint" aria-label="close">✕</button></div>
        <p class="why-hint">${t("hint_text")}</p>
        <p><b>${t({ play: "p_play", sanctuary: "p_sanct", market: "p_market" }[entry.kind])}</b></p>
        ${entryHTML(entry, { title: false, clickable: true })}
      </div></div>`);
    const el = document.getElementById("hint");
    el.onclick = (e) => { if (e.target === el) el.remove(); };
    document.getElementById("closehint").onclick = () => el.remove();
    el.querySelectorAll("[data-pick]").forEach((row) => (row.onclick = () => {
      const now = Game.view && Game.view.decision;
      el.remove();
      if (!now || now.kind !== entry.kind) return;
      const id = Number(row.dataset.pick);
      if (now.kind === "play") chosenCard = id;
      Game.view.decision = null;
      Game.send({ action: "choose", card: id });
      render();
    }));
  }

  function rulesHTML() {
    const legend = ["stone", "chimera", "thistle", "clue", "night"].map((k) => `<span class="legend-item">${Cards.icon(k)} ${t(k)}</span>`).join("");
    return `<div class="overlay" id="rules"><div class="sheet rules">
        <div class="row"><h2 style="margin:0;flex:1">${t("rules_title")}</h2>
          <button class="ghost small" id="closerules" aria-label="close">✕</button></div>
        <div class="legend">${legend}</div>
        ${RULES[lang].map(([h, text]) => `<div><h3>${esc(h)}</h3><p>${esc(text)}</p></div>`).join("")}
      </div></div>`;
  }

  // ------------------------------------------------------------ public API

  return {
    init(container) {
      root = container;
      Game.on((type, data) => {
        if (type === "view" || type === "home") render();
        else if (type === "error") App.toast(t("error", { e: t(data) }));
        else if (type === "fatal") renderMessage(t(data));
        else if (type === "hint" && App.mode === "table") showHint(data);
      });
      // Hidden shortcuts for advice from the heuristic bot (shown nowhere):
      //   keyboard: H
      //   phone:    press and hold the instruction at the top for a moment
      document.addEventListener("keydown", (e) => {
        if (App.mode !== "table" || e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.target.closest && e.target.closest("input, textarea, select")) return;
        if (e.key === "Escape") document.getElementById("hint")?.remove();
        if (e.key === "h" || e.key === "H") requestHint();
      });
      // Phone: tap a small card on the table to see it big, tap again to close.
      root.addEventListener("click", (e) => {
        const card = e.target.closest(".mat .card");
        if (card && matchMedia("(max-width: 520px)").matches) zoomCard(card);
      });
      let holdTimer = null;
      root.addEventListener("pointerdown", (e) => {
        if (!e.target.closest(".prompt.active")) return;
        holdTimer = setTimeout(() => { holdTimer = null; requestHint(); }, 600);
      });
      const cancelHold = () => { clearTimeout(holdTimer); holdTimer = null; };
      root.addEventListener("pointerup", cancelHold);
      root.addEventListener("pointercancel", cancelHold);
      root.addEventListener("pointerleave", cancelHold);
      // no context menu / text selection while holding the instruction
      root.addEventListener("contextmenu", (e) => { if (e.target.closest(".prompt")) e.preventDefault(); });
      render();
    },
    render,
    showRules() {
      const existing = document.getElementById("rules");
      if (existing) return existing.remove();
      document.body.insertAdjacentHTML("beforeend", rulesHTML());
      const el = document.getElementById("rules");
      el.onclick = (e) => { if (e.target === el) el.remove(); };
      document.getElementById("closerules").onclick = () => el.remove();
    },
  };
})();
