# Prompt-Serie: Python-Golden-Model Schritt für Schritt

Gedacht für einen Coding-Agenten, der `AGENTS.md` liest. Reihenfolge einhalten, pro Prompt eine eigene Sitzung oder einen eigenen Commit. Vor dem nächsten Schritt kurz die Ergebnisse und `docs/decisions.md` lesen.

Hinweis: Bei Claude Code liest der Agent `CLAUDE.md`. Legt dort eine Datei mit dem Inhalt `@AGENTS.md` an, dann gilt dieselbe Anleitung.

| # | Schritt | Ergebnis |
|---|---|---|
| 0 | Setup und Parameter | Gerüst, `params.py`, Testlauf |
| 1 | Fixkomma und Sin/Cos-LUT | Winkel-Tabelle, Hex-Export |
| 2 | LFSR und Löcher | Zufall, Loch-Automat |
| 3 | Feldspeicher-Modell | 64-KB-SRAM-Modell mit Zugriffskosten |
| 4 | Spieler-Kinematik | Bewegung ohne Kollision |
| 5 | Kollision, Spur, Runde | vollständige Spiellogik |
| 6 | Renderer und VGA-Timing | Bilder und Zeitmodell |
| 7 | Timing-Budget | SRAM-Fahrplan pro Frame |
| 8 | Trace, Replay, Export | Testvektoren für RTL |
| 9 | Spielbarkeits-Experimente | Parameterempfehlung |
| 10 | Spezifikation einfrieren | `golden_model_spec.md`, Tag `golden-v1` |

---

## Prompt 0: Setup und Parameter

```text
Ziel: Projektgerüst für das Golden Model anlegen.

Aufgaben:
1. Lege golden/ an: pyproject.toml (Python >= 3.11, Extras dev = pytest, ruff, mypy; render = Pillow; viewer = pygame), src/achtung/, tests/, tools/, experiments/, vectors/, out/ (in .gitignore). Lege außerdem docs/decisions.md an (Tabelle: Datum, Entscheidung, Begründung, Status).
2. Schreibe src/achtung/params.py mit allen Konstanten, je mit Einheit und Kommentar:
   FIELD_W=160, FIELD_H=120, CELL_PX=4, FRAC_BITS=4, ANGLE_BITS=6, MAX_PLAYERS=4,
   CLK_HZ=25_175_000, SCK_DIV=4, SRAM_BYTES=65536,
   SPEED_Q (Schritt pro Frame in Fixkomma, Startwert 8 = 0,5 Zellen), TURN_STEP=1 (Winkelschritte pro Frame),
   HOLE_INTERVAL_MIN, HOLE_INTERVAL_MASK, HOLE_LEN, HOLE_COLLIDES=False, CONNECTIVITY=8, MARGIN, MIN_START_DIST.
   Das sind Startwerte, sie werden in Prompt 9 erkundet. Markiere sie als "tunable".
3. Abgeleitete Größen (Bitbreiten von x und y, Zellenzahl, Feldbytes) als berechnete Konstanten mit Integer-Arithmetik. Prüfe per assert, dass das Feld in den SRAM passt.
4. CLI-Gerüst: python -m achtung --version und --help.

Akzeptanz: pytest läuft grün (Test für Parameter-Konsistenz, Test für Import, Test für CLI), ruff und mypy --strict sauber, decisions.md enthält die Startwerte mit Begründung.
Nicht tun: keine Spiellogik, keine Gleitkommazahlen.
```

## Prompt 1: Fixkomma und Sin/Cos-LUT

```text
Ziel: Winkel- und Fixkomma-Grundlagen.

Aufgaben:
1. src/achtung/fixedpoint.py: mask(v, bits), to_signed(v, bits), wrap_add, wrap_sub, sar (arithmetisches Schieben). Alles mit Bitbreiten-Argument.
2. tools/gen_lut.py (hier ist float erlaubt): erzeugt eine Viertelwellen-Tabelle für sin mit vorzeichenbehafteter Amplitude (Startwert +-127, 8 Bit), für ANGLE_BITS 5, 6 oder 7. Ausgabe: src/achtung/lut_data.py (Tupel aus Ganzzahlen, Kopfzeile "GENERIERT") und out/sincos.hex im $readmemh-Format.
3. src/achtung/lut.py: sin_q(angle) und cos_q(angle), die genau wie später die Hardware arbeiten: nur die Viertelwelle nachschlagen, Quadrant über Spiegelung und Negation ableiten, cos(a) = sin(a + N/4).

Akzeptanz: Tests für Symmetrie, Nullstellen und Maxima, cos = sin um eine Viertelwelle verschoben, Fehler gegen die float-Referenz höchstens 1 LSB, Neugenerierung ergibt identische lut_data.py, AST-Test "kein float im Kern" ist vorhanden und grün.
Nicht tun: kein float außerhalb von tools/.
```

## Prompt 2: LFSR und Löcher

```text
Ziel: Zufallsquelle und Loch-Automat.

Aufgaben:
1. src/achtung/lfsr.py: 16-Bit-Fibonacci-LFSR, Taps 16,14,13,11, Seed ungleich 0, eine Funktion step(state) -> state. Dokumentiere, welche Bits wofür verwendet werden (ein gemeinsamer LFSR für alle Spieler, wird einmal pro Frame weitergeschaltet).
2. Loch-Automat pro Spieler (in state.py oder hole.py): Zustände RUN und HOLE. In RUN zählt ein Zähler die neu betretenen Zellen bis zum Lochbeginn (Intervall = HOLE_INTERVAL_MIN + (LFSR-Bits & HOLE_INTERVAL_MASK)), in HOLE zählt er HOLE_LEN Zellen herunter. Dokumentiere die Bitbreite des Zählers.
3. Trage in decisions.md ein: gemeinsamer statt pro-Spieler-LFSR, Zählen in Zellen statt Frames, jeweils mit Begründung (Fläche, Optik).

Akzeptanz: Test Periode genau 65535 und Seed 0 wird abgelehnt, Test Determinismus, Test Lochstatistik über 10000 Zellen (Intervalle liegen in den Grenzen, Lochlänge konstant), kein Loch in den ersten MIN Zellen.
Nicht tun: noch keine Kollision, keine Bewegung.
```

## Prompt 3: Feldspeicher-Modell

```text
Ziel: Modell des 23LC512 als Spielfeld mit Zugriffskosten.

Aufgaben:
1. src/achtung/memory.py: Klasse FieldMemory (bytearray der Größe SRAM_BYTES, Start 0). read_cell(x, y), write_cell(x, y, value), clear(), read_line(y) -> Liste von FIELD_W Zellwerten. Speicherlayout genau nach AGENTS.md Abschnitt 2 (gerade x = hohes Nibble). Zugriff außerhalb des Feldes löst einen Fehler aus.
2. Kostenmodell in SCK-Takten, Quad-Modus: Lesen von n Bytes = 2 (Befehl) + 4 (Adresse) + 2 (Dummy-Byte) + 2n, Schreiben von n Bytes = 2 + 4 + 2n. Markiere Dummy-Byte, Opcodes und 16-Bit-Adresse mit "# UNVERIFIED:" (bisher nur vom 23LC1024 bekannt).
3. Zugriffsstatistik mit Phasen-Label ("display", "game", "clear"): Anzahl der Zugriffe und SCK-Takte pro Phase. Eine Zellen-Schreiboperation ist Lesen plus Schreiben eines Bytes (Read-Modify-Write), das Löschen des ganzen Feldes ein einziger sequenzieller Schreib-Burst.

Akzeptanz: Round-trip-Test für alle Zellen, Nachbarzellen im selben Byte beeinflussen sich nicht, Kosten: Lesen von 1 Byte = 10, Schreiben von 1 Byte = 8, Löschen des Feldes = 19206 SCK-Takte, Anzeigezeile = 8 + 160 = 168.
```

## Prompt 4: Spieler-Kinematik

```text
Ziel: Bewegung ohne Kollision.

Aufgaben:
1. src/achtung/state.py: PlayerState mit x_fp, y_fp, angle, alive, Loch-Zustand, letzte Zelle. Jedes Feld mit dokumentierter Bitbreite, eine Funktion bits(state) summiert die Flip-Flops.
2. Kinematik in game.py oder kinematics.py: Eingabe links/rechts ändert angle um +-TURN_STEP (beide Tasten = keine Drehung), Position += (cos_q, sin_q) * SPEED_Q, danach passende Rechtsverschiebung und vorzeichenrichtiges Wrapping. Ergebnis: neue Position, Flag "neue Zelle betreten", Flag "außerhalb des Feldes". Positionen werden nicht gewrappt, sondern als Außerhalb gemeldet.
3. Schlage in decisions.md die Fixkomma-Formate vor (Bitbreiten, Skalierung der LUT-Amplitude).

Akzeptanz: Geradeausflug mit festem Winkel hat die erwartete Geschwindigkeit (Toleranz dokumentiert), Dauerdrehen links ergibt eine geschlossene Kreisbahn mit dokumentiertem Radius in Zellen, Winkel 0 ist Osten, Außerhalb-Erkennung an allen vier Kanten, kein Zustandsüberlauf (Property-Test mit Zufallseingaben über 10000 Frames).
Nicht tun: kein Lesen oder Schreiben im Feld.
```

## Prompt 5: Kollision, Spur, Runde

```text
Ziel: vollständige Spiellogik.

Aufgaben:
1. game.py: GameState und step_frame(state, buttons) -> Liste von Ereignissen. Spieler werden in Indexreihenfolge verarbeitet. Betritt ein lebender Spieler eine neue Zelle: außerhalb des Feldes = Tod, Zellwert ungleich 0 = Tod (im Loch nur, wenn HOLE_COLLIDES gesetzt ist), sonst Spieler-ID schreiben (nicht im Loch). Zugriffe laufen über FieldMemory mit Phase "game".
2. Option CONNECTIVITY: bei 4 wird bei diagonalem Zellwechsel zusätzlich eine orthogonale Nachbarzelle geprüft und geschrieben (feste Regel, z. B. erst x-Nachbar), bei 8 nicht. Ziel ist, das Durchrutschen diagonaler Spuren zu vermeiden bzw. messbar zu machen.
3. Rundenautomat: CLEARING (Dauer CLEAR_FRAMES, neue Konstante in params.py, vorläufig 3), RUNNING, ROUND_OVER (bei höchstens einem lebenden Spieler, bei nur einem Spieler bei null), danach neuer Start. Startpositionen und -winkel kommen aus dem LFSR, mit Abstand MARGIN zum Rand und MIN_START_DIST untereinander. Punkte: jeder lebende Spieler erhält +1, wenn ein anderer stirbt (optional, im Modell vorhanden, am Chip nicht angezeigt).
4. Zwei Köpfe, die im selben Frame dieselbe leere Zelle betreten: der Spieler mit dem kleineren Index schreibt zuerst, der zweite stirbt. Halte das als Regel in decisions.md fest.

Akzeptanz: Tests für Wandtod, Selbstkollision (enge Kurve), Fremdkollision, Loch-Durchgang bei HOLE_COLLIDES=False, Gleichzeitig-Regel, Tunneling-Szenario bei CONNECTIVITY 4 gegen 8, Rundenende und Neustart, Determinismus.
```

## Prompt 6: Renderer und VGA-Timing

```text
Ziel: Bilder zum Anschauen und ein Zeitmodell für die Hardware.

Aufgaben:
1. render.py (Pillow nur als Extra): Feld in ein 640x480-Bild umsetzen (jede Zelle CELL_PX x CELL_PX), Palette mit 1 Bit pro Farbkanal (Hintergrund schwarz, Spieler 1..4 = rot, grün, blau, gelb) und optional 2 Bit pro Kanal. Zusätzlich eine ASCII-Ausgabe für Tests ohne Pillow.
2. vga.py: zyklengenaues Modell für 640x480 @ 60 Hz: Horizontal 640 + 16 + 96 + 48 = 800, Vertikal 480 + 10 + 2 + 33 = 525, negative Sync-Polarität. Generator liefert pro Pixeltakt hcount, vcount, active, de, hsync, vsync. Funktion line_cell_info(y) liefert Zellzeile und Byte-Adressbereich der Zeile.

Akzeptanz: 800 x 525 Takte pro Frame, 640 x 480 aktive Pixel pro Frame, HSync 96 Takte, VSync 2 Zeilen, Bildrate 59,94 Hz +- 0,01 bei CLK_HZ, ASCII-Rendering-Test, PNG-Größe 640 x 480.
```

## Prompt 7: Timing-Budget

```text
Ziel: Beweisen, dass der SRAM-Fahrplan pro Frame aufgeht.

Aufgaben:
1. budget.py mit CLI "python -m achtung budget": Bilanz pro Frame in clk-Takten (1 SCK = SCK_DIV clk).
   - Anzeige: pro sichtbarer Zeile ein Burst aus Kopf (8 SCK) plus 160 Nibbles. Prüfe, dass der Burst in die Zeitspanne passt und der Kopf in die vorhergehende Austastlücke.
   - Spiellogik in der vertikalen Austastlücke: 45 Zeilen x 800 clk. Zugriffe für alle Spieler (je Lesen plus Schreiben eines Bytes).
   - Feld löschen: sequenzieller Schreib-Burst über das ganze Feld. Berechne, wie viele Austastlücken das bei SCK_DIV=4 braucht und mit schnellerem SCK in der Austastlücke (z. B. clk/2, noch unter 20 MHz).
2. Leite CLEAR_FRAMES aus der Rechnung ab und setze die Konstante in params.py (Begründung in decisions.md).
3. Flip-Flop-Bilanz: summiere die Bits aller Zustandsstrukturen und vergleiche mit 320 pro Tile.

Akzeptanz: Tests mit den Erwartungswerten 672 clk pro Anzeigezeile von 800, 9000 SCK in der Austastlücke bei clk/4, 72 SCK für vier Spieler, 19206 SCK zum Löschen (etwa 2,13 Austastlücken). Ausgabe als lesbare Tabelle.
```

## Prompt 8: Trace, Replay, Export für RTL

```text
Ziel: Testvektoren, die später die Verilog-Simulation (cocotb) 1:1 vergleichen kann.

Aufgaben:
1. trace.py: Trace als JSON Lines, eine Zeile pro Frame: frame, lfsr, round_state, Liste der Spieler (x_fp, y_fp, angle, alive, hole_state, hole_cnt) und field_crc32 (zlib.crc32 über die Feldbytes).
2. Stimulus-Dateien: Textdatei, eine Zeile pro Frame mit dem ui_in-Wert in Hex. CLI: python -m achtung run --players N --frames F --seed S --inputs random|<datei> --trace out/trace.jsonl --png-every K.
3. python -m achtung export: schreibt nach vectors/ params.json, params.vh (localparams für Verilog), sincos.hex und drei Szenarien (2 Spieler Geradeaus mit Absturz, 4 Spieler zufällig 600 Frames, Lochtest), je mit stimulus.hex, trace.jsonl und PNGs alle 60 Frames. Dazu vectors/README.md, das das Format beschreibt.

Akzeptanz: Zwei Läufe mit gleichem Seed ergeben identische SHA-256 des Traces, Export ist reproduzierbar, README beschreibt jedes Feld, Test lädt einen exportierten Trace und spielt ihn aus dem Stimulus erneut ab.
Nicht tun: das Format ohne Eintrag in decisions.md ändern.
```

## Prompt 9: Spielbarkeits-Experimente

```text
Ziel: Die Frage beantworten, ob das Spiel mit dieser Auflösung spielbar ist.

Aufgaben:
1. experiments/sweep.py mit zwei Bots (zufällige Drehung, wandvermeidender Bot mit kurzer Vorausschau) und einem Parametergitter: Feld 160x120 mit 4 px und 80x60 mit 8 px, ANGLE_BITS 5/6/7, SPEED_Q, TURN_STEP, CONNECTIVITY 4/8.
2. Metriken: Rundendauer in Frames, Todesursachen (Wand, Selbst, Fremd), Anzahl Tunneling-Ereignisse (Vergleich mit lückenloser Referenzlinie), minimaler Kurvenradius in Zellen im Vergleich zur Linienbreite von 1 Zelle, Anteil "unfairer" Selbstkollisionen in engen Kurven.
3. Ausgabe: out/sweep.csv und docs/playability.md mit Tabelle, Fazit und empfohlenem Parametersatz (begründet). Trage die Empfehlung in decisions.md ein.
4. Optional (Extra viewer): python -m achtung play, ein pygame-Fenster mit Tastatursteuerung für 2 Spieler, 60 FPS, damit man das Spielgefühl wirklich testen kann. Nicht Teil der Akzeptanz.

Akzeptanz: Sweep läuft deterministisch und in unter 10 Minuten, jede Aussage in playability.md ist durch eine Zahl aus sweep.csv belegt, empfohlener Parametersatz ist in params.py übernommen und alle Tests laufen weiter grün.
```

## Prompt 10: Spezifikation einfrieren

```text
Ziel: Das Golden Model als verbindliche Vorlage für die RTL-Entwicklung festschreiben.

Aufgaben:
1. docs/golden_model_spec.md schreiben: finale Parameter, Tabelle aller Register mit Bitbreite und Flip-Flop-Summe pro Modul, Zustandsautomaten (Mermaid), Speicherlayout, SRAM-Fahrplan pro Frame, Algorithmen als Pseudocode, Schnittstelle zum RTL (was bitgenau reproduziert werden muss: Trace-Felder, LUT, LFSR), Liste aller "# UNVERIFIED:"-Stellen als offene Hardware-Fragen.
2. AGENTS.md um einen Abschnitt "Finale Parameter" ergänzen (nur Verweis und die wichtigsten Werte).
3. Alle Vektoren neu exportieren, Test-Suite vollständig laufen lassen und das Ergebnis in der Spezifikation festhalten. Schlage den Git-Tag golden-v1 vor (nicht selbst setzen).

Akzeptanz: Spezifikation und Code stimmen überein (ein Test prüft die Parameter in der Spezifikation gegen params.py), Vektoren sind aktuell, die offenen Hardware-Fragen sind vollständig aufgelistet.
```
