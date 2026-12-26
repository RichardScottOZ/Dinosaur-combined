"""Command-line interface for the Dinosaur Database Integration System."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from dinosaur_combined.fetchers import GBIFFetcher, PBDBFetcher
from dinosaur_combined.integrator import DataIntegrator, create_sample_data
from dinosaur_combined.schema import DinosaurClade, GeologicalPeriod


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dinosaur-cli",
        description=(
            "Dinosaur Database Integration System — fetch, merge, query, and export "
            "dinosaur paleontology archives."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Fetch live data command
    fetch_parser = subparsers.add_parser(
        "fetch", help="Fetch live dinosaur data from PBDB or GBIF"
    )
    fetch_parser.add_argument(
        "source",
        choices=["pbdb", "gbif"],
        help="Live API source to query",
    )
    fetch_parser.add_argument(
        "--taxon",
        default="Dinosauria^Aves",
        help="Taxon to query (PBDB default: 'Dinosauria^Aves'; GBIF e.g. 'Tyrannosaurus rex')",
    )
    fetch_parser.add_argument(
        "--mode",
        choices=["taxa", "occurrences"],
        default="taxa",
        help="PBDB query mode: species taxa list or fossil occurrences (default: taxa)",
    )
    fetch_parser.add_argument(
        "--all-clades",
        action="store_true",
        help="PBDB only: fetch Theropoda^Aves, Sauropodomorpha, and Ornithischia with clade tags",
    )
    fetch_parser.add_argument(
        "--institution",
        help="GBIF only: filter museum specimens by institution code (e.g., AMNH, YPM, USNM)",
    )
    fetch_parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum records to fetch (or per clade with --all-clades; default: 100)",
    )
    fetch_parser.add_argument(
        "--database",
        "-d",
        help="Optional existing database JSON to load and merge fetched records into",
    )
    fetch_parser.add_argument(
        "--output",
        "-o",
        default="dinosaur_database.json",
        help="Output JSON database path (default: dinosaur_database.json)",
    )

    # Import command
    import_parser = subparsers.add_parser("import", help="Import records from a local JSON file")
    import_parser.add_argument(
        "source", help="Data source code (pbdb, gbif, amnh, dinodata, nhm, dinoanimals)"
    )
    import_parser.add_argument("file", help="Input JSON file with records")
    import_parser.add_argument(
        "--database",
        "-d",
        help="Optional existing integrated database JSON to merge into",
    )
    import_parser.add_argument(
        "--output",
        "-o",
        default="dinosaur_database.json",
        help="Output file for integrated database (default: dinosaur_database.json)",
    )

    # Export command
    export_parser = subparsers.add_parser("export", help="Export an integrated database to JSON or CSV")
    export_parser.add_argument("output", help="Output file path")
    export_parser.add_argument(
        "--database",
        "-d",
        default="dinosaur_database.json",
        help="Input database JSON file (default: dinosaur_database.json)",
    )
    export_parser.add_argument(
        "--format",
        choices=["json", "csv"],
        help="Output format (inferred from file extension if omitted)",
    )

    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show database statistics")
    stats_parser.add_argument(
        "--database",
        "-d",
        default="dinosaur_database.json",
        help="Database file to analyze (default: dinosaur_database.json)",
    )

    # Query command
    query_parser = subparsers.add_parser("query", help="Query the database")
    query_parser.add_argument("--name", help="Substring search on scientific name")
    query_parser.add_argument("--genus", help="Exact match on genus")
    query_parser.add_argument(
        "--period",
        choices=["triassic", "jurassic", "cretaceous"],
        help="Filter by geological period",
    )
    query_parser.add_argument(
        "--clade",
        choices=["theropoda", "sauropodomorpha", "ornithischia"],
        help="Filter by dinosaur clade",
    )
    query_parser.add_argument("--country", help="Filter by country name or code")
    query_parser.add_argument("--source", help="Filter by source database substring")
    query_parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum matching results to display (default: 20)",
    )
    query_parser.add_argument(
        "--database",
        "-d",
        default="dinosaur_database.json",
        help="Database file to query (default: dinosaur_database.json)",
    )

    # Sources command
    subparsers.add_parser("sources", help="List available data sources and live fetchers")

    # Sample command
    sample_parser = subparsers.add_parser("sample", help="Generate sample database")
    sample_parser.add_argument(
        "--output",
        "-o",
        default="sample_database.json",
        help="Output JSON file (default: sample_database.json)",
    )

    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate database records")
    validate_parser.add_argument(
        "--database",
        "-d",
        default="dinosaur_database.json",
        help="Database file to validate (default: dinosaur_database.json)",
    )

    return parser


def _load_integrator(database_path: str | None) -> DataIntegrator:
    integrator = DataIntegrator()
    if database_path and Path(database_path).exists():
        loaded = integrator.import_from_json(database_path)
        print(f"Loaded {loaded} existing records from {database_path}")
    return integrator


def handle_fetch(args: argparse.Namespace) -> int:
    """Fetch live records from PBDB or GBIF and integrate them."""
    try:
        integrator = _load_integrator(args.database)

        if args.source == "pbdb":
            fetcher = PBDBFetcher()
            if args.all_clades:
                print(
                    f"Fetching PBDB {args.mode} across Theropoda^Aves, "
                    f"Sauropodomorpha, and Ornithischia (limit={args.limit}/clade)..."
                )
                records = fetcher.fetch_all_clades(
                    mode=args.mode, limit_per_clade=args.limit
                )
            elif args.mode == "occurrences":
                print(f"Fetching PBDB occurrences for '{args.taxon}' (limit={args.limit})...")
                records = fetcher.fetch_occurrences(taxon=args.taxon, limit=args.limit)
            else:
                print(f"Fetching PBDB taxa for '{args.taxon}' (limit={args.limit})...")
                records = fetcher.fetch_taxa(taxon=args.taxon, limit=args.limit)
        else:
            fetcher = GBIFFetcher()
            taxon_name = None if args.taxon == "Dinosauria^Aves" else args.taxon
            if not taxon_name and not args.institution:
                taxon_name = "Tyrannosaurus rex"
            print(
                f"Fetching GBIF fossil specimens (taxon={taxon_name or 'any'}, "
                f"institution={args.institution or 'any'}, limit={args.limit})..."
            )
            records = fetcher.fetch_fossil_specimens(
                taxon_name=taxon_name,
                institution_code=args.institution,
                limit=args.limit,
            )

        count = integrator.add_records_from_source(args.source, records)
        integrator.export_to_json(args.output)

        stats = integrator.get_statistics()
        print(f"Fetched and processed {count} records from {args.source}")
        print(f"Saved integrated database to {args.output}")
        print(f"  Unique taxa: {stats['unique_species']}")
        print(f"  Merged duplicates: {stats['total_merged_records']}")
        print(f"  By period: {stats['by_period']}")
        print(f"  By clade: {stats['by_clade']}")
        return 0
    except Exception as exc:
        print(f"Error fetching live data from {args.source}: {exc}")
        return 1


def handle_import(args: argparse.Namespace) -> int:
    """Import records from a local JSON file, optionally merging into an existing DB."""
    print(f"Importing from {args.source}...")
    try:
        integrator = _load_integrator(args.database)

        with Path(args.file).open("r", encoding="utf-8") as fh:
            records = json.load(fh)
        if not isinstance(records, list):
            records = [records]

        count = integrator.add_records_from_source(args.source, records)
        print(f"Successfully imported {count} records from {args.source}")

        integrator.export_to_json(args.output)
        print(f"Database exported to {args.output}")

        stats = integrator.get_statistics()
        print("\nDatabase Statistics:")
        print(f"  Total dinosaurs: {stats['unique_species']}")
        print(f"  Merged records: {stats['total_merged_records']}")
        print(f"  By period: {stats['by_period']}")
        print(f"  By clade: {stats['by_clade']}")
        return 0
    except Exception as exc:
        print(f"Error importing data: {exc}")
        return 1


def handle_export(args: argparse.Namespace) -> int:
    """Export an integrated database to JSON or CSV."""
    try:
        integrator = DataIntegrator()
        loaded = integrator.import_from_json(args.database)
        out_path = Path(args.output)
        fmt = args.format or ("csv" if out_path.suffix.lower() == ".csv" else "json")

        if fmt == "csv":
            integrator.export_to_csv(out_path)
        else:
            integrator.export_to_json(out_path)

        print(f"Exported {loaded} dinosaurs to {out_path} ({fmt.upper()})")
        return 0
    except FileNotFoundError:
        print(f"Error: Database file '{args.database}' not found")
        return 1
    except Exception as exc:
        print(f"Error exporting database: {exc}")
        return 1


def handle_stats(args: argparse.Namespace) -> int:
    """Show database statistics."""
    try:
        integrator = DataIntegrator()
        integrator.import_from_json(args.database)
        stats = integrator.get_statistics()

        print("=" * 60)
        print("DINOSAUR DATABASE STATISTICS")
        print("=" * 60)
        print(f"\nTotal Unique Taxa: {stats['unique_species']}")
        print(f"Total Merged Duplicates: {stats['total_merged_records']}")
        print(f"Total Sites: {stats['total_sites']}")

        print("\nRecords by Source:")
        for source, count in sorted(stats["records_by_source"].items()):
            print(f"  - {source}: {count}")

        print("\nBy Geological Period:")
        for period, count in stats["by_period"].items():
            if count > 0:
                print(f"  {period}: {count}")

        print("\nBy Clade:")
        for clade, count in stats["by_clade"].items():
            if count > 0:
                print(f"  {clade}: {count}")

        return 0
    except FileNotFoundError:
        print(f"Error: Database file '{args.database}' not found")
        return 1
    except Exception as exc:
        print(f"Error reading database: {exc}")
        return 1


def handle_query(args: argparse.Namespace) -> int:
    """Query the integrated database."""
    try:
        integrator = DataIntegrator()
        integrator.import_from_json(args.database)
        results = list(integrator.database.dinosaurs.values())

        if args.name:
            needle = args.name.lower()
            results = [d for d in results if needle in d.scientific_name.lower()]

        if args.genus:
            genus_needle = args.genus.lower()
            results = [
                d
                for d in results
                if (d.taxonomy.genus or "").lower() == genus_needle
            ]

        if args.period:
            period_enum = GeologicalPeriod.from_value(args.period)
            results = [d for d in results if d.stratigraphy.geological_period == period_enum]

        if args.clade:
            clade_enum = DinosaurClade.from_value(args.clade)
            results = [d for d in results if d.clade == clade_enum]

        if args.country:
            country_needle = args.country.lower()
            results = [
                d
                for d in results
                if country_needle in (d.location.country or "").lower()
            ]

        if args.source:
            src_needle = args.source.lower()
            results = [
                d
                for d in results
                if any(src_needle in s.source_database.lower() for s in d.data_sources)
            ]

        print(f"\nFound {len(results)} results:\n")
        for dino in results[: args.limit]:
            print(dino.scientific_name)
            print(f"  Clade: {dino.clade.value}")
            print(f"  Period: {dino.stratigraphy.geological_period.value}")
            if dino.stratigraphy.age_min_ma is not None and dino.stratigraphy.age_max_ma is not None:
                print(
                    f"  Age: {dino.stratigraphy.age_min_ma:g}–{dino.stratigraphy.age_max_ma:g} Ma"
                )
            print(f"  Location: {dino.location.country or 'Unknown'}")
            sources = sorted({s.source_database for s in dino.data_sources})
            if sources:
                print(f"  Sources: {', '.join(sources)}")
            print()

        if len(results) > args.limit:
            print(f"... and {len(results) - args.limit} more results")

        return 0
    except FileNotFoundError:
        print(f"Error: Database file '{args.database}' not found")
        return 1
    except Exception as exc:
        print(f"Error querying database: {exc}")
        return 1


def handle_sources(_args: argparse.Namespace) -> int:
    """List available data sources and live fetchers."""
    print("\nAvailable Data Sources:")
    print("=" * 60)

    sources = [
        ("Paleobiology Database (PBDB)", "pbdb", "Live API + JSON | Global fossil taxa & occurrences"),
        ("GBIF Fossil Specimens", "gbif", "Live API + JSON | Museum specimens (AMNH, YPM, NHM, USNM)"),
        ("American Museum of Natural History", "amnh", "Local JSON | AMNH collection records"),
        ("DinoData", "dinodata", "Local JSON | Physical characteristics & discovery history"),
        ("Natural History Museum London", "nhm", "Local JSON | NHM Dino Directory"),
        ("DinoAnimals Complete Database", "dinoanimals", "Local JSON | Genus/species listings"),
    ]

    for name, code, description in sources:
        print(f"\n{name}")
        print(f"  Code: {code}")
        print(f"  Support: {description}")

    print("\nExamples:")
    print("  dinosaur-cli fetch pbdb --all-clades --limit 100 -o live_dinos.json")
    print('  dinosaur-cli fetch gbif --taxon "Tyrannosaurus rex" --database live_dinos.json -o live_dinos.json')
    print("  dinosaur-cli import dinodata examples/dinodata_sample.json -o combined.json")
    return 0


def handle_sample(args: argparse.Namespace) -> int:
    """Generate a sample integrated database."""
    print("Generating sample database...")
    database = create_sample_data()
    integrator = DataIntegrator()
    integrator.database = database

    integrator.export_to_json(args.output)
    stats = integrator.get_statistics()
    print(f"Sample database created: {args.output} ({stats['unique_species']} dinosaurs)")
    return 0


def handle_validate(args: argparse.Namespace) -> int:
    """Validate database records using full schema reconstruction."""
    try:
        print(f"Validating {args.database}...")
        integrator = DataIntegrator()
        integrator.import_from_json(args.database)
        issues = integrator.validate_records()

        if issues:
            print(f"\nFound {len(issues)} validation issues:")
            for record_id, issue in issues[:10]:
                print(f"  {record_id}: {issue}")
            if len(issues) > 10:
                print(f"  ... and {len(issues) - 10} more issues")
            return 1

        print("\nNo validation issues found!")
        return 0
    except FileNotFoundError:
        print(f"Error: Database file '{args.database}' not found")
        return 1
    except Exception as exc:
        print(f"Error validating database: {exc}")
        return 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    handlers = {
        "fetch": handle_fetch,
        "import": handle_import,
        "export": handle_export,
        "stats": handle_stats,
        "query": handle_query,
        "sources": handle_sources,
        "sample": handle_sample,
        "validate": handle_validate,
    }

    handler = handlers.get(args.command)
    if handler is None:
        parser.print_help()
        return 0
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
