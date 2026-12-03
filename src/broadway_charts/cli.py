"""Command line entry point: `python -m broadway_charts <command>`."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from pathlib import Path

from .broadwayworld import apply as apply_broadwayworld
from .broadwayworld import cached as cached_broadwayworld
from .broadwayworld import fetch_many as fetch_broadwayworld
from .discover import build as build_discovered, merge_cancelled
from .dramanerds import apply as apply_dramanerds
from .dramanerds import bucket as bucket_dramanerds
from .bestplays import choose as choose_bestplays
from .bestplays import fill as fill_bestplays
from .bestplays import index as index_bestplays
from .bestplays import load_volumes
from .bestplays import title_key as bp_key
from .dramanerds import choose as choose_dramanerds
from .dramanerds import load as load_dramanerds
from .grosses import BoxOffice, load_corgis, load_playbill, match, merge
from .obd import Dataset, Show
from .playbill import fetch_range
from .playbill_synopsis import fetch_many as fetch_synopses
from .playbill_synopsis import cached as cached_synopsis
from .playbill_vault import fill as fill_vault
from .playbill_vault import key as vault_key
from .playbill_vault import load as load_vault_page
from .playbill_vault import matches as vault_matches
from .playbill_vault import overlap as vault_overlap
from .playbill_scan import fill as fill_scan
from .playbill_scan import parse as parse_scan
from .roles import department
from .variety import cached as cached_variety
from .variety import fill as fill_variety
from .variety_grosses import dataset_from_cache as variety_dataset
from .variety import fetch_many as fetch_variety
from .playbill_shows import apply as apply_playbill
from .playbill_shows import cached_credits, choose as choose_playbill
from .playbill_shows import fetch_credits, fill as fill_playbill, person_index, person_key
from .playbill_shows import load_entries, save_entries, search, title_key
from .ibdb_grosses import load_cache as load_ibdb_grosses
from .ibdb_grosses import merge as merge_ibdb_grosses
from .ibdb_wayback import fill as fill_ibdb
from .ibdb_wayback import load_pages as load_ibdb_pages
from .render import file_slug, render_show
from .roles import department
from .tony import FIRST_YEAR as TONY_FIRST_YEAR
from .tony import fetch_years, link as link_awards, load as load_awards
from .tony import summary as awards_summary
from .playbill_awards import fetch_many as fetch_playbill_awards
from .playbill_awards import load as load_playbill_awards
from .wikipedia import load_index, resolve_all

DEFAULT_CACHE = Path("data/cache/wikipedia")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="broadway_charts")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="render one markdown file per production")
    gen.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    gen.add_argument("--out", type=Path, default=Path("data/shows"))
    gen.add_argument("--min-year", type=int, default=1927)
    gen.add_argument("--limit", type=int, default=0)
    gen.add_argument("--id", dest="show_id", default=None, help="render a single production id")
    gen.add_argument(
        "--wiki", type=Path, default=DEFAULT_CACHE / "index.json",
        help="Wikipedia match index written by the enrich command",
    )
    gen.add_argument(
        "--grosses", type=Path, default=Path("data/raw/corgis/broadway.csv"),
        help="CORGIS weekly gross CSV (fallback when Playbill cache is absent)",
    )
    gen.add_argument(
        "--playbill", type=Path, default=Path("data/cache/playbill"),
        help="Playbill weekly gross cache written by the boxoffice command",
    )
    gen.add_argument(
        "--variety-grosses", type=Path, default=Path("data/cache/variety_grosses"),
        help="Variety weekly gross cache written by scripts/fetch_variety_grosses.py",
    )
    gen.add_argument(
        "--tony", type=Path, default=Path("data/cache/tony"),
        help="Tony Awards ceremony cache written by the awards command",
    )
    gen.add_argument(
        "--playbill-awards", type=Path, default=Path("data/cache/playbill_awards"),
        help="Playbill production-page awards cache",
    )
    gen.add_argument(
        "--synopsis", type=Path, default=Path("data/cache/playbill_synopsis"),
        help="Playbill synopsis cache",
    )
    gen.add_argument(
        "--no-discover", action="store_true",
        help="do not add runs found in the box-office cache but missing from the seed",
    )
    gen.add_argument(
        "--vault", type=Path, default=Path("data/cache/playbill_shows/entries.json"),
        help="Playbill production matches written by the vault command",
    )
    gen.add_argument(
        "--credits", type=Path, default=Path("data/cache/playbill_credits"),
        help="Playbill credit cache written by the vault command",
    )
    gen.add_argument(
        "--dramanerds", type=Path, default=Path("data/cache/dramanerds"),
        help="Drama Nerds export directory from the fetch command",
    )
    gen.add_argument(
        "--bww", type=Path, default=Path("data/cache/broadwayworld"),
        help="BroadwayWorld page cache written by the bww command",
    )
    gen.add_argument(
        "--variety", type=Path, default=Path("data/cache/variety"),
        help="Variety review cache written by the variety command",
    )
    gen.add_argument(
        "--vault-wayback", type=Path, default=Path("data/cache/playbill_vault"),
        help="archived Playbill Vault cast pages fetched from the Wayback Machine",
    )
    gen.add_argument(
        "--ibdb-wayback", type=Path, default=Path("data/cache/ibdb_wayback/pages"),
        help="Parsed archived IBDB pages written by scripts/fetch_ibdb_wayback.py",
    )
    gen.add_argument(
        "--ibdb-grosses", type=Path, default=Path("data/cache/ibdb_grosses"),
        help="Weekly grosses parsed from IBDB pages by scripts/build_ibdb_grosses.py",
    )
    gen.add_argument(
        "--ibdb-live", type=Path, default=Path("data/cache/ibdb_live/pages"),
        help="Parsed IBDB pages fetched from the live site by scripts/fetch_ibdb_live.py",
    )
    gen.add_argument(
        "--bestplays", type=Path, default=Path("data/cache/bestplays"),
        help="Best Plays yearbook scans from scripts/fetch_bestplays.py",
    )
    gen.add_argument(
        "--scans", type=Path, default=Path("data/scans/manifest.json"),
        help="Scanned Playbill programmes to read house staff from",
    )
    gen.add_argument(
        "--scan-cache", type=Path, default=Path("data/cache/playbill_scans"),
        help="Downloaded Playbill scans from scripts/fetch_playbill_scans.py",
    )

    bww = sub.add_parser("bww", help="fetch BroadwayWorld cast and production-team pages for gaps")
    bww.add_argument("--out", type=Path, default=Path("data/shows"),
                     help="rendered corpus to inspect for missing departments")
    bww.add_argument("--cache", type=Path, default=Path("data/cache/broadwayworld"))
    bww.add_argument("--limit", type=int, default=0)
    bww.add_argument("--workers", type=int, default=8)
    bww.add_argument("--refresh", action="store_true")
    variety = sub.add_parser("variety", help="fetch Variety review credits for cast gaps")
    variety.add_argument("--out", type=Path, default=Path("data/shows"))
    variety.add_argument("--cache", type=Path, default=Path("data/cache/variety"))
    variety.add_argument("--limit", type=int, default=0)
    variety.add_argument("--workers", type=int, default=6)

    vault = sub.add_parser("vault", help="match productions to Playbill and cache full credits")
    vault.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    vault.add_argument("--playbill", type=Path, default=Path("data/cache/playbill"))
    vault.add_argument("--index", type=Path, default=Path("data/cache/playbill_shows/index.json"))
    vault.add_argument("--out", type=Path, default=Path("data/cache/playbill_shows/entries.json"))
    vault.add_argument("--credits", type=Path, default=Path("data/cache/playbill_credits"))
    vault.add_argument("--min-year", type=int, default=1927)
    vault.add_argument("--limit", type=int, default=0)
    vault.add_argument("--workers", type=int, default=8)
    vault.add_argument("--refresh", action="store_true")
    vault.add_argument("--no-discover", action="store_true")

    enrich = sub.add_parser("enrich", help="resolve productions to Wikipedia articles")
    enrich.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    enrich.add_argument("--cache", type=Path, default=DEFAULT_CACHE / "index.json")
    enrich.add_argument("--pages", type=Path, default=DEFAULT_CACHE / "pages")
    enrich.add_argument("--min-year", type=int, default=1927)
    enrich.add_argument("--min-performances", type=int, default=0)
    enrich.add_argument("--limit", type=int, default=0)
    enrich.add_argument("--refresh", action="store_true")

    awards = sub.add_parser("awards", help="fetch Tony Awards ceremony pages")
    awards.add_argument("--start", type=int, default=TONY_FIRST_YEAR)
    awards.add_argument("--end", type=int, default=date.today().year)
    awards.add_argument("--cache", type=Path, default=Path("data/cache/tony"))
    awards.add_argument("--delay", type=float, default=0.4)
    awards.add_argument("--refresh", action="store_true")

    pb_awards = sub.add_parser(
        "playbill-awards", help="fetch awards listed on Playbill production pages"
    )
    pb_awards.add_argument("--entries", type=Path, default=Path("data/cache/playbill_shows/entries.json"))
    pb_awards.add_argument("--cache", type=Path, default=Path("data/cache/playbill_awards"))
    pb_awards.add_argument("--workers", type=int, default=8)
    pb_awards.add_argument("--limit", type=int, default=0)

    pb_syn = sub.add_parser(
        "playbill-synopsis", help="fetch synopses from Playbill production pages"
    )
    pb_syn.add_argument("--entries", type=Path, default=Path("data/cache/playbill_shows/entries.json"))
    pb_syn.add_argument("--cache", type=Path, default=Path("data/cache/playbill_synopsis"))
    pb_syn.add_argument("--workers", type=int, default=8)
    pb_syn.add_argument("--limit", type=int, default=0)

    box = sub.add_parser("boxoffice", help="fetch Playbill weekly gross reports")
    box.add_argument("--start", type=date.fromisoformat, default=date(1985, 6, 9))
    box.add_argument("--end", type=date.fromisoformat, default=date.today())
    box.add_argument("--cache", type=Path, default=Path("data/cache/playbill"))
    box.add_argument("--delay", type=float, default=0.15)
    box.add_argument("--workers", type=int, default=4)

    exported = sub.add_parser("export-web", help="export the relational store as JSON")
    exported.add_argument("--database", default="sqlite:///data/broadway.db")
    exported.add_argument("--out", type=Path, default=Path("data/export"))

    stats = sub.add_parser("stats", help="report coverage of the seed dataset")
    stats.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    stats.add_argument("--min-year", type=int, default=1927)

    args = parser.parse_args(argv)
    if args.command == "boxoffice":
        return _boxoffice(args)
    if args.command == "awards":
        return _awards(args)
    if args.command == "bww":
        return _bww(args)
    if args.command == "variety":
        return _variety(args)
    if args.command == "playbill-awards":
        return _playbill_awards(args)
    if args.command == "playbill-synopsis":
        return _playbill_synopsis(args)
    if args.command == "export-web":
        return _export_web(args)
    dataset = Dataset.load(args.data)
    if args.command == "generate":
        return _generate(dataset, args)
    if args.command == "enrich":
        return _enrich(dataset, args)
    if args.command == "vault":
        return _vault(dataset, args)
    return _stats(dataset, args.min_year)


def _export_web(args) -> int:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from .web.export import export

    engine = create_engine(args.database)
    with Session(engine) as session:
        counts = export(session, args.out)
    print(
        f"exported {counts['productions']} productions, {counts['people']} people, "
        f"{counts['venues']} venues to {args.out}"
    )
    return 0


def _selected(dataset: Dataset, min_year: int) -> list[Show]:
    return sorted(
        (
            show
            for show in dataset.shows.values()
            if (show.opening_date and show.opening_year and show.opening_year >= min_year)
            or (
                show.opening_date is None
                and (show.never_opened or show.discovered or show.box_start is not None)
            )
        ),
        key=lambda show: (show.opening_date or date.min, show.id),
    )


def _folder(show: Show, box_office: BoxOffice | None) -> str:
    if show.never_opened:
        return "undated"
    if show.opening_year:
        return str(show.opening_year)
    if box_office:
        return str(box_office.first_week.year)
    return "undated"


def _generate(dataset: Dataset, args: argparse.Namespace) -> int:
    if args.show_id:
        shows = [dataset.shows[args.show_id]] if args.show_id in dataset.shows else []
    else:
        shows = _selected(dataset, args.min_year)

    wiki_index = load_index(args.wiki) if args.wiki.is_file() else {}
    datasets = []
    if args.playbill.is_dir() and any(args.playbill.glob("*.json.gz")):
        datasets.append(load_playbill(args.playbill))
    if args.grosses.is_file():
        datasets.append(load_corgis(args.grosses))
    primary_grosses = (
        merge(datasets[0], datasets[1]) if len(datasets) == 2 else (datasets[0] if datasets else None)
    )
    variety_box = variety_dataset(args.variety_grosses, dataset.shows.values())
    grosses = (
        merge(primary_grosses, variety_box)
        if primary_grosses and variety_box
        else (primary_grosses or variety_box)
    )

    if _discover(dataset, args):
        if args.show_id:
            shows = [dataset.shows[args.show_id]] if args.show_id in dataset.shows else []
        else:
            shows = _selected(dataset, args.min_year)

    if args.limit:
        shows = shows[: args.limit]

    entries = load_entries(args.vault)
    dramas = load_dramanerds(args.dramanerds) if args.dramanerds.is_dir() else []
    drama_index = bucket_dramanerds(dramas)

    person_by_name = person_index(dataset.people)
    synopsis_ids: dict[str, str] = {}
    variety_sources: dict[str, tuple[str, str]] = {}
    bestplays_sources: dict[str, str] = {}
    vault_sources: dict[str, str] = {}
    scan_sources: dict[str, str] = {}
    ibdb_sources: dict[str, str] = {}
    ibdb_pages = load_ibdb_pages(args.ibdb_wayback) if args.ibdb_wayback.is_dir() else {}
    ibdb_grosses = load_ibdb_grosses(args.ibdb_grosses) if args.ibdb_grosses.is_dir() else {}
    # Live pages win over archived ones: the 2023+ site prints rows the 2019
    # snapshot never had, and the harvester only writes shows it verified.
    if args.ibdb_live.is_dir():
        ibdb_pages.update(load_ibdb_pages(args.ibdb_live))
    vault_index: dict[tuple[str, str], list] = {}
    if args.vault_wayback.is_dir():
        for path in sorted(args.vault_wayback.glob("*.json.gz")):
            try:
                page = load_vault_page(path)
            except (OSError, ValueError, KeyError):
                continue
            vault_index.setdefault((vault_key(page.title), vault_key(page.theatre)), []).append(page)
    scans: dict[str, str] = {}
    if args.scans.is_file():
        for entry in json.loads(args.scans.read_text()):
            if (args.scan_cache / f"{entry['identifier']}.txt").is_file():
                scans[entry["show_id"]] = entry["identifier"]
    given = {
        person.name.split()[0].lower()
        for person in dataset.people.values()
        if person.name and person.name.split()
    }
    volumes = load_volumes(args.bestplays, given) if args.bestplays.is_dir() else []
    yearbook = index_bestplays(volumes) if volumes else {}
    for show in shows:
        playbill = entries.get(show.id)
        credit_id = show.id
        if playbill is None and show.box_start is not None:
            # A run merged into a seed record keeps the seed id, but its
            # Playbill entry and credit cache were filed under the id discovery
            # created for it.
            playbill = choose_playbill(show, list(entries.values()))
            if playbill is not None:
                credit_id = next(
                    key for key, entry in entries.items() if entry is playbill
                )
        if playbill:
            synopsis_ids[show.id] = credit_id
            apply_playbill(show, playbill, dataset.theatres)
            credits = cached_credits(args.credits, credit_id)
            if credits:
                new_credits, new_people = fill_playbill(show, credits, dataset.people, person_by_name)
                show.credits = show.credits + tuple(new_credits)
                dataset.people.update({person.id: person for person in new_people})
        for page in vault_index.get(
            (vault_key(show.title), vault_key(show.theatre_name or "")), []
        ):
            if not vault_matches(show, page):
                continue
            if page.cast:
                # Revivals share a title and a theatre, so agreeing cast is the
                # check that the archived page is this production.
                if vault_overlap(show, page, dataset.people) < 0.5:
                    continue
            elif not (page.opening and show.opening_date):
                continue
            new_credits, new_people = fill_vault(
                show, page, dataset.people, person_by_name
            )
            if new_credits:
                show.credits = show.credits + tuple(new_credits)
                dataset.people.update({person.id: person for person in new_people})
                vault_sources[show.id] = page.url
                break
        identifier = scans.get(show.id) or scans.get(f"bway-{show.id}")
        if identifier:
            page = parse_scan(
                (args.scan_cache / f"{identifier}.txt").read_text(errors="ignore"), identifier
            )
            new_credits, new_people = fill_scan(show, page, dataset.people, person_by_name)
            if new_credits:
                show.credits = show.credits + tuple(new_credits)
                dataset.people.update({person.id: person for person in new_people})
                scan_sources[show.id] = identifier
        matches = yearbook.get(bp_key(show.title), [])
        # Pass the house: a title alone is not decisive when two productions of
        # it opened days apart (Hamlet at the Royale and the Broadhurst, 1931),
        # and claiming the wrong one suppresses the cast fallback below.
        entry = (
            choose_bestplays(
                [row[0] for row in matches], show.opening_date, show.theatre_name
            )
            if matches
            else None
        )
        if entry is not None:
            new_credits, new_people = fill_bestplays(
                show, entry, dataset.people, person_by_name
            )
            if new_credits:
                show.credits = show.credits + tuple(new_credits)
                dataset.people.update({person.id: person for person in new_people})
                # choose() may merge scans of one opening, so the entry it
                # returns is not always the object held in `matches`.
                source = next(
                    (
                        identifier
                        for row, identifier in matches
                        if row.opening == entry.opening and row.venue == entry.venue
                    ),
                    next((identifier for row, identifier in matches if row is entry), None),
                )
                if source:
                    bestplays_sources[show.id] = source
        page = ibdb_pages.get(show.id)
        if page is not None:
            new_credits, new_people = fill_ibdb(show, page, dataset.people, person_by_name)
            if new_credits:
                show.credits = show.credits + tuple(new_credits)
                dataset.people.update({person.id: person for person in new_people})
                ibdb_sources[show.id] = page.url
        if not any(department(credit.role) == "cast" for credit in show.credits):
            # The fetch command keys its cache by the rendered public id, while
            # the seed keys shows by the bare OBD numeric id.
            review = cached_variety(args.variety, show.id) or cached_variety(
                args.variety, f"bway-{show.id}"
            )
            if review:
                new_credits, new_people = fill_variety(
                    show, review, dataset.people, person_by_name
                )
                show.credits = show.credits + tuple(new_credits)
                dataset.people.update({person.id: person for person in new_people})
                variety_sources[show.id] = (review.issue, review.url)
        drama = choose_dramanerds(show, drama_index.get(title_key(show.title), []))
        if drama:
            changed, new_people, new_theatres = apply_dramanerds(
                show, drama, dataset.people, dataset.theatres
            )
            dataset.people.update({person.id: person for person in new_people})
            dataset.theatres.update({theatre.id: theatre for theatre in new_theatres})
            for person in new_people:
                person_by_name.setdefault(person_key(person.name), person.id)
        bww = cached_broadwayworld(args.bww, show.id)
        if bww:
            new_credits, new_people = apply_broadwayworld(
                show, bww, dataset.people, person_by_name
            )
            show.credits = show.credits + tuple(new_credits)
            dataset.people.update({person.id: person for person in new_people})

    tony_awards, _missing = load_awards(args.tony) if args.tony.is_dir() else ([], [])
    awards_by_show = link_awards(tony_awards, dataset) if tony_awards else {}
    if args.playbill_awards.is_dir():
        for award in load_playbill_awards(args.playbill_awards, entries, dataset):
            for production_id in award.production_ids:
                awards_by_show.setdefault(production_id, []).append(award)

    used: set[tuple[str, str]] = set()
    written = 0
    matched_wiki = matched_box = matched_awards = matched_synopsis = 0
    matched_variety = 0
    matched_bestplays = 0
    matched_vault = 0
    matched_scans = 0
    matched_ibdb = 0
    matched_ibdb_grosses = 0
    for show in shows:
        wiki = wiki_index.get(show.id)
        if wiki and not wiki.pageid:
            wiki = None
        box_office = match(show, grosses) if grosses and not show.never_opened else None
        if box_office and primary_grosses and variety_box:
            # Name only the sources that actually reported this production, not
            # every source the merged dataset was built from.
            labels = [
                dataset.source for dataset in (primary_grosses, variety_box) if match(show, dataset)
            ]
            if labels:
                box_office = replace(box_office, source="+".join(labels))
        weeks = ibdb_grosses.get(show.id)
        if weeks:
            merged_grosses = merge_ibdb_grosses(box_office, weeks)
            if merged_grosses is not box_office:
                box_office = merged_grosses
                matched_ibdb_grosses += 1
        awards = awards_by_show.get(show.id, [])
        synopsis = cached_synopsis(args.synopsis, synopsis_ids.get(show.id, show.id))
        matched_wiki += bool(wiki)
        matched_box += bool(box_office)
        matched_awards += bool(awards)
        matched_synopsis += bool(synopsis)
        variety = variety_sources.get(show.id)
        matched_variety += bool(variety)
        bestplays = bestplays_sources.get(show.id)
        matched_bestplays += bool(bestplays)
        vault = vault_sources.get(show.id)
        matched_vault += bool(vault)
        scan = scan_sources.get(show.id)
        matched_scans += bool(scan)
        ibdb = ibdb_sources.get(show.id)
        matched_ibdb += bool(ibdb)
        directory = args.out / _folder(show, box_office)
        slug = file_slug(show)
        if (str(directory), slug) in used:
            slug = f"{slug}-{show.id}"
        used.add((str(directory), slug))
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{slug}.md").write_text(
            render_show(
                show,
                dataset.people,
                dataset.theatres,
                wiki=wiki,
                box_office=box_office,
                awards=awards,
                synopsis=synopsis,
                variety=variety,
                bestplays=bestplays,
                vault=vault,
                scan=scan,
                ibdb=ibdb,
            ),
            encoding="utf-8",
        )
        written += 1
    print(
        f"wrote {written} files under {args.out} "
        f"(wikipedia {matched_wiki}, box office {matched_box}, awards {matched_awards}, "
        f"synopsis {matched_synopsis}, variety {matched_variety}, "
        f"bestplays {matched_bestplays}, vault {matched_vault}, scans {matched_scans}, "
        f"ibdb {matched_ibdb}, ibdb-grosses {matched_ibdb_grosses})"
    )
    return 0


def _discover(dataset: Dataset, args: argparse.Namespace) -> bool:
    if args.no_discover or not args.playbill.is_dir():
        return False
    if not any(args.playbill.glob("*.json.gz")):
        return False
    discovered, new_theatres = build_discovered(dataset, args.playbill)
    merged = merge_cancelled(dataset, discovered)
    dataset.shows.update(discovered)
    dataset.theatres.update(new_theatres)
    if merged:
        print(f"merged {merged} later runs into existing seed productions")
    if discovered:
        print(f"discovered {len(discovered)} runs missing from the seed dataset")
    return bool(discovered)


def _vault(dataset: Dataset, args: argparse.Namespace) -> int:
    _discover(dataset, args)
    shows = _selected(dataset, args.min_year)
    if args.limit:
        shows = shows[: args.limit]
    by_key = {title_key(show.title): show.title for show in shows}
    print(f"searching Playbill for {len(shows)} productions")
    results = search(list(by_key.values()), args.index)
    entries = {}
    for show in shows:
        entry = choose_playbill(show, results.get(title_key(show.title), []))
        if entry:
            entries[show.id] = entry
    save_entries(entries, args.out)
    print(f"matched {len(entries)} of {len(shows)} productions to Playbill")
    if not entries:
        return 0

    def task(item):
        show_id, entry = item
        return show_id, fetch_credits(entry, args.credits, show_id, refresh=args.refresh)

    downloaded = failures = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(task, item) for item in sorted(entries.items())]
        for index, future in enumerate(futures, 1):
            try:
                future.result()
                downloaded += 1
            except Exception as exc:  # network or parse failure; report and continue
                failures += 1
                if failures <= 5:
                    print(f"  failed: {exc}")
            if index % 250 == 0:
                print(f"  credits {index}/{len(futures)}", flush=True)
    print(f"cached {downloaded} credit lists ({failures} failed)")
    return 0


def _bww(args: argparse.Namespace) -> int:
    """Fetch BroadwayWorld pages for rendered records still missing key credits."""
    if not args.out.is_dir():
        print(f"no rendered corpus at {args.out}")
        return 1
    targets: list[str] = []
    seen: set[str] = set()
    for path in sorted(args.out.rglob("*.md")):
        text = path.read_text()
        front = text.split("---\n")[1] if text.startswith("---\n") else ""
        if not any(marker in front for marker in ("cast: []", "creative: []", "producers: []")):
            continue
        match = re.search(r'^id: "([^"]+)"', front, re.MULTILINE)
        if not match:
            continue
        identifier = match.group(1).removeprefix("bway-")
        if identifier.startswith("pb-") or identifier in seen:
            continue
        seen.add(identifier)
        targets.append(identifier)
    if args.limit:
        targets = targets[: args.limit]
    print(f"fetching {len(targets)} BroadwayWorld pages")
    found, failed = fetch_broadwayworld(
        targets, args.cache, workers=args.workers, refresh=args.refresh
    )
    print(f"BroadwayWorld returned data for {found} ({failed} empty or failed)")
    return 0


_EMPTY_CAST = re.compile(r"^  cast: \[\]$", re.MULTILINE)
_OPENING = re.compile(r'^  opening: "(\d{4}-\d{2}-\d{2})"', re.MULTILINE)
_VENUE_NAME = re.compile(r'^    - name: "([^"]+)"', re.MULTILINE)
_ID = re.compile(r'^id: "([^"]+)"', re.MULTILINE)
_TITLE = re.compile(r'^title: "([^"]+)"', re.MULTILINE)


def _variety(args: argparse.Namespace) -> int:
    """Fetch Variety opening reviews for rendered records with no cast.

    The front matter is read with regexes rather than YAML: loading 7,360
    documents with ``yaml.safe_load`` peaked over a gigabyte and was killed by
    the OOM reaper twice, while the three fields needed here are flat strings.
    """
    if not args.out.is_dir():
        print(f"no rendered corpus at {args.out}")
        return 1
    targets: list[tuple[str, str, str, date]] = []
    for path in sorted(args.out.rglob("*.md")):
        text = path.read_text()
        if not text.startswith("---\n"):
            continue
        front = text.split("---\n")[1]
        if not _EMPTY_CAST.search(front):
            continue
        opening = _OPENING.search(front)
        if opening is None:
            continue
        try:
            opened = date.fromisoformat(opening.group(1))
        except ValueError:
            continue
        if not 1927 <= opened.year <= 1961:
            continue
        venue = _VENUE_NAME.search(front)
        targets.append(
            (_ID.search(front).group(1), _TITLE.search(front).group(1), venue.group(1) if venue else "", opened)
        )
    if args.limit:
        targets = targets[: args.limit]
    print(f"fetching Variety reviews for {len(targets)} cast-gap productions", flush=True)
    found, checked = fetch_variety(targets, args.cache, workers=args.workers)
    print(f"Variety cast found for {found} of {checked}")
    return 0


def _playbill_synopsis(args: argparse.Namespace) -> int:
    entries = load_entries(args.entries)
    if args.limit:
        entries = dict(list(entries.items())[: args.limit])
    print(f"fetching synopses for {len(entries)} Playbill productions")
    found, failed = fetch_synopses(entries, args.cache, workers=args.workers)
    print(f"Playbill synopses found on {found} pages ({failed} failed)")
    return 0


def _playbill_awards(args: argparse.Namespace) -> int:
    entries = load_entries(args.entries)
    if args.limit:
        entries = dict(list(entries.items())[: args.limit])
    print(f"fetching awards for {len(entries)} Playbill productions")
    found, failed = fetch_playbill_awards(entries, args.cache, workers=args.workers)
    print(f"Playbill awards found on {found} pages ({failed} failed)")
    return 0


def _enrich(dataset: Dataset, args: argparse.Namespace) -> int:
    shows = _selected(dataset, args.min_year)
    if args.min_performances:
        shows = [show for show in shows if (show.performances or 0) >= args.min_performances]
    if args.limit:
        shows = shows[: args.limit]
    print(f"resolving {len(shows)} productions against Wikipedia")
    matches = resolve_all(shows, args.cache, args.pages, refresh=args.refresh)
    with_plot = sum(1 for match in matches.values() if match.plot)
    print(f"matched {len(matches)} articles ({with_plot} with a plot section)")
    return 0


def _awards(args: argparse.Namespace) -> int:
    print(f"fetching Tony Awards ceremonies {args.start}-{args.end} into {args.cache}")
    downloaded, failures = fetch_years(
        args.start, args.end, args.cache, delay=args.delay, refresh=args.refresh
    )
    print(f"downloaded {downloaded} ceremony pages")
    if failures:
        print(f"failed years: {', '.join(str(year) for year in failures)}")
    awards, missing = load_awards(args.cache, args.start, args.end)
    counts = awards_summary(awards)
    print(
        f"parsed {counts['records']} records "
        f"({counts['wins']} wins, {counts['nominated']} nominations, "
        f"{counts['honored']} honorary)"
    )
    if missing:
        print(f"missing ceremony pages: {', '.join(str(year) for year in missing)}")
    return 0 if not failures else 1


def _boxoffice(args: argparse.Namespace) -> int:
    print(f"fetching Playbill weeks {args.start} to {args.end} into {args.cache}")
    fetched = fetch_range(args.start, args.end, args.cache, delay=args.delay, workers=args.workers)
    print(f"downloaded {fetched} weeks")
    return 0


def _stats(dataset: Dataset, min_year: int) -> int:
    shows = _selected(dataset, min_year)
    total = len(shows)
    departments: Counter[str] = Counter()
    for show in shows:
        present = {department(credit.role) for credit in show.credits}
        departments.update(present)

    def pct(count: int) -> str:
        return f"{count / total * 100:5.1f}%" if total else "  0.0%"

    print(f"productions selected since {min_year}: {total}")
    print(f"  with closing date      {pct(sum(1 for s in shows if s.closing_date))}")
    print(f"  with preview date      {pct(sum(1 for s in shows if s.preview_date))}")
    print(f"  with performance count {pct(sum(1 for s in shows if s.performances))}")
    print(f"  with any credits       {pct(sum(1 for s in shows if s.credits))}")
    for name in ("cast", "understudies", "orchestra", "crew", "music"):
        print(f"  with {name:<18} {pct(departments[name])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
