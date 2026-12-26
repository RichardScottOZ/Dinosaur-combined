"""
Unified Schema for Dinosaur Archives Integration.

Defines the standardized data model combining records from:
- The Paleobiology Database (PBDB) — live v1.2 API and local exports
- Global Biodiversity Information Facility (GBIF) — live museum fossil specimens
- American Museum of Natural History (AMNH)
- DinoData
- Natural History Museum (London) Dino Directory
- DinoAnimals Complete Dinosaur Database
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import re
from typing import Any


def normalize_name(name: str | None) -> str:
    """Normalize a scientific or genus name for case/whitespace-insensitive lookup."""
    if not name:
        return ""
    return re.sub(r"\s+", " ", str(name).strip()).lower()


class DinosaurClade(Enum):
    """Major dinosaur clades."""

    THEROPODA = "Theropoda"
    SAUROPODOMORPHA = "Sauropodomorpha"
    ORNITHISCHIA = "Ornithischia"
    UNKNOWN = "Unknown"

    @classmethod
    def from_value(cls, value: str | DinosaurClade | None) -> DinosaurClade:
        if isinstance(value, cls):
            return value
        if not value:
            return cls.UNKNOWN
        cleaned = str(value).strip().lower()
        for member in cls:
            if member.value.lower() == cleaned or member.name.lower() == cleaned:
                return member
        return cls.UNKNOWN


class GeologicalPeriod(Enum):
    """Mesozoic geological time periods."""

    TRIASSIC = "Triassic"
    JURASSIC = "Jurassic"
    CRETACEOUS = "Cretaceous"
    UNKNOWN = "Unknown"

    @classmethod
    def from_value(cls, value: str | GeologicalPeriod | None) -> GeologicalPeriod:
        if isinstance(value, cls):
            return value
        if not value:
            return cls.UNKNOWN
        cleaned = str(value).strip().lower()
        for member in cls:
            if member.value.lower() == cleaned or member.name.lower() == cleaned:
                return member
        return cls.UNKNOWN


class FossilQuality(Enum):
    """Quality assessment of fossil remains."""

    EXCELLENT = "Excellent"  # Complete or near-complete skeleton
    GOOD = "Good"  # Substantial remains
    MODERATE = "Moderate"  # Fragmentary but diagnostic
    POOR = "Poor"  # Limited fragmentary remains
    UNKNOWN = "Unknown"

    @classmethod
    def from_value(cls, value: str | FossilQuality | None) -> FossilQuality:
        if isinstance(value, cls):
            return value
        if not value:
            return cls.UNKNOWN
        cleaned = str(value).strip().lower()
        for member in cls:
            if member.value.lower() == cleaned or member.name.lower() == cleaned:
                return member
        return cls.UNKNOWN


@dataclass
class TaxonomicClassification:
    """Complete taxonomic classification."""

    kingdom: str = "Animalia"
    phylum: str = "Chordata"
    class_name: str = "Reptilia"
    superorder: str = "Dinosauria"
    order: str | None = None
    suborder: str | None = None
    infraorder: str | None = None
    superfamily: str | None = None
    family: str | None = None
    subfamily: str | None = None
    genus: str | None = None
    species: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kingdom": self.kingdom,
            "phylum": self.phylum,
            "class_name": self.class_name,
            "superorder": self.superorder,
            "order": self.order,
            "suborder": self.suborder,
            "infraorder": self.infraorder,
            "superfamily": self.superfamily,
            "family": self.family,
            "subfamily": self.subfamily,
            "genus": self.genus,
            "species": self.species,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> TaxonomicClassification:
        if not data:
            return cls()
        return cls(
            kingdom=data.get("kingdom") or "Animalia",
            phylum=data.get("phylum") or "Chordata",
            class_name=data.get("class_name") or "Reptilia",
            superorder=data.get("superorder") or "Dinosauria",
            order=data.get("order"),
            suborder=data.get("suborder"),
            infraorder=data.get("infraorder"),
            superfamily=data.get("superfamily"),
            family=data.get("family"),
            subfamily=data.get("subfamily"),
            genus=data.get("genus"),
            species=data.get("species"),
        )


@dataclass
class GeographicLocation:
    """Geographic information for fossil discovery."""

    country: str | None = None
    state_province: str | None = None
    locality: str | None = None
    formation: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    elevation: float | None = None
    paleolocation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "country": self.country,
            "state_province": self.state_province,
            "locality": self.locality,
            "formation": self.formation,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "elevation": self.elevation,
            "paleolocation": self.paleolocation,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> GeographicLocation:
        if not data:
            return cls()
        return cls(
            country=data.get("country"),
            state_province=data.get("state_province"),
            locality=data.get("locality"),
            formation=data.get("formation"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            elevation=data.get("elevation"),
            paleolocation=data.get("paleolocation"),
        )


@dataclass
class StratigraphicInfo:
    """
    Stratigraphic and temporal information.

    Age bounds follow standard geological convention in Ma (millions of years ago):
    - `age_min_ma`: younger (smaller) age bound (e.g., 66.0 Ma)
    - `age_max_ma`: older (larger) age bound (e.g., 68.0 Ma)
    If bounds are provided reversed, they are automatically normalized so
    `age_min_ma <= age_max_ma`.
    """

    geological_period: GeologicalPeriod = GeologicalPeriod.UNKNOWN
    epoch: str | None = None
    stage: str | None = None
    age_min_ma: float | None = None
    age_max_ma: float | None = None
    formation_name: str | None = None
    member_name: str | None = None

    def __post_init__(self) -> None:
        if (
            self.age_min_ma is not None
            and self.age_max_ma is not None
            and self.age_min_ma > self.age_max_ma
        ):
            self.age_min_ma, self.age_max_ma = self.age_max_ma, self.age_min_ma

    def to_dict(self) -> dict[str, Any]:
        return {
            "period": self.geological_period.value,
            "epoch": self.epoch,
            "stage": self.stage,
            "age_min_ma": self.age_min_ma,
            "age_max_ma": self.age_max_ma,
            "formation_name": self.formation_name,
            "member_name": self.member_name,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> StratigraphicInfo:
        if not data:
            return cls()
        return cls(
            geological_period=GeologicalPeriod.from_value(
                data.get("period") or data.get("geological_period")
            ),
            epoch=data.get("epoch"),
            stage=data.get("stage"),
            age_min_ma=data.get("age_min_ma"),
            age_max_ma=data.get("age_max_ma"),
            formation_name=data.get("formation_name"),
            member_name=data.get("member_name"),
        )


@dataclass
class PhysicalCharacteristics:
    """Physical characteristics and measurements."""

    length_meters: float | None = None
    height_meters: float | None = None
    weight_kg: float | None = None
    diet: str | None = None
    locomotion: str | None = None
    distinctive_features: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "length_meters": self.length_meters,
            "height_meters": self.height_meters,
            "weight_kg": self.weight_kg,
            "diet": self.diet,
            "locomotion": self.locomotion,
            "distinctive_features": list(self.distinctive_features),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> PhysicalCharacteristics:
        if not data:
            return cls()
        return cls(
            length_meters=data.get("length_meters"),
            height_meters=data.get("height_meters"),
            weight_kg=data.get("weight_kg"),
            diet=data.get("diet"),
            locomotion=data.get("locomotion"),
            distinctive_features=list(data.get("distinctive_features") or []),
        )


@dataclass
class Reference:
    """Bibliographic reference."""

    reference_id: str | None = None
    authors: str | None = None
    year: int | None = None
    title: str | None = None
    journal: str | None = None
    volume: str | None = None
    pages: str | None = None
    doi: str | None = None
    url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "reference_id": self.reference_id,
            "authors": self.authors,
            "year": self.year,
            "title": self.title,
            "journal": self.journal,
            "volume": self.volume,
            "pages": self.pages,
            "doi": self.doi,
            "url": self.url,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Reference:
        return cls(
            reference_id=data.get("reference_id"),
            authors=data.get("authors"),
            year=data.get("year"),
            title=data.get("title"),
            journal=data.get("journal"),
            volume=data.get("volume"),
            pages=data.get("pages"),
            doi=data.get("doi"),
            url=data.get("url"),
        )


@dataclass
class MuseumCollection:
    """Museum collection and specimen information."""

    institution: str | None = None
    collection_code: str | None = None
    catalog_number: str | None = None
    specimen_count: int | None = None
    holotype: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "institution": self.institution,
            "collection_code": self.collection_code,
            "catalog_number": self.catalog_number,
            "specimen_count": self.specimen_count,
            "holotype": self.holotype,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MuseumCollection:
        return cls(
            institution=data.get("institution"),
            collection_code=data.get("collection_code"),
            catalog_number=data.get("catalog_number"),
            specimen_count=data.get("specimen_count"),
            holotype=bool(data.get("holotype", False)),
        )


@dataclass
class DataSource:
    """Tracks the provenance of a record."""

    source_database: str
    source_id: str | None = None
    last_updated: datetime | None = None
    data_quality: str | None = None
    url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_database": self.source_database,
            "source_id": self.source_id,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
            "data_quality": self.data_quality,
            "url": self.url,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | str) -> DataSource:
        if isinstance(data, str):
            return cls(source_database=data)
        raw_dt = data.get("last_updated")
        parsed_dt = None
        if isinstance(raw_dt, str) and raw_dt:
            try:
                parsed_dt = datetime.fromisoformat(raw_dt)
            except ValueError:
                parsed_dt = None
        return cls(
            source_database=data.get("source_database") or "Unknown",
            source_id=data.get("source_id"),
            last_updated=parsed_dt,
            data_quality=data.get("data_quality"),
            url=data.get("url"),
        )


@dataclass
class Dinosaur:
    """Comprehensive dinosaur record integrating data from multiple archives."""

    record_id: str
    scientific_name: str
    common_name: str | None = None

    taxonomy: TaxonomicClassification = field(default_factory=TaxonomicClassification)
    clade: DinosaurClade = DinosaurClade.UNKNOWN

    location: GeographicLocation = field(default_factory=GeographicLocation)
    stratigraphy: StratigraphicInfo = field(default_factory=StratigraphicInfo)
    characteristics: PhysicalCharacteristics = field(default_factory=PhysicalCharacteristics)

    fossil_quality: FossilQuality = FossilQuality.UNKNOWN
    fossil_elements: list[str] = field(default_factory=list)

    collections: list[MuseumCollection] = field(default_factory=list)
    references: list[Reference] = field(default_factory=list)
    data_sources: list[DataSource] = field(default_factory=list)

    discovery_year: int | None = None
    discoverer: str | None = None
    etymology: str | None = None
    description: str | None = None
    images: list[str] = field(default_factory=list)

    valid_name: bool = True
    accepted_name: str | None = None

    notes: str | None = None
    additional_data: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"{self.scientific_name} ({self.clade.value})"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full dinosaur record without losing fields."""
        return {
            "record_id": self.record_id,
            "scientific_name": self.scientific_name,
            "common_name": self.common_name,
            "taxonomy": self.taxonomy.to_dict(),
            "clade": self.clade.value,
            "location": self.location.to_dict(),
            "stratigraphy": self.stratigraphy.to_dict(),
            "characteristics": self.characteristics.to_dict(),
            "fossil_quality": self.fossil_quality.value,
            "fossil_elements": list(self.fossil_elements),
            "collections": [c.to_dict() for c in self.collections],
            "references": [r.to_dict() for r in self.references],
            "data_sources": [s.to_dict() for s in self.data_sources],
            "discovery_year": self.discovery_year,
            "discoverer": self.discoverer,
            "etymology": self.etymology,
            "description": self.description,
            "images": list(self.images),
            "valid_name": self.valid_name,
            "accepted_name": self.accepted_name,
            "notes": self.notes,
            "additional_data": dict(self.additional_data),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Dinosaur:
        """Reconstruct a full Dinosaur instance from a serialized dictionary."""
        return cls(
            record_id=str(data.get("record_id") or "unknown"),
            scientific_name=str(data.get("scientific_name") or "Unknown"),
            common_name=data.get("common_name"),
            taxonomy=TaxonomicClassification.from_dict(data.get("taxonomy")),
            clade=DinosaurClade.from_value(data.get("clade")),
            location=GeographicLocation.from_dict(data.get("location")),
            stratigraphy=StratigraphicInfo.from_dict(data.get("stratigraphy")),
            characteristics=PhysicalCharacteristics.from_dict(data.get("characteristics")),
            fossil_quality=FossilQuality.from_value(data.get("fossil_quality")),
            fossil_elements=list(data.get("fossil_elements") or []),
            collections=[MuseumCollection.from_dict(c) for c in (data.get("collections") or [])],
            references=[Reference.from_dict(r) for r in (data.get("references") or [])],
            data_sources=[DataSource.from_dict(s) for s in (data.get("data_sources") or [])],
            discovery_year=data.get("discovery_year"),
            discoverer=data.get("discoverer"),
            etymology=data.get("etymology"),
            description=data.get("description"),
            images=list(data.get("images") or []),
            valid_name=bool(data.get("valid_name", True)),
            accepted_name=data.get("accepted_name"),
            notes=data.get("notes"),
            additional_data=dict(data.get("additional_data") or {}),
        )

    def to_flat_dict(self) -> dict[str, Any]:
        """Return a flat row dictionary suitable for CSV export."""
        source_names = sorted({s.source_database for s in self.data_sources})
        return {
            "record_id": self.record_id,
            "scientific_name": self.scientific_name,
            "common_name": self.common_name or "",
            "clade": self.clade.value,
            "order": self.taxonomy.order or "",
            "family": self.taxonomy.family or "",
            "genus": self.taxonomy.genus or "",
            "species": self.taxonomy.species or "",
            "period": self.stratigraphy.geological_period.value,
            "stage": self.stratigraphy.stage or "",
            "age_min_ma": self.stratigraphy.age_min_ma,
            "age_max_ma": self.stratigraphy.age_max_ma,
            "country": self.location.country or "",
            "state_province": self.location.state_province or "",
            "locality": self.location.locality or "",
            "formation": self.location.formation or "",
            "latitude": self.location.latitude,
            "longitude": self.location.longitude,
            "length_meters": self.characteristics.length_meters,
            "height_meters": self.characteristics.height_meters,
            "weight_kg": self.characteristics.weight_kg,
            "diet": self.characteristics.diet or "",
            "locomotion": self.characteristics.locomotion or "",
            "discovery_year": self.discovery_year,
            "discoverer": self.discoverer or "",
            "collections_count": len(self.collections),
            "references_count": len(self.references),
            "valid_name": self.valid_name,
            "data_sources": "; ".join(source_names),
        }


@dataclass
class FossilSite:
    """Information about a fossil site/locality."""

    site_id: str
    site_name: str
    location: GeographicLocation = field(default_factory=GeographicLocation)
    stratigraphy: StratigraphicInfo = field(default_factory=StratigraphicInfo)
    dinosaurs_found: list[str] = field(default_factory=list)
    excavation_history: str | None = None
    references: list[Reference] = field(default_factory=list)
    data_sources: list[DataSource] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "site_id": self.site_id,
            "site_name": self.site_name,
            "location": self.location.to_dict(),
            "stratigraphy": self.stratigraphy.to_dict(),
            "dinosaurs_found": list(self.dinosaurs_found),
            "excavation_history": self.excavation_history,
            "references": [r.to_dict() for r in self.references],
            "data_sources": [s.to_dict() for s in self.data_sources],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FossilSite:
        return cls(
            site_id=str(data.get("site_id") or "unknown"),
            site_name=str(data.get("site_name") or "Unknown"),
            location=GeographicLocation.from_dict(data.get("location")),
            stratigraphy=StratigraphicInfo.from_dict(data.get("stratigraphy")),
            dinosaurs_found=list(data.get("dinosaurs_found") or []),
            excavation_history=data.get("excavation_history"),
            references=[Reference.from_dict(r) for r in (data.get("references") or [])],
            data_sources=[DataSource.from_dict(s) for s in (data.get("data_sources") or [])],
        )


@dataclass
class DinosaurDatabase:
    """The integrated dinosaur database with O(1) scientific-name and genus indexes."""

    dinosaurs: dict[str, Dinosaur] = field(default_factory=dict)
    sites: dict[str, FossilSite] = field(default_factory=dict)
    _name_index: dict[str, str] = field(default_factory=dict, init=False, repr=False)
    _genus_index: dict[str, list[str]] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        self.rebuild_indexes()

    def rebuild_indexes(self) -> None:
        """Rebuild lookup indexes from `self.dinosaurs`."""
        self._name_index.clear()
        self._genus_index.clear()
        for record_id, dino in self.dinosaurs.items():
            self._index_record(record_id, dino)

    def _index_record(self, record_id: str, dino: Dinosaur) -> None:
        norm_name = normalize_name(dino.scientific_name)
        if norm_name and norm_name != "unknown":
            self._name_index[norm_name] = record_id
        norm_genus = normalize_name(dino.taxonomy.genus)
        if norm_genus:
            bucket = self._genus_index.setdefault(norm_genus, [])
            if record_id not in bucket:
                bucket.append(record_id)

    def add_dinosaur(self, dinosaur: Dinosaur) -> None:
        """Add or update a dinosaur record in the database."""
        self.dinosaurs[dinosaur.record_id] = dinosaur
        self._index_record(dinosaur.record_id, dinosaur)

    def remove_dinosaur(self, record_id: str) -> Dinosaur | None:
        """Remove a dinosaur record and update indexes."""
        removed = self.dinosaurs.pop(record_id, None)
        if removed is not None:
            self.rebuild_indexes()
        return removed

    def add_site(self, site: FossilSite) -> None:
        """Add a fossil site to the database."""
        self.sites[site.site_id] = site

    def get_by_name(self, scientific_name: str) -> Dinosaur | None:
        """Find a dinosaur by scientific name (case/whitespace-insensitive, O(1))."""
        norm = normalize_name(scientific_name)
        record_id = self._name_index.get(norm)
        if record_id is not None and record_id in self.dinosaurs:
            return self.dinosaurs[record_id]
        # Fallback in case `self.dinosaurs` was mutated directly
        for dinosaur in self.dinosaurs.values():
            if normalize_name(dinosaur.scientific_name) == norm:
                return dinosaur
        return None

    def get_by_genus(self, genus: str) -> list[Dinosaur]:
        """Get all dinosaurs belonging to a genus (case-insensitive, O(1) bucket)."""
        norm = normalize_name(genus)
        ids = self._genus_index.get(norm, [])
        return [self.dinosaurs[rid] for rid in ids if rid in self.dinosaurs]

    def get_by_period(self, period: GeologicalPeriod) -> list[Dinosaur]:
        """Get all dinosaurs from a specific geological period."""
        return [
            d for d in self.dinosaurs.values() if d.stratigraphy.geological_period == period
        ]

    def get_by_clade(self, clade: DinosaurClade) -> list[Dinosaur]:
        """Get all dinosaurs from a specific clade."""
        return [d for d in self.dinosaurs.values() if d.clade == clade]

    def stats(self) -> dict[str, Any]:
        """Get database statistics."""
        return {
            "total_dinosaurs": len(self.dinosaurs),
            "total_sites": len(self.sites),
            "by_period": {
                period.value: len(self.get_by_period(period)) for period in GeologicalPeriod
            },
            "by_clade": {
                clade.value: len(self.get_by_clade(clade)) for clade in DinosaurClade
            },
        }
