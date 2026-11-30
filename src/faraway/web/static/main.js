"use strict";
// Page shell: switches between terminal and table, language, toasts.
// Both views stay alive all the time and listen to the same Game, so
// switching never interrupts the game.

const ICON_TABLE = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">
  <rect x="3" y="6" width="8" height="11" rx="1.5" transform="rotate(-10 7 11.5)"/>
  <rect x="9" y="5" width="8" height="11" rx="1.5"/>
  <rect x="14" y="6" width="8" height="11" rx="1.5" transform="rotate(10 18 11.5)"/></svg>`;
const ICON_TERMINAL = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
  <rect x="2.5" y="4" width="19" height="16" rx="2"/><path d="M7 10l3 2.5L7 15M12.5 15.5h4.5"/></svg>`;

const App = {
  mode: load("mode") === "table" ? "table" : "terminal",

  setMode(mode) {
    this.mode = mode;
    save("mode", mode);
    const table = mode === "table";
    document.getElementById("table-view").hidden = !table;
    document.getElementById("terminal-view").hidden = table;
    document.body.classList.toggle("table", table);
    document.getElementById("btn-rules").hidden = !table;
    const btn = document.getElementById("btn-mode");
    btn.innerHTML = table ? ICON_TERMINAL : ICON_TABLE;
    btn.title = table ? t("to_terminal") : t("to_table");
    if (table) TableView.render();
    else TerminalView.focus();
  },

  setLang(newLang, redraw = true) {
    lang = newLang;
    save("lang", lang);
    document.documentElement.lang = lang;
    document.getElementById("btn-lang").textContent = lang === "en" ? "DE" : "EN";
    document.getElementById("btn-rules").title = t("rules_title");
    if (!redraw) return;
    this.setMode(this.mode); // refresh titles
    TableView.render();
    TerminalView.refresh();
  },

  toast(text) {
    const el = document.getElementById("toast");
    el.textContent = text;
    el.hidden = false;
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => (el.hidden = true), 2500);
  },
};

document.getElementById("btn-mode").onclick = () => App.setMode(App.mode === "table" ? "terminal" : "table");
document.getElementById("btn-lang").onclick = () => App.setLang(lang === "en" ? "de" : "en");
document.getElementById("btn-rules").onclick = () => TableView.showRules();
Game.on((type, data) => { if (type === "status") document.getElementById("status").textContent = data; });

// Start only when everything (CSS, fonts) is loaded – otherwise the terminal
// could measure its size too early and wrap every line after 2 characters.
function startApp() {
  TerminalView.init(document.getElementById("term-inner"));
  TableView.init(document.getElementById("table-root"));
  App.setLang(lang, false);
  App.setMode(App.mode);
  Game.start();
}
if (document.readyState === "complete") startApp();
else window.addEventListener("load", startApp);
