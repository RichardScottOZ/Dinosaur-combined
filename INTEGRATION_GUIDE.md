# Dinosaur Database Integration Guide

This guide describes the architecture, schema conventions, live API fetchers, CLI workflow, and Python API for `dinosaur_combined`.

## Architecture

```text
dinosaur_combined/
├── schema.py      # Unified dataclasses, lossless JSON/CSV serialization, O(1) indexes
├── adapters.py    # Source adapters: PBDB, GBIF, AMNH, DinoData, NHM London, DinoAnimals
├── fetchers.py    # Zero-dependency stdlib HTTP fetchers for live PBDB v1.2 & GBIF APIs
├── integrator.py  # Deduplication, field-complete merging, synonym resolution, validation
├── cli.py         # `dinosaur-cli` and `python -m dinosaur_combined`
└── demo.py        # Offline demonstration script
```

## Schema Conventions

- **Age bounds (`StratigraphicInfo`)**: `age_min_ma` is the younger (smaller) age bound and `age_max_ma` is the older (larger) age bound in millions of years ago (Ma), e.g., `66.0`–`68.0 Ma` for latest Cretaceous *Tyrannosaurus rex*. Reversed bounds are automatically normalized on construction.
- **Period inference**: Stage names (e.g., `Maastrichtian`, `Kimmeridgian`, `Norian`) and Ma ranges automatically map to `GeologicalPeriod` (`TRIASSIC`, `JURASSIC`, `CRETACEOUS`).
- **Clade inference**: Derived from explicit clade hints, `order`/`class` taxonomy, or known dinosaur family mappings when PBDB returns `NO_ORDER_SPECIFIED`.
- **Lossless JSON round-trip**: `Dinosaur.to_dict()` / `Dinosaur.from_dict()` preserve all taxonomy, stratigraphy, coordinates, measurements, museum collections, references, images, and provenance metadata.

## Deduplication & Merging

1. **Exact normalized name lookup ($O(1)$)**: Matches records with identical case/whitespace-normalized `scientific_name` (ignoring `"Unknown"`).
2. **Genus-bucket matching ($O(1)$ bucket lookup)**: Matches records sharing a non-empty `genus`, compatible `species` (genus-only records do not collapse into named species), and overlapping age ranges (or matching known periods).
3. **Complete gap-filling merge**: Merges sources, collections, references, images, taxonomy, clade, stratigraphy (widening known Ma range across occurrences), coordinates, physical characteristics, and discovery metadata regardless of import order.
4. **Synonym resolution**: `integrator.resolve_synonyms({"Old name": "Valid name"})` merges the junior synonym into the accepted species, records the synonym name under `additional_data["synonyms"]`, and removes the duplicate entry.

## CLI Reference

```bash
# Live PBDB fetch across all three non-avian clades
dinosaur-cli fetch pbdb --all-clades --limit 100 -o dinos.json

# Live PBDB fossil occurrences for a specific taxon
dinosaur-cli fetch pbdb --mode occurrences --taxon "Tyrannosaurus" --limit 50 -o trex.json

# Live GBIF museum fossil specimens merged into an existing database
dinosaur-cli fetch gbif --taxon "Tyrannosaurus rex" --limit 50 --database dinos.json -o dinos.json

# Incremental local JSON imports
dinosaur-cli import pbdb examples/pbdb_sample.json -o combined.json
dinosaur-cli import dinodata examples/dinodata_sample.json --database combined.json -o combined.json
dinosaur-cli import amnh examples/amnh_sample.json --database combined.json -o combined.json

# Query, inspect, validate, and export
dinosaur-cli query --database combined.json --period cretaceous --clade theropoda
dinosaur-cli stats --database combined.json
dinosaur-cli validate --database combined.json
dinosaur-cli export combined.csv --database combined.json
dinosaur-cli sources
```

## Extending with a New Adapter

Subclass `BaseAdapter` in `dinosaur_combined/adapters.py`, implement `parse_record(record) -> Dinosaur | None`, and register the source code in `AdapterFactory._canonical_sources`.
