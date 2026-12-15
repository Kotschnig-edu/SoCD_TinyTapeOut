# Spielbarkeit: Ergebnisse des Parameter-Sweeps (Schritt 9)

Frage: Ist „Achtung, die Kurve!“ mit 160x120 Zellen à 4x4 Pixel, ganzzahliger Kinematik und einem einzigen LFSR spielbar, und welcher Parametersatz ist der beste?

Datenbasis: `golden/experiments/sweep.py`, 48 Konfigurationen × 2 Bots × 16 Runden = 1536 Runden, 2 Spieler. Laufzeit 79 s, deterministisch (feste Seeds, per Test geprüft). Rohdaten: `golden/out/sweep.csv`, versionierte Kopie `golden/experiments/sweep_results.csv`. Alle Tabellen unten erzeugt `golden/experiments/summarize.py` aus dieser Datei, jede Zahl ist eine Summe oder ein Quotient ihrer Spalten.

## Aufbau

| Achse | Werte |
|---|---|
| Feld | 160x120 Zellen à 4 px (MARGIN 16, MIN_START_DIST 24), 80x60 Zellen à 8 px (MARGIN 8, MIN_START_DIST 12) |
| `ANGLE_BITS` | 5, 6, 7 |
| `TURN_STEP` | 1, 2 |
| Geschwindigkeit | 2 px/Frame (0,5 Zellen bei 4 px) und 3 px/Frame; `SPEED_Q = px · 2^FRAC_BITS / CELL_PX`, `FRAC_BITS = 6` |
| `CONNECTIVITY` | 4, 8 |
| Bots | `random`: hält links/rechts/nichts, wechselt mit Wahrscheinlichkeit 1/16 pro Frame. `avoid`: wie `random`, prüft aber 48 px voraus für geradeaus/links/rechts und weicht Wand und Spuren aus |

Metriken: Rundendauer (bis ROUND_OVER, Kappung bei 2400 Frames), Todesursachen, **Tunnel** = diagonaler Schritt zwischen zwei belegten orthogonalen Nachbarn, den eine lückenlose 4-zusammenhängende Linie blockiert hätte, **Radius** = gemessener Kreisradius bei Dauerdrehen (halbe Bounding-Box) in Zellen, verglichen mit der Linienbreite von 1 Zelle, **unfair** = Selbstkollision mit einer Zelle, die höchstens einen halben Kreis zuvor geschrieben wurde (Artefakt grober Zellen, keine echte geschlossene Schleife).

## Ergebnisse

### A: Rundendauer und Todesursachen je Bot

| bot | Runden | gekappt | Ø Frames/Runde | Wand | Selbst | Fremd |
|---|---|---|---|---|---|---|
| avoid | 768 | 1 | 398.9 | 16.2 % | 61.2 % | 22.6 % |
| random | 768 | 0 | 79.8 | 31.7 % | 60.3 % | 8.0 % |

### B: Durchrutschen (avoid-Bot) je Feld und Konnektivität

| field | connectivity | Frames | Tunnel | Tunnel/1000 Frames | Ø Frames/Runde |
|---|---|---|---|---|---|
| 160x120 | 4 | 56788 | 0 | 0.0 | 295.8 |
| 160x120 | 8 | 119113 | 639 | 5.4 | 620.4 |
| 80x60 | 4 | 53448 | 0 | 0.0 | 278.4 |
| 80x60 | 8 | 76982 | 122 | 1.6 | 400.9 |

### C: Kurvenradius und unfaire Selbstkollisionen (beide Bots)

| field | angle_bits | turn_step | speed_px | Frames/Kreis | Radius [Zellen] | unfair/Selbst | Ø Frames/Runde |
|---|---|---|---|---|---|---|---|
| 160x120 | 5 | 1 | 2 | 32 | 2.5 | 1 / 59 | 248.3 |
| 160x120 | 5 | 1 | 3 | 32 | 3.8 | 0 / 53 | 182.5 |
| 160x120 | 5 | 2 | 2 | 16 | 1.3 | 8 / 55 | 443.0 |
| 160x120 | 5 | 2 | 3 | 16 | 1.9 | 3 / 52 | 361.6 |
| 160x120 | 6 | 1 | 2 | 64 | 5.1 | 0 / 40 | 363.7 |
| 160x120 | 6 | 1 | 3 | 64 | 7.6 | 0 / 23 | 223.0 |
| 160x120 | 6 | 2 | 2 | 32 | 2.5 | 3 / 58 | 257.1 |
| 160x120 | 6 | 2 | 3 | 32 | 3.8 | 3 / 55 | 185.8 |
| 160x120 | 7 | 1 | 2 | 128 | 10.2 | 0 / 6 | 290.9 |
| 160x120 | 7 | 1 | 3 | 128 | 15.2 | 0 / 0 | 102.7 |
| 160x120 | 7 | 2 | 2 | 64 | 5.1 | 4 / 40 | 372.6 |
| 160x120 | 7 | 2 | 3 | 64 | 7.6 | 3 / 26 | 226.3 |
| 80x60 | 5 | 1 | 2 | 32 | 1.3 | 10 / 60 | 213.8 |
| 80x60 | 5 | 1 | 3 | 32 | 1.9 | 3 / 58 | 173.3 |
| 80x60 | 5 | 2 | 2 | 16 | 0.6 | 6 / 49 | 352.4 |
| 80x60 | 5 | 2 | 3 | 16 | 0.9 | 5 / 46 | 238.0 |
| 80x60 | 6 | 1 | 2 | 64 | 2.5 | 2 / 45 | 228.4 |
| 80x60 | 6 | 1 | 3 | 64 | 3.8 | 1 / 28 | 204.3 |
| 80x60 | 6 | 2 | 2 | 32 | 1.3 | 9 / 58 | 202.9 |
| 80x60 | 6 | 2 | 3 | 32 | 1.9 | 0 / 54 | 164.1 |
| 80x60 | 7 | 1 | 2 | 128 | 5.1 | 0 / 6 | 199.8 |
| 80x60 | 7 | 1 | 3 | 128 | 7.6 | 2 / 5 | 92.6 |
| 80x60 | 7 | 2 | 2 | 64 | 2.5 | 0 / 48 | 238.3 |
| 80x60 | 7 | 2 | 3 | 64 | 3.8 | 1 / 29 | 179.0 |

### D: Winkelauflösung bei gleicher Drehrate (avoid-Bot, Kreis in 64 Frames)

| field | angle_bits | turn_step | Ø Frames/Runde | Selbst | Tunnel/1000 Frames |
|---|---|---|---|---|---|
| 160x120 | 6 | 1 | 481.0 | 57.8 % | 4.4 |
| 160x120 | 7 | 2 | 493.9 | 60.0 % | 5.2 |
| 80x60 | 6 | 1 | 335.0 | 65.6 % | 1.4 |
| 80x60 | 7 | 2 | 319.4 | 65.6 % | 0.9 |

### E: Geschwindigkeit (random-Bot)

| field | speed_px | Ø Frames/Runde | Wand | Selbst |
|---|---|---|---|---|
| 160x120 | 2 | 94.9 | 31.5 % | 64.5 % |
| 160x120 | 3 | 74.8 | 41.0 % | 50.8 % |
| 80x60 | 2 | 82.3 | 19.4 % | 71.4 % |
| 80x60 | 3 | 67.3 | 34.6 % | 55.0 % |

## Auswertung

1. **Konnektivität 8 lässt Köpfe durch diagonale Spuren schlüpfen.** Auf 160x120 zählt der avoid-Bot 639 Tunnel in 119113 Frames (5,4 pro 1000 Frames, Tabelle B), also bei einer 60-Sekunden-Partie rund 19 Mal. Mit Konnektivität 4 sind es 0. Die Runden werden dabei kürzer (295,8 statt 620,4 Frames), weil genau diese Kreuzungen jetzt tödlich sind, wie es das Original verlangt. Kosten: höchstens 144 statt 72 SCK pro Frame, 1,6 % der Austastlücke (`python -m achtung budget`).
2. **Ein Kurvenradius von 2,5 Zellen oder weniger erzeugt unfaire Selbstkollisionen.** Bei 5,1 Zellen (160x120, ANGLE_BITS 6, TURN_STEP 1, 2 px) gibt es 0 unfaire unter 40 Selbstkollisionen. Bei 1,3 Zellen (ANGLE_BITS 5, TURN_STEP 2) sind es 8 von 55, auf 80x60 mit 1,3 Zellen 10 von 60 bzw. 9 von 58 (Tabelle C). Der Radius muss also deutlich größer als die Linienbreite von 1 Zelle sein.
3. **ANGLE_BITS 7 bringt bei gleicher Drehrate keinen messbaren Vorteil.** Mit einem Kreis in 64 Frames liefert ANGLE_BITS 7 / TURN_STEP 2 493,9 Frames pro Runde und 60,0 % Selbsttode, ANGLE_BITS 6 / TURN_STEP 1 liefert 481,0 Frames und 57,8 % (Tabelle D). Dazu kommen 4 unfaire Selbstkollisionen (von 40) gegenüber 0 (Tabelle C). Das siebte Winkelbit kostet 1 FF pro Spieler und die doppelte ROM-Größe (33 statt 17 Worte), ohne messbaren Vorteil. ANGLE_BITS 7 mit TURN_STEP 1 (Kreis in 128 Frames, Radius 10,2 Zellen) ist so träge, dass fast nur noch Wand- und Fremdtode bleiben: 6 Selbsttode in 32 Runden statt 40.
4. **3 px pro Frame ist zu schnell.** Der random-Bot stirbt auf 160x120 bei 3 px in 41,0 % der Fälle an der Wand (bei 2 px: 31,5 %), die Runden schrumpfen von 94,9 auf 74,8 Frames (Tabelle E). 2 px/Frame (`SPEED_Q = 32`) bleibt.
5. **80x60 Zellen à 8 px ist keine Alternative.** Bei gleicher Pixelgeschwindigkeit halbiert sich der Radius in Zellen (z. B. 2,5 statt 5,1), die unfairen Selbstkollisionen steigen (2 von 45 statt 0 von 40 bei ANGLE_BITS 6, TURN_STEP 1, 2 px), die Runden werden kürzer (Tabelle B: 278,4 statt 295,8 Frames bei Konnektivität 4). Das große Feld kostet im Chip keine Flip-Flops zusätzlich, nur SRAM, der ohnehin reicht.
6. **Gesamturteil: spielbar.** Mit dem empfohlenen Satz dauert eine Runde des ausweichenden Bots auf 160x120 im Mittel mehrere Sekunden (481,0 Frames bei ANGLE_BITS 6 / TURN_STEP 1 über beide Konnektivitäten, Tabelle D), es gibt weder Tunnel noch unfaire Selbstkollisionen.

## Empfohlener Parametersatz

| Parameter | Wert | Begründung |
|---|---|---|
| Feld | 160x120 Zellen à 4 px | Punkt 5 |
| `ANGLE_BITS` | 6 | Punkt 3 |
| `TURN_STEP` | 1 (Kreis in 64 Frames ≈ 1,07 s, Radius 5,1 Zellen) | Punkte 2 und 3 |
| `SPEED_Q` | 32 bei `FRAC_BITS = 6` (2 px/Frame = 120 px/s) | Punkt 4 |
| `CONNECTIVITY` | **4** (bisher 8) | Punkt 1 |
| Übrige (`HOLE_*`, `MARGIN`, `MIN_START_DIST`) | unverändert | im Sweep nicht variiert |

Übernommen in `golden/src/achtung/params.py` (nur `CONNECTIVITY` ändert sich), Vektoren neu exportiert, alle Tests grün.

## Grenzen

- Bots sind keine Menschen. Der random-Bot hält Drehungen oft länger als einen ganzen Kreis und erzeugt so viele echte Selbsttode (60,3 %, Tabelle A). Der avoid-Bot sieht nur 48 px voraus und ignoriert die Köpfe anderer Spieler.
- „Unfair“ ist eine Näherung über das Alter der getroffenen Zelle (≤ halber Kreis).
- Lochparameter, Start-Abstände und 3 oder 4 Spieler wurden nicht variiert. Das Spielgefühl mit echten Tasten (optionales `play` mit pygame) ist noch offen.
