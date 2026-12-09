# Brainstorm: „Achtung, die Kurve!“ auf Tiny Tapeout

Stand 09.12.2026 · Ausgangsbasis für die weitere Planung. Zahlen mit *(ungeprüft)* sind eigene Schätzungen. Details und Quellen stehen in `Projekt_Breakdown_Achtung_die_Kurve.md`.

## 1. Ziel

- VGA 640x480 @ 60 Hz, Pixeltakt 25,175 MHz, Spielfeld **160x120 Zellen** (4x4 Pixel), 4 Bit pro Zelle
- **2 Spieler als Mindestziel, 4 Spieler als Ausbau**, Löcher in den Spuren per LFSR
- Spielfeld im externen **SRAM 23LC512** (64 KB, Quad-SPI, max. 20 MHz), im Chip nur Spielerzustände
- Fläche: **2 Tiles** angepeilt *(ungeprüft, ca. 300 Flip-Flops geschätzt, Faustregel der TT-Doku: ca. 320 pro Tile)*

## 2. Systemüberblick

```mermaid
flowchart LR
    BTN["Taster<br/>Sipeed BTN 4+4<br/>+ 4 externe"] -->|"ui_in[7:0]"| IN
    subgraph CHIP["Tiny-Tapeout-Chip, clk 25,175 MHz"]
        IN["Input-Sync<br/>1x pro Frame"] --> GAME["Spiel-Engine<br/>Position, Winkel,<br/>Kollision, LFSR"]
        GAME <--> MEM["QSPI-Controller<br/>SCK = clk/4"]
        VID["VGA-Timing<br/>+ Farbtabelle"] <--> MEM
    end
    MEM <-->|"uio[7:0]"| SRAM["SRAM 23LC512<br/>Spielfeld 9,6 KB"]
    VID -->|"uo_out[7:0]"| DISP["Tiny VGA<br/>oder DVI-Pmod"]
```

| Pins | Belegung |
|---|---|
| `ui_in[7:0]` | 4 Taster + 4 DIP (Sipeed-Pmod) oder 8 Taster |
| `uo_out[7:0]` | Tiny VGA (2 Bit je Farbe + HS/VS) **oder** DVI-Pmod (R, G, B je 1 Bit, HS, VS, DE, CK) |
| `uio[7:0]` | QSPI nach TT-Standard: SCK `uio[3]`, SIO0 bis SIO3 `uio[1,2,4,5]`, CS `uio[6]` |

## 3. Ablauf pro Frame

```mermaid
stateDiagram-v2
    [*] --> Sichtbar
    Sichtbar: Sichtbare Zeile
    Sichtbar: 1 Burst, Zeile aus SRAM lesen
    HBlank: H-Blank
    HBlank: Burst-Kopf der nächsten Zeile
    VBlank: V-Blank, 45 Zeilen
    VBlank: Tasten sampeln, Spieler bewegen,
    VBlank: Kollision lesen, Kopf schreiben
    Sichtbar --> HBlank: Zeilenende
    HBlank --> Sichtbar: nächste Zeile
    HBlank --> VBlank: Zeile 480
    VBlank --> Sichtbar: Zeile 0
```

Rechnung dahinter: Bei `SCK = clk/4` (6,3 MHz) liefert Quad-SPI genau ein Nibble pro 4x4-Zelle, also eine Zeile pro Burst und kaum Pufferbedarf *(ungeprüft)*. Zum Vergleich: Das SRAM erlaubt höchstens 20 MHz.

## 4. Offene Entscheidungen

| Thema | Optionen | Vorschlag |
|---|---|---|
| Shuttle / PDK | offen, TTGF26g schließt am 11.12.2026 | nächsten Shuttle prüfen, PDK danach festlegen |
| Spielerzahl | 2 (vorhandene Taster) oder 4 (+4 Taster) | erst 2, dann 4 |
| Display | Tiny VGA bestellen oder DVI-Pmod verdrahten | Tiny VGA, DVI als Option |
| Spielfeld | 160x120 oder 80x60 | 160x120, im Golden Model prüfen |
| Richtungen | 32 oder 64 Winkelschritte | im Golden Model testen |
| Fläche | 1 oder 2 Tiles | 2 Tiles, echte Zahl aus OpenLane |

**Hauptrisiken:** Flächenbedarf über 2 Tiles, Taktgenauigkeit am Demoboard (DVI-Pmod braucht mindestens 25 MHz), SRAM-Verdrahtung auf dem Breadboard bei 6 MHz, noch fehlendes TT-Devkit.

## 5. Teststrategie

```mermaid
flowchart LR
    A["1 Python Golden Model<br/>Festkomma, LFSR, Raster"] --> B["2 RTL-Simulation<br/>Verilator + cocotb<br/>SRAM-Modell, Bilder als PNG"]
    B --> C["3 FPGA: Basys 3<br/>echtes SRAM, echter Monitor"]
    C --> D["4 TT-CI mit OpenLane<br/>Fläche, Timing, Gate-Level"]
    D --> E["5 Abgabe"]
    E --> F["6 ASIC auf TT-Devkit"]
    A -.->|"Referenzdaten"| B
    B -.->|"gleiche Testfälle"| C
```

| Stufe | Prüft | Prüft **nicht** |
|---|---|---|
| 1 Golden Model | Spielbarkeit, Auflösung, Parameter | Hardware-Timing |
| 2 RTL-Simulation | Logik, QSPI-Protokoll, Frame-Bilder | Pads, Analoges |
| 3 Basys 3 | Echtzeit, VGA-Timing, Bedienung, echtes SRAM | Pad-Delay (ca. 10 ns), Chipfläche |
| 4 TT-CI | Fläche, Timing, Gate-Level | Bedienung |
| 6 ASIC | alles | – |

### FPGA-Aufbau

```mermaid
flowchart LR
    BTNB["5 Taster onboard<br/>+ Sipeed BTN 4+4"] --> WRAP
    subgraph B3["Basys 3"]
        PLL["MMCM<br/>100 MHz auf 25,175 MHz"] --> CORE
        WRAP["Wrapper<br/>TT-Ports: ui_in, uo_out, uio"] <--> CORE["Spiel-Design<br/>identisch zum ASIC"]
    end
    WRAP -->|"2 MSB je Kanal"| VGAB["Onboard-VGA<br/>Monitor"]
    WRAP <-->|"Pmod JA, kurze Drähte"| SRAMB["23LC512 auf Breadboard<br/>Pull-ups auf CS und HOLD"]
```

**Regeln, damit der FPGA-Test später nicht täuscht:**

- Nur ASIC-taugliche Strukturen: keine Block-RAMs, keine DSPs, kein Spielfeld im FPGA
- Flip-Flop-Zahl in jedem Synthese-Report beobachten, Budget aus Abschnitt 1
- Top-Modul mit den TT-Ports, nur der Wrapper kennt Basys-Pins (XDC)
- Dieselben Testfälle in Simulation und auf dem FPGA verwenden

## 6. Vorhandene Hardware und Lücken

| Vorhanden | Verwendung |
|---|---|
| Basys 3 | FPGA-Hauptplattform, VGA und 5 Taster onboard |
| 23LC512 SRAM | Spielfeld |
| Sipeed PMOD-BTN 4+4 | 4 Taster + 4 DIP-Konfiguration |
| 1bitsquared DVI-Pmod | optionales Display, braucht Jumper-Verdrahtung |
| 7-Segment-Pmods, LED x8, UART-Pmod | Debug und Punkte, nur FPGA-Phase |

| **Fehlt** | Wofür |
|---|---|
| TT-Devkit (Demoboard + Chip) | ASIC-Betrieb nach der Fertigung |
| 4 Taster zusätzlich | Spieler 3 und 4 am ASIC |
| Tiny VGA Pmod | empfohlene Displaylösung |
| Breadboard, Jumper, Pull-ups | SRAM-Aufbau |

## 7. Nächste Schritte

1. Shuttle und PDK klären, Tiles und Devkit im Preisrechner kalkulieren
2. Python-Golden-Model: Festkomma-Bewegung, Raster, LFSR, Kollision, Spielbarkeitstest
3. Datenblatt 23LC512 gegenprüfen (Opcodes, Dummy-Byte, Power-up-Modus)
4. Schaltpläne prüfen: Sipeed BTN 4+4 (Belegung, Entprellung) und QSPI-Pmod
5. VGA-Timing auf dem Basys 3 zum Laufen bringen, danach SRAM-Controller
6. Erste Flächenabschätzung per Synthese, dann Tile-Zahl festlegen
