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
