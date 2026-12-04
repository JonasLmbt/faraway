"use strict";
// Terminal view: a black xterm.js terminal that shows the game as text and
// reads commands. It gets exactly the same data from Game as the table view,
// so you can switch between the two at any moment.

const TerminalView = (() => {
  const A = {
    reset: "\x1b[0m", bold: "\x1b[1m", dim: "\x1b[2m",
    red: "\x1b[31m", green: "\x1b[32m", yellow: "\x1b[33m", blue: "\x1b[34m", magenta: "\x1b[35m", cyan: "\x1b[36m",
  };
  const COLOR = { red: A.red, green: A.green, yellow: A.yellow, blue: A.blue };
  const ICONS = ["stone", "chimera", "thistle", "clue", "night"];

  let term, fit;
  let buffer = "";          // what the user is typing
  let prompt = "> ";
  let home = { step: "name", name: load("name") || "" };
  let options = [];          // cards you can pick by number right now
  let seen = { n: null, decision: null, lobby: null, phase: null, marketRound: null, waiting: null };

  // ------------------------------------------------------------ output

  function lines(text) { return String(text).split(/\r?\n/).join("\r\n"); }

  /** Print text above the prompt line, then draw the prompt again. */
  function print(...texts) {
    term.write("\r\x1b[2K" + texts.map(lines).join("\r\n") + "\r\n");
    drawPrompt();
  }
  function drawPrompt() { term.write("\r\x1b[2K" + A.bold + prompt + A.reset + buffer); }
  function setPrompt(p) { prompt = p; drawPrompt(); }
  const bold = (s) => A.bold + s + A.reset;
  const dim = (s) => A.dim + s + A.reset;

  // ------------------------------------------------------------ cards as text

  function pad(s, n) { return s + " ".repeat(Math.max(0, n - s.length)); }

  function icons(obj) {
    return ICONS.filter((k) => obj && obj[k]).map((k) => (obj[k] > 1 ? `${obj[k]}×` : "") + t(k)).join(" ");
  }

  function scoring(s) {
    if (!s) return "";
    if (s.type === "flat") return `${s.points} ${t("points_word")}`;
    if (s.type === "per") return `${s.points} ${t("per")} ${s.targets.map((x) => t(x)).join("/")}`;
    return `${s.points} ${t("per")} ${t("color_set")}`;
  }

  // On a phone the terminal has only ~55 columns: no column padding there,
  // otherwise every card line would wrap into a mess.
  const narrow = () => Boolean(term) && term.cols < 72;

  function tag(card) {
    const num = card.kind === "sanctuary" ? `S${card.id}` : String(card.id);
    const color = card.color ? t(card.color) : "—";
    const text = narrow() ? `[${num} ${color}]` : `[${num.padStart(card.kind === "sanctuary" ? 0 : 3).padEnd(3)} ${pad(color, 6)}]`;
    return card.color ? COLOR[card.color] + text + A.reset : text;
  }

  function cardLine(card) {
    const req = card.requirement && Object.keys(card.requirement).length ? `${t("needs")} ${icons(card.requirement)}` : "";
    if (narrow()) return [tag(card), icons(card.icons), req, scoring(card.scoring)].filter(Boolean).join(" · ");
    return `${tag(card)}  ${pad(icons(card.icons), 20)}  ${pad(req, 28)}  ${scoring(card.scoring)}`.trimEnd();
  }

  // "══════ Round 3/8 ═════…" – as wide as the terminal allows
  function rule(text) {
    const width = term ? Math.min(60, term.cols - 2) : 60;
    return bold(`══════ ${text} ${"═".repeat(Math.max(2, width - text.length - 8))}`);
  }

  const row = (cards) => (cards && cards.length ? cards.map(tag).join(" ") : "—");
  const numbered = (cards, extra = () => "") => cards.map((c, i) => `  ${i + 1}) ${cardLine(c)}${extra(c)}`);

  // ------------------------------------------------------------ screens

  function banner() {
    print(
      "",
      bold("  ╔══════════════════╗"),
      bold("  ║     FARAWAY      ║"),
      bold("  ╚══════════════════╝"),
      "",
      dim(wrap("  " + t("t_hint"))),
      "",
    );
  }

  function showHome() {
    options = [];
    seen = { n: null, decision: null, lobby: null, phase: null, marketRound: null, waiting: null };
    if (!home.name) {
      home.step = "name";
      setPrompt(`${t("t_ask_name")} > `);
    } else if (Game.code) {
      home.step = "join";
      print(`${t("join_title", { code: Game.code })}  (${home.name})`);
      Game.join(Game.code, home.name).catch((e) => { print(A.red + t("error", { e: t(e.message) }) + A.reset); Game.leave(); });
    } else {
      home.step = "menu";
      print("  " + t("t_menu"));
      setPrompt(`${t("t_ask_menu")} > `);
    }
  }

  function showLobby(v) {
    const out = ["", bold(`${t("room")} ${v.code}`) + "   " + dim(`${location.origin}/r/${v.code}`), `${t("players")} (${v.seats.length}/${v.max_seats}):`];
    v.seats.forEach((s, i) => {
      const tags = [s.host && t("host"), s.bot && t("bot"), i === v.you && t("you"), !s.connected && t("offline")].filter(Boolean);
      out.push(`  ${i + 1}. ${s.name}${tags.length ? dim("  (" + tags.join(", ") + ")") : ""}`);
    });
    out.push(dim(v.is_host ? t("t_lobby_cmds_host", { kinds: (v.bot_kinds || []).join(", ") }) : t("t_lobby_cmds_guest")));
    print(...out);
    setPrompt("> ");
  }

  function showBoard(v) {
    const me = v.seats[v.you];
    const out = ["", rule(`${t("round")} ${v.round}/${v.rounds}`)];
    out.push(`${pad(t("market") + ":", 9)}${v.market ? row(v.market) : dim(t("market_hidden"))}`);
    v.seats.forEach((s, i) => {
      if (i === v.you) return;
      const sanct = s.sanctuaries.length ? `   ${t("sanct_deck")}: ${row(s.sanctuaries)}` : "";
      out.push(`${pad(s.name, 9)}${narrow() ? " " : ""}${row(s.played)}${sanct}  ${dim("(" + s.score + ")")}`);
    });
    out.push("", bold(t("your_row") + ":"));
    me.played.forEach((c, i) => out.push(`  ${i + 1}. ${cardLine(c)}`));
    if (!me.played.length) out.push("  —");
    if (me.sanctuaries.length) {
      out.push(bold(t("your_sanct") + ":"));
      me.sanctuaries.forEach((c) => out.push(`     ${cardLine(c)}`));
    }
    out.push(`${t("score_now")}: ${bold(String(me.score))}`);
    print(...out);
  }

  function showDecision(v) {
    const d = v.decision;
    options = d.options;
    if (d.kind === "play") {
      showBoard(v);
      const me = v.seats[v.you];
      const last = me.played.length ? me.played[me.played.length - 1].id : null;
      print("", bold(t("your_hand") + ":"),
        ...numbered(options, (c) => (last !== null && c.id > last ? "  " + A.magenta + t("to_sanct") + A.reset : "")));
      setPrompt(`${t("t_choose_play")} [1-${options.length}] > `);
    } else if (d.kind === "sanctuary") {
      print("", bold(t("t_you_draw")), ...numbered(options));
      setPrompt(`${t("t_choose_sanct")} [1-${options.length}] > `);
    } else {
      print("", bold(t("t_you_take")), `${t("your_hand")}: ${row(v.hand)}`, ...numbered(options));
      setPrompt(`${t("t_choose_market")} [1-${options.length}] > `);
    }
  }

  function showEvent(v, e) {
    const who = e.seat !== undefined ? v.seats[e.seat].name : "";
    switch (e.kind) {
      case "played": {
        const extra = e.sanctuary ? "  " + A.magenta + "→ " + t("t_draws") + A.reset : "";
        return `  ${pad(who, 9)}${cardLine(e.card)}${extra}`;
      }
      case "sanctuary": return "  " + t("t_keeps", { who, card: tag(e.card) });
      case "market": return "  " + t("t_takes", { who, card: tag(e.card) });
      case "game_over": return "";
      case "error": return A.red + t("e_error") + A.reset;
    }
    return null;
  }

  function showFinal(v) {
    const out = ["", rule(t("final"))];
    v.seats.forEach((s) => {
      out.push("", bold(`${s.name}: ${s.score} ${t("points_word")}`));
      s.played.forEach((c, i) => out.push(`  ${String(s.region_points[i]).padStart(3)}  ${cardLine(c)}`));
      s.sanctuaries.forEach((c, i) => out.push(`  ${String(s.sanctuary_points[i]).padStart(3)}  ${cardLine(c)}`));
    });
    const ranking = v.seats.map((s) => s).sort((a, b) => b.score - a.score);
    out.push("", rule(t("e_over")));
    ranking.forEach((s, i) => out.push(`  ${i + 1}. ${pad(s.name, 10)} ${String(s.score).padStart(3)}`));
    if (v.seed !== undefined) out.push("", dim(t("seed_line", { seed: v.seed })));
    out.push("", dim(v.is_host ? t("t_over_cmds_host") : t("t_over_cmds_guest")));
    print(...out);
    setPrompt("> ");
  }

  // A bot's journal: every option it considered, best first (after the game).
  function showWhy(v, args) {
    if (v.phase !== "over") return print(t("t_why_after"));
    const seat = v.seats[Number(args[0]) - 1];
    if (!seat) return print(t("t_why_usage"));
    if (!seat.journal) return print(t("t_why_none"));
    const round = args[1] ? Number(args[1]) : null;
    const out = ["", bold(t("why_title", { who: seat.name })), dim(wrap(t("why_hint")))];
    for (const entry of seat.journal) {
      if (round !== null && entry.round !== round) continue;
      out.push("", bold(`${t("round")} ${entry.round} · ${t("j_" + entry.kind)}`));
      out.push(...entryLines(entry));
    }
    print(...out);
  }

  // The options of one decision, best first: value, parts, points per card.
  function entryLines(entry) {
    const label = (card) => tag(card);
    const out = ["  " + verdict(entry, label)];
    for (const o of entry.options) {
      const chosen = o.card.id === entry.chosen;
      const mark = chosen ? A.bold + "▶" + A.reset : " ";
      out.push(`  ${mark} ${tag(o.card)} ${bold(num(o.total).padStart(6))}`);
      for (const line of optionLines(entry.kind, o, label)) out.push(`        ${line}`);
    }
    return out;
  }

  // What would a bot do in my place? (hidden commands: hint or tipp, hint mc = Monte Carlo)
  function requestHint(bot) {
    if (!Game.view || !Game.view.decision) return print(t("hint_none"));
    print(dim(t("hint_wait")));
    Game.hint(/^m/i.test(bot || "") ? "montecarlo" : "heuristic");
  }

  function showHint(entry) {
    const d = Game.view && Game.view.decision;
    if (!d || d.kind !== entry.kind) return;
    const lines = ["", bold(t("hint_title")), `  ${t("k_" + entry.bot).split(" – ")[0]}`, ...entryLines(entry)];
    const best = options.findIndex((c) => c.id === entry.chosen);
    if (best >= 0) lines.push("", dim(`→ ${best + 1}`));
    print(...lines);
    drawPrompt();
  }

  // ------------------------------------------------------------ react to new views

  function onView(v) {
    if (v.you === null) { print(t("removed")); return Game.leave(); }

    if (v.phase === "lobby") {
      const key = JSON.stringify(v.seats.map((s) => [s.name, s.bot, s.connected]));
      if (seen.phase !== "lobby" || key !== seen.lobby) showLobby(v);
      seen.lobby = key;
      seen.phase = "lobby";
      options = [];
      return;
    }

    // New events (only the ones we have not printed yet)
    const newest = v.events.length ? v.events[v.events.length - 1].n : 0;
    if (seen.n === null) {
      seen.n = newest; // just connected or switched: don't replay old events
    } else {
      const fresh = v.events.filter((e) => e.n > seen.n);
      if (fresh.some((e) => e.kind === "played")) print("", bold(t("t_revealed")));
      const out = fresh.map((e) => showEvent(v, e)).filter((x) => x);
      if (out.length) print(...out);
      seen.n = newest;
    }

    // The market is revealed once everyone has played
    if (v.market && seen.marketRound !== v.round && v.phase === "playing") {
      seen.marketRound = v.round;
      if (!(v.decision && v.decision.kind === "market")) print(`  ${pad(t("market") + ":", 9)}${row(v.market)}`);
    }

    // A decision for me?
    const d = v.decision;
    const key = d ? `${v.round}:${d.kind}:${d.options.map((c) => c.id).join(",")}` : null;
    if (d && key !== seen.decision) {
      showDecision(v);
    } else if (!d) {
      options = [];
      const waiting = v.seats.filter((s) => s.waiting).map((s) => s.name).join(", ");
      if (v.phase === "playing" && waiting && waiting !== seen.waiting) print(dim(t("waiting_for", { names: waiting })));
      seen.waiting = waiting;
      setPrompt("> ");
    }
    seen.decision = key;

    if (v.phase === "over" && seen.phase !== "over") showFinal(v);
    seen.phase = v.phase;
  }

  // ------------------------------------------------------------ input

  function onKey(data) {
    if (data.startsWith("\x1b")) return; // arrow keys etc.
    for (const ch of data) {
      if (ch === "\r" || ch === "\n") {
        const line = buffer.trim();
        buffer = "";
        term.write("\r\n");
        drawPrompt();
        if (line) handle(line);
      } else if (ch === "\x7f" || ch === "\b") {
        if (buffer) { buffer = buffer.slice(0, -1); term.write("\b \b"); }
      } else if (ch === "\x03") {
        buffer = "";
        term.write("^C\r\n");
        drawPrompt();
      } else if (ch >= " ") {
        buffer += ch;
        term.write(ch);
      }
    }
  }

  function handle(line) {
    const [cmd, ...args] = line.split(/\s+/);
    const c = cmd.toLowerCase();
    const v = Game.view;

    // Commands that work everywhere
    if (c === "help" || c === "?") return print(t("t_help"));
    if (c === "rules" || c === "regeln") {
      return print("", ...RULES[lang].flatMap(([h, text]) => [bold(h), wrap(text), ""]));
    }
    if (c === "lang" && ["de", "en"].includes((args[0] || "").toLowerCase())) return App.setLang(args[0].toLowerCase());
    if (c === "table" || c === "tisch") return App.setMode("table");
    if (c === "clear") { term.clear(); return; }
    if (c === "leave") return Game.leave();

    // Start screen
    if (!Game.view) {
      if (home.step === "name") {
        home.name = line.slice(0, 20);
        save("name", home.name);
        return showHome();
      }
      if (home.step === "menu") {
        if (line === "1") return Game.create(home.name).catch((e) => print(t("error", { e: t(e.message) })));
        if (line === "3") { location.href = "/arena"; return; }
        if (line === "2") { home.step = "code"; return setPrompt(`${t("t_ask_code")} > `); }
        return print(t("t_range", { n: 2 }));
      }
      if (home.step === "code") {
        return Game.join(line, home.name).catch((e) => { print(A.red + t(e.message) + A.reset); home.step = "menu"; showHome(); });
      }
      return;
    }

    // A number answers the current decision
    if (/^\d+$/.test(line)) {
      if (!options.length) return print(t("nothing_to_choose"));
      const n = Number(line);
      if (n < 1 || n > options.length) return print(t("t_range", { n: options.length }));
      const card = options[n - 1];
      options = [];
      setPrompt("> ");
      return Game.send({ action: "choose", card: card.id });
    }

    if (c === "board" || c === "b") return v.phase === "lobby" ? showLobby(v) : (v.decision ? showDecision(v) : showBoard(v));
    if (c === "players" || c === "p") return showLobby(v);
    if (c === "bot") return Game.send({ action: "add_bot", kind: (args[0] || "random").toLowerCase() });
    if (c === "kick" || c === "remove") return Game.send({ action: "remove_seat", seat: Number(args[0]) - 1 });
    if (c === "start") return Game.send({ action: "start" });
    if (c === "takeover") return Game.send({ action: "takeover", seat: Number(args[0]) - 1 });
    if (c === "lobby") return Game.send({ action: "lobby" });
    if (c === "why" || c === "warum") return showWhy(v, args);
    if (c === "hint" || c === "tipp") return requestHint(args[0]);
    print(t("t_unknown"));
  }

  function wrap(text, width = Math.min(90, (term ? term.cols : 90) - 2)) {
    const words = text.split(" ");
    const out = [];
    let lineText = "";
    for (const w of words) {
      if ((lineText + " " + w).trim().length > width) { out.push(lineText); lineText = w; }
      else lineText = (lineText + " " + w).trim();
    }
    if (lineText) out.push(lineText);
    return out.join("\r\n");
  }

  // ------------------------------------------------------------ public API

  return {
    init(container) {
      term = new Terminal({
        fontFamily: 'ui-monospace, "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace',
        fontSize: window.innerWidth < 600 ? 11 : 14,
        cursorBlink: true,
        theme: { background: "#000000", foreground: "#e8e8e8", cursor: "#e8e8e8" },
      });
      fit = new FitAddon.FitAddon();
      term.loadAddon(fit);
      term.open(container);
      term.onData(onKey);
      new ResizeObserver(() => this.fit()).observe(container);
      this.fit();
      banner();

      Game.on((type, data) => {
        if (type === "view") onView(data);
        else if (type === "hint" && App.mode === "terminal") showHint(data);
        else if (type === "error") print(A.red + t("error", { e: t(data) }) + A.reset);
        else if (type === "fatal") { print(A.red + t(data) + A.reset); Game.leave(); }
        else if (type === "home") showHome();
      });
    },
    fit() {
      // While the table view is shown the terminal is hidden (size 0). Fitting
      // then would shrink it to 2 columns and garble every line written meanwhile.
      if (!term.element || term.element.offsetWidth === 0) return;
      try { fit.fit(); } catch { /* not measurable yet */ }
    },
    focus() { this.fit(); term.focus(); },
    /** Called after the language changed: redraw what matters now. */
    refresh() {
      if (!Game.view) return showHome();
      seen.decision = null;
      seen.lobby = null;
      seen.phase = null;
      onView(Game.view);
    },
  };
})();
