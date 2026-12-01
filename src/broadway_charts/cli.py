"""Command line entry point: `python -m broadway_charts <command>`."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from .obd import Dataset
from .render import file_slug, render_show
from .roles import department


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="broadway_charts")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="render one markdown file per production")
    gen.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    gen.add_argument("--out", type=Path, default=Path("data/shows"))
    gen.add_argument("--min-year", type=int, default=1927)
    gen.add_argument("--limit", type=int, default=0)
    gen.add_argument("--id", dest="show_id", default=None, help="render a single production id")

    stats = sub.add_parser("stats", help="report coverage of the seed dataset")
    stats.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    stats.add_argument("--min-year", type=int, default=1927)

    args = parser.parse_args(argv)
    dataset = Dataset.load(args.data)
    if args.command == "generate":
        return _generate(dataset, args)
    return _stats(dataset, args.min_year)


def _generate(dataset: Dataset, args: argparse.Namespace) -> int:
    if args.show_id:
        shows = [dataset.shows[args.show_id]]
    else:
        shows = sorted(
            (
                show
                for show in dataset.shows.values()
                if show.opening_date and show.opening_year and show.opening_year >= args.min_year
            ),
            key=lambda show: (show.opening_date, show.id),
        )
    if args.limit:
        shows = shows[: args.limit]

    used: set[str] = set()
    written = 0
    for show in shows:
        slug = file_slug(show)
        if slug in used:
            slug = f"{slug}-{show.id}"
        used.add(slug)
        directory = args.out / str(show.opening_year)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{slug}.md").write_text(
            render_show(show, dataset.people, dataset.theatres), encoding="utf-8"
        )
        written += 1
    print(f"wrote {written} files under {args.out}")
    return 0


def _stats(dataset: Dataset, min_year: int) -> int:
    shows = [
        show
        for show in dataset.shows.values()
        if show.opening_date and show.opening_year and show.opening_year >= min_year
    ]
    total = len(shows)
    departments: Counter[str] = Counter()
    for show in shows:
        present = {department(credit.role) for credit in show.credits}
        departments.update(present)

    def pct(count: int) -> str:
        return f"{count / total * 100:5.1f}%" if total else "  0.0%"

    print(f"productions with an opening date since {min_year}: {total}")
    print(f"  with closing date      {pct(sum(1 for s in shows if s.closing_date))}")
    print(f"  with preview date      {pct(sum(1 for s in shows if s.preview_date))}")
    print(f"  with performance count {pct(sum(1 for s in shows if s.performances))}")
    print(f"  with any credits       {pct(sum(1 for s in shows if s.credits))}")
    for name in ("cast", "understudies", "orchestra", "crew", "music"):
        print(f"  with {name:<18} {pct(departments[name])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
