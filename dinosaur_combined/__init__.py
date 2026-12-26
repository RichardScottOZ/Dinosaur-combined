"""Dinosaur-combined: multi-source dinosaur paleontology integration package."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import re

from dinosaur_combined.adapters import (
    AdapterFactory,
    AMNHAdapter,
    BaseAdapter,
    DinoAnimalsAdapter,
    DinoDataAdapter,
    GBIFAdapter,
    NHMLondonAdapter,
    PBDBAdapter,
)
from dinosaur_combined.fetchers import GBIFFetcher, PBDBFetcher
from dinosaur_combined.integrator import DataIntegrator, create_sample_data
from dinosaur_combined.schema import (
    DataSource,
    Dinosaur,
    DinosaurClade,
    DinosaurDatabase,
    FossilQuality,
    FossilSite,
    GeographicLocation,
    GeologicalPeriod,
    MuseumCollection,
    PhysicalCharacteristics,
    Reference,
    StratigraphicInfo,
    TaxonomicClassification,
)

__all__ = [
    "AMNHAdapter",
    "AdapterFactory",
    "BaseAdapter",
    "DataIntegrator",
    "DataSource",
    "DinoAnimalsAdapter",
    "DinoDataAdapter",
    "Dinosaur",
    "DinosaurClade",
    "DinosaurDatabase",
    "FossilQuality",
    "FossilSite",
    "GBIFAdapter",
    "GBIFFetcher",
    "GeographicLocation",
    "GeologicalPeriod",
    "MuseumCollection",
    "NHMLondonAdapter",
    "PBDBAdapter",
    "PBDBFetcher",
    "PhysicalCharacteristics",
    "Reference",
    "StratigraphicInfo",
    "TaxonomicClassification",
    "__version__",
    "create_sample_data",
]

try:
    __version__ = version("dinosaur-combined")
except PackageNotFoundError:
    _pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    _match = (
        re.search(r'^version = "([^"]+)"$', _pyproject.read_text(encoding="utf-8"), re.MULTILINE)
        if _pyproject.exists()
        else None
    )
    __version__ = _match.group(1) if _match else "0.0.0"
