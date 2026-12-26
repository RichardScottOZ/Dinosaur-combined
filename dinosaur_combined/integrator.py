"""
Integration Engine.

Combines dinosaur records from multiple paleontology sources with indexed
deduplication, lossless JSON/CSV serialization, synonym resolution, and
record validation.
"""

from __future__ import annotations

from collections import defaultdict
import csv
import json
from pathlib import Path
from typing import Any

from dinosaur_combined.adapters import AdapterFactory
from dinosaur_combined.schema import (
    Dinosaur,
    DinosaurClade,
    DinosaurDatabase,
    FossilQuality,
    FossilSite,
    GeologicalPeriod,
    normalize_name,
)


class DataIntegrator:
    """Main integration engine for combining dinosaur data from multiple sources."""

    def __init__(self):
        self.database = DinosaurDatabase()
        self.duplicates_map: dict[str, list[str]] = defaultdict(list)

    def add_records_from_source(self, source: str, records: list[dict[str, Any]]) -> int:
        """
        Parse and integrate raw records from a named data source.

        Returns the number of records successfully processed.
        """
        adapter = AdapterFactory.get_adapter(source)
        count = 0

        for record in records:
            try:
                dinosaur = adapter.parse_record(record)
                if dinosaur is not None:
                    self._integrate_record(dinosaur)
                    count += 1
            except Exception as exc:
                print(f"Error processing record from {source}: {exc}")
                continue

        return count

    def _integrate_record(self, new_dinosaur: Dinosaur) -> None:
        """Integrate a single Dinosaur record, merging if a match exists."""
        existing = self._find_matching_record(new_dinosaur)
        if existing is not None:
            self._merge_records(existing, new_dinosaur)
            self.database.add_dinosaur(existing)
        else:
            self.database.add_dinosaur(new_dinosaur)

    def _find_matching_record(self, dinosaur: Dinosaur) -> Dinosaur | None:
        """
        Locate an existing matching dinosaur using O(1) name and genus indexes.

        Matching criteria:
        1. Exact normalized scientific name match (ignoring "Unknown")
        2. Same non-empty genus + compatible species + temporal overlap
        """
        if normalize_name(dinosaur.scientific_name) not in {"", "unknown"}:
            existing = self.database.get_by_name(dinosaur.scientific_name)
            if existing is not None:
                return existing

        if not dinosaur.taxonomy.genus:
            return None

        for candidate in self.database.get_by_genus(dinosaur.taxonomy.genus):
            if self._is_likely_same_species(candidate, dinosaur):
                return candidate

        return None

    def _is_likely_same_species(self, dino1: Dinosaur, dino2: Dinosaur) -> bool:
        """Determine whether two records likely represent the same species."""
        g1 = normalize_name(dino1.taxonomy.genus)
        g2 = normalize_name(dino2.taxonomy.genus)
        if not g1 or not g2 or g1 != g2:
            return False

        s1 = normalize_name(dino1.taxonomy.species)
        s2 = normalize_name(dino2.taxonomy.species)
        # Do not collapse a genus-only indeterminate specimen into a named species
        # or two different species into one.
        if bool(s1) != bool(s2):
            return False
        if s1 and s2 and s1 != s2:
            return False

        return self._has_temporal_overlap(dino1, dino2)

    def _has_temporal_overlap(self, dino1: Dinosaur, dino2: Dinosaur) -> bool:
        """
        Check whether two records have overlapping temporal ranges.

        Uses Ma bounds (`age_min_ma <= age_max_ma`) when both records have them;
        otherwise compares geological periods when both are known.
        """
        s1 = dino1.stratigraphy
        s2 = dino2.stratigraphy

        if (
            s1.age_min_ma is not None
            and s1.age_max_ma is not None
            and s2.age_min_ma is not None
            and s2.age_max_ma is not None
        ):
            return not (s1.age_max_ma < s2.age_min_ma or s2.age_max_ma < s1.age_min_ma)

        if (
            s1.geological_period != GeologicalPeriod.UNKNOWN
            and s2.geological_period != GeologicalPeriod.UNKNOWN
        ):
            return s1.geological_period == s2.geological_period

        return True

    def _merge_records(self, existing: Dinosaur, new: Dinosaur) -> None:
        """Merge fields from `new` into `existing`, filling gaps without losing data."""
        if new.record_id != existing.record_id and new.record_id not in self.duplicates_map[existing.record_id]:
            self.duplicates_map[existing.record_id].append(new.record_id)

        # Merge data sources (deduplicated by database + source_id)
        seen_sources = {(s.source_database, s.source_id) for s in existing.data_sources}
        for src in new.data_sources:
            key = (src.source_database, src.source_id)
            if key not in seen_sources:
                existing.data_sources.append(src)
                seen_sources.add(key)

        # Merge references
        seen_refs = {
            (r.reference_id, r.title, r.year) for r in existing.references
        }
        for ref in new.references:
            key = (ref.reference_id, ref.title, ref.year)
            if key not in seen_refs:
                existing.references.append(ref)
                seen_refs.add(key)

        # Merge museum collections
        seen_colls = {
            (c.institution, c.collection_code, c.catalog_number)
            for c in existing.collections
        }
        for coll in new.collections:
            key = (coll.institution, coll.collection_code, coll.catalog_number)
            if key not in seen_colls:
                existing.collections.append(coll)
                seen_colls.add(key)

        # Merge images & lists preserving insertion order
        for img in new.images:
            if img not in existing.images:
                existing.images.append(img)

        for feat in new.characteristics.distinctive_features:
            if feat not in existing.characteristics.distinctive_features:
                existing.characteristics.distinctive_features.append(feat)

        for elem in new.fossil_elements:
            if elem not in existing.fossil_elements:
                existing.fossil_elements.append(elem)

        # Fill missing scalar metadata
        if not existing.common_name and new.common_name:
            existing.common_name = new.common_name
        if not existing.description and new.description:
            existing.description = new.description
        if not existing.etymology and new.etymology:
            existing.etymology = new.etymology
        if existing.discovery_year is None and new.discovery_year is not None:
            existing.discovery_year = new.discovery_year
        if not existing.discoverer and new.discoverer:
            existing.discoverer = new.discoverer
        if not existing.notes and new.notes:
            existing.notes = new.notes

        # Fill clade and fossil quality
        if existing.clade == DinosaurClade.UNKNOWN and new.clade != DinosaurClade.UNKNOWN:
            existing.clade = new.clade
        if (
            existing.fossil_quality == FossilQuality.UNKNOWN
            and new.fossil_quality != FossilQuality.UNKNOWN
        ):
            existing.fossil_quality = new.fossil_quality

        # Fill taxonomy gaps
        for attr in (
            "order",
            "suborder",
            "infraorder",
            "superfamily",
            "family",
            "subfamily",
            "genus",
            "species",
        ):
            if not getattr(existing.taxonomy, attr) and getattr(new.taxonomy, attr):
                setattr(existing.taxonomy, attr, getattr(new.taxonomy, attr))

        # Fill physical characteristics
        for attr in ("length_meters", "height_meters", "weight_kg", "diet", "locomotion"):
            if getattr(existing.characteristics, attr) is None and getattr(new.characteristics, attr) is not None:
                setattr(existing.characteristics, attr, getattr(new.characteristics, attr))

        # Fill location gaps
        for attr in (
            "country",
            "state_province",
            "locality",
            "formation",
            "elevation",
            "paleolocation",
        ):
            if not getattr(existing.location, attr) and getattr(new.location, attr):
                setattr(existing.location, attr, getattr(new.location, attr))
        if (
            existing.location.latitude is None
            and existing.location.longitude is None
            and new.location.latitude is not None
            and new.location.longitude is not None
        ):
            existing.location.latitude = new.location.latitude
            existing.location.longitude = new.location.longitude

        # Fill stratigraphy gaps and widen known Ma envelope across occurrences
        if (
            existing.stratigraphy.geological_period == GeologicalPeriod.UNKNOWN
            and new.stratigraphy.geological_period != GeologicalPeriod.UNKNOWN
        ):
            existing.stratigraphy.geological_period = new.stratigraphy.geological_period
        for attr in ("epoch", "stage", "formation_name", "member_name"):
            if not getattr(existing.stratigraphy, attr) and getattr(new.stratigraphy, attr):
                setattr(existing.stratigraphy, attr, getattr(new.stratigraphy, attr))

        if new.stratigraphy.age_min_ma is not None:
            if existing.stratigraphy.age_min_ma is None:
                existing.stratigraphy.age_min_ma = new.stratigraphy.age_min_ma
            else:
                existing.stratigraphy.age_min_ma = min(
                    existing.stratigraphy.age_min_ma, new.stratigraphy.age_min_ma
                )
        if new.stratigraphy.age_max_ma is not None:
            if existing.stratigraphy.age_max_ma is None:
                existing.stratigraphy.age_max_ma = new.stratigraphy.age_max_ma
            else:
                existing.stratigraphy.age_max_ma = max(
                    existing.stratigraphy.age_max_ma, new.stratigraphy.age_max_ma
                )

        for k, v in new.additional_data.items():
            existing.additional_data.setdefault(k, v)

    def resolve_synonyms(self, synonyms: dict[str, str]) -> int:
        """
        Merge junior synonyms into their accepted valid species and remove duplicates.

        Returns the number of synonym records resolved.
        """
        resolved = 0
        for invalid_name, valid_name in synonyms.items():
            invalid_record = self.database.get_by_name(invalid_name)
            valid_record = self.database.get_by_name(valid_name)
            if (
                invalid_record is not None
                and valid_record is not None
                and invalid_record.record_id != valid_record.record_id
            ):
                self._merge_records(valid_record, invalid_record)
                synonyms_list = valid_record.additional_data.setdefault("synonyms", [])
                if invalid_record.scientific_name not in synonyms_list:
                    synonyms_list.append(invalid_record.scientific_name)
                self.database.remove_dinosaur(invalid_record.record_id)
                self.database.add_dinosaur(valid_record)
                resolved += 1
        return resolved

    def export_to_json(self, filename: str | Path) -> Path:
        """Export the full integrated database to JSON."""
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        stats = self.get_statistics()

        payload = {
            "metadata": {
                "total_records": len(self.database.dinosaurs),
                "total_sites": len(self.database.sites),
                "sources": sorted(stats["records_by_source"].keys()),
                "records_by_source": stats["records_by_source"],
                "total_merged_records": stats["total_merged_records"],
                "statistics": self.database.stats(),
            },
            "dinosaurs": [dino.to_dict() for dino in self.database.dinosaurs.values()],
            "sites": [site.to_dict() for site in self.database.sites.values()],
            "duplicates_map": dict(self.duplicates_map),
        }

        with path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        return path

    def export_to_csv(self, filename: str | Path) -> Path:
        """Export a flat summary table of all dinosaurs to CSV."""
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = [dino.to_flat_dict() for dino in self.database.dinosaurs.values()]
        fieldnames = (
            list(rows[0].keys())
            if rows
            else list(Dinosaur(record_id="", scientific_name="").to_flat_dict().keys())
        )
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def import_from_json(self, filename: str | Path) -> int:
        """
        Load a previously exported JSON database into `self.database`.

        Merges loaded records into the current integrator state and returns
        the number of dinosaur records loaded.
        """
        path = Path(filename)
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        count = 0
        for raw_dino in data.get("dinosaurs") or []:
            dino = Dinosaur.from_dict(raw_dino)
            self._integrate_record(dino)
            count += 1

        for raw_site in data.get("sites") or []:
            site = FossilSite.from_dict(raw_site)
            self.database.add_site(site)

        for canonical_id, dup_ids in (data.get("duplicates_map") or {}).items():
            for dup_id in dup_ids:
                if dup_id not in self.duplicates_map[canonical_id]:
                    self.duplicates_map[canonical_id].append(dup_id)

        return count

    def get_statistics(self) -> dict[str, Any]:
        """Get comprehensive statistics about the integrated database."""
        stats = self.database.stats()

        source_counts: dict[str, int] = defaultdict(int)
        for dino in self.database.dinosaurs.values():
            for source in dino.data_sources:
                source_counts[source.source_database] += 1

        stats["records_by_source"] = dict(source_counts)
        stats["total_merged_records"] = sum(len(v) for v in self.duplicates_map.values())
        stats["unique_species"] = len(self.database.dinosaurs)
        return stats

    def validate_records(self) -> list[tuple[str, str]]:
        """Validate all records and return a list of `(record_id, issue)` tuples."""
        issues: list[tuple[str, str]] = []

        for record_id, dinosaur in self.database.dinosaurs.items():
            if not dinosaur.scientific_name or dinosaur.scientific_name == "Unknown":
                issues.append((record_id, "Missing scientific name"))
            if not dinosaur.taxonomy.genus:
                issues.append((record_id, "Missing genus"))
            if not dinosaur.data_sources:
                issues.append((record_id, "No data sources"))

            c = dinosaur.characteristics
            if c.length_meters is not None and c.length_meters < 0:
                issues.append((record_id, "Invalid length (negative)"))
            if c.height_meters is not None and c.height_meters < 0:
                issues.append((record_id, "Invalid height (negative)"))
            if c.weight_kg is not None and c.weight_kg < 0:
                issues.append((record_id, "Invalid weight (negative)"))

            s = dinosaur.stratigraphy
            if (
                s.age_min_ma is not None
                and s.age_max_ma is not None
                and s.age_min_ma > s.age_max_ma
            ):
                issues.append((record_id, "Invalid age range (age_min_ma > age_max_ma)"))

            loc = dinosaur.location
            if loc.latitude is not None and not (-90.0 <= loc.latitude <= 90.0):
                issues.append((record_id, "Invalid latitude (out of [-90, 90])"))
            if loc.longitude is not None and not (-180.0 <= loc.longitude <= 180.0):
                issues.append((record_id, "Invalid longitude (out of [-180, 180])"))

        return issues


def create_sample_data() -> DinosaurDatabase:
    """Create a small integrated sample database for demonstrations and offline testing."""
    integrator = DataIntegrator()

    pbdb_records = [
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
            "locality": "Hell Creek Formation",
            "formation": "Hell Creek",
            "lat": 47.5,
            "lng": -107.0,
            "reference_no": "1234",
            "ref_author": "Osborn, H.F.",
            "ref_pubyr": 1905,
        },
        {
            "occurrence_no": "1002",
            "taxon_no": "5002",
            "genus": "Triceratops",
            "species": "horridus",
            "order": "Ornithischia",
            "family": "Ceratopsidae",
            "interval": "Cretaceous",
            "max_ma": 68.0,
            "min_ma": 66.0,
            "cc": "US",
            "state": "Wyoming",
            "formation": "Lance Formation",
            "lat": 43.0,
            "lng": -105.0,
        },
    ]

    dinodata_records = [
        {
            "id": "2001",
            "genus": "Velociraptor",
            "species": "mongoliensis",
            "common_name": "Velociraptor",
            "order": "Theropoda",
            "family": "Dromaeosauridae",
            "clade": "Theropoda",
            "period": "Cretaceous",
            "country": "Mongolia",
            "formation": "Djadochta Formation",
            "length_m": 2.0,
            "weight_kg": 15.0,
            "diet": "Carnivore",
            "locomotion": "Bipedal",
            "discovery_year": 1924,
            "discoverer": "Peter Kaisen",
            "etymology": "Swift seizer",
            "description": "Small theropod dinosaur with a distinctive sickle claw",
        },
        {
            "id": "2002",
            "genus": "Brachiosaurus",
            "species": "altithorax",
            "common_name": "Brachiosaurus",
            "order": "Sauropodomorpha",
            "family": "Brachiosauridae",
            "clade": "Sauropodomorpha",
            "period": "Jurassic",
            "country": "United States",
            "formation": "Morrison Formation",
            "length_m": 26.0,
            "weight_kg": 56000.0,
            "diet": "Herbivore",
            "locomotion": "Quadrupedal",
            "discovery_year": 1900,
            "etymology": "Arm lizard",
        },
    ]

    integrator.add_records_from_source("pbdb", pbdb_records)
    integrator.add_records_from_source("dinodata", dinodata_records)
    return integrator.database
