"""
Data Source Adapters.

Transforms raw records from individual paleontology databases (both local JSON
files and live PBDB / GBIF API responses) into the unified Dinosaur schema.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from dinosaur_combined.schema import (
    DataSource,
    Dinosaur,
    DinosaurClade,
    GeographicLocation,
    GeologicalPeriod,
    MuseumCollection,
    PhysicalCharacteristics,
    Reference,
    StratigraphicInfo,
    TaxonomicClassification,
)

# PBDB placeholder sentinels to treat as missing values
_PBDB_PLACEHOLDERS = {
    "no_order_specified",
    "no_family_specified",
    "no_class_specified",
    "no_phylum_specified",
    "no_genus_specified",
}

# Stage / epoch keywords -> GeologicalPeriod for real PBDB & GBIF intervals
_STAGE_TO_PERIOD: dict[str, GeologicalPeriod] = {
    # Triassic
    "triassic": GeologicalPeriod.TRIASSIC,
    "induan": GeologicalPeriod.TRIASSIC,
    "olenekian": GeologicalPeriod.TRIASSIC,
    "anisian": GeologicalPeriod.TRIASSIC,
    "ladinian": GeologicalPeriod.TRIASSIC,
    "carnian": GeologicalPeriod.TRIASSIC,
    "norian": GeologicalPeriod.TRIASSIC,
    "rhaetian": GeologicalPeriod.TRIASSIC,
    # Jurassic
    "jurassic": GeologicalPeriod.JURASSIC,
    "hettangian": GeologicalPeriod.JURASSIC,
    "sinemurian": GeologicalPeriod.JURASSIC,
    "pliensbachian": GeologicalPeriod.JURASSIC,
    "toarcian": GeologicalPeriod.JURASSIC,
    "aalenian": GeologicalPeriod.JURASSIC,
    "bajocian": GeologicalPeriod.JURASSIC,
    "bathonian": GeologicalPeriod.JURASSIC,
    "callovian": GeologicalPeriod.JURASSIC,
    "oxfordian": GeologicalPeriod.JURASSIC,
    "kimmeridgian": GeologicalPeriod.JURASSIC,
    "tithonian": GeologicalPeriod.JURASSIC,
    # Cretaceous
    "cretaceous": GeologicalPeriod.CRETACEOUS,
    "berriasian": GeologicalPeriod.CRETACEOUS,
    "valanginian": GeologicalPeriod.CRETACEOUS,
    "hauterivian": GeologicalPeriod.CRETACEOUS,
    "barremian": GeologicalPeriod.CRETACEOUS,
    "aptian": GeologicalPeriod.CRETACEOUS,
    "albian": GeologicalPeriod.CRETACEOUS,
    "cenomanian": GeologicalPeriod.CRETACEOUS,
    "turonian": GeologicalPeriod.CRETACEOUS,
    "coniacian": GeologicalPeriod.CRETACEOUS,
    "santonian": GeologicalPeriod.CRETACEOUS,
    "campanian": GeologicalPeriod.CRETACEOUS,
    "maastrichtian": GeologicalPeriod.CRETACEOUS,
}

# Common dinosaur families -> clade fallback when PBDB leaves `order` unspecified
_FAMILY_CLADE_HINTS: dict[str, DinosaurClade] = {
    # Theropoda
    "tyrannosauridae": DinosaurClade.THEROPODA,
    "dromaeosauridae": DinosaurClade.THEROPODA,
    "troodontidae": DinosaurClade.THEROPODA,
    "allosauridae": DinosaurClade.THEROPODA,
    "spinosauridae": DinosaurClade.THEROPODA,
    "carcharodontosauridae": DinosaurClade.THEROPODA,
    "abelisauridae": DinosaurClade.THEROPODA,
    "ceratosauridae": DinosaurClade.THEROPODA,
    "coelophysidae": DinosaurClade.THEROPODA,
    "compsognathidae": DinosaurClade.THEROPODA,
    "ornithomimidae": DinosaurClade.THEROPODA,
    "oviraptoridae": DinosaurClade.THEROPODA,
    "therizinosauridae": DinosaurClade.THEROPODA,
    "megalosauridae": DinosaurClade.THEROPODA,
    "herrerasauridae": DinosaurClade.THEROPODA,
    # Sauropodomorpha
    "diplodocidae": DinosaurClade.SAUROPODOMORPHA,
    "brachiosauridae": DinosaurClade.SAUROPODOMORPHA,
    "camarasauridae": DinosaurClade.SAUROPODOMORPHA,
    "titanosauridae": DinosaurClade.SAUROPODOMORPHA,
    "saltasauridae": DinosaurClade.SAUROPODOMORPHA,
    "nemegtosauridae": DinosaurClade.SAUROPODOMORPHA,
    "rebbachisauridae": DinosaurClade.SAUROPODOMORPHA,
    "dicraeosauridae": DinosaurClade.SAUROPODOMORPHA,
    "mamenchisauridae": DinosaurClade.SAUROPODOMORPHA,
    "cetiosauridae": DinosaurClade.SAUROPODOMORPHA,
    "plateosauridae": DinosaurClade.SAUROPODOMORPHA,
    "massospondylidae": DinosaurClade.SAUROPODOMORPHA,
    # Ornithischia
    "ceratopsidae": DinosaurClade.ORNITHISCHIA,
    "protoceratopsidae": DinosaurClade.ORNITHISCHIA,
    "hadrosauridae": DinosaurClade.ORNITHISCHIA,
    "iguanodontidae": DinosaurClade.ORNITHISCHIA,
    "stegosauridae": DinosaurClade.ORNITHISCHIA,
    "ankylosauridae": DinosaurClade.ORNITHISCHIA,
    "nodosauridae": DinosaurClade.ORNITHISCHIA,
    "pachycephalosauridae": DinosaurClade.ORNITHISCHIA,
    "hypsilophodontidae": DinosaurClade.ORNITHISCHIA,
    "heterodontosauridae": DinosaurClade.ORNITHISCHIA,
    "chaoyangsauridae": DinosaurClade.ORNITHISCHIA,
    "psittacosauridae": DinosaurClade.ORNITHISCHIA,
    "rhabdodontidae": DinosaurClade.ORNITHISCHIA,
    "thescelosauridae": DinosaurClade.ORNITHISCHIA,
}


def _clean_str(value: Any, *, ignore_pbdb_placeholders: bool = False) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if ignore_pbdb_placeholders and text.lower() in _PBDB_PLACEHOLDERS:
        return None
    return text


def _safe_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def infer_geological_period(
    interval: str | None = None,
    age_min_ma: float | None = None,
    age_max_ma: float | None = None,
) -> GeologicalPeriod:
    """Infer Mesozoic GeologicalPeriod from interval/stage name or Ma age range."""
    if interval:
        lower = interval.strip().lower()
        for token, period in _STAGE_TO_PERIOD.items():
            if token in lower:
                return period

    ages = [a for a in (age_min_ma, age_max_ma) if a is not None]
    if ages:
        mid = sum(ages) / len(ages)
        if 201.4 <= mid <= 252.0:
            return GeologicalPeriod.TRIASSIC
        if 145.0 <= mid < 201.4:
            return GeologicalPeriod.JURASSIC
        if 66.0 <= mid < 145.0:
            return GeologicalPeriod.CRETACEOUS

    return GeologicalPeriod.UNKNOWN


def infer_clade(
    *,
    clade_hint: str | None = None,
    order: str | None = None,
    class_name: str | None = None,
    family: str | None = None,
) -> DinosaurClade:
    """Infer DinosaurClade from explicit hint, order/class strings, or family."""
    for candidate in (clade_hint, order, class_name):
        if not candidate:
            continue
        low = candidate.strip().lower()
        if "theropod" in low:
            return DinosaurClade.THEROPODA
        if "sauropod" in low:
            return DinosaurClade.SAUROPODOMORPHA
        if "ornithisch" in low or "ceratops" in low or "ornithopod" in low or "thyreophor" in low:
            return DinosaurClade.ORNITHISCHIA

    if family:
        mapped = _FAMILY_CLADE_HINTS.get(family.strip().lower())
        if mapped is not None:
            return mapped

    return DinosaurClade.UNKNOWN


def _split_binomial(
    name: str | None, genus: str | None, species: str | None
) -> tuple[str | None, str | None, str]:
    """Resolve (genus, species_epithet, scientific_name) cleanly."""
    clean_genus = _clean_str(genus)
    clean_species = _clean_str(species)
    clean_name = _clean_str(name)

    # Handle GBIF-style species field containing full binomial ("Tyrannosaurus rex")
    if clean_species and " " in clean_species:
        parts = clean_species.split()
        if not clean_genus:
            clean_genus = parts[0]
        if len(parts) >= 2 and parts[0].lower() == (clean_genus or "").lower():
            clean_species = parts[1]

    if clean_name and (not clean_genus or not clean_species):
        # Strip authorship / qualifiers where appropriate (keep first 2 tokens if binomial)
        tokens = [
            t
            for t in clean_name.replace("(", " ").replace(")", " ").split()
            if t.lower() not in {"cf.", "aff.", "sp.", "indet.", "n.", "gen.", "nov."}
        ]
        if tokens and not clean_genus and tokens[0][0].isupper():
            clean_genus = tokens[0]
        if (
            len(tokens) >= 2
            and not clean_species
            and tokens[1][0].islower()
            and tokens[1].isalpha()
        ):
            clean_species = tokens[1]

    if clean_genus and clean_species:
        sci_name = f"{clean_genus} {clean_species}"
    elif clean_genus:
        sci_name = clean_genus
    elif clean_name:
        sci_name = clean_name
    else:
        sci_name = "Unknown"

    return clean_genus, clean_species, sci_name


class BaseAdapter:
    """Base class for all data source adapters."""

    def __init__(self, source_name: str):
        self.source_name = source_name

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        """Parse a raw source record into the unified Dinosaur schema."""
        raise NotImplementedError

    def create_data_source(
        self, source_id: str | None = None, url: str | None = None
    ) -> DataSource:
        """Create a provenance DataSource entry for this adapter."""
        return DataSource(
            source_database=self.source_name,
            source_id=source_id,
            last_updated=datetime.now(),
            url=url,
        )


class PBDBAdapter(BaseAdapter):
    """
    Adapter for The Paleobiology Database (PBDB).

    Supports both hand-crafted local JSON records and live PBDB v1.2 API
    responses (`occs/list.json` and `taxa/list.json` with `vocab=pbdb`).
    """

    def __init__(self):
        super().__init__("Paleobiology Database (PBDB)")

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        raw_class = _clean_str(record.get("class"), ignore_pbdb_placeholders=True)
        order = _clean_str(record.get("order"), ignore_pbdb_placeholders=True)
        family = _clean_str(record.get("family"), ignore_pbdb_placeholders=True)
        raw_genus = _clean_str(record.get("genus"), ignore_pbdb_placeholders=True)
        raw_species = _clean_str(record.get("species"), ignore_pbdb_placeholders=True)
        raw_name = _clean_str(
            record.get("accepted_name")
            or record.get("taxon_name")
            or record.get("identified_name")
        )

        genus, species, scientific_name = _split_binomial(raw_name, raw_genus, raw_species)

        taxonomy = TaxonomicClassification(
            class_name=raw_class or "Reptilia",
            order=order,
            family=family,
            genus=genus,
            species=species,
        )

        location = GeographicLocation(
            country=_clean_str(record.get("cc") or record.get("country")),
            state_province=_clean_str(record.get("state")),
            locality=_clean_str(record.get("locality") or record.get("collection_name")),
            formation=_clean_str(record.get("formation")),
            latitude=_safe_float(record.get("lat")),
            longitude=_safe_float(record.get("lng")),
        )

        # PBDB convention: max_ma = older (larger), min_ma = younger (smaller)
        # Taxa endpoint uses firstapp_max_ma / lastapp_min_ma
        age_max_ma = _safe_float(
            record.get("max_ma")
            if record.get("max_ma") is not None
            else record.get("firstapp_max_ma")
        )
        age_min_ma = _safe_float(
            record.get("min_ma")
            if record.get("min_ma") is not None
            else record.get("lastapp_min_ma")
        )
        interval = _clean_str(record.get("interval") or record.get("early_interval"))
        period = infer_geological_period(
            interval=interval, age_min_ma=age_min_ma, age_max_ma=age_max_ma
        )
        stage = (
            interval
            if interval and interval.lower() not in {"triassic", "jurassic", "cretaceous"}
            else None
        )

        stratigraphy = StratigraphicInfo(
            geological_period=period,
            stage=stage,
            age_min_ma=age_min_ma,
            age_max_ma=age_max_ma,
            formation_name=_clean_str(record.get("formation")),
        )

        clade = infer_clade(
            clade_hint=_clean_str(record.get("clade")),
            order=order,
            class_name=raw_class,
            family=family,
        )

        characteristics = PhysicalCharacteristics(
            diet=_clean_str(record.get("diet")),
            locomotion=_clean_str(record.get("life_habit")),
        )

        raw_id = (
            record.get("occurrence_no")
            or record.get("oid")
            or record.get("taxon_no")
            or record.get("accepted_no")
        )
        source_id = str(raw_id) if raw_id is not None else None
        taxon_no = record.get("accepted_no") or record.get("taxon_no")
        url = (
            f"https://paleobiodb.org/classic/basicTaxonInfo?taxon_no={taxon_no}"
            if taxon_no
            else None
        )

        dinosaur = Dinosaur(
            record_id=f"pbdb_{source_id or scientific_name.lower().replace(' ', '_')}",
            scientific_name=scientific_name,
            taxonomy=taxonomy,
            location=location,
            stratigraphy=stratigraphy,
            characteristics=characteristics,
            clade=clade,
            data_sources=[self.create_data_source(source_id=source_id, url=url)],
        )

        if record.get("reference_no"):
            dinosaur.references.append(
                Reference(
                    reference_id=str(record["reference_no"]),
                    authors=_clean_str(record.get("ref_author")),
                    year=_safe_int(record.get("ref_pubyr")),
                )
            )

        return dinosaur


class GBIFAdapter(BaseAdapter):
    """
    Adapter for GBIF fossil specimen occurrences (`api.gbif.org/v1/occurrence/search`).

    Aggregates specimen records from major natural history museums including
    AMNH, NHM London, Yale Peabody Museum (YPM), Smithsonian (USNM), and more.
    """

    def __init__(self):
        super().__init__("GBIF Fossil Specimens")

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        order = _clean_str(record.get("order"))
        family = _clean_str(record.get("family"))
        genus, species, scientific_name = _split_binomial(
            _clean_str(record.get("species") or record.get("scientificName")),
            _clean_str(record.get("genus")),
            _clean_str(record.get("specificEpithet") or record.get("species")),
        )

        taxonomy = TaxonomicClassification(
            kingdom=_clean_str(record.get("kingdom")) or "Animalia",
            phylum=_clean_str(record.get("phylum")) or "Chordata",
            class_name=_clean_str(record.get("class")) or "Reptilia",
            order=order,
            family=family,
            genus=genus,
            species=species,
        )

        location = GeographicLocation(
            country=_clean_str(record.get("countryCode") or record.get("country")),
            state_province=_clean_str(record.get("stateProvince")),
            locality=_clean_str(record.get("locality")),
            formation=_clean_str(record.get("formation")),
            latitude=_safe_float(record.get("decimalLatitude")),
            longitude=_safe_float(record.get("decimalLongitude")),
            elevation=_safe_float(record.get("elevation")),
        )

        period_text = _clean_str(
            record.get("earliestPeriodOrLowestSystem")
            or record.get("latestPeriodOrHighestSystem")
        )
        stage_text = _clean_str(
            record.get("earliestAgeOrLowestStage")
            or record.get("latestAgeOrHighestStage")
        )
        stratigraphy = StratigraphicInfo(
            geological_period=infer_geological_period(interval=period_text or stage_text),
            epoch=_clean_str(record.get("earliestEpochOrLowestSeries")),
            stage=stage_text,
            formation_name=_clean_str(record.get("formation")),
            member_name=_clean_str(record.get("member")),
        )

        clade = infer_clade(
            clade_hint=_clean_str(record.get("clade")),
            order=order,
            class_name=_clean_str(record.get("class")),
            family=family,
        )

        collections: list[MuseumCollection] = []
        institution = _clean_str(record.get("institutionCode") or record.get("institutionName"))
        catalog_number = _clean_str(record.get("catalogNumber"))
        if institution or catalog_number:
            type_status = (_clean_str(record.get("typeStatus")) or "").lower()
            collections.append(
                MuseumCollection(
                    institution=institution,
                    collection_code=_clean_str(record.get("collectionCode")),
                    catalog_number=catalog_number,
                    holotype="holotype" in type_status,
                )
            )

        images: list[str] = []
        for item in record.get("media") or []:
            if isinstance(item, dict):
                img_url = _clean_str(item.get("identifier"))
                if img_url:
                    images.append(img_url)

        gbif_key = record.get("key") or record.get("gbifID")
        source_id = str(gbif_key) if gbif_key is not None else None
        url = f"https://www.gbif.org/occurrence/{source_id}" if source_id else None

        return Dinosaur(
            record_id=f"gbif_{source_id or scientific_name.lower().replace(' ', '_')}",
            scientific_name=scientific_name,
            taxonomy=taxonomy,
            location=location,
            stratigraphy=stratigraphy,
            clade=clade,
            collections=collections,
            images=images,
            data_sources=[self.create_data_source(source_id=source_id, url=url)],
        )


class AMNHAdapter(BaseAdapter):
    """Adapter for American Museum of Natural History collection records."""

    def __init__(self):
        super().__init__("American Museum of Natural History")

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        order = _clean_str(record.get("order"))
        family = _clean_str(record.get("family"))
        genus, species, scientific_name = _split_binomial(
            _clean_str(record.get("scientific_name")),
            _clean_str(record.get("genus")),
            _clean_str(record.get("species")),
        )

        taxonomy = TaxonomicClassification(
            order=order,
            family=family,
            genus=genus,
            species=species,
        )

        type_status = (_clean_str(record.get("type_status")) or "").lower()
        collection = MuseumCollection(
            institution="American Museum of Natural History",
            collection_code=_clean_str(record.get("collection")),
            catalog_number=_clean_str(record.get("catalog_number")),
            holotype=type_status == "holotype",
        )

        location = GeographicLocation(
            country=_clean_str(record.get("country")),
            state_province=_clean_str(record.get("state_province")),
            locality=_clean_str(record.get("locality")),
            formation=_clean_str(record.get("formation")),
        )

        clade = infer_clade(
            clade_hint=_clean_str(record.get("clade")),
            order=order,
            family=family,
        )

        raw_id = record.get("catalog_number") or record.get("specimen_id")
        cat_num = _clean_str(record.get("catalog_number"))
        url = (
            f"https://www.amnh.org/research/paleontology/collections/search/{cat_num}"
            if cat_num
            else None
        )

        return Dinosaur(
            record_id=f"amnh_{raw_id or scientific_name.lower().replace(' ', '_')}",
            scientific_name=scientific_name,
            taxonomy=taxonomy,
            clade=clade,
            location=location,
            collections=[collection],
            images=list(record.get("images") or []),
            data_sources=[
                self.create_data_source(
                    source_id=_clean_str(record.get("specimen_id") or cat_num),
                    url=url,
                )
            ],
        )


class DinoDataAdapter(BaseAdapter):
    """Adapter for DinoData records."""

    def __init__(self):
        super().__init__("DinoData")

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        order = _clean_str(record.get("order"))
        family = _clean_str(record.get("family"))
        genus, species, scientific_name = _split_binomial(
            _clean_str(record.get("scientific_name")),
            _clean_str(record.get("genus")),
            _clean_str(record.get("species")),
        )

        taxonomy = TaxonomicClassification(
            order=order,
            family=family,
            genus=genus,
            species=species,
        )

        characteristics = PhysicalCharacteristics(
            length_meters=_safe_float(record.get("length_m")),
            height_meters=_safe_float(record.get("height_m")),
            weight_kg=_safe_float(record.get("weight_kg")),
            diet=_clean_str(record.get("diet")),
            locomotion=_clean_str(record.get("locomotion")),
        )

        location = GeographicLocation(
            country=_clean_str(record.get("country")),
            state_province=_clean_str(record.get("state_province")),
            locality=_clean_str(record.get("locality")),
            formation=_clean_str(record.get("formation")),
        )

        stratigraphy = StratigraphicInfo(
            geological_period=infer_geological_period(interval=_clean_str(record.get("period"))),
            formation_name=_clean_str(record.get("formation")),
        )

        clade = infer_clade(
            clade_hint=_clean_str(record.get("clade")),
            order=order,
            family=family,
        )

        source_id = _clean_str(record.get("id"))
        return Dinosaur(
            record_id=f"dinodata_{source_id or scientific_name.lower().replace(' ', '_')}",
            scientific_name=scientific_name,
            common_name=_clean_str(record.get("common_name")),
            taxonomy=taxonomy,
            characteristics=characteristics,
            location=location,
            stratigraphy=stratigraphy,
            clade=clade,
            discovery_year=_safe_int(record.get("discovery_year")),
            discoverer=_clean_str(record.get("discoverer")),
            etymology=_clean_str(record.get("etymology")),
            description=_clean_str(record.get("description")),
            data_sources=[self.create_data_source(source_id=source_id)],
        )


class NHMLondonAdapter(BaseAdapter):
    """Adapter for Natural History Museum London Dino Directory."""

    def __init__(self):
        super().__init__("Natural History Museum London")

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        order = _clean_str(record.get("order"))
        family = _clean_str(record.get("family"))
        genus, species, scientific_name = _split_binomial(
            _clean_str(record.get("scientific_name")),
            _clean_str(record.get("genus")),
            _clean_str(record.get("species")),
        )

        taxonomy = TaxonomicClassification(
            order=order,
            family=family,
            genus=genus,
            species=species,
        )

        stratigraphy = StratigraphicInfo(
            geological_period=infer_geological_period(interval=_clean_str(record.get("period")))
        )

        location = GeographicLocation(country=_clean_str(record.get("country")))
        clade = infer_clade(
            clade_hint=_clean_str(record.get("clade")),
            order=order,
            family=family,
        )

        source_id = _clean_str(record.get("id"))
        return Dinosaur(
            record_id=f"nhm_{source_id or scientific_name.lower().replace(' ', '_')}",
            scientific_name=scientific_name,
            common_name=_clean_str(record.get("common_name")),
            taxonomy=taxonomy,
            clade=clade,
            location=location,
            stratigraphy=stratigraphy,
            description=_clean_str(record.get("description")),
            images=list(record.get("images") or []),
            data_sources=[
                self.create_data_source(source_id=source_id, url=_clean_str(record.get("url")))
            ],
        )


class DinoAnimalsAdapter(BaseAdapter):
    """Adapter for DinoAnimals Complete Dinosaur Database."""

    def __init__(self):
        super().__init__("DinoAnimals Complete Database")

    def parse_record(self, record: dict[str, Any]) -> Dinosaur | None:
        order = _clean_str(record.get("order"))
        family = _clean_str(record.get("family"))
        genus, species, scientific_name = _split_binomial(
            _clean_str(record.get("scientific_name")),
            _clean_str(record.get("genus")),
            _clean_str(record.get("species")),
        )

        taxonomy = TaxonomicClassification(
            order=order,
            family=family,
            genus=genus,
            species=species,
        )

        characteristics = PhysicalCharacteristics(
            length_meters=_safe_float(record.get("length")),
            weight_kg=_safe_float(record.get("weight")),
            diet=_clean_str(record.get("diet")),
        )

        stratigraphy = StratigraphicInfo(
            geological_period=infer_geological_period(interval=_clean_str(record.get("period")))
        )

        clade = infer_clade(
            clade_hint=_clean_str(record.get("clade")),
            order=order,
            family=family,
        )

        source_id = _clean_str(record.get("id"))
        return Dinosaur(
            record_id=f"dinoanimals_{source_id or scientific_name.lower().replace(' ', '_')}",
            scientific_name=scientific_name,
            taxonomy=taxonomy,
            clade=clade,
            characteristics=characteristics,
            stratigraphy=stratigraphy,
            valid_name=bool(record.get("valid", True)),
            accepted_name=_clean_str(record.get("accepted_name")),
            data_sources=[self.create_data_source(source_id=source_id)],
        )


class AdapterFactory:
    """Factory for creating source-specific adapters."""

    _canonical_sources: dict[str, type[BaseAdapter]] = {
        "pbdb": PBDBAdapter,
        "gbif": GBIFAdapter,
        "amnh": AMNHAdapter,
        "dinodata": DinoDataAdapter,
        "nhm": NHMLondonAdapter,
        "dinoanimals": DinoAnimalsAdapter,
    }

    _aliases: dict[str, str] = {
        "paleobiology_database": "pbdb",
        "gbif_fossils": "gbif",
        "american_museum": "amnh",
        "natural_history_museum": "nhm",
    }

    @classmethod
    def get_adapter(cls, source: str) -> BaseAdapter:
        """Get an adapter instance for a data source name or alias."""
        source_key = source.strip().lower().replace(" ", "_").replace("-", "_")
        canonical = cls._aliases.get(source_key, source_key)
        adapter_class = cls._canonical_sources.get(canonical)
        if adapter_class is None:
            valid = ", ".join(sorted(cls._canonical_sources))
            raise ValueError(f"No adapter found for source '{source}'. Available: {valid}")
        return adapter_class()

    @classmethod
    def list_sources(cls) -> list[str]:
        """List all canonical data source codes."""
        return sorted(cls._canonical_sources.keys())
