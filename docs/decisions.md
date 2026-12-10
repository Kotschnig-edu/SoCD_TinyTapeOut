# Entscheidungslog

Jede Parameter-, Schnittstellen- oder Regeländerung am Golden Model wird hier mit Begründung eingetragen. Status: **fest** (Randbedingung aus `AGENTS.md`), **vorläufig** (Startwert, tunable), **Vorschlag** (wartet auf Rücksprache), **verworfen**.

| Datum | Entscheidung | Begründung | Status |
|---|---|---|---|
| 2026-12-10 | Spielfeld `FIELD_W=160`, `FIELD_H=120`, `CELL_PX=4` | Füllt 640x480 exakt, 4x4-Pixel-Zellen; Vorgabe aus `AGENTS.md` Abschnitt 1 | fest |
| 2026-12-10 | `CELL_BITS=4`, 2 Zellen pro Byte, Feld = 9600 Byte | Vorgabe Zellwerte 0, 1..4, 0xF; passt mit großem Abstand in 64 KB SRAM | fest |
| 2026-12-10 | `CLK_HZ=25_175_000` | VGA-Pixeltakt 640x480 @ 60 Hz, ein Takt für alles | fest |
| 2026-12-10 | `SCK_DIV=4` (SCK = 6,29 MHz), muss Zweierpotenz sein | Ein Nibble pro 4-Pixel-Zelle im Quad-Modus; Zweierpotenz spart Teilerlogik; unter 20 MHz SRAM-Grenze | fest |
| 2026-12-10 | `SRAM_BYTES=65536`, `SRAM_MAX_SCK_HZ=20_000_000` | Datenblatt-Eckdaten 23LC512 (geprüft laut `AGENTS.md`) | fest |
| 2026-12-10 | `MAX_PLAYERS=4` | Ausbauziel; Zellwerte 1..4 reichen genau | fest |
| 2026-12-10 | `FRAC_BITS=4` | 16 Unterschritte pro Zelle genügen für glatte Bahnen bei Geschwindigkeit 0,5 Zellen/Frame, x-Register dann 8+4 = 12 Bit | vorläufig |
| 2026-12-10 | `ANGLE_BITS=6` (64 Richtungen) | Mitte zwischen 32 und 128, Vergleich in Schritt 9 | vorläufig |
| 2026-12-10 | `SPEED_Q=8` (0,5 Zellen/Frame = 30 Zellen/s = 120 px/s) | Feldbreite in ca. 5 s, ähnlich dem Original; unter 1 Zelle/Frame, damit pro Frame höchstens eine neue Zelle je Achse betreten wird (per `assert` erzwungen) | vorläufig |
| 2026-12-10 | `TURN_STEP=1` | 64 Frames (ca. 1 s) für einen Vollkreis; Kreisradius ca. 64 · 0,5 / 2π ≈ 5 Zellen | vorläufig |
| 2026-12-10 | `HOLE_INTERVAL_MIN=64`, `HOLE_INTERVAL_MASK=63` | Loch alle 64..127 betretenen Zellen, also ca. alle 2..4 s; Maske 2^k−1, damit nur LFSR-Bits verundet werden | vorläufig |
| 2026-12-10 | `HOLE_LEN=3` Zellen | Breit genug, dass ein Kopf (1 Zelle) sicher durchpasst, aber selten genug, um Spuren nicht aufzulösen | vorläufig |
| 2026-12-10 | `HOLE_COLLIDES=False` | Wie im Original: im Loch ist der Spieler „unsichtbar“ und kollidiert nicht | vorläufig |
| 2026-12-10 | `CONNECTIVITY=8` | Einfachste Logik (eine Zelle pro Schritt); 4er-Variante wird in Schritt 5/9 gegen Durchrutschen gemessen | vorläufig |
| 2026-12-10 | `MARGIN=16`, `MIN_START_DIST=24` Zellen | Ca. 0,5 s Reaktionszeit bis zur Wand bzw. zum nächsten Spieler; Startbereich 128x88 Zellen bietet Platz für 4 Spieler | vorläufig |
| 2026-12-10 | Abgeleitete Größen per Integer-Arithmetik in `params.py`, Konsistenz per `assert` beim Import | Fehlerhafte Parameterkombinationen fallen sofort auf, nicht erst in der Simulation | fest |
| 2026-12-10 | CLI-Unterbefehl `params` (Ausgabe des Parametersatzes) | Kleiner Zusatz zu `--version`/`--help`, erleichtert Reviews und Fehlersuche | vorläufig |
