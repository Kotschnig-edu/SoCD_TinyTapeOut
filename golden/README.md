# Golden Model „Achtung, die Kurve!“

Hardware-nahes Python-Modell des Spiels, Referenz für die spätere Verilog-Implementierung (cocotb). Regeln und Randbedingungen stehen in `../AGENTS.md`, Entscheidungen in `../docs/decisions.md`.

```bash
cd golden
pip install -e ".[dev]"          # Python >= 3.11
python -m pytest -q
ruff check . && ruff format --check .
mypy --strict src
python -m achtung --help
```

| Ordner | Inhalt |
|---|---|
| `src/achtung/` | Modellkern, nur Standardbibliothek, nur Ganzzahlen |
| `tests/` | pytest-Tests |
| `tools/` | Generatoren (einziger Ort mit Gleitkomma) |
| `experiments/` | Spielbarkeits-Experimente |
| `vectors/` | exportierte Testvektoren für RTL |
| `out/` | lokale Ergebnisse, nicht versioniert |
