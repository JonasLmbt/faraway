"use strict";
// Texts in English and German, used by both the terminal and the table view.
// t("key", {name: value}) looks up a text in the current language and fills in {name}.

const TEXTS = {
  en: {
    title: "Faraway", arena: "Arena",
    // cards
    stone: "stone", chimera: "chimera", thistle: "thistle", clue: "clue", night: "night",
    red: "red", green: "green", blue: "blue", yellow: "yellow",
    needs: "needs", per: "per", points_word: "points", color_set: "color set",
    set_long: "set of all 4 colors",
    // general
    your_name: "Your name", create: "Create room", join: "Join room", join_go: "Join", code_label: "Room code", join_title: "Join room {code}",
    room: "Room", share: "Share this link to invite friends:", copy: "Copy link", copied: "Link copied",
    players: "Players", add_bot: "Add bot", remove: "Remove", start: "Start game",
    host: "host", bot: "bot", you: "you", offline: "offline",
    wait_host: "Waiting for the host to start the game…", need_two: "At least 2 players are needed.",
    round: "Round", deck: "Deck", sanct_deck: "Sanctuaries", market: "Market",
    market_hidden: "Hidden until everyone has played and chosen their sanctuary.",
    your_row: "Your row", your_sanct: "Your sanctuaries", your_hand: "Your hand",
    log: "Log", score_now: "score now",
    p_play: "Choose a card from your hand to play.",
    p_sanct: "Choose a sanctuary to keep.",
    p_market: "Take a card from the market.",
    p_chosen: "You played {card} – waiting for the others…",
    waiting_for: "Waiting for: {names}", waiting: "choosing…",
    to_sanct: "→ sanctuary",
    e_round: "Round {r}", e_played: "{who} played", e_sanct: "{who} kept", e_market: "{who} took",
    e_over: "Game over", e_error: "The game crashed – sorry!",
    final: "Final scores", lobby: "Back to lobby", close: "Show table", leave: "Leave room",
    takeover: "Bot takes over", home: "Start page",
    connected: "connected", disconnected: "reconnecting…",
    not_in_room: "You are not part of this room.", room_not_found: "This room does not exist (any more).",
    room_full: "This room is full.", game_running: "The game has already started.",
    host_only: "Only the host can do that.", nothing_to_choose: "There is nothing to choose right now.",
    invalid_choice: "That is not a valid choice.", cannot_remove_host: "The host cannot be removed.",
    not_enough_players: "At least 2 players are needed.", cannot_takeover: "This seat cannot be taken over.",
    error: "Error: {e}", removed: "You were removed from the room.",
    why: "Why?", why_title: "Why did {who} play like that?", why_all: "all",
    hint_title: "What would the bot do in your place?",
    hint_text: "▶ = its choice. Click a card to take it.",
    hint_none: "There is nothing to decide right now.", hint_wait: "The bot is thinking…",

    why_hint: "For every decision: all options the bot weighed, the best on top (▶ = its choice). The big number is the value it compares – estimated points at the end of the game plus a few rules of thumb.",
    x_row: "Your row at the end: ≈ {v} points ({gain} through this choice)",
    x_row_market: "Played next round, your row at the end: ≈ {v} points ({gain} through this card)",
    x_row_sanct: "Your row at the end: ≈ {v} points ({gain} through this sanctuary)",
    x_by: "from", x_itself: "the card itself", x_your: "your",
    x_sanctuary: "Sanctuary right now: {v}", x_future_sanctuaries: "Room for later sanctuaries: {v}",
    x_market: "Market order (high number = picks later): {v}", x_opening: "Opening book: {v}",
    x_verdict: "Chosen: {card} – {margin} ahead of {other}, mainly because {reason} ({v}).",
    x_only: "Chosen: {card} (the only option).",
    r_final_estimate: "the row is worth more at the end", r_sanctuary: "it gives a sanctuary now",
    r_future_sanctuaries: "it leaves more room for later sanctuaries", r_market: "its lower number picks earlier from the market",
    r_opening: "the opening book prefers it",
    j_play: "plays", j_sanctuary: "keeps sanctuary", j_market: "takes from market",
    seed_line: "Seed of this game: {seed}",
    t_why_usage: "Usage: why N [ROUND]  – e.g. why 3 or why 3 7", t_why_after: "The bots explain their moves after the game.",
    t_why_none: "This player has no explanations (only heuristic and Monte Carlo bots keep a journal).",
    rules_title: "How to play", to_table: "Switch to table view", to_terminal: "Switch to terminal view",
    // terminal
    t_hint: "Type help for all commands, table to switch to the table view.",
    t_ask_name: "What's your name?",
    t_menu: "1) Create a new room\r\n  2) Join a room\r\n  3) Arena: watch bots play",
    t_ask_menu: "Choose [1-3]",
    t_ask_code: "Room code",
    t_lobby_cmds_host: "Commands: bot TYPE = add a bot (types: {kinds}) · kick N = remove player N · start = start the game",
    bot_kind: "Bot type", unknown_bot: "This bot type is not available.",
    k_random: "Random – plays at random", k_greedy: "Greedy – takes what scores right now",
    k_montecarlo: "Monte Carlo – simulates many games (strongest)",
    x_simulated: "{v} points on average in {n} simulated games", r_simulated: "it did better in the simulated games",
    k_heuristic: "Heuristic – thinks ahead", k_mean: "Mean – snatches cards from the others",
    t_lobby_cmds_guest: "Waiting for the host to start. Commands: players · help",
    t_choose_play: "Which card do you play?",
    t_choose_sanct: "Which sanctuary do you keep?",
    t_choose_market: "Which card do you take?",
    t_you_draw: "You draw sanctuaries:", t_you_take: "Take a card from the market:",
    t_revealed: "Revealed:", t_draws: "draws a sanctuary", t_keeps: "{who} keeps sanctuary {card}", t_takes: "{who} takes {card} from the market",
    t_unknown: "Unknown command. Type help.",
    t_range: "Please enter a number from 1 to {n}.",
    t_over_cmds_host: "Type why N to see why bot N played like that, lobby for a new game with the same players, or leave.",
    t_over_cmds_guest: "Type why N to see why bot N played like that. Wait for the host to open the lobby, or type leave.",
    t_help: [
      "Commands (anytime):",
      "  help        this help",
      "  rules       the rules of the game",
      "  table       switch to the table view (the icon top right does the same)",
      "  lang de|en  change the language",
      "  board       show the table again",
      "  clear       clear the screen",
      "  leave       leave the room",
      "In the lobby (host):  bot TYPE · kick N · start   (e.g. bot greedy)",
      "During the game:      type the number of your choice and press Enter",
      "                      takeover N  (host: a bot plays for player N)",
      "After the game:       why N [ROUND]  (why bot N played like that) · lobby (host)",
    ].join("\r\n"),
  },
  de: {
    title: "Faraway", arena: "Arena",
    stone: "Stein", chimera: "Chimäre", thistle: "Distel", clue: "Hinweis", night: "Nacht",
    red: "rot", green: "grün", blue: "blau", yellow: "gelb",
    needs: "braucht", per: "pro", points_word: "Punkte", color_set: "Farbsatz",
    set_long: "Satz aus allen 4 Farben",
    your_name: "Dein Name", create: "Raum erstellen", join: "Raum beitreten", join_go: "Beitreten", code_label: "Raumcode", join_title: "Raum {code} beitreten",
    room: "Raum", share: "Teile diesen Link, um Freunde einzuladen:", copy: "Link kopieren", copied: "Link kopiert",
    players: "Spieler", add_bot: "Bot hinzufügen", remove: "Entfernen", start: "Spiel starten",
    host: "Host", bot: "Bot", you: "du", offline: "offline",
    wait_host: "Warte, bis der Host das Spiel startet…", need_two: "Es werden mindestens 2 Spieler gebraucht.",
    round: "Runde", deck: "Stapel", sanct_deck: "Heiligtümer", market: "Markt",
    market_hidden: "Verdeckt, bis alle ausgespielt und ihr Heiligtum gewählt haben.",
    your_row: "Deine Reihe", your_sanct: "Deine Heiligtümer", your_hand: "Deine Hand",
    log: "Verlauf", score_now: "Punkte jetzt",
    p_play: "Wähle eine Karte aus deiner Hand zum Ausspielen.",
    p_sanct: "Wähle ein Heiligtum, das du behältst.",
    p_market: "Nimm eine Karte aus dem Markt.",
    p_chosen: "Du hast {card} gespielt – warte auf die anderen…",
    waiting_for: "Warte auf: {names}", waiting: "wählt…",
    to_sanct: "→ Heiligtum",
    e_round: "Runde {r}", e_played: "{who} spielt", e_sanct: "{who} behält", e_market: "{who} nimmt",
    e_over: "Spiel vorbei", e_error: "Das Spiel ist abgestürzt – sorry!",
    final: "Endwertung", lobby: "Zurück zur Lobby", close: "Tisch zeigen", leave: "Raum verlassen",
    takeover: "Bot übernimmt", home: "Startseite",
    connected: "verbunden", disconnected: "verbinde neu…",
    not_in_room: "Du gehörst nicht zu diesem Raum.", room_not_found: "Diesen Raum gibt es nicht (mehr).",
    room_full: "Der Raum ist voll.", game_running: "Das Spiel läuft bereits.",
    host_only: "Das darf nur der Host.", nothing_to_choose: "Gerade gibt es nichts zu wählen.",
    invalid_choice: "Das ist keine gültige Wahl.", cannot_remove_host: "Der Host kann nicht entfernt werden.",
    not_enough_players: "Es werden mindestens 2 Spieler gebraucht.", cannot_takeover: "Dieser Platz kann nicht übernommen werden.",
    error: "Fehler: {e}", removed: "Du wurdest aus dem Raum entfernt.",
    why: "Warum?", why_title: "Warum hat {who} so gespielt?", why_all: "alle",
    hint_title: "Was würde der Bot an deiner Stelle tun?",
    hint_text: "▶ = seine Wahl. Klick auf eine Karte, um sie zu nehmen.",
    hint_none: "Gerade gibt es nichts zu entscheiden.", hint_wait: "Der Bot denkt nach…",

    why_hint: "Für jede Entscheidung: alle Möglichkeiten, die der Bot abgewogen hat, die beste oben (▶ = seine Wahl). Die große Zahl ist der Wert, den er vergleicht – geschätzte Punkte am Spielende plus ein paar Faustregeln.",
    x_row: "Deine Reihe am Ende: ≈ {v} Punkte ({gain} durch diese Wahl)",
    x_row_market: "Nächste Runde gespielt, deine Reihe am Ende: ≈ {v} Punkte ({gain} durch diese Karte)",
    x_row_sanct: "Deine Reihe am Ende: ≈ {v} Punkte ({gain} durch dieses Heiligtum)",
    x_by: "davon", x_itself: "die Karte selbst", x_your: "deine",
    x_sanctuary: "Heiligtum sofort: {v}", x_future_sanctuaries: "Platz für spätere Heiligtümer: {v}",
    x_market: "Marktreihenfolge (hohe Zahl = wählt später): {v}", x_opening: "Eröffnungsbuch: {v}",
    x_verdict: "Gewählt: {card} – {margin} vor {other}, vor allem weil {reason} ({v}).",
    x_only: "Gewählt: {card} (die einzige Möglichkeit).",
    r_final_estimate: "die Reihe am Ende mehr wert ist", r_sanctuary: "es sofort ein Heiligtum gibt",
    r_future_sanctuaries: "mehr Platz für spätere Heiligtümer bleibt", r_market: "die niedrigere Zahl früher im Markt wählt",
    r_opening: "das Eröffnungsbuch sie bevorzugt",
    j_play: "spielt", j_sanctuary: "behält Heiligtum", j_market: "nimmt aus dem Markt",
    seed_line: "Seed dieser Partie: {seed}",
    t_why_usage: "Aufruf: why N [RUNDE]  – z. B. why 3 oder why 3 7", t_why_after: "Die Bots erklären ihre Züge nach der Partie.",
    t_why_none: "Für diesen Spieler gibt es keine Erklärungen (nur Heuristik- und Monte-Carlo-Bots führen ein Journal).",
    rules_title: "Spielregeln", to_table: "Zur Tischansicht wechseln", to_terminal: "Zur Terminalansicht wechseln",
    t_hint: "Tippe help für alle Befehle, table für die Tischansicht.",
    t_ask_name: "Wie heißt du?",
    t_menu: "1) Neuen Raum erstellen\r\n  2) Einem Raum beitreten\r\n  3) Arena: Bots zuschauen",
    t_ask_menu: "Wähle [1-3]",
    t_ask_code: "Raumcode",
    t_lobby_cmds_host: "Befehle: bot TYP = Bot hinzufügen (Typen: {kinds}) · kick N = Spieler N entfernen · start = Spiel starten",
    bot_kind: "Bot-Typ", unknown_bot: "Diesen Bot-Typ gibt es nicht.",
    k_random: "Zufall – spielt zufällig", k_greedy: "Gierig – nimmt, was sofort Punkte bringt",
    k_montecarlo: "Monte Carlo – simuliert viele Partien (am stärksten)",
    x_simulated: "im Schnitt {v} Punkte in {n} simulierten Partien", r_simulated: "sie in den simulierten Partien besser abschnitt",
    k_heuristic: "Heuristik – denkt voraus", k_mean: "Fies – schnappt anderen Karten weg",
    t_lobby_cmds_guest: "Warte, bis der Host startet. Befehle: players · help",
    t_choose_play: "Welche Karte spielst du aus?",
    t_choose_sanct: "Welches Heiligtum behältst du?",
    t_choose_market: "Welche Karte nimmst du?",
    t_you_draw: "Du ziehst Heiligtümer:", t_you_take: "Nimm eine Karte aus dem Markt:",
    t_revealed: "Aufgedeckt:", t_draws: "zieht Heiligtum", t_keeps: "{who} behält Heiligtum {card}", t_takes: "{who} nimmt {card} aus dem Markt",
    t_unknown: "Unbekannter Befehl. Tippe help.",
    t_range: "Bitte eine Zahl von 1 bis {n} eingeben.",
    t_over_cmds_host: "Tippe why N, um zu sehen, warum Bot N so gespielt hat, lobby für eine neue Partie mit denselben Leuten, oder leave.",
    t_over_cmds_guest: "Tippe why N, um zu sehen, warum Bot N so gespielt hat. Warte, bis der Host die Lobby öffnet, oder tippe leave.",
    t_help: [
      "Befehle (jederzeit):",
      "  help        diese Hilfe",
      "  rules       die Spielregeln",
      "  table       zur Tischansicht wechseln (das Symbol oben rechts geht auch)",
      "  lang de|en  Sprache wechseln",
      "  board       den Tisch noch einmal anzeigen",
      "  clear       Bildschirm leeren",
      "  leave       den Raum verlassen",
      "In der Lobby (Host):  bot TYP · kick N · start   (z. B. bot greedy)",
      "Während des Spiels:   Zahl deiner Wahl eintippen und Enter drücken",
      "                      takeover N  (Host: ein Bot spielt für Spieler N)",
      "Nach dem Spiel:       why N [RUNDE]  (warum Bot N so gespielt hat) · lobby (Host)",
    ].join("\r\n"),
  },
};

// The rules as [heading, text] pairs – shown by the i icon and by "rules".
const RULES = {
  en: [
    ["Goal", "Over 8 rounds everyone builds a row of 8 region cards. At the end the rows are scored – most points wins."],
    ["Setup", "Everyone gets 3 region cards. In the middle lies a market of (players + 1) cards. It stays hidden until everyone has played their card and chosen their sanctuary."],
    ["1. Play", "Everyone secretly chooses one card from their hand. All cards are revealed at the same time and added to the right end of each row."],
    ["2. Sanctuaries", "From round 2 on: if you played a higher number than in the previous round, you draw 1 sanctuary plus 1 for every clue (magnifier) in your cards and sanctuaries. Keep one, the rest go under the deck. Everyone does this at the same time."],
    ["3. Market", "Except in round 8: the player with the lowest card just played takes a card from the market first, then the next lowest, and so on. Low numbers are weaker cards, but you choose first."],
    ["Scoring", "After round 8 the rows are revealed from RIGHT to LEFT – the card of round 8 first. Each card only sees itself, the cards to its right (played later) and all sanctuaries. Cards to its left are still face down."],
    ["Requirements", "Many cards show a light box with wonder icons below the number: they only score if the cards they see show at least these wonders (stone, chimera, thistle). Otherwise they score 0."],
    ["Points", "The sky below the color band shows whether a card is a night card (dark) or a day card (light). A number = fixed points. “3 × moon” = 3 points per night card the card sees. Colored squares = points per card of that color (the thick band at the top). Four colors = points per complete set of all four colors. Sanctuaries are scored last and see everything."],
    ["Tip", "Play cards with requirements early (left), and the cards that provide the wonders later (right) – then they are visible when it counts."],
  ],
  de: [
    ["Ziel", "In 8 Runden baut jeder eine Reihe aus 8 Regionskarten. Am Ende werden die Reihen gewertet – die meisten Punkte gewinnen."],
    ["Aufbau", "Jeder bekommt 3 Regionskarten. In der Mitte liegt ein Markt aus (Spielerzahl + 1) Karten. Er bleibt verdeckt, bis alle ihre Karte gespielt und ihr Heiligtum gewählt haben."],
    ["1. Ausspielen", "Alle wählen geheim eine Karte aus ihrer Hand. Die Karten werden gleichzeitig aufgedeckt und rechts an die eigene Reihe gelegt."],
    ["2. Heiligtümer", "Ab Runde 2: Wer eine höhere Zahl als in der Vorrunde gelegt hat, zieht 1 Heiligtum plus 1 für jeden Hinweis (Lupe) in seinen Karten und Heiligtümern. Eines behält man, der Rest kommt unter den Stapel. Alle machen das gleichzeitig."],
    ["3. Markt", "Außer in Runde 8: Wer gerade die niedrigste Zahl gelegt hat, nimmt zuerst eine Karte aus dem Markt, dann die nächstniedrigere usw. Niedrige Zahlen sind schwächere Karten, dafür wählt man früher."],
    ["Wertung", "Nach Runde 8 werden die Reihen von RECHTS nach LINKS aufgedeckt – zuerst die Karte aus Runde 8. Jede Karte sieht nur sich selbst, die Karten rechts von ihr (später gelegt) und alle Heiligtümer. Karten links davon sind noch verdeckt."],
    ["Bedingungen", "Viele Karten zeigen unter der Zahl ein helles Feld mit Wunder-Symbolen: Sie punkten nur, wenn die Karten, die sie sehen, mindestens diese Wunder zeigen (Stein, Chimäre, Distel). Sonst gibt es 0 Punkte."],
    ["Punkte", "Der Himmel unter dem Farbband zeigt, ob eine Karte eine Nachtkarte (dunkel) oder Tageskarte (hell) ist. Eine Zahl = feste Punkte. „3 × Mond“ = 3 Punkte pro Nachtkarte, die die Karte sieht. Farbige Quadrate = Punkte pro Karte dieser Farbe (das dicke Band oben). Vier Farben = Punkte pro vollständigem Satz aus allen vier Farben. Heiligtümer werden zuletzt gewertet und sehen alles."],
    ["Tipp", "Karten mit Bedingungen früh (links) spielen und die Karten, die die Wunder liefern, später (rechts) – dann sind sie sichtbar, wenn es zählt."],
  ],
};

function load(key) { try { return localStorage.getItem(key); } catch { return null; } }
function save(key, value) { try { localStorage.setItem(key, value); } catch { /* private mode */ } }
function forget(key) { try { localStorage.removeItem(key); } catch { /* ignore */ } }

let lang = load("lang") || ((navigator.language || "en").startsWith("de") ? "de" : "en");

function t(key, values = {}) {
  let s = (TEXTS[lang] && TEXTS[lang][key]) ?? TEXTS.en[key] ?? key;
  for (const [k, v] of Object.entries(values)) s = s.replaceAll(`{${k}}`, v);
  return s;
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ------------------------------------------------------------ explaining a bot decision
// Shared by the table and the terminal. `label(card)` draws a card number
// (a colored chip on the table, a tag in the terminal).

/** 4.25 -> "4.3" (de: "4,3"); sign=true adds "+" to positive numbers. */
function num(value, sign = false) {
  let s = Math.abs(value).toFixed(1);
  if (lang === "de") s = s.replace(".", ",");
  return (value < 0 ? "−" : sign ? "+" : "") + s;
}

const PART_ORDER = ["sanctuary", "future_sanctuaries", "market", "opening"];

/** One option in plain words: a list of lines (strings, may contain label() HTML). */
function optionLines(kind, option, label) {
  // Monte Carlo bots don't calculate parts, they count what came out.
  if (option.parts.simulated !== undefined) return [t("x_simulated", { v: num(option.parts.simulated), n: option.worlds })];
  const lines = [];
  const effects = option.effects || [];
  const gain = effects.reduce((sum, e) => sum + e.points, 0);
  const rowKey = kind === "market" ? "x_row_market" : kind === "sanctuary" ? "x_row_sanct" : "x_row";
  lines.push(t(rowKey, { v: num(option.parts.final_estimate), gain: num(gain, true) }));
  if (effects.length) {
    const isItself = (e) => e.card.id === option.card.id && e.card.kind === option.card.kind;
    const sorted = [...effects.filter(isItself), ...effects.filter((e) => !isItself(e))];
    lines.push(`${t("x_by")}: ` + sorted.map((e) =>
      `${isItself(e) ? t("x_itself") : `${t("x_your")} ${label(e.card)}`} ${num(e.points, true)}`).join(" · "));
  }
  for (const name of PART_ORDER) {
    const value = option.parts[name];
    if (value && Math.abs(value) >= 0.05) lines.push(t("x_" + name, { v: num(value, true) }));
  }
  return lines;
}

/** Why the chosen option beat the runner-up: the part with the biggest advantage. */
function verdict(entry, label) {
  const best = entry.options.find((o) => o.card.id === entry.chosen) || entry.options[0];
  const other = entry.options.find((o) => o !== best);
  if (!other) return t("x_only", { card: label(best.card) });
  let reason = best.parts.simulated !== undefined ? "simulated" : "final_estimate";
  let lead = -Infinity;
  for (const name of Object.keys(best.parts)) {
    const diff = best.parts[name] - (other.parts[name] || 0);
    if (diff > lead) { lead = diff; reason = name; }
  }
  return t("x_verdict", {
    card: label(best.card), other: label(other.card), margin: num(best.total - other.total),
    reason: t("r_" + reason), v: num(lead, true),
  });
}
