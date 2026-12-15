# Claude Response

Das Golden Model ist komplett: Ich habe die Prompts 1 bis 10 aus PROMPTS_Golden_Model.md der Reihe nach abgearbeitet. Am Ende laufen 221 Tests grün (vorher 15), ruff und mypy --strict melden keine Fehler, und der Sweep braucht 79 s statt der erlaubten 10 Minuten.

Was neu ist

Modellkern in golden/src/achtung/: Sinus-Tabelle, Zufallsgenerator (LFSR), Loch-Automat, SRAM-Modell mit Zugriffskosten, Bewegung, Spiellogik mit Rundenablauf, VGA-Timing, Bildausgabe, Zeit- und Flächenbilanz, Trace und Export.
Befehle: python -m achtung budget | run | export, dazu tools/gen_lut.py für die Sinus-Tabelle.
Testvektoren für die spätere Verilog-Simulation in golden/vectors/: drei Szenarien, Format in vectors/README.md. Ein Test spielt die eingecheckten Vektoren nach und merkt so, wenn sie veraltet sind.
Dokumente: playability.md mit der Sweep-Auswertung, golden_model_spec.md als eingefrorene Spezifikation (ein Test vergleicht sie mit params.py), Abschnitt 8 „Finale Parameter“ in der AGENTS.md, rund 45 neue Einträge in decisions.md.
Drei Parameter habe ich geändert, alle begründet im Log:

FRAC_BITS 4 → 6, SPEED_Q 8 → 32: Mit 4 Nachkommabits waren nur 48 der 64 Richtungen wirklich verschieden. Die Geschwindigkeit bleibt bei 0,5 Zellen pro Frame. Kosten: 4 Flip-Flops mehr pro Spieler.
CONNECTIVITY 8 → 4: Mit 8 rutschte der Kopf etwa 5,4-mal pro 1000 Frames durch diagonale Spuren, mit 4 nie. Kosten: 1,6 % der Austastlücke.
Die übrigen Startwerte hat der Sweep bestätigt. Das Budget kommt auf etwa 256 Flip-Flops, rund 40 % von 2 Tiles. Darin stecken aber zwei Schätzungen: 40 Flip-Flops für den SRAM-Controller und die Faustregel von 320 Flip-Flops pro Tile.

Weitere eigene Festlegungen:

Die „letzte Zelle“ ist kein eigenes Register. Sie wird aus der alten Position berechnet, das spart 15 Flip-Flops pro Spieler.
Startpositionen werden über mehrere Frames gezogen, ein Kandidat pro Frame. So bleibt es bei einem LFSR-Schritt pro Frame.
Alle Pfade im Kern nutzen joinpath statt /. Der Test „kein / im Kern“ braucht dadurch keine Ausnahme.
Offene Punkte

Ungeprüft (UNVERIFIED) sind: Befehlscodes, 16-Bit-Adresse und Dummy-Byte des 23LC512, sein Modus nach dem Einschalten und das Umschalten in den Quad-Modus, die beiden Flip-Flop-Schätzungen und die Loch- und Startparameter. Die Liste steht in Abschnitt 8 der Spezifikation.
Das optionale Spielfenster mit pygame (play) habe ich nicht gebaut. Mit echten Tasten hat das Spiel also noch niemand getestet.
Die Bots im Sweep sind einfach gehalten, die Grenzen stehen in playability.md.
Für die Werkzeuge habe ich ein lokales venv in golden/.venv angelegt (gitignored).
Es gibt keinen Commit und keinen Tag. Vorgeschlagen ist der Tag golden-v1. Weil die Prompts einen Commit pro Schritt vorsehen, die Arbeit jetzt aber in einem Stück vorliegt, kann ich alles als einen Commit oder aufgeteilt in mehrere Commits anlegen.
Soll ich das als Commit auf dem Branch feature/golden-step0-setup anlegen, als einen Commit oder aufgeteilt nach Schritten?