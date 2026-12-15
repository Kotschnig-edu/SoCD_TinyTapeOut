# AGENTS.md: „Achtung, die Kurve!“ als Tiny-Tapeout-Chip

Dieses Repository baut ein Achtung-die-Kurve-Spiel für einen Tiny-Tapeout-ASIC. Aktueller Schwerpunkt: ein **hardware-nahes Python-Golden-Model** (Ordner `golden/`), gegen das später die Verilog-Implementierung per cocotb verglichen wird. Lies dieses Dokument vor jeder Aufgabe.

Sprache: Dokumentation auf Deutsch, Code-Bezeichner, Docstrings und Commit-Texte auf Englisch.

## 1. Projektkontext

- Ausgabe: VGA 640x480 @ 60 Hz, Pixeltakt 25,175 MHz, Spielfeld **160x120 Zellen** (4x4 Pixel), 4 Bit pro Zelle
- Spieler: Mindestziel 2, Ausbau auf 4. Löcher in den Spuren kommen aus einem LFSR
- Das Spielfeld liegt im externen SRAM **23LC512** (64 KB, Quad-SPI). Im Chip liegen nur die Spielerzustände
- Fläche: 2 Tiles angepeilt, Faustregel der TT-Doku ca. 320 Flip-Flops pro Tile. Jedes Register im Modell zählt deshalb
- Hintergrund und Quellen: `docs/Projekt_Breakdown_Achtung_die_Kurve.md`, `docs/Brainstorm_Achtung_die_Kurve.md`

## 2. Harte Randbedingungen (nicht ändern ohne Rücksprache)

| Thema | Festlegung |
|---|---|
| Chip-Pins | `ui_in[7:0]` Eingänge, `uo_out[7:0]` Ausgänge, `uio[7:0]` bidirektional, dazu `clk`, `rst_n` |
| Eingabe | Spieler `p` (0..3): `ui_in[2p]` = links, `ui_in[2p+1]` = rechts, im Modell **active-high** (Pegelumkehr macht später der Wrapper) |
| Zellwerte | `0` leer, `1..4` Spieler 1..4, `0xF` reserviert. **Außerhalb des Feldes = Tod**, keine Randzellen im Speicher |
| Speicherlayout | Byte-Adresse = `(y * FIELD_W + x) >> 1`, gerade `x` = **hohes Nibble** (kommt im Quad-Modus zuerst) |
| Spielschritt | **Ein Update pro Frame**, nur in der vertikalen Austastlücke. Spieler werden **nacheinander in Indexreihenfolge** verarbeitet (wie die Hardware es täte) |
| SRAM-Zugriffe | Anzeige liest pro sichtbarer Zeile einen Burst, `SCK = clk/4` (6,3 MHz). Der 23LC512 erlaubt höchstens 20 MHz |
| Zufall | Ein einziger 16-Bit-LFSR (Taps 16,14,13,11), Periode 65535 |
| Rechnen | **Nur Ganzzahlen** mit expliziter Bitbreite. Keine Gleitkommazahlen, keine Division, kein Modulo außer Zweierpotenzen |

Faktenstatus: Pinzahl, Pixeltakt und SRAM-Eckdaten (64 KB, SQI, 20 MHz) sind in Datenblättern geprüft. **Ungeprüft** sind: Opcodes, Dummy-Byte und Power-up-Modus des 23LC512 (bisher nur vom Schwesterbaustein 23LC1024 bekannt), die Flip-Flop-Schätzung und alle Spielparameter. Solche Stellen im Code mit `# UNVERIFIED:` markieren.

## 3. Verzeichnisstruktur

```text
AGENTS.md
docs/
  decisions.md              # Entscheidungslog, jede Parameter-/Schnittstellenänderung
  golden_model_spec.md      # entsteht am Ende (Prompt 10)
golden/
  pyproject.toml
  src/achtung/
    params.py               # alle Konstanten, einzige Quelle der Wahrheit
    fixedpoint.py           # mask, to_signed, wrap-Helfer
    lut_data.py             # GENERIERT, nicht von Hand ändern
    lfsr.py  memory.py  state.py  game.py  render.py  vga.py  budget.py  trace.py  cli.py
  tools/gen_lut.py          # einziger Ort, an dem float erlaubt ist
  tests/
  experiments/
  vectors/                  # exportierte Testvektoren für RTL
  out/                      # Ergebnisse, gitignored
rtl/  test/  fpga/          # später
```

## 4. Befehle

```bash
cd golden
pip install -e ".[dev]"          # Python >= 3.11
python -m pytest -q
ruff check . && ruff format --check .
mypy --strict src
python -m achtung --help         # CLI
```

Abhängigkeiten: Kern (`src/achtung` ohne `render.py`) nutzt **nur die Standardbibliothek**. `Pillow` nur als Extra `render`, `pygame` nur als Extra `viewer`.

## 5. Regeln für das Golden Model

1. **Hardware-nah:** Jedes Register hat eine dokumentierte Bitbreite. Nach jeder Rechenoperation wird maskiert oder vorzeichenrichtig gewrappt. Python-Ganzzahlen dürfen nie „zufällig“ größer werden als das Hardware-Register
2. **Deterministisch:** gleicher Seed und gleiche Eingaben ergeben bitgleiche Ergebnisse. Kein `random`, kein `time`, keine Abhängigkeit von Dict-/Set-Reihenfolge
3. **Zustand explizit:** Es gibt keinen versteckten globalen Zustand. `step_frame(state, buttons)` verändert nur `state` und das Feld und liefert Ereignisse zurück
4. **Parameter zentral:** Alle Zahlen stehen in `params.py` mit Einheit und Begründung. Keine Magic Numbers im Code
5. **Ein Konzept pro Modul:** Module entsprechen später den Verilog-Modulen (LFSR, Spielerlogik, SRAM-Controller, VGA-Timing)
6. **Flip-Flop-Bilanz:** Jede Zustandsstruktur dokumentiert ihre Bits, `budget.py` summiert sie
7. **Tests vor Fertigmeldung:** Jede Änderung braucht Tests, ein Test prüft per AST, dass in `src/achtung` weder Gleitkomma-Literale noch `/` noch `float(` vorkommen

## 6. Arbeitsweise (gilt für jeden Schritt)

- Bearbeite **nur den aktuellen Schritt** aus `PROMPTS_Golden_Model.md`, keine vorgezogenen Features
- Lies zuerst `docs/decisions.md`, damit du bisherige Entscheidungen nicht widersprichst
- Trage jede neue Entscheidung (Parameterwert, Interface, Regel) mit Begründung in `docs/decisions.md` ein
- Erfinde keine Datenblattwerte. Wenn etwas fehlt: als `# UNVERIFIED:` markieren und im Abschlussbericht nennen
- Ändere **Schnittstellenverträge** (Abschnitt 2, Trace-Format, Hex-Dateien) nicht stillschweigend. Frage nach oder lege einen Vorschlag in `docs/decisions.md` ab
- Führe vor der Fertigmeldung `pytest`, `ruff` und `mypy` aus
- Führe keine Git-Operationen (commit, push) aus, außer es wird verlangt

**Abschlussbericht** (kurz): geänderte Dateien, Entscheidungen, Testergebnis, offene Punkte.

## 7. Definition of Done pro Schritt

- Alle Akzeptanzkriterien des Prompts erfüllt und durch Tests belegt
- `pytest`, `ruff`, `mypy --strict` laufen ohne Fehler
- `docs/decisions.md` aktualisiert, `# UNVERIFIED:`-Stellen aufgelistet
- Keine Änderung außerhalb des Schritt-Umfangs

## 8. Finale Parameter (golden-v1)

Verbindlich ist `docs/golden_model_spec.md` (Parameter, Register, Automaten, Pseudocode, offene Hardware-Fragen), Quelle der Zahlen bleibt `golden/src/achtung/params.py`. Die wichtigsten Werte:

| Thema | Wert |
|---|---|
| Position | `FRAC_BITS=6`: `x_fp` 14 Bit, `y_fp` 13 Bit |
| Richtung | `ANGLE_BITS=6` (64 Richtungen), `TURN_STEP=1`, Viertelwellen-ROM 17 × 8 Bit, Amplitude 127 |
| Tempo | `SPEED_Q=32` = 0,5 Zellen/Frame = 120 px/s |
| Spur | `CONNECTIVITY=4`, Löcher alle 64..127 Zellen, 3 Zellen lang, im Loch keine Kollision |
| Runde | `CLEAR_FRAMES=3`, `ROUND_OVER_FRAMES=64` |
| Fläche | 42 FF pro Spieler, ca. 256 FF gesamt bei 4 Spielern (40 % von 2 Tiles) |
| Testvektoren | `golden/vectors/`, Format in `golden/vectors/README.md` |

## 9. Nicht tun

- Gleitkomma, Zufallsmodule oder Zeitfunktionen im Kern
- `lut_data.py` von Hand ändern (immer `tools/gen_lut.py` neu laufen lassen)
- Parameter in `params.py` ändern, um einen Test grün zu bekommen, ohne Begründung im Log
- Spielfeld oder Spielerzustände in ein größeres Format legen, als die Hardware später tragen kann
