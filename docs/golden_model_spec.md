# Spezifikation Golden Model „Achtung, die Kurve!“ (golden-v1)

Verbindliche Vorlage für die RTL-Entwicklung. Quelle der Wahrheit für alle Zahlen ist `golden/src/achtung/params.py`. Ein Test (`golden/tests/test_spec.py`) prüft die Tabelle in Abschnitt 1 gegen `params.py`. Begründungen stehen in `docs/decisions.md`, die Spielbarkeitsmessung in `docs/playability.md`.

## 1. Finale Parameter

| Name | Wert | Einheit / Bedeutung |
|---|---|---|
| `FIELD_W` | 160 | Zellen horizontal |
| `FIELD_H` | 120 | Zellen vertikal |
| `CELL_PX` | 4 | Pixel pro Zellkante |
| `CELL_BITS` | 4 | Bit pro Zelle im SRAM |
| `FRAC_BITS` | 6 | Nachkommabits der Position |
| `ANGLE_BITS` | 6 | Bit des Winkelregisters (64 Richtungen) |
| `LUT_BITS` | 8 | Bit eines Sinuswerts (Zweierkomplement) |
| `LUT_AMP` | 127 | Amplitude der Sinus-LUT |
| `LUT_SHIFT` | 7 | Rückskalierung `>> 7` |
| `MAX_PLAYERS` | 4 | Spieler |
| `CLK_HZ` | 25175000 | Systemtakt = Pixeltakt (Hz) |
| `SCK_DIV` | 4 | SCK = clk / 4 |
| `SCK_HZ` | 6293750 | SPI-Takt (Hz) |
| `SRAM_BYTES` | 65536 | Kapazität 23LC512 |
| `SPEED_Q` | 32 | Weg pro Frame in Fixkomma (0,5 Zellen) |
| `TURN_STEP` | 1 | Winkelschritte pro Frame |
| `HOLE_INTERVAL_MIN` | 64 | Zellen bis zum ersten bzw. zwischen zwei Löchern, Minimum |
| `HOLE_INTERVAL_MASK` | 63 | Zufallsanteil des Intervalls (LFSR-Bits) |
| `HOLE_LEN` | 3 | Zellen pro Loch |
| `HOLE_COLLIDES` | False | Kopf im Loch kollidiert nicht |
| `CONNECTIVITY` | 4 | Spur 4-zusammenhängend |
| `MARGIN` | 16 | Zellen Mindestabstand des Starts zum Rand |
| `MIN_START_DIST` | 24 | Zellen Mindestabstand (Chebyshev) zwischen Starts |
| `CLEAR_FRAMES` | 3 | Frames in CLEARING (mindestens) |
| `ROUND_OVER_FRAMES` | 64 | Frames Standbild nach Rundenende |
| `LFSR_BITS` | 16 | Breite des LFSR |
| `LFSR_DEFAULT_SEED` | 44257 | Default-Seed (0xACE1) |
| `HOLE_RAND_SHIFT` | 2 | Bitfenster-Versatz pro Spieler |
| `X_FP_BITS` | 14 | Breite `x_fp` |
| `Y_FP_BITS` | 13 | Breite `y_fp` |
| `HOLE_CNT_BITS` | 7 | Breite Loch-Zähler |
| `FIELD_BYTES` | 9600 | Feldgröße im SRAM |
| `LINE_BYTES` | 80 | Bytes pro Zellzeile |
| `VGA_H_TOTAL` | 800 | Takte pro Zeile |
| `VGA_V_TOTAL` | 525 | Zeilen pro Frame |

Alle Werte stehen auch in `golden/vectors/params.vh` (Verilog-`localparam`s) und `golden/vectors/params.json`.

## 2. Register und Flip-Flops

| Modul | Register | Bit | Anmerkung |
|---|---|---|---|
| Spieler (je 1) | `x_fp` | 14 | vorzeichenlos, 8.6 |
| | `y_fp` | 13 | vorzeichenlos, 7.6 |
| | `angle` | 6 | 0 = Osten, wächst gegen den Uhrzeigersinn |
| | `alive` | 1 | |
| | `hole_mode` | 1 | 0 = RUN, 1 = HOLE |
| | `hole_cnt` | 7 | zählt Zellen abwärts |
| | **Summe** | **42** | × 4 Spieler = **168** |
| Spielsteuerung | `lfsr` | 16 | |
| | `round_state` | 2 | 0 CLEARING, 1 RUNNING, 2 ROUND_OVER |
| | `timer` | 7 | Rundentimer (max. 64) |
| | `spawn_idx` | 3 | nächster zu platzierender Spieler (0..4) |
| | **Summe** | **28** | |
| VGA-Timing | `hcount`, `vcount` | 10 + 10 | **20** |
| SQI-Controller | Schätzung | 40 | UNVERIFIED, entsteht erst in der RTL |
| **Gesamt** | | **256** | von 640 (2 Tiles × 320, UNVERIFIED) = 40 % |

Nicht im Chip: `frame`-Zähler, Punktestand (`SCORE_BITS = 8`, nur Modell). „Letzte Zelle“ ist kein Register, sie ist `x_fp >> 6`, `y_fp >> 6` vor dem Update. Quelle: `python -m achtung budget`.

## 3. Zustandsautomaten

```mermaid
stateDiagram-v2
    [*] --> CLEARING: Reset (timer = CLEAR_FRAMES, spawn_idx = 0)
    CLEARING --> CLEARING: 1. Frame: Feld löschen; je Frame 1 Spawn-Kandidat; timer--
    CLEARING --> RUNNING: timer == 0 und alle Spieler platziert / alle alive = 1
    RUNNING --> RUNNING: Spieler-Updates in Indexreihenfolge
    RUNNING --> ROUND_OVER: lebende ≤ 1 (bei 1 Spieler: 0) / timer = ROUND_OVER_FRAMES
    ROUND_OVER --> ROUND_OVER: timer--
    ROUND_OVER --> CLEARING: timer == 0 / timer = CLEAR_FRAMES, spawn_idx = 0, alive = 0
```

Loch-Automat je Spieler, schaltet nur beim Betreten einer neuen Zelle:

```mermaid
stateDiagram-v2
    [*] --> RUN: Spawn / cnt = MIN + rnd(p)
    RUN --> RUN: Zelle zeichnen, cnt-- (cnt > 0)
    RUN --> HOLE: Zelle zeichnen, cnt == 0 / cnt = HOLE_LEN
    HOLE --> HOLE: Zelle nicht zeichnen, cnt-- (cnt > 0)
    HOLE --> RUN: Zelle nicht zeichnen, cnt == 0 / cnt = MIN + rnd(p)
```

`rnd(p) = (lfsr >> (2·p)) & 63`, mit dem LFSR-Wert des aktuellen Frames.

## 4. Speicherlayout (23LC512)

- Byte-Adresse einer Zelle: `(y · 160 + x) >> 1`, Feld belegt die Adressen 0 bis 9599.
- Gerades `x` liegt im **hohen Nibble** (wird im Quad-Modus zuerst übertragen), ungerades `x` im niedrigen.
- Zellwerte: `0` leer, `1..4` Spieler 1..4 (Spielerindex + 1), `0xF` reserviert. Außerhalb des Feldes = Tod, es gibt keine Randzellen.
- Eine Zellzeile = 80 aufeinanderfolgende Bytes.

## 5. SRAM-Fahrplan pro Frame

Alle Bursts im SQI-Modus, `SCK = clk/4`. Lesen von n Byte = 2 (Befehl) + 4 (Adresse) + 2 (Dummy) + 2n SCK, Schreiben = 2 + 4 + 2n SCK.

| Phase | Wann | Kosten | Grenze | Reserve |
|---|---|---|---|---|
| Anzeige | jede sichtbare Pixelzeile | 168 SCK = 672 clk (Kopf 32 clk in der H-Austastung, Daten 640 clk = sichtbare Zeile, 1 Nibble = 1 Zelle) | 800 clk | 128 clk |
| Spiel | V-Austastung (45 Zeilen) | je Spieler und neuer Zelle 10 + 8 = 18 SCK; bei diagonalem Schritt 36 SCK; 4 Spieler höchstens 144 SCK | 9000 SCK | 98,4 % |
| Löschen | CLEARING | ein Schreib-Burst 19206 SCK = 2,13 Austastlücken → 3 Frames (clk/2 wären 2) | `CLEAR_FRAMES = 3` | – |

## 6. Algorithmen

### 6.1 LFSR

```text
fb   = s[0] ^ s[2] ^ s[3] ^ s[5]          // Polynom x^16+x^14+x^13+x^11+1
s    = {fb, s[15:1]}                      // einmal pro Frame, zu Beginn des Updates
seed = 1..0xFFFF (0 verboten), Periode 65535
```

### 6.2 Sinus/Kosinus (Viertelwelle, 17 Worte)

```text
ROM[i] = round(127 · sin(2π·i/64)), i = 0..16
       = 0,12,25,37,49,60,71,81,90,98,106,112,117,122,125,126,127
sin_parts(a):  q = a[5:4]; i = a[3:0]
               if q[0]: i = 16 - i
               return (neg = q[1], mag = ROM[i])
cos_parts(a) = sin_parts(a + 16 mod 64)
```

### 6.3 Frame-Update (`step_frame`)

```text
lfsr = step(lfsr)
case round_state:
  CLEARING:
    if timer == CLEAR_FRAMES: SRAM-Feld löschen
    if spawn_idx < n:
      x = 16 + lfsr[6:0]; y = 16 + lfsr[13:7]; a = lfsr[15:10]
      if x < 144 and y < 104 and Chebyshev-Abstand zu allen platzierten ≥ 24:
        Spieler[spawn_idx] = (x·64+32, y·64+32, a, alive=0, hole=RUN/MIN+rnd(spawn_idx))
        spawn_idx++
    if timer > 0: timer--
    if timer == 0 and spawn_idx == n: alle alive = 1; round_state = RUNNING
  RUNNING:
    for p in 0..n-1:                                  // Indexreihenfolge
      if not alive[p]: continue
      L = ui_in[2p]; R = ui_in[2p+1]
      if L and not R: angle += TURN_STEP              // mod 64
      if R and not L: angle -= TURN_STEP
      (nx, mx) = cos_parts(angle); (ny, my) = sin_parts(angle)
      vx = ±((mx·32 + 64) >> 7) mit Vorzeichen nx      // Betrag runden, dann Vorzeichen
      vy = ∓((my·32 + 64) >> 7) mit Vorzeichen ny      // y zeigt nach unten
      X = x_fp + vx; Y = y_fp + vy                    // 15 bzw. 14 Bit signed
      alt = (x_fp >> 6, y_fp >> 6); neu = (X >> 6, Y >> 6)
      if X < 0 or Y < 0 or neu.x ≥ 160 or neu.y ≥ 120:
        alive[p] = 0 (Wand); Position bleibt; continue
      x_fp = X; y_fp = Y
      if neu == alt: continue
      in_hole = hole_step(p)                          // vor der Kollisionsprüfung
      if in_hole and not HOLE_COLLIDES: continue      // kein SRAM-Zugriff
      zellen = [(neu.x, alt.y), neu] if diagonal and CONNECTIVITY == 4 else [neu]
      for z in zellen:
        v = SRAM lesen(z)
        if v != 0: alive[p] = 0 (self, falls v == p+1, sonst other); break
        if not in_hole: SRAM schreiben(z, p+1)
    if lebende ≤ (n > 1 ? 1 : 0): round_state = ROUND_OVER; timer = 64
  ROUND_OVER:
    timer--
    if timer == 0: round_state = CLEARING; timer = 3; spawn_idx = 0; alle alive = 0
```

Folgerung: Betreten zwei Köpfe im selben Frame dieselbe leere Zelle, gewinnt der kleinere Index, der andere stirbt.

### 6.4 VGA

640x480 @ 59,94 Hz: H 640 + 16 + 96 + 48 = 800, V 480 + 10 + 2 + 33 = 525, beide Syncs negativ. Sichtbare Zeile `y` zeigt Zellzeile `y >> 2`, Bytes `80·(y>>2)` bis `80·(y>>2) + 79`.

## 7. Schnittstelle zur RTL (bitgenau zu reproduzieren)

| Was | Wo | Vergleich |
|---|---|---|
| LFSR-Folge | `trace.jsonl` Feld `lfsr` | jeden Frame |
| Rundenautomat | `round_state` | jeden Frame |
| Spielerregister | `players[].x_fp, y_fp, angle, alive, hole_state, hole_cnt` | jeden Frame |
| Feldinhalt | `field_crc32` (CRC-32 über 9600 Bytes) | in RUNNING und ROUND_OVER jeden Frame |
| Sinus-ROM | `vectors/sincos.hex` | einmalig |
| Parameter | `vectors/params.vh` | per `` `include `` |
| Eingaben | `vectors/<szenario>/stimulus.hex` | ein `ui_in`-Byte pro Frame |

Formate: `golden/vectors/README.md` (Trace-Format v1). Nicht bitgenau: VGA-Pipeline-Latenz, Zeitpunkt der SRAM-Zugriffe innerhalb der Austastlücke, Verteilung des Löschens auf die CLEARING-Frames (das Modell löscht im ersten Frame komplett).

## 8. Offene Hardware-Fragen (alle `# UNVERIFIED:`-Stellen)

| # | Frage | Stelle |
|---|---|---|
| 1 | Opcodes READ `0x03` / WRITE `0x02` im SQI-Modus beim 23LC512 | `params.py` (`SRAM_OPCODE_*`) |
| 2 | 16-Bit-Adresse (4 Nibbles) beim 23LC512 | `params.py` (`SQI_ADDR_SCK`), `memory.py` |
| 3 | Dummy-Byte (2 SCK) vor Lesedaten im SQI-Modus | `params.py` (`SQI_DUMMY_SCK`), `memory.py` |
| 4 | Power-up-Modus des 23LC512 (SPI oder SQI) und Befehl zum Umschalten in den Quad-Modus (beim 23LC1024: EQIO `0x38`); dazu Modusregister für sequenziellen Burst | nicht im Modell; betrifft die Reset-Sequenz der RTL |
| 5 | Flip-Flops pro Tile (Faustregel 320) | `params.py` (`TT_FF_PER_TILE`), `budget.py` |
| 6 | Flip-Flops des SQI-Controllers (Schätzung 40) | `params.py` (`SRAM_CTRL_FF_ESTIMATE`), `budget.py` |
| 7 | Loch- und Startparameter (`HOLE_*`, `MARGIN`, `MIN_START_DIST`, `ROUND_OVER_FRAMES`) sind nicht gemessen, nur geschätzt | `params.py` |

## 9. Testergebnis beim Einfrieren

Stand 2026-12-15, Python 3.14, `golden/.venv`:

- `python -m pytest -q`: **226 passed** (inkl. Spielfenster-Test, headless)
- `ruff check .` und `ruff format --check .`: sauber
- `mypy --strict src`: keine Fehler (20 Quelldateien)
- `python -m achtung export`: Vektoren neu erzeugt; der Replay-Test spielt alle drei Szenarien bytegenau nach

Vorgeschlagener Git-Tag: **`golden-v1`** auf dem Commit mit diesem Stand (nicht automatisch gesetzt).
