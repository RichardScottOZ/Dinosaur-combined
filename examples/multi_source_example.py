"""Comprehensive example demonstrating integration from multiple local sources."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

from dinosaur_combined import DataIntegrator, DinosaurClade, GeologicalPeriod


def example_multi_source_integration() -> Path:
    """Integrate PBDB, DinoData, and AMNH sample files and verify merging."""
    print("=" * 80)
    print("MULTI-SOURCE INTEGRATION EXAMPLE")
    print("=" * 80)
    print()

    examples_dir = Path(__file__).resolve().parent
    integrator = DataIntegrator()

    for source, filename in [
        ("pbdb", "pbdb_sample.json"),
        ("dinodata", "dinodata_sample.json"),
        ("amnh", "amnh_sample.json"),
    ]:
        records = json.loads((examples_dir / filename).read_text(encoding="utf-8"))
        count = integrator.add_records_from_source(source, records)
        print(f"Imported {count} records from {source} ({filename})")

    stats = integrator.get_statistics()
    print(f"\nUnique species: {stats['unique_species']}")
    print(f"Merged duplicate records: {stats['total_merged_records']}")
    print(f"By period: {stats['by_period']}")
    print(f"By clade: {stats['by_clade']}")

    trex = integrator.database.get_by_name("Tyrannosaurus rex")
    if trex:
        print(f"\nMerged record: {trex.scientific_name}")
        print(f"  Clade: {trex.clade.value}")
        print(f"  Age: {trex.stratigraphy.age_min_ma}–{trex.stratigraphy.age_max_ma} Ma")
        print(f"  Coordinates: ({trex.location.latitude}, {trex.location.longitude})")
        print(f"  Collections: {[c.catalog_number for c in trex.collections]}")
        print(f"  Sources: {[s.source_database for s in trex.data_sources]}")

    cretaceous = integrator.database.get_by_period(GeologicalPeriod.CRETACEOUS)
    theropods = integrator.database.get_by_clade(DinosaurClade.THEROPODA)
    print(f"\nCretaceous dinosaurs: {len(cretaceous)} | Theropods: {len(theropods)}")

    output_path = Path(tempfile.gettempdir()) / "dinosaur_multi_source_example.json"
    integrator.export_to_json(output_path)
    print(f"Exported combined database to {output_path}")

    issues = integrator.validate_records()
    print(f"Validation issues: {len(issues)}")
    return output_path


def example_synonym_resolution() -> None:
    """Demonstrate resolving a historical taxonomic synonym."""
    integrator = DataIntegrator()
    integrator.add_records_from_source(
        "dinodata",
        [
            {
                "id": "1",
                "genus": "Tyrannosaurus",
                "species": "rex",
                "clade": "Theropoda",
                "period": "Cretaceous",
            },
            {
                "id": "2",
                "genus": "Dynamosaurus",
                "species": "imperiosus",
                "clade": "Theropoda",
                "period": "Cretaceous",
                "description": "Junior synonym named alongside Tyrannosaurus rex in 1905",
            },
        ],
    )
    resolved = integrator.resolve_synonyms({"Dynamosaurus imperiosus": "Tyrannosaurus rex"})
    print(
        f"\nResolved {resolved} synonym -> {len(integrator.database.dinosaurs)} unique species"
    )


if __name__ == "__main__":
    example_multi_source_integration()
    example_synonym_resolution()
