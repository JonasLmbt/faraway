"use strict";
// The arena page: bots play against each other, and every game can be watched.
//
// The part of the address after # says what is shown, so every game has its own link:
//   /arena          choose bots and start a run
//   /arena#3        results of run 3
//   /arena#3/17     game 17 of run 3, step by step
//   /arena#bots     how the bots work, all-time statistics (see bots.js)
//   /arena#best/greedy   the best game a bot ever played (or: worst)
//
// The server sends card NUMBERS only; `cards` holds the data for drawing them.

Object.assign(TEXTS.en, {
  a_intro: "Let bots play against each other and watch any of their games.",
  a_bots: "Who plays?", a_add: "Add bot", a_games: "Number of games", a_start: "Start", a_runs: "Earlier runs",
  a_fair: "Every deal is played so often that each bot sits in every seat once. That way all bots get the same cards.",
  a_slow: "Monte Carlo thinks for a long time: expect several seconds per game.",
  a_busy: "A run is in progress. You can watch it, and start a new one when it is finished.", a_watch: "Watch the current run",
  a_back: "All runs", a_back_run: "Results", a_stop: "Stop", a_to_game: "Back to the game",
  a_running: "{done} of {total} games played", a_done: "{done} games played",
  a_stopped: "Stopped after {done} games", a_time: "Stopped after {done} games (time limit)", a_error: "The run crashed after {done} games.",
  a_stopping: "Stopping…", a_wait: "The first game is being played…",
  a_bot: "Bot", a_win: "Wins", a_avg: "Average", a_best: "Best", a_worst: "Worst",
  a_high: "Highest score", a_low: "Lowest score", a_close: "Closest game", a_clear: "Clearest win",
  a_lead: "{n} points ahead", a_tie: "tie",
  a_all: "All games", a_game: "Game", a_gap: "Lead", a_winner: "Won by", a_anybody: "everybody", a_more: "Show more",
  a_first: "To the start", a_prev: "Back", a_play: "Play", a_pause: "Pause", a_next: "Next", a_last: "To the end", a_end: "End",
  a_hand: "Hand", a_options: "Sanctuaries to choose from",
  a_ev_start: "Round {r} begins", a_ev_played: "Everybody reveals a card", a_ev_sanct: "{who} keeps a sanctuary",
  a_ev_market: "{who} takes a card from the market", a_ev_over: "Final scoring", a_why: "Why?", a_about: "How do the bots work?", a_seed_only: "Seed {seed}",
  a_seed: "Game {n} · seed {seed}",
  arena_busy: "another run is in progress", arena_gone: "This run no longer exists.", arena_bots: "choose 2 to 6 bots", arena_deals: "invalid number of games",
});
Object.assign(TEXTS.de, {
  a_intro: "Lass Bots gegeneinander spielen und schau dir jede ihrer Partien an.",
  a_bots: "Wer spielt?", a_add: "Bot hinzufügen", a_games: "Anzahl Partien", a_start: "Starten", a_runs: "Frühere Läufe",
  a_fair: "Jede Kartenverteilung wird so oft gespielt, dass jeder Bot einmal auf jedem Platz sitzt. So bekommen alle dieselben Karten.",
  a_slow: "Monte Carlo denkt lange nach: Rechne mit mehreren Sekunden pro Partie.",
  a_busy: "Gerade läuft schon ein Lauf. Du kannst zuschauen und danach einen neuen starten.", a_watch: "Beim aktuellen Lauf zuschauen",
  a_back: "Alle Läufe", a_back_run: "Ergebnisse", a_stop: "Stoppen", a_to_game: "Zurück zum Spiel",
  a_running: "{done} von {total} Partien gespielt", a_done: "{done} Partien gespielt",
  a_stopped: "Nach {done} Partien gestoppt", a_time: "Nach {done} Partien gestoppt (Zeitlimit)", a_error: "Der Lauf ist nach {done} Partien abgestürzt.",
  a_stopping: "Wird gestoppt…", a_wait: "Die erste Partie läuft…",
  a_bot: "Bot", a_win: "Siege", a_avg: "Schnitt", a_best: "Beste", a_worst: "Schlechteste",
  a_high: "Höchste Punktzahl", a_low: "Niedrigste Punktzahl", a_close: "Knappste Partie", a_clear: "Deutlichster Sieg",
  a_lead: "{n} Punkte Vorsprung", a_tie: "unentschieden",
  a_all: "Alle Partien", a_game: "Partie", a_gap: "Vorsprung", a_winner: "Gewonnen von", a_anybody: "allen", a_more: "Mehr anzeigen",
  a_first: "Zum Anfang", a_prev: "Zurück", a_play: "Abspielen", a_pause: "Anhalten", a_next: "Weiter", a_last: "Zum Ende", a_end: "Ende",
  a_hand: "Hand", a_options: "Heiligtümer zur Auswahl",
  a_ev_start: "Runde {r} beginnt", a_ev_played: "Alle decken eine Karte auf", a_ev_sanct: "{who} behält ein Heiligtum",
  a_ev_market: "{who} nimmt eine Karte aus dem Markt", a_ev_over: "Endwertung", a_why: "Warum?", a_about: "Wie funktionieren die Bots?", a_seed_only: "Seed {seed}",
  a_seed: "Partie {n} · Seed {seed}",
  arena_busy: "es läuft schon ein anderer Lauf", arena_gone: "Diesen Lauf gibt es nicht mehr.", arena_bots: "wähle 2 bis 6 Bots", arena_deals: "ungültige Anzahl Partien",
});

const Arena = (() => {
  const root = document.getElementById("arena");
  const PAGE = 50; // games shown at once in the list

  let cards = null; // {regions: {id: card}, sanctuaries: {id: card}}
  let kinds = []; // bot types the server offers
  let runs = []; // all runs of the server
  let run = null; // the run being shown (info + games)
  let game = null; // the game being watched
  let timer = null; // next request for new games
  let player = null; // automatic playback

  // what the visitor has chosen
  let chosen = (load("arenaBots") || "greedy,heuristic,mean").split(",");
  let deals = Number(load("arenaDeals")) || 20;
  let sort = { key: "n", down: false };
  let winner = "";
  let shown = PAGE;

  // ------------------------------------------------------------ helpers

  async function api(url, body) {
    const res = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "error");
    return data;
  }

  function toast(text) {
    const el = document.getElementById("toast");
    el.textContent = text;
    el.hidden = false;
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => (el.hidden = true), 3500);
  }

  /** "greedy#2" -> "Gierig 2" */
  function botName(label) {
    const [kind, n] = label.split("#");
    const text = t("k_" + kind);
    return (text === "k_" + kind ? kind : text.split(" – ")[0]) + (n ? ` ${n}` : "");
  }

  const region = (id) => cards.regions[id];
  const sanctuary = (id) => cards.sanctuaries[id];
  const winners = (g) => g.byBot.flatMap((s, i) => (s === g.top ? [i] : []));

  /** Prepare a game from the server: scores per BOT instead of per seat. */
  function prepare(g, n) {
    const byBot = [];
    g.seats.forEach((bot, seat) => (byBot[bot] = g.scores[seat]));
    const sorted = [...byBot].sort((a, b) => b - a);
    return { ...g, n, byBot, top: sorted[0], gap: sorted[0] - sorted[1] };
  }

  function go(hash) { location.hash = hash; }

  // ------------------------------------------------------------ page 1: choose bots

  function status(r) { return t("a_" + r.state, { done: r.done, total: r.total }); }

  function renderStart() {
    const current = runs.find((r) => r.state === "running" || r.state === "stopping");
    const options = [5, 10, 20, 50, 100, 200];
    root.innerHTML = `
      <section class="sheet">
        <h1>${t("arena")}</h1>
        <p>${t("a_intro")} <a href="#bots">${t("a_about")}</a></p>
        <div><h3>${t("a_bots")}</h3>
          <div class="pick-bots">${chosen.map((kind, i) => `
            <div class="pick-bot">
              <select data-bot="${i}" aria-label="${t("bot_kind")}">${kinds.map((k) =>
                `<option value="${esc(k)}" ${k === kind ? "selected" : ""}>${esc(t("k_" + k) === "k_" + k ? k : t("k_" + k))}</option>`).join("")}</select>
              ${chosen.length > 2 ? `<button class="ghost small" data-drop="${i}" aria-label="${t("remove")}">✕</button>` : ""}
            </div>`).join("")}</div>
          ${chosen.length < 6 ? `<button class="ghost small" id="add">+ ${t("a_add")}</button>` : ""}
        </div>
        <div><label for="deals">${t("a_games")}</label>
          <select id="deals">${options.map((d) => `<option value="${d}" ${d === deals ? "selected" : ""}>${d * chosen.length}</option>`).join("")}</select>
          <p class="muted small-text">${t("a_fair")}</p>
          ${chosen.includes("montecarlo") ? `<p class="muted small-text">${t("a_slow")}</p>` : ""}
        </div>
        ${current
          ? `<p>${t("a_busy")}</p><a class="button" href="#${current.id}">${t("a_watch")}</a>`
          : `<button id="start">${t("a_start")}</button>`}
      </section>
      ${runs.length ? `<section class="sheet"><h3>${t("a_runs")}</h3><ul class="runs">${runs.map((r) => `
        <li><a href="#${r.id}"><b>${r.labels.map((l) => esc(botName(l))).join(" · ")}</b><span class="muted">${status(r)}</span></a></li>`).join("")}</ul></section>` : ""}`;

    root.querySelectorAll("[data-bot]").forEach((el) => (el.onchange = () => { chosen[el.dataset.bot] = el.value; renderStart(); }));
    root.querySelectorAll("[data-drop]").forEach((el) => (el.onclick = () => { chosen.splice(el.dataset.drop, 1); renderStart(); }));
    const add = root.querySelector("#add");
    if (add) add.onclick = () => { chosen.push(kinds.find((k) => !chosen.includes(k)) || kinds[0]); renderStart(); };
    root.querySelector("#deals").onchange = (e) => (deals = Number(e.target.value));
    const start = root.querySelector("#start");
    if (start) start.onclick = async () => {
      start.disabled = true;
      save("arenaBots", chosen.join(","));
      save("arenaDeals", deals);
      try {
        const { id, token } = await api("/api/arena", { bots: chosen, deals });
        save("arenaToken", `${id}:${token}`);
        go(id);
      } catch (e) {
        toast(t("error", { e: t(e.message) }));
        await openStart();
      }
    };
  }

  async function openStart() {
    const data = await api("/api/arena");
    kinds = data.kinds;
    runs = data.runs;
    chosen = chosen.filter((k) => kinds.includes(k));
    while (chosen.length < 2) chosen.push(kinds[0]);
    renderStart();
  }

  // ------------------------------------------------------------ page 2: results of a run

  function statistics() {
    return run.labels.map((label, i) => {
      const best = run.games.reduce((a, b) => (b.byBot[i] > a.byBot[i] ? b : a));
      const worst = run.games.reduce((a, b) => (b.byBot[i] < a.byBot[i] ? b : a));
      const wins = run.games.reduce((sum, g) => sum + (g.byBot[i] === g.top ? 1 / winners(g).length : 0), 0);
      const points = run.games.reduce((sum, g) => sum + g.byBot[i], 0);
      return { label, i, best, worst, win: (wins / run.games.length) * 100, avg: points / run.games.length };
    }).sort((a, b) => b.win - a.win);
  }

  function highlights() {
    const pick = (better) => run.games.reduce((a, b) => (better(b, a) ? b : a));
    const low = (g) => Math.min(...g.byBot);
    const who = (g, score) => esc(botName(run.labels[g.byBot.indexOf(score)]));
    const high = pick((a, b) => a.top > b.top);
    const worst = pick((a, b) => low(a) < low(b));
    const close = pick((a, b) => a.gap < b.gap);
    const clear = pick((a, b) => a.gap > b.gap);
    return [
      ["a_high", high, high.top, who(high, high.top)],
      ["a_low", worst, low(worst), who(worst, low(worst))],
      ["a_close", close, [...close.byBot].sort((a, b) => b - a).slice(0, 2).join(" : "), close.gap ? t("a_lead", { n: close.gap }) : t("a_tie")],
      ["a_clear", clear, [...clear.byBot].sort((a, b) => b - a).slice(0, 2).join(" : "), who(clear, clear.top)],
    ];
  }

  function gameList() {
    const get = { n: (g) => g.n, gap: (g) => g.gap }[sort.key] || ((g) => g.byBot[sort.key]);
    return run.games
      .filter((g) => winner === "" || winners(g).includes(Number(winner)))
      .sort((a, b) => (sort.down ? get(b) - get(a) : get(a) - get(b)) || a.n - b.n);
  }

  function resultsHTML() {
    const list = gameList();
    const th = (key, text) => `<th class="num"><button class="sort" data-sort="${key}">${text}${sort.key === String(key) ? (sort.down ? " ↓" : " ↑") : ""}</button></th>`;
    const link = (g, text) => `<a href="#${run.id}/${g.n}">${text}</a>`;
    return `
        <div class="scroll"><table>
          <tr><th>${t("a_bot")}</th><th class="num">${t("a_win")}</th><th class="num">${t("a_avg")}</th><th class="num">${t("a_best")}</th><th class="num">${t("a_worst")}</th></tr>
          ${statistics().map((s) => `<tr><td><b>${esc(botName(s.label))}</b></td><td class="num">${Math.round(s.win)} %</td><td class="num">${num(s.avg)}</td>
            <td class="num">${link(s.best, s.best.byBot[s.i])}</td><td class="num">${link(s.worst, s.worst.byBot[s.i])}</td></tr>`).join("")}
        </table></div>
        <div class="highlights">${highlights().map(([title, g, big, small]) => `
          <a href="#${run.id}/${g.n}"><span>${t(title)}</span><b>${big}</b><span>${small}</span></a>`).join("")}</div>
      </section>
      <section class="sheet wide">
        <div class="row"><h2 class="grow">${t("a_all")}</h2>
          <label class="inline">${t("a_winner")} <select id="winner"><option value="">${t("a_anybody")}</option>
            ${run.labels.map((l, i) => `<option value="${i}" ${winner === String(i) ? "selected" : ""}>${esc(botName(l))}</option>`).join("")}</select></label></div>
        <div class="scroll"><table class="games">
          <tr>${th("n", t("a_game"))}${run.labels.map((l, i) => th(i, esc(botName(l)))).join("")}${th("gap", t("a_gap"))}</tr>
          ${list.slice(0, shown).map((g) => `<tr data-game="${g.n}"><td class="num">${link(g, g.n + 1)}</td>
            ${g.byBot.map((s) => `<td class="num ${s === g.top ? "won" : ""}">${s}</td>`).join("")}<td class="num">${g.gap}</td></tr>`).join("")}
        </table></div>
        ${list.length > shown ? `<button class="ghost small" id="more">${t("a_more")}</button>` : ""}`;
  }

  function renderRun() {
    const [myRun, token] = (load("arenaToken") || "").split(":");
    const active = run.state === "running";
    root.innerHTML = `
      <section class="sheet wide">
        <a class="back" href="#">← ${t("a_back")}</a>
        <h1>${run.labels.map((l) => esc(botName(l))).join(" · ")}</h1>
        <div class="row"><span>${status(run)}</span>
          ${active ? `<progress max="${run.total}" value="${run.done}"></progress>` : ""}
          ${active && Number(myRun) === run.id ? `<button class="ghost small" id="stop">${t("a_stop")}</button>` : ""}</div>
        ${run.games.length ? resultsHTML() : active ? `<p class="muted">${t("a_wait")}</p>` : ""}
      </section>`;

    root.querySelectorAll("[data-sort]").forEach((b) => (b.onclick = () => {
      // first click on points or lead: highest first; second click turns it round
      const key = b.dataset.sort;
      sort = { key, down: sort.key === key ? !sort.down : key !== "n" };
      renderRun();
    }));
    root.querySelectorAll("[data-game]").forEach((row) => (row.onclick = () => go(`${run.id}/${row.dataset.game}`)));
    const filter = root.querySelector("#winner");
    if (filter) filter.onchange = () => { winner = filter.value; shown = PAGE; renderRun(); };
    const more = root.querySelector("#more");
    if (more) more.onclick = () => { shown += PAGE; renderRun(); };
    const stop = root.querySelector("#stop");
    if (stop) stop.onclick = () => { stop.disabled = true; api(`/api/arena/${run.id}/stop`, { token }).catch((e) => toast(t(e.message))); };
  }

  /** Get the games we don't know yet. */
  async function update(id) {
    const known = run && run.id === id ? run.games : [];
    const data = await api(`/api/arena/${id}?from=${known.length}`);
    run = { ...data, games: [...known, ...data.games.map((g, i) => prepare(g, known.length + i))] };
  }

  /** While a run is going on: ask for new games every second. */
  function keepUpdating(id) {
    clearTimeout(timer);
    if (!["running", "stopping"].includes(run.state)) return;
    timer = setTimeout(async () => {
      if (location.hash !== `#${id}`) return; // somebody is watching a game now
      try {
        await update(id);
        // don't redraw while the filter menu is open, that would close it
        if (location.hash === `#${id}` && document.activeElement?.id !== "winner") renderRun();
      } catch { /* connection lost for a moment: simply try again */ }
      keepUpdating(id);
    }, 1000);
  }

  async function openRun(id) {
    if (!run || run.id !== id) { sort = { key: "n", down: false }; winner = ""; shown = PAGE; }
    await update(id);
    renderRun();
    keepUpdating(id);
  }

  // ------------------------------------------------------------ page 3: watch a game

  /** Turn the card numbers of a journal entry into cards (see Cards.decision). */
  function withCards(entry) {
    const card = entry.kind === "sanctuary" ? sanctuary : region;
    return { ...entry, options: entry.options.map((o) => ({
      ...o, card: card(o.card),
      effects: (o.effects || []).map((e) => ({ ...e, card: e.region ? region(e.card) : sanctuary(e.card) })),
    })) };
  }

  function seatName(seat) { return esc(botName(game.labels[game.seats[seat]])); }

  function eventText(f) {
    const who = f.player !== undefined ? seatName(f.player) : "";
    return { round_start: t("a_ev_start", { r: f.round }), played: t("a_ev_played"), sanctuary: t("a_ev_sanct", { who }),
      market: t("a_ev_market", { who }), game_over: t("a_ev_over") }[f.event];
  }

  /** The middle of the table: the market, or the sanctuaries somebody chooses from. */
  function middleHTML(f) {
    const box = (title, html) => `<div class="table-row"><h3>${title}</h3><div class="row-cards">${html}</div></div>`;
    if (f.event === "sanctuary") {
      return box(t("a_options"), f.options.map((id) => Cards.face(sanctuary(id), { size: "m", chosen: id === f.card })).join(""));
    }
    // the photo was taken AFTER the card left the market: put it back, highlighted
    const taken = f.event === "market" ? f.card : null;
    const market = [...f.market, ...(taken ? [taken] : [])].sort((a, b) => a - b);
    if (!market.length) return "";
    return box(t("market"), market.map((id) => Cards.face(region(id), { size: "m", chosen: id === taken })).join(""));
  }

  function seatHTML(f, seat) {
    const p = f.players[seat];
    const over = f.event === "game_over";
    const acting = f.player === seat;
    const played = p.played.map((id, i) => Cards.face(region(id), {
      size: "m", chosen: f.event === "played" && i === p.played.length - 1, points: over ? p.region_points[i] : undefined }));
    const kept = p.sanctuaries.map((id, i) => Cards.face(sanctuary(id), {
      size: "s", chosen: f.event === "sanctuary" && acting && i === p.sanctuaries.length - 1, points: over ? p.sanctuary_points[i] : undefined }));
    const hand = p.hand.map((id) => Cards.face(region(id), { size: "s", chosen: f.event === "market" && acting && id === f.card }));
    return `<section class="seat-panel ${acting ? "acting" : ""} ${over && p.score === Math.max(...game.scores) ? "winner" : ""}">
        <div class="plaque"><span class="pname">${seatName(seat)}</span><span class="pscore">${p.score}</span>
          ${game.journals[seat] ? `<button class="ghost small" data-why="${seat}">${t("why")}</button>` : ""}</div>
        <div class="mat">
          <div class="row-cards">${played.join("")}</div>
          ${kept.length ? `<div class="row-cards">${kept.join("")}</div>` : ""}
          ${over ? "" : `<div class="line"><h3>${t("a_hand")}</h3><div class="row-cards">${hand.join("")}</div></div>`}
        </div>
      </section>`;
  }

  /** The explanations that belong to this step (a bot decides once per round and kind). */
  function reasonsHTML(f) {
    const kind = { played: "play", sanctuary: "sanctuary", market: "market" }[f.event];
    if (!kind) return "";
    const seats = f.player !== undefined ? [f.player] : f.players.map((_, i) => i);
    return seats.map((seat) => {
      const entry = (game.journals[seat] || []).find((e) => e.round === f.round && e.kind === kind);
      return entry ? `<h2>${seatName(seat)}</h2>${Cards.decision(withCards(entry), { title: false })}` : "";
    }).join("");
  }

  function renderGame() {
    const f = game.frames[game.step];
    const last = game.frames.length - 1;
    const why = reasonsHTML(f);
    const starts = game.frames.flatMap((x, i) => (x.event === "round_start" ? [i] : []));
    const now = f.event === "game_over" ? null : f.round;
    const button = (id, text, title, off) => `<button class="ghost" id="${id}" title="${t(title)}" aria-label="${t(title)}" ${off ? "disabled" : ""}>${text}</button>`;
    root.innerHTML = `
      <div class="replay">
        <header>
          <a class="back" href="#${game.back}">← ${t(game.back === "bots" ? "b_title" : "a_back_run")}</a>
          <span>${game.n === undefined ? t("a_seed_only", { seed: game.seed }) : t("a_seed", { n: game.n + 1, seed: game.seed })}</span>
        </header>
        <div class="rounds">
          ${starts.map((step, i) => `<button class="${now === i + 1 ? "" : "ghost"}" data-step="${step}" aria-label="${t("round")} ${i + 1}">${i + 1}</button>`).join("")}
          <button class="${now === null ? "" : "ghost"}" data-step="${last}">${t("a_end")}</button></div>
        <h1>${eventText(f)}</h1>
        ${now ? `<div class="middle">${middleHTML(f)}</div>` : ""}
        <div class="seats-grid">${f.players.map((_, seat) => seatHTML(f, seat)).join("")}</div>
        ${why ? `<details class="sheet wide" id="reasons" ${load("arenaWhy") === "1" ? "open" : ""}><summary>${t("a_why")}</summary>${why}</details>` : ""}
      </div>
      <nav class="controls">
        ${button("first", "⏮", "a_first", !game.step)}${button("prev", "‹", "a_prev", !game.step)}
        ${button("play", player ? "❚❚" : "▶", player ? "a_pause" : "a_play")}
        ${button("next", "›", "a_next", game.step === last)}${button("last", "⏭", "a_last", game.step === last)}
      </nav>`;
    root.querySelectorAll("[data-step]").forEach((b) => (b.onclick = () => jump(Number(b.dataset.step))));
    // Why? – during the game it opens the current round, at the end all rounds
    root.querySelectorAll("[data-why]").forEach((b) => (b.onclick = () => {
      pause();
      renderGame();
      const seat = Number(b.dataset.why);
      Cards.showWhy({ name: botName(game.labels[game.seats[seat]]), journal: game.journals[seat].map(withCards) }, now);
    }));
    root.querySelector("#first").onclick = () => jump(0);
    root.querySelector("#prev").onclick = () => jump(game.step - 1);
    root.querySelector("#next").onclick = () => jump(game.step + 1);
    root.querySelector("#last").onclick = () => jump(last);
    root.querySelector("#play").onclick = togglePlay;
    const details = root.querySelector("#reasons");
    if (details) details.ontoggle = () => save("arenaWhy", details.open ? "1" : "0");
  }

  function show(step) {
    game.step = Math.max(0, Math.min(game.frames.length - 1, step));
    if (game.step === game.frames.length - 1) pause();
    renderGame();
  }

  /** The visitor chose a step: stop the automatic playback. */
  function jump(step) { pause(); show(step); }

  function pause() { clearInterval(player); player = null; }

  function togglePlay() {
    if (player) { pause(); return renderGame(); }
    if (game.step === game.frames.length - 1) game.step = 0;
    player = setInterval(() => show(game.step + 1), 1500);
    renderGame();
  }

  async function openGame(id, n) {
    if (!run || run.id !== id) await update(id);
    game = { ...(await api(`/api/arena/${id}/${n}`)), labels: run.labels, back: id, n, step: 0 };
    renderGame();
  }

  /** which: "best" or "worst" – a game from the all-time statistics */
  async function openRecord(which, bot) {
    game = { ...(await api(`/api/bots/${bot}/${which}`)), back: "bots", step: 0 };
    renderGame();
  }

  async function openBots() { root.innerHTML = botsHTML(await api("/api/bots"), botName, cards); }

  // ------------------------------------------------------------ which page?

  async function route() {
    pause();
    document.getElementById("why")?.remove();
    clearTimeout(timer);
    game = null;
    document.documentElement.lang = lang;
    document.getElementById("btn-lang").textContent = lang === "en" ? "DE" : "EN";
    document.getElementById("btn-back").title = t("a_to_game");
    const [id, n] = location.hash.slice(1).split("/");
    try {
      cards = cards || (await api("/api/cards"));
      if (id === "bots") await openBots();
      else if (id === "best" || id === "worst") await openRecord(id, n);
      else if (n !== undefined) await openGame(Number(id), Number(n));
      else if (id) await openRun(Number(id));
      else await openStart();
      scrollTo(0, 0);
    } catch (e) {
      root.innerHTML = `<section class="sheet"><p>${esc(t(e.message))}</p><a class="button" href="/arena">${t("a_back")}</a></section>`;
    }
  }

  addEventListener("hashchange", route);
  document.getElementById("btn-lang").onclick = () => {
    const step = game && game.step;
    lang = lang === "en" ? "de" : "en";
    save("lang", lang);
    route().then(() => { if (game && step) show(step); });
  };
  addEventListener("keydown", (e) => {
    if (!game || e.ctrlKey || e.metaKey || e.altKey) return;
    const why = document.getElementById("why"); // the explanations lie on top of the game
    if (why) { if (e.key === "Escape") why.remove(); return; }
    if (e.key === "ArrowRight") jump(game.step + 1);
    else if (e.key === "ArrowLeft") jump(game.step - 1);
    else if (e.key === "Escape") go(game.back);
    else if (e.key === " " && !e.target.closest("button, summary, a")) { e.preventDefault(); togglePlay(); }
  });
  // Phone: tap a card in a row to see it big.
  root.addEventListener("click", (e) => {
    const card = e.target.closest(".mat .card");
    if (card && matchMedia("(max-width: 760px)").matches) Cards.zoom(card);
  });
  route();
})();
