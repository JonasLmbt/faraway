# Faraway – Engine, Bots, Online-Server

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

## Struktur

```
cards.xlsx                 Kartendaten (Blätter: regions, sanctuaries)
src/faraway/
  cards.py                 ✅ Typen + Loader (fertig, als Vorlage)
  scoring.py               ✏️  Endwertung – Schritt 1
  game.py                  ✏️  Spielablauf – Schritt 2
  bots/base.py             Bot-Schnittstelle
tests/
  conftest.py              Fabriken: region(...), sanctuary(...)
  test_cards.py            ✅ grün
  test_scoring.py          🔴 wird grün, sobald scoring.py steht
```

## Fahrplan

1. **Wertung** – `scoring.py` implementieren, bis `pytest tests/test_scoring.py` grün ist.
   Danach eigene Tests mit echten Karten (`all_regions()[41]`) und nachgerechneten Partien.
2. **Spielablauf** – `game.py`: Aufbau, Runden, Heiligtümer, Markt. Tests für jede Regel.
3. **Simulator** – Bots gegeneinander spielen lassen, Siegquoten und Ø-Punkte messen.
4. **Bots** – Zufall → Greedy → Heuristik → ISMCTS → gelernte Bewertung.
   Optional: Bot, der seine Züge begründet, bzw. LLM-Bot mit Suchbot als Werkzeug.
5. **Online** – FastAPI + WebSockets, eigenes neutrales Frontend, Deployment auf den Server.

## Terminal und Web

```powershell
python -m faraway              # im Terminal gegen Bots spielen (--lang de, --bots 4, --watch)
python -m faraway.web          # Webserver lokal auf http://127.0.0.1:8095
powershell -File deploy\deploy.ps1   # aktuellen Stand auf den Server bringen
```

Server: Docker-Container `faraway` (127.0.0.1:8095) in `~/faraway`, nginx-Seite
`faraway.lmbt.app`, HTTPS über den Cloudflare-Tunnel. Die Website startet als schwarzes
Terminal (Befehle: `help`); das Symbol oben rechts schaltet jederzeit auf den Holztisch um –
beides sind nur zwei Ansichten desselben Raums (`src/faraway/web/static/terminal.js` und `table.js`).

## Bots

```powershell
python -m pytest tests/test_greedy_bot.py -x -v       # GreedyBot schreiben (src/faraway/bots/greedy_bot.py)
python -m faraway.arena --bots random,greedy --games 1000 --jobs 4
```

Neue Bots in `BOTS` in `src/faraway/arena.py` eintragen.

Nächster Bot: `src/faraway/bots/heuristic_bot.py`, Tests in `tests/test_heuristic_bot.py`,
messen mit `--bots greedy,heuristic`.
