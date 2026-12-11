"""The "ufi usage" command."""

import argparse
from typing import Any

from ufi.app.bootstrap import AppContext
from ufi.application.storage import Listing, Storage
from ufi.domain.categories import CATEGORIES
from ufi.domain.errors import UsageError


def human(size: int) -> str:
    value = float(size)
    for unit in ("B", "kB", "MB", "GB"):
        if abs(value) < 1000:
            return f"{size} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1000
    return f"{value:.1f} TB"


def add_parser(commands: Any) -> None:
    usage = commands.add_parser("usage", help="what is taking up space (from earlier scans)")
    usage.add_argument("path", nargs="?", help="a scanned folder; leave out to list them")
    view = usage.add_mutually_exclusive_group()
    view.add_argument("--largest", action="store_true", help="the largest files")
    view.add_argument("--types", action="store_true", help="totals by category and extension")
    view.add_argument("--old", type=int, metavar="DAYS", help="not changed for DAYS days")
    view.add_argument("--growth", action="store_true", help="compare earlier scans")
    usage.add_argument("--limit", type=int, default=20, help="rows to show (default 20)")
    usage.add_argument("--sort", choices=("size", "name", "files"), default="size")
    usage.add_argument("--category", help=f"with --largest: one of {', '.join(CATEGORIES)}")


def run(context: AppContext, args: argparse.Namespace) -> int:
    chosen = args.largest or args.types or args.old is not None or args.growth
    if not 1 <= args.limit <= 1_000_000:
        raise UsageError("--limit must be between 1 and 1000000")
    if args.old is not None and not 0 <= args.old <= 36_500:
        raise UsageError("--old needs a number of days from 0 to 36500")
    if args.category is not None and (not args.largest or args.category not in CATEGORIES):
        raise UsageError(f"--category goes with --largest and is one of {', '.join(CATEGORIES)}")
    if args.path is None:
        if chosen:
            raise UsageError("name a scanned folder")
        _roots(Storage(context.db))
        return 0

    storage = Storage(context.db)
    if args.largest:
        for file in storage.largest(args.path, args.limit, args.category):
            print(f"{human(file.size):>10}  {file.path}")
    elif args.types:
        categories, extensions = storage.types(args.path)
        for title, rows in (("by category", categories), ("by file extension", extensions)):
            print(f"{title} (from names, not contents):")
            for name, size, count in rows[: args.limit]:
                print(f"{human(size):>10}  {count:>7} files  {name}")
    elif args.old is not None:
        old = storage.old(args.path, args.old, args.limit)
        print(f"{old.count} files, {human(old.size)}, not changed for {args.old} days or more")
        for file in old.files:
            print(f"{human(file.size):>10}  {file.path}")
        if old.unreliable:
            print(f"{old.unreliable} files left out: their dates cannot be trusted")
    elif args.growth:
        growth = storage.growth(args.path, args.limit)
        print(f"scans for {growth.root}")
        for point in growth.points:
            print(f"{point.taken_at} UTC  {human(point.size):>10}  {point.files} files")
        for name, change in growth.changes:
            sign = "+" if change > 0 else "-"
            print(f"since the scan before: {name} {sign}{human(abs(change))}")
        if len(growth.points) < 2:
            print("scan again later to see how it changes")
    else:
        _listing(storage.children(args.path, args.limit, args.sort), args.sort)
    return 0


def _roots(storage: Storage) -> None:
    roots = storage.roots()
    if not roots:
        print("nothing scanned yet; start with: ufi scan FOLDER")
    for root in roots:
        print(f"{human(root.size):>10}  {root.files} files  {root.path}")
        state = "" if root.complete else ", incomplete"
        disk = (
            f"disk: {human(root.disk_used)} used, {human(root.disk_free)} free"
            f" of {human(root.disk_total)}"
            if root.disk_total
            else "not reachable now"
        )
        print(f"            scanned {root.scanned_at} UTC{state}; {disk}")


def _listing(listing: Listing, sort: str) -> None:
    print(f"{listing.path}: {human(listing.size)} in {listing.files} files")
    state = "" if listing.complete else "; incomplete: a newer or first scan did not finish"
    print(f"scanned {listing.scanned_at} UTC{state}")
    for item in listing.items:
        share = 100 * item.size / listing.size if listing.size else 0
        name = item.name + ("/" if item.kind == "dir" else "")
        note = "  (hard link, counted elsewhere)" if item.hard_link else ""
        print(f"{human(item.size):>10}  {share:>3.0f}%  {name}{note}")
    if listing.smaller_count:
        word = "item" if listing.smaller_count == 1 else "items"
        which = "smaller" if sort == "size" else "more"
        print(f"{human(listing.smaller_size):>10}  {listing.smaller_count} {which} {word}")
