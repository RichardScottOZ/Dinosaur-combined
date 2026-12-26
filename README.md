# Dinosaur-combined

A zero-dependency Python package and CLI for fetching, integrating, deduplicating, querying, and exporting dinosaur paleontology records from live APIs and museum archives into one unified database.

## Features

- **Zero External Runtime Dependencies**: Built purely on the Python 3.10+ standard library (`urllib.request`, `dataclasses`, `json`, `csv`, `argparse`)
- **Live Paleontology APIs**: Built-in bounded-timeout fetchers for the **Paleobiology Database (PBDB v1.2)** (non-avian `Dinosauria^Aves` taxa and occurrences) and **GBIF Fossil Specimens** (museum collections from AMNH, YPM, NHM, USNM, and more)
- **Unified Schema & Lossless Round-Trip**: Full JSON serialization (`to_dict()` / `from_dict()`) and flat CSV export
- **Indexed Deduplication & Complete Merging**: $O(1)$ scientific-name and genus indexing, geological age-range overlap checks (`age_min_ma <= age_max_ma`), stage/Ma-to-period inference, synonym resolution, and gap-filling merges across sources
- **CLI & Python API**: Fetch live data, merge multiple local JSON files incrementally, query by taxonomy/period/clade/country/source, inspect statistics, and validate records

## Supported Data Sources

| Source | Code | Integration | Notes |
| --- | --- | --- | --- |
| **Paleobiology Database (PBDB)** | `pbdb` | Live v1.2 API + JSON | Non-avian dinosaur taxa & fossil occurrences (`Dinosauria^Aves`) |
| **GBIF Fossil Specimens** | `gbif` | Live v1 API + JSON | Aggregated museum specimens (AMNH, YPM, NHM, USNM, CMC, etc.) |
| **American Museum of Natural History** | `amnh` | Local JSON | Museum collection & type specimen records |
| **DinoData** | `dinodata` | Local JSON | Physical measurements, diet, locomotion, discovery metadata |
| **Natural History Museum London** | `nhm` | Local JSON | Dino Directory descriptions & images |
| **DinoAnimals Complete Database** | `dinoanimals` | Local JSON | Genus/species listings & synonym status |

## Installation

Requires **Python 3.10+**.

```bash
git clone https://github.com/RichardScottOZ/Dinosaur-combined.git
cd Dinosaur-combined

# Install package (zero external runtime dependencies)
pip install .

# Development install with pytest and ruff
pip install -e ".[dev]"
```

## Quick Start

### Live Fetch (PBDB + GBIF)

```bash
# Fetch live non-avian dinosaurs across Theropoda, Sauropodomorpha, and Ornithischia from PBDB
dinosaur-cli fetch pbdb --all-clades --limit 100 -o live_dinosaurs.json

# Enrich with live GBIF museum fossil specimens for Tyrannosaurus rex
dinosaur-cli fetch gbif --taxon "Tyrannosaurus rex" --limit 50 --database live_dinosaurs.json -o live_dinosaurs.json

# Inspect statistics, query, validate, and export to CSV
dinosaur-cli stats --database live_dinosaurs.json
dinosaur-cli query --database live_dinosaurs.json --clade theropoda --period cretaceous
dinosaur-cli validate --database live_dinosaurs.json
dinosaur-cli export live_dinosaurs.csv --database live_dinosaurs.json
```

### Offline / Local Workflow

```bash
# Generate a sample database
dinosaur-cli sample --output sample_database.json

# Merge local JSON exports from multiple sources
dinosaur-cli import pbdb examples/pbdb_sample.json -o combined.json
dinosaur-cli import dinodata examples/dinodata_sample.json --database combined.json -o combined.json
dinosaur-cli import amnh examples/amnh_sample.json --database combined.json -o combined.json

# Run the built-in demonstration
python -m dinosaur_combined.demo
```

### Python API

```python
from dinosaur_combined import (
    DataIntegrator,
    GBIFFetcher,
    GeologicalPeriod,
    PBDBFetcher,
)

integrator = DataIntegrator()

# Fetch live records from PBDB (non-avian dinosaurs) and GBIF (museum specimens)
pbdb_records = PBDBFetcher().fetch_all_clades(mode="taxa", limit_per_clade=50)
integrator.add_records_from_source("pbdb", pbdb_records)

gbif_records = GBIFFetcher().fetch_fossil_specimens(taxon_name="Tyrannosaurus rex", limit=25)
integrator.add_records_from_source("gbif", gbif_records)

# Query & export
trex = integrator.database.get_by_name("Tyrannosaurus rex")
cretaceous = integrator.database.get_by_period(GeologicalPeriod.CRETACEOUS)
integrator.export_to_json("combined_database.json")
integrator.export_to_csv("combined_database.csv")
```

## Project Structure

```text
Dinosaur-combined/
├── dinosaur_combined/
│   ├── __init__.py        # Public API exports & __version__
│   ├── __main__.py        # `python -m dinosaur_combined` CLI entry point
│   ├── schema.py          # Unified dataclasses, lossless serialization, O(1) indexes
│   ├── adapters.py        # PBDB, GBIF, AMNH, DinoData, NHM, DinoAnimals adapters
│   ├── fetchers.py        # Stdlib HTTP fetchers for live PBDB v1.2 & GBIF APIs
│   ├── integrator.py      # Deduplication, merging, synonym resolution, JSON/CSV I/O
│   ├── cli.py             # `dinosaur-cli` command-line interface
│   └── demo.py            # Offline demonstration script
├── tests/
│   └── test_integration.py
├── examples/
│   ├── pbdb_sample.json
│   ├── dinodata_sample.json
│   ├── amnh_sample.json
│   └── multi_source_example.py
├── .github/workflows/ci.yml
├── pyproject.toml
├── LICENSE
├── INTEGRATION_GUIDE.md
└── DATA_SOURCES.md
```

## Documentation

- [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) — Architecture, schema conventions, CLI & API guide
- [DATA_SOURCES.md](DATA_SOURCES.md) — Details on each integrated data source and live API fields

## License

Released under the [MIT License](LICENSE). Please respect the data licenses and citation policies of upstream archives (such as PBDB CC BY 4.0 and GBIF dataset citations).
