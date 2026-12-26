"""Demonstration script showing the Dinosaur Database Integration System in action."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

from dinosaur_combined import (
    DataIntegrator,
    DinosaurClade,
    GeologicalPeriod,
    create_sample_data,
)


def main(output_path: str | Path | None = None) -> Path:
    print("=" * 70)
    print("DINOSAUR DATABASE INTEGRATION SYSTEM - DEMONSTRATION")
    print("=" * 70)
    print()

    # Step 1: Create sample database
    print("Step 1: Creating sample integrated database...")
    database = create_sample_data()
    print(f"Created database with {len(database.dinosaurs)} dinosaurs\n")

    # Step 2: Query examples
    print("Step 2: Querying by period, clade, and name...")
    cretaceous = database.get_by_period(GeologicalPeriod.CRETACEOUS)
    theropods = database.get_by_clade(DinosaurClade.THEROPODA)
    trex = database.get_by_name("Tyrannosaurus rex")
    print(f"  Cretaceous dinosaurs: {len(cretaceous)}")
    print(f"  Theropod dinosaurs: {len(theropods)}")
    if trex:
        print(
            f"  Found {trex.scientific_name} ({trex.taxonomy.family}, "
            f"{trex.stratigraphy.age_min_ma}–{trex.stratigraphy.age_max_ma} Ma)"
        )
    print()

    # Step 3: Deduplication across PBDB + DinoData + AMNH
    print("Step 3: Demonstrating multi-source deduplication...")
    integrator = DataIntegrator()
    integrator.add_records_from_source(
        "pbdb",
        [
            {
                "occurrence_no": "1001",
                "taxon_no": "5001",
                "genus": "Tyrannosaurus",
                "species": "rex",
                "order": "Theropoda",
                "family": "Tyrannosauridae",
                "interval": "Cretaceous",
                "max_ma": 68.0,
                "min_ma": 66.0,
                "cc": "US",
                "state": "Montana",
                "formation": "Hell Creek",
                "lat": 47.5,
                "lng": -107.0,
            }
        ],
    )
    integrator.add_records_from_source(
        "dinodata",
        [
            {
                "id": "2001",
                "genus": "Tyrannosaurus",
                "species": "rex",
                "common_name": "T. rex",
                "order": "Theropoda",
                "family": "Tyrannosauridae",
                "clade": "Theropoda",
                "period": "Cretaceous",
                "country": "United States",
                "length_m": 12.0,
                "weight_kg": 8400.0,
                "diet": "Carnivore",
                "discovery_year": 1905,
                "discoverer": "Barnum Brown",
            }
        ],
    )

    merged = integrator.database.get_by_name("Tyrannosaurus rex")
    assert merged is not None
    print(f"  Merged record: {merged.scientific_name} ({merged.common_name})")
    print(f"  Length: {merged.characteristics.length_meters} m, Weight: {merged.characteristics.weight_kg} kg")
    print(f"  Coords: ({merged.location.latitude}, {merged.location.longitude})")
    print(f"  Sources: {[s.source_database for s in merged.data_sources]}\n")

    # Step 4: Export & round-trip verify
    target = (
        Path(output_path)
        if output_path is not None
        else Path(tempfile.gettempdir()) / "dinosaur_demo_database.json"
    )
    integrator.export_to_json(target)
    with target.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    print(f"Exported {len(payload['dinosaurs'])} merged record(s) to {target}")
    print("=" * 70)
    return target


if __name__ == "__main__":
    main()
