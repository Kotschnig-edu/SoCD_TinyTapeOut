# Golden Model „Achtung, die Kurve!“

Hardware-nahes Python-Modell des Spiels, Referenz für die spätere Verilog-Implementierung (cocotb). Regeln und Randbedingungen stehen in `../AGENTS.md`, Entscheidungen in `../docs/decisions.md`, die verbindliche Spezifikation in `../docs/golden_model_spec.md`.

```bash
cd golden

python -m achtung play --players 2

# Rest is bullshit schwurbler output

pip install -e ".[dev,render,viewer]"   # Python >= 3.11, render = Pillow, viewer = pygame-ce
python -m pytest -q
ruff check . && ruff format --check .
mypy --strict src

python -m achtung --help
python -m achtung params                     # Parametersatz
python -m achtung budget                     # SRAM-Fahrplan und Flip-Flop-Bilanz
python -m achtung run --players 4 --frames 600 --seed 0x1234 \
       --inputs random --trace out/trace.jsonl --png-every 60
python -m achtung play --players 2           # Spielfenster: P1 A/D, P2 Pfeile, P3 J/L, P4 Num4/6; P Pause, R Neustart, Esc Ende
python -m achtung export                     # Testvektoren nach vectors/
python tools/gen_lut.py                      # Sinus-LUT neu erzeugen (lut_data.py, out/sincos.hex)
python experiments/sweep.py                  # Spielbarkeits-Sweep -> out/sweep.csv (ca. 2 min)
python experiments/summarize.py              # Tabellen für docs/playability.md
```

| Ordner | Inhalt |
|---|---|
| `src/achtung/` | Modellkern, nur Standardbibliothek, nur Ganzzahlen (`render.py` braucht optional Pillow) |
| `tests/` | pytest-Tests |
| `tools/` | Generatoren (einziger Ort mit Gleitkomma) |
| `experiments/` | Spielbarkeits-Experimente |
| `vectors/` | exportierte Testvektoren für RTL, Format in `vectors/README.md` |
| `out/` | lokale Ergebnisse, nicht versioniert |

| Modul | Späteres Verilog-Modul / Zweck |
|---|---|
| `params.py` | `localparam`s (`vectors/params.vh`), `GameConfig` für Experimente |
| `fixedpoint.py` | Hilfsfunktionen für Bitbreiten |
| `lut.py`, `lut_data.py` | Viertelwellen-Sinus-ROM |
| `lfsr.py` | 16-Bit-LFSR |
| `hole.py` | Loch-Automat pro Spieler |
| `state.py`, `kinematics.py` | Spielerregister und Bewegung |
| `memory.py` | SQI-SRAM-Controller mit Kostenmodell |
| `game.py` | Spielsteuerung, Kollision, Rundenautomat |
| `vga.py` | VGA-Timing |
| `render.py` | Bilder (nur Modell) |
| `play.py` | Spielfenster mit Tastatur (nur Modell, pygame-ce) |
| `budget.py` | Zeit- und Flächenbilanz (nur Analyse) |
| `stimulus.py`, `trace.py`, `export.py` | Testbench-Daten |
