"""
Automated offline test suite for the dinosaur_combined package.

Covers schema serialization, adapters (including live PBDB v1.2 & GBIF formats),
deduplication & merging invariants, synonym resolution, bounded HTTP fetchers,
and all CLI subcommands without requiring network access.
"""

from __future__ import annotations

import csv
import io
import json
import subprocess
import sys

import pytest

import dinosaur_combined
from dinosaur_combined import (
    AdapterFactory,
    AMNHAdapter,
    DataIntegrator,
    DinoAnimalsAdapter,
    DinoDataAdapter,
    Dinosaur,
    DinosaurClade,
    DinosaurDatabase,
    GBIFAdapter,
    GBIFFetcher,
    GeologicalPeriod,
    NHMLondonAdapter,
    PBDBAdapter,
    PBDBFetcher,
    StratigraphicInfo,
    TaxonomicClassification,
)
from dinosaur_combined.adapters import infer_geological_period
from dinosaur_combined.cli import main as cli_main
from dinosaur_combined.fetchers import fetch_json_with_deadline


def test_package_exports_and_version():
    assert dinosaur_combined.DataIntegrator is DataIntegrator
    assert dinosaur_combined.PBDBFetcher is PBDBFetcher
    assert dinosaur_combined.GBIFFetcher is GBIFFetcher
    assert dinosaur_combined.__version__


def test_stratigraphic_age_normalization_and_overlap():
    """StratigraphicInfo normalizes reversed bounds so age_min_ma <= age_max_ma."""
    strat = StratigraphicInfo(
        geological_period=GeologicalPeriod.CRETACEOUS,
        age_min_ma=68.0,
        age_max_ma=66.0,
    )
    assert strat.age_min_ma == 66.0
    assert strat.age_max_ma == 68.0

    # Two identical PBDB records must be detected as temporally overlapping
    integrator = DataIntegrator()
    pbdb_rec_1 = {
        "occurrence_no": "1001",
        "genus": "Tyrannosaurus",
        "species": "rex",
        "order": "Theropoda",
        "interval": "Cretaceous",
        "max_ma": 68.0,
        "min_ma": 66.0,
    }
    pbdb_rec_2 = {
        "occurrence_no": "1002",
        "genus": "Tyrannosaurus",
        "species": "rex",
        "order": "Theropoda",
        "interval": "Cretaceous",
        "max_ma": 72.2,
        "min_ma": 66.0,
    }
    d1 = PBDBAdapter().parse_record(pbdb_rec_1)
    d2 = PBDBAdapter().parse_record(pbdb_rec_2)
    assert d1 is not None and d2 is not None
    assert integrator._has_temporal_overlap(d1, d2)

    integrator.add_records_from_source("pbdb", [pbdb_rec_1, pbdb_rec_2])
    assert len(integrator.database.dinosaurs) == 1
    merged = integrator.database.get_by_name("Tyrannosaurus rex")
    assert merged is not None
    assert merged.stratigraphy.age_min_ma == 66.0
    assert merged.stratigraphy.age_max_ma == 72.2


def test_pbdb_live_api_v12_parsing_and_placeholders():
    """PBDBAdapter handles real v1.2 API fields, string coords, stages, and placeholders."""
    adapter = PBDBAdapter()
    live_occ = {
        "occurrence_no": "139292",
        "accepted_name": "Tyrannosaurus rex",
        "accepted_no": "54833",
        "early_interval": "Late Maastrichtian",
        "max_ma": 72.2,
        "min_ma": 66,
        "reference_no": "4218",
        "class": "Reptilia",
        "order": "NO_ORDER_SPECIFIED",
        "family": "Tyrannosauridae",
        "genus": "Tyrannosaurus",
        "lng": "-113.028900",
        "lat": "51.906399",
        "formation": "Scollard",
        "cc": "CA",
    }

    dino = adapter.parse_record(live_occ)
    assert dino is not None
    assert dino.scientific_name == "Tyrannosaurus rex"
    assert dino.taxonomy.genus == "Tyrannosaurus"
    assert dino.taxonomy.species == "rex"
    assert dino.taxonomy.order is None  # Placeholder stripped
    assert dino.taxonomy.family == "Tyrannosauridae"
    assert dino.clade == DinosaurClade.THEROPODA  # Inferred from Tyrannosauridae
    assert dino.stratigraphy.geological_period == GeologicalPeriod.CRETACEOUS
    assert dino.stratigraphy.stage == "Late Maastrichtian"
    assert dino.stratigraphy.age_min_ma == 66.0
    assert dino.stratigraphy.age_max_ma == 72.2
    assert dino.location.latitude == pytest.approx(51.906399)
    assert dino.location.longitude == pytest.approx(-113.0289)
    assert dino.location.country == "CA"

    # Also test PBDB taxa endpoint format (firstapp_max_ma / lastapp_min_ma)
    live_taxon = {
        "taxon_no": "251932",
        "taxon_name": "Nyasasaurus parringtoni",
        "accepted_name": "Nyasasaurus parringtoni",
        "order": "NO_ORDER_SPECIFIED",
        "family": "NO_FAMILY_SPECIFIED",
        "genus": "Nyasasaurus",
        "firstapp_max_ma": 247,
        "lastapp_min_ma": 241.464,
    }
    dino2 = adapter.parse_record(live_taxon)
    assert dino2 is not None
    assert dino2.scientific_name == "Nyasasaurus parringtoni"
    assert dino2.stratigraphy.geological_period == GeologicalPeriod.TRIASSIC
    assert dino2.stratigraphy.age_min_ma == pytest.approx(241.464)
    assert dino2.stratigraphy.age_max_ma == pytest.approx(247.0)


def test_gbif_adapter_parsing():
    """GBIFAdapter parses live museum fossil specimen JSON into Dinosaur + MuseumCollection."""
    adapter = GBIFAdapter()
    gbif_rec = {
        "key": 3899036706,
        "scientificName": "Tyrannosaurus rex Osborn, 1905",
        "genus": "Tyrannosaurus",
        "species": "Tyrannosaurus rex",
        "family": "Tyrannosauridae",
        "institutionCode": "CMC",
        "collectionCode": "Vertebrate Paleontology",
        "catalogNumber": "VP11219",
        "typeStatus": "HOLOTYPE",
        "countryCode": "US",
        "stateProvince": "South Dakota",
        "decimalLatitude": 45.708601,
        "decimalLongitude": -101.19687,
        "formation": "Hell Creek Formation",
        "earliestPeriodOrLowestSystem": "Cretaceous",
        "media": [{"identifier": "https://example.org/specimen.jpg"}],
    }

    dino = adapter.parse_record(gbif_rec)
    assert dino is not None
    assert dino.scientific_name == "Tyrannosaurus rex"
    assert dino.taxonomy.genus == "Tyrannosaurus"
    assert dino.taxonomy.species == "rex"
    assert dino.clade == DinosaurClade.THEROPODA
    assert dino.stratigraphy.geological_period == GeologicalPeriod.CRETACEOUS
    assert len(dino.collections) == 1
    assert dino.collections[0].institution == "CMC"
    assert dino.collections[0].catalog_number == "VP11219"
    assert dino.collections[0].holotype is True
    assert dino.images == ["https://example.org/specimen.jpg"]


def test_adapters_handle_explicit_null_fields_and_factory_lists_strings():
    """Adapters do not crash on explicit JSON nulls, and AdapterFactory.list_sources returns strings."""
    for source, adapter in [
        ("pbdb", PBDBAdapter()),
        ("amnh", AMNHAdapter()),
        ("dinodata", DinoDataAdapter()),
        ("nhm", NHMLondonAdapter()),
        ("dinoanimals", DinoAnimalsAdapter()),
        ("gbif", GBIFAdapter()),
    ]:
        parsed = adapter.parse_record(
            {
                "id": "1",
                "genus": "Stegosaurus",
                "species": "stenops",
                "order": None,
                "family": None,
                "period": None,
                "clade": None,
                "type_status": None,
            }
        )
        assert parsed is not None
        assert parsed.scientific_name == "Stegosaurus stenops"
        assert isinstance(AdapterFactory.get_adapter(source), type(adapter))

    sources = AdapterFactory.list_sources()
    assert all(isinstance(s, str) for s in sources)
    assert {"pbdb", "gbif", "amnh", "dinodata", "nhm", "dinoanimals"}.issubset(set(sources))

    with pytest.raises(ValueError):
        AdapterFactory.get_adapter("nonexistent_source")


def test_deduplication_guards_and_order_independent_merging():
    """
    Records with missing genus must not falsely merge; UNKNOWN period does not
    block valid merges; and AMNH-first merges still inherit PBDB/DinoData fields.
    """
    integrator = DataIntegrator()

    # Two distinct unnamed records (genus=None) must NOT merge into one
    d_unknown_1 = Dinosaur(record_id="u1", scientific_name="Unknown")
    d_unknown_2 = Dinosaur(record_id="u2", scientific_name="Unknown")
    integrator._integrate_record(d_unknown_1)
    integrator._integrate_record(d_unknown_2)
    assert len(integrator.database.dinosaurs) == 2

    # Add AMNH (no period, no clade) FIRST, then DinoData, then PBDB
    integrator = DataIntegrator()
    integrator.add_records_from_source(
        "amnh",
        [
            {
                "specimen_id": "3001",
                "catalog_number": "AMNH-5027",
                "genus": "Tyrannosaurus",
                "species": "rex",
                "collection": "Vertebrate Paleontology",
                "type_status": "holotype",
                "country": "United States",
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
                "length_m": 12.0,
                "height_m": 4.0,
                "weight_kg": 8400.0,
                "diet": "Carnivore",
                "locomotion": "Bipedal",
                "discovery_year": 1905,
                "discoverer": "Barnum Brown",
            }
        ],
    )
    integrator.add_records_from_source(
        "pbdb",
        [
            {
                "occurrence_no": "1001",
                "genus": "Tyrannosaurus",
                "species": "rex",
                "max_ma": 68.0,
                "min_ma": 66.0,
                "lat": 47.5,
                "lng": -107.0,
                "formation": "Hell Creek",
            }
        ],
    )

    assert len(integrator.database.dinosaurs) == 1
    trex = integrator.database.get_by_name("Tyrannosaurus rex")
    assert trex is not None
    assert trex.clade == DinosaurClade.THEROPODA
    assert trex.stratigraphy.geological_period == GeologicalPeriod.CRETACEOUS
    assert trex.characteristics.height_meters == 4.0
    assert trex.characteristics.locomotion == "Bipedal"
    assert trex.discovery_year == 1905
    assert trex.discoverer == "Barnum Brown"
    assert trex.location.latitude == pytest.approx(47.5)
    assert len(trex.collections) == 1
    assert len(trex.data_sources) == 3


def test_synonym_resolution_removes_duplicate_record():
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
                "description": "Historical synonym of T. rex",
            },
        ],
    )
    assert len(integrator.database.dinosaurs) == 2

    resolved = integrator.resolve_synonyms({"Dynamosaurus imperiosus": "Tyrannosaurus rex"})
    assert resolved == 1
    assert len(integrator.database.dinosaurs) == 1
    trex = integrator.database.get_by_name("Tyrannosaurus rex")
    assert trex is not None
    assert trex.description == "Historical synonym of T. rex"
    assert "Dynamosaurus imperiosus" in trex.additional_data["synonyms"]


def test_lossless_json_roundtrip_and_csv_export(tmp_path):
    """Exported JSON preserves all fields and reloads cleanly via import_from_json."""
    integrator = DataIntegrator()
    integrator.add_records_from_source(
        "pbdb",
        [
            {
                "occurrence_no": "1001",
                "genus": "Triceratops",
                "species": "horridus",
                "order": "Ornithischia",
                "family": "Ceratopsidae",
                "interval": "Maastrichtian",
                "max_ma": 68.0,
                "min_ma": 66.0,
                "cc": "US",
                "state": "Wyoming",
                "lat": 43.0,
                "lng": -105.0,
                "reference_no": "99",
                "ref_author": "Marsh",
                "ref_pubyr": 1889,
            }
        ],
    )
    integrator.add_records_from_source(
        "amnh",
        [
            {
                "specimen_id": "55",
                "catalog_number": "AMNH-5116",
                "genus": "Triceratops",
                "species": "horridus",
                "type_status": "holotype",
                "images": ["https://example.org/triceratops.jpg"],
            }
        ],
    )

    json_path = tmp_path / "roundtrip.json"
    integrator.export_to_json(json_path)

    reloaded = DataIntegrator()
    count = reloaded.import_from_json(json_path)
    assert count == 1
    dino = reloaded.database.get_by_name("Triceratops horridus")
    assert dino is not None
    assert dino.location.latitude == pytest.approx(43.0)
    assert dino.location.state_province == "Wyoming"
    assert dino.stratigraphy.stage == "Maastrichtian"
    assert len(dino.collections) == 1
    assert dino.collections[0].catalog_number == "AMNH-5116"
    assert len(dino.references) == 1
    assert dino.references[0].year == 1889
    assert dino.images == ["https://example.org/triceratops.jpg"]
    assert reloaded.validate_records() == []

    # CSV export
    csv_path = tmp_path / "roundtrip.csv"
    reloaded.export_to_csv(csv_path)
    with csv_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert rows[0]["scientific_name"] == "Triceratops horridus"
    assert rows[0]["collections_count"] == "1"


def test_fetchers_and_wall_clock_deadline(monkeypatch):
    """PBDBFetcher, GBIFFetcher, and wall-clock deadline timeout work cleanly."""

    class FakeResponse:
        def __init__(self, payload_bytes: bytes):
            self._buf = io.BytesIO(payload_bytes)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n: int = -1) -> bytes:
            return self._buf.read(n)

    def fake_urlopen(request, timeout=15.0):
        url = request.full_url
        if "paleobiodb.org" in url:
            return FakeResponse(
                json.dumps(
                    {
                        "records": [
                            {
                                "taxon_no": "1",
                                "accepted_name": "Allosaurus fragilis",
                                "genus": "Allosaurus",
                                "family": "Allosauridae",
                                "firstapp_max_ma": 155.0,
                                "lastapp_min_ma": 145.0,
                            }
                        ]
                    }
                ).encode("utf-8")
            )
        if "/species/match" in url:
            return FakeResponse(json.dumps({"usageKey": 4822633}).encode("utf-8"))
        return FakeResponse(
            json.dumps(
                {
                    "endOfRecords": True,
                    "results": [
                        {
                            "key": 999,
                            "genus": "Tyrannosaurus",
                            "species": "Tyrannosaurus rex",
                            "institutionCode": "YPM",
                            "catalogNumber": "YPM VP 065056",
                        }
                    ],
                }
            ).encode("utf-8")
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    pbdb_recs = PBDBFetcher().fetch_all_clades(mode="taxa", limit_per_clade=1)
    assert len(pbdb_recs) == 3
    assert {r["clade"] for r in pbdb_recs} == {"Theropoda", "Sauropodomorpha", "Ornithischia"}

    gbif_recs = GBIFFetcher().fetch_fossil_specimens(taxon_name="Tyrannosaurus rex", limit=5)
    assert len(gbif_recs) == 1
    assert gbif_recs[0]["institutionCode"] == "YPM"

    # Test wall-clock deadline abort on slow trickle
    class SlowResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n: int = -1) -> bytes:
            return b'{"records":'

    ticks = iter([0.0, 0.5, 5.0])
    monkeypatch.setattr("dinosaur_combined.fetchers.time.monotonic", lambda: next(ticks))
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: SlowResponse())
    with pytest.raises(TimeoutError):
        fetch_json_with_deadline("https://example.invalid/slow.json", total_timeout=1.0)


def test_cli_end_to_end_and_module_entrypoint(tmp_path):
    """CLI `sample`, `import --database`, `stats`, `query`, `export`, `validate`, and `-m` work."""
    db_path = tmp_path / "sample.json"
    result = subprocess.run(
        [sys.executable, "-m", "dinosaur_combined", "sample", "--output", str(db_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    assert db_path.exists()

    # Merge a second local JSON file into the existing database
    extra_file = tmp_path / "amnh.json"
    extra_file.write_text(
        json.dumps(
            [
                {
                    "specimen_id": "3001",
                    "catalog_number": "AMNH-5027",
                    "genus": "Tyrannosaurus",
                    "species": "rex",
                    "type_status": "holotype",
                }
            ]
        ),
        encoding="utf-8",
    )
    merged_path = tmp_path / "merged.json"
    assert (
        cli_main(["import", "amnh", str(extra_file), "--database", str(db_path), "-o", str(merged_path)])
        == 0
    )
    assert cli_main(["stats", "--database", str(merged_path)]) == 0
    assert cli_main(["query", "--database", str(merged_path), "--name", "Tyrannosaurus"]) == 0
    assert cli_main(["validate", "--database", str(merged_path)]) == 0
    assert cli_main(["sources"]) == 0

    csv_out = tmp_path / "export.csv"
    assert cli_main(["export", str(csv_out), "--database", str(merged_path)]) == 0
    assert csv_out.exists()


def test_period_inference_and_database_indexes():
    assert infer_geological_period(interval="Norian") == GeologicalPeriod.TRIASSIC
    assert infer_geological_period(interval="Kimmeridgian") == GeologicalPeriod.JURASSIC
    assert infer_geological_period(interval="Campanian") == GeologicalPeriod.CRETACEOUS
    assert infer_geological_period(age_min_ma=148.0, age_max_ma=152.0) == GeologicalPeriod.JURASSIC

    db = DinosaurDatabase()
    d = Dinosaur(
        record_id="r1",
        scientific_name="Allosaurus fragilis",
        taxonomy=TaxonomicClassification(genus="Allosaurus", species="fragilis"),
    )
    db.add_dinosaur(d)
    assert db.get_by_name("  allosaurus   fragilis ") is d
    assert db.get_by_genus("ALLOSAURUS") == [d]
