"use strict";
// The connection to the server – shared by the terminal and the table view.
// Both views subscribe with Game.on(fn) and receive the same events:
//   fn("view", view)          new state of the room (see rooms.py view_for)
//   fn("error", code)         a request was rejected (e.g. "host_only")
//   fn("fatal", code)         the room can't be used (e.g. "room_not_found")
//   fn("status", text)        connection state
//   fn("home")                we are not in a room (start screen)
//   fn("hint", entry)         a bot's advice for my current decision

const Game = {
  code: (location.pathname.match(/^\/r\/([A-Za-z]+)/) || [])[1]?.toUpperCase() || null,
  view: null,
  ws: null,
  retry: 0,
  listeners: [],

  on(fn) { this.listeners.push(fn); },
  emit(type, data) { for (const fn of this.listeners) fn(type, data); },

  token() { return this.code ? load(`tok:${this.code}`) : null; },
  hasSeat() { return Boolean(this.token()); },

  async post(url, body) {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "error");
    return data;
  },

  async create(name) {
    const { code, token } = await this.post("/api/rooms", { name });
    this.enter(code, token);
  },

  async join(code, name) {
    const { token } = await this.post(`/api/rooms/${code.toUpperCase()}/join`, { name });
    this.enter(code.toUpperCase(), token);
  },

  enter(code, token) {
    save(`tok:${code}`, token);
    this.code = code;
    history.replaceState(null, "", `/r/${code}`);
    this.connect();
  },

  connect() {
    if (this.ws) { this.ws.onclose = null; this.ws.close(); }
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws/${this.code}?token=${encodeURIComponent(this.token())}`);
    this.ws = ws;
    ws.onopen = () => { this.retry = 0; this.emit("status", t("connected")); this.flush(); };
    ws.onmessage = (msg) => {
      const data = JSON.parse(msg.data);
      if (data.type === "hint") {
        this.emit("hint", data);
      } else if (data.type === "view") {
        this.view = data;
        this.emit("view", data);
      } else if (data.type === "error") {
        if (data.fatal) {
          ws.onclose = null;
          if (data.error === "not_in_room") forget(`tok:${this.code}`);
          this.emit("fatal", data.error);
        } else {
          this.emit("error", data.error);
        }
      }
    };
    ws.onclose = () => {
      this.emit("status", t("disconnected"));
      setTimeout(() => this.connect(), Math.min(10000, 500 * 2 ** this.retry++));
    };
  },

  outbox: [], // messages typed while the connection was briefly down

  send(message) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(message));
    else this.outbox.push(message);
  },

  flush() {
    const queued = this.outbox.splice(0);
    for (const message of queued) this.send(message);
  },

  // Ask a bot (heuristic or montecarlo) what it would do in my place (answer: the "hint" event).
  hint(bot) {
    if (this.view && this.view.decision) this.send({ action: "hint", bot });
  },

  leave() {
    if (this.ws) { this.ws.onclose = null; this.ws.close(); this.ws = null; }
    if (this.code) forget(`tok:${this.code}`);
    this.outbox = [];
    this.code = null;
    this.view = null;
    history.replaceState(null, "", "/");
    this.emit("home");
  },

  start() {
    if (this.code && this.hasSeat()) this.connect();
    else this.emit("home");
  },
};
