"use strict";
// The page about the bots (/arena#bots): how they think and how well they play.
// arena.js loads the numbers and shows the page.

Object.assign(TEXTS.en, {
  b_title: "The bots", b_intro: "Five ways to play Faraway, from pure chance to simulated games.",
  b_champion: "Best game ever", b_watch: "Watch this game", b_vs: "against {others}",
  b_games: "Games", b_none: "No games yet.", b_empty: "As soon as bots play in the arena, their statistics appear here.",
  b_duels: "Who beats whom?", b_duels_text: "How often the bot on the left had more points than the bot above, whenever both sat at the same table.",
  b_source: "All games played in the arena on this website count.",
});
Object.assign(TEXTS.de, {
  b_title: "Die Bots", b_intro: "Fünf Arten, Faraway zu spielen: vom reinen Zufall bis zu simulierten Partien.",
  b_champion: "Beste Partie aller Zeiten", b_watch: "Partie ansehen", b_vs: "gegen {others}",
  b_games: "Partien", b_none: "Noch keine Partien.", b_empty: "Sobald Bots in der Arena spielen, erscheinen hier ihre Statistiken.",
  b_duels: "Wer schlägt wen?", b_duels_text: "So oft hatte der Bot links mehr Punkte als der Bot oben, wenn beide am selben Tisch saßen.",
  b_source: "Gezählt werden alle Partien, die auf dieser Website in der Arena gespielt wurden.",
});

// How every bot works, strongest first.
const BOT_INFO = {
  en: {
    montecarlo: ["Tries its options out and takes what really works best.", [
      "It can't see the other hands and the decks, so it deals the unseen cards at random: one possible world.",
      "In this world it plays every promising option through to the end of the game.",
      "It repeats this in up to 80 worlds (or as many as it manages in about a second when it plays with people) and takes the option with the best average. Clearly worse ones are dropped early."]],
    heuristic: ["Estimates what its row will be worth at the end.", [
      "It works out how likely it is to still collect the wonders and colors its cards need.",
      "It adds a bonus for sanctuaries and for low numbers, which pick first from the market.",
      "For the first card it looks into an opening book made from many simulated games."]],
    mean: ["Greedy, but with an eye on the others.", [
      "It likes low numbers, because then it picks early from the market.",
      "In the market it adds up what a card brings itself and what it would bring the best opponent who picks later. So it sometimes takes a card just to keep it from somebody."]],
    greedy: ["Takes whatever brings the most points right now.", [
      "For every option it counts its points as if the game were over.",
      "It never plans ahead, so it misses cards that only pay off later."]],
    random: ["Picks any card at random.", ["It doesn't think at all. Every other bot has to beat it."]],
  },
  de: {
    montecarlo: ["Probiert seine Möglichkeiten aus und nimmt, was wirklich am besten klappt.", [
      "Die anderen Hände und die Stapel sieht er nicht. Also verteilt er die unbekannten Karten zufällig: eine mögliche Welt.",
      "In dieser Welt spielt er jede aussichtsreiche Möglichkeit bis zum Ende der Partie durch.",
      "Das wiederholt er in bis zu 80 Welten (oder so vielen, wie er in etwa einer Sekunde schafft, wenn er mit Menschen spielt) und nimmt die Möglichkeit mit dem besten Schnitt. Klar schlechtere sortiert er früh aus."]],
    heuristic: ["Schätzt, was seine Reihe am Ende wert sein wird.", [
      "Er berechnet, wie wahrscheinlich er die Wunder und Farben noch sammelt, die seine Karten brauchen.",
      "Dazu kommt ein Bonus für Heiligtümer und für niedrige Zahlen, die zuerst aus dem Markt wählen.",
      "Für die erste Karte schaut er in ein Eröffnungsbuch, das aus vielen simulierten Partien entstanden ist."]],
    mean: ["Gierig, aber mit einem Auge auf die anderen.", [
      "Er mag niedrige Zahlen, weil er dann früh aus dem Markt wählen darf.",
      "Im Markt zählt er zusammen, was eine Karte ihm bringt und was sie dem besten Gegner brächte, der nach ihm dran ist. Manchmal nimmt er also eine Karte nur, damit sie ein anderer nicht bekommt."]],
    greedy: ["Nimmt, was sofort die meisten Punkte bringt.", [
      "Für jede Möglichkeit zählt er seine Punkte so, als wäre die Partie vorbei.",
      "Er plant nie voraus und verpasst deshalb Karten, die sich erst später lohnen."]],
    random: ["Nimmt irgendeine Karte.", ["Er denkt gar nicht nach. Jeder andere Bot muss ihn schlagen."]],
  },
};

/** The whole page. data: GET /api/bots; name(kind) -> "Greedy"; cards: see arena.js */
function botsHTML(data, name, cards) {
  const percent = (x) => `${Math.round(x * 100)} %`;
  const face = (kind, size, points) => (id, i) => Cards.face(cards[kind][id], { size, points: points[i] });

  const best = data.champion;
  const champion = best ? `
      <section class="sheet wide champion">
        <h2>${t("b_champion")}</h2>
        <p><b class="big">${best.score}</b> <b>${esc(name(best.bot))}</b>
          <span class="muted">${t("b_vs", { others: best.bots.flatMap((b, i) => (i === best.seat ? [] : [`${esc(name(b))} (${best.scores[i]})`])).join(", ") })}</span></p>
        <div class="row-cards">${best.played.map(face("regions", "m", best.region_points)).join("")}</div>
        <div class="row-cards">${best.sanctuaries.map(face("sanctuaries", "s", best.sanctuary_points)).join("")}</div>
        <a class="button" href="#best/${best.bot}">${t("b_watch")}</a>
      </section>` : `<section class="sheet wide"><p>${t("b_empty")}</p></section>`;

  const numbers = (kind) => {
    const s = data.bots[kind];
    if (!s) return `<p class="muted">${t("b_none")}</p>`;
    const box = (title, value, href) => (href ? `<a href="${href}">` : "<div>") + `<span>${t(title)}</span><b>${value}</b>` + (href ? "</a>" : "</div>");
    return `<div class="highlights">${box("b_games", s.games)}${box("a_win", percent(s.win))}${box("a_avg", num(s.average))}
      ${box("a_best", s.best, `#best/${kind}`)}${box("a_worst", s.worst, `#worst/${kind}`)}</div>`;
  };

  // bots without a text (new ones) still show their numbers
  const order = [...new Set([...Object.keys(BOT_INFO[lang]), ...data.kinds])].filter((kind) => data.kinds.includes(kind));
  const bots = order.map((kind) => {
    const [short, steps] = BOT_INFO[lang][kind] || ["", []];
    return `<section class="sheet wide"><h2>${esc(name(kind))}</h2><p><b>${short}</b></p>
      <ul class="how">${steps.map((s) => `<li>${s}</li>`).join("")}</ul>${numbers(kind)}</section>`;
  }).join("");

  const met = order.filter((kind) => data.duels[kind]);
  const duels = met.length ? `
      <section class="sheet wide"><h2>${t("b_duels")}</h2><p class="muted">${t("b_duels_text")}</p>
        <div class="scroll"><table><tr><th></th>${met.map((k) => `<th class="num">${esc(name(k))}</th>`).join("")}</tr>
          ${met.map((a) => `<tr><td><b>${esc(name(a))}</b></td>${met.map((b) => {
            const x = data.duels[a][b];
            return `<td class="num ${x > 0.5 ? "won" : ""}">${x === undefined ? "–" : percent(x)}</td>`;
          }).join("")}</tr>`).join("")}</table></div>
        <p class="muted small-text">${t("b_source")}</p></section>` : "";

  return `<section class="sheet wide"><a class="back" href="#">← ${t("arena")}</a><h1>${t("b_title")}</h1><p>${t("b_intro")}</p></section>
    ${champion}${duels}${bots}`;
}
