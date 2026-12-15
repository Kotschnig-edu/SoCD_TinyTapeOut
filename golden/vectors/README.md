# Testvektoren für die RTL-Simulation

Erzeugt mit `python -m achtung export` (aus `golden/`). **Nicht von Hand ändern.** Der Export ist reproduzierbar: zwei Läufe ergeben bitgleiche Dateien. Ein Test (`tests/test_trace_export.py`) spielt jedes Szenario aus `stimulus.hex` erneut ab und vergleicht mit `trace.jsonl`. Veraltete Vektoren fallen dadurch sofort auf.

Format-Version: `TRACE_FORMAT_VERSION = 1` (steht in `params.json`, `params.vh` und jeder `meta.json`). Jede Formatänderung braucht einen Eintrag in `docs/decisions.md`.

## Dateien

| Datei | Inhalt |
|---|---|
| `params.json` | Alle ganzzahligen und booleschen Konstanten aus `src/achtung/params.py` in Definitionsreihenfolge, dazu `TRACE_FORMAT_VERSION` |
| `params.vh` | Dieselben Werte als Verilog-`localparam` (bool als 0/1), zum Einbinden per `` `include `` |
| `sincos.hex` | Viertelwellen-Sinus-ROM für `ANGLE_BITS`, `$readmemh`-Format: eine Kommentarzeile `//`, dann `N/4 + 1` Zeilen mit je 2 Hex-Ziffern (8 Bit Zweierkomplement, Amplitude 127). Adressierung siehe `src/achtung/lut.py` |
| `<szenario>/meta.json` | Beschreibung des Laufs, siehe unten |
| `<szenario>/stimulus.hex` | Eine Zeile pro Frame: `ui_in` als 2 Hex-Ziffern, `$readmemh`-tauglich. Bit `2p` = Spieler p links, Bit `2p+1` = rechts, active-high |
| `<szenario>/trace.jsonl` | Eine JSON-Zeile pro Frame, siehe unten |
| `<szenario>/frame_NNNNN.png` | Bild des Feldes (640x480, 1 Bit pro Kanal) nach `NNNNN` Frame-Updates, alle 60 Frames. Nur zur Ansicht, nicht zum Vergleich |

## `meta.json`

| Feld | Bedeutung |
|---|---|
| `name` | Name des Szenarios (= Ordnername) |
| `description` | Kurzbeschreibung |
| `players` | Anzahl Spieler (1..4) |
| `frames` | Anzahl Frame-Updates = Zeilen in `stimulus.hex` und `trace.jsonl` |
| `seed` | Startwert des 16-Bit-LFSR nach Reset (dezimal) |
| `stimulus` | Dateiname der Eingaben |
| `trace` | Dateiname des Traces |
| `png_every` | Abstand der PNG-Bilder in Frames (0 = keine) |
| `trace_format_version` | Version des Trace-Formats |

## `trace.jsonl`

Ablauf in der RTL-Testbench: Reset mit `seed` → für jeden Frame `ui_in` aus `stimulus.hex` anlegen → ein Spiel-Update (vertikale Austastlücke) → Register und Feld mit Zeile `frame` vergleichen. Zeile `k` beschreibt den Zustand **nach** dem `k`-ten Update (ab 0).

Schlüsselreihenfolge fest, Trennzeichen ohne Leerzeichen:

```json
{"frame":0,"lfsr":22128,"round_state":0,"players":[{"x_fp":0,"y_fp":0,"angle":0,"alive":0,"hole_state":0,"hole_cnt":0}],"field_crc32":0}
```

| Feld | Breite | Bedeutung |
|---|---|---|
| `frame` | – | Index des Updates ab 0 nach Reset (nur Modell, kein Register) |
| `lfsr` | 16 Bit | LFSR-Wert nach dem Schritt dieses Frames (ein Schritt pro Frame, zu Beginn des Updates) |
| `round_state` | 2 Bit | 0 = CLEARING, 1 = RUNNING, 2 = ROUND_OVER |
| `players` | – | Liste in Spielerindex-Reihenfolge, Länge = `players` |
| `players[].x_fp` | `X_FP_BITS` | x-Position, vorzeichenlos, `FRAC_BITS` Nachkommabits (Zelle = `x_fp >> FRAC_BITS`) |
| `players[].y_fp` | `Y_FP_BITS` | y-Position, vorzeichenlos, `FRAC_BITS` Nachkommabits, y wächst nach unten |
| `players[].angle` | `ANGLE_BITS` | Richtung, 0 = Osten, wächst gegen den Uhrzeigersinn |
| `players[].alive` | 1 Bit | 1 = lebt in der laufenden Runde |
| `players[].hole_state` | 1 Bit | 0 = RUN (Spur wird gezeichnet), 1 = HOLE (Lücke) |
| `players[].hole_cnt` | `HOLE_CNT_BITS` | Verbleibende Zellen bis zum nächsten Zustandswechsel des Loch-Automaten |
| `field_crc32` | 32 Bit | `zlib.crc32` (CRC-32/ISO-HDLC, wie Ethernet) über die `FIELD_BYTES` Feldbytes ab SRAM-Adresse 0 |

Hinweise:

- Während CLEARING behalten Spieler, die in dieser Runde noch nicht platziert sind, ihre alten Registerwerte (direkt nach Reset 0).
- Außerhalb des Feldes wird die Position nicht gespeichert, ein an der Wand gestorbener Spieler steht im Trace auf seiner letzten gültigen Position.
- Das Löschen des Feldes erscheint im Trace komplett im ersten CLEARING-Frame (Hardware: verteilt auf `CLEAR_FRAMES` Austastlücken). Für den Feldvergleich deshalb erst ab dem letzten CLEARING-Frame bzw. im Zustand RUNNING die CRC prüfen.

## Szenarien

| Ordner | Spieler | Frames | Inhalt |
|---|---|---|---|
| `straight_crash` | 2 | 400 | Keine Tasten: beide fliegen geradeaus bis zum Absturz (Wand oder Spur), mehrere Runden |
| `random4` | 4 | 600 | Zufällige, über mehrere Frames gehaltene Tasten |
| `holes` | 1 | 900 | Lange Schlangenlinie (Halbkreise, 60 Frames geradeaus), mehrere Löcher in einer Runde |
