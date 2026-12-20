"""Command-line entry point for the installed desktop client."""

import argparse
from importlib.metadata import version
from pathlib import Path

from toxtempassistant_core import initialize, review


def main() -> None:
    """Initialize a single assay folder or serve its tools."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--version", action="version", version=version("toxtempassistant-mcp")
    )
    location = parser.add_mutually_exclusive_group()
    location.add_argument("--folder", type=Path)
    location.add_argument("--draft", help="Managed draft ID from drafts")
    commands = parser.add_subparsers(dest="action")
    commands.add_parser("drafts")
    init = commands.add_parser("init")
    init.add_argument("title")
    init.add_argument("sources", nargs="+")
    commands.add_parser("serve")
    commands.add_parser("review")
    commands.add_parser("sync").add_argument("origin")
    listing = commands.add_parser("list")
    listing.add_argument("origin")
    checkout = commands.add_parser("checkout")
    checkout.add_argument("origin")
    checkout.add_argument("assay", type=int)
    checkout.add_argument("sources", nargs="*")
    args = parser.parse_args()
    from .library import allocate, drafts, resolve

    if args.action == "drafts":
        for item in drafts():
            print(
                item["draft_id"],
                repr(item["title"]),
                item["answered"],
                "/",
                item["total"],
            )
        return
    if args.action in (None, "serve"):
        from .server import create_server

        fixed = (
            args.folder.resolve()
            if args.folder
            else resolve(args.draft)
            if args.draft
            else None
        )
        create_server(fixed).run(transport="stdio")
        return
    if args.action == "list":
        from .connected import listing as show

        show(args.origin)
        return
    if args.folder:
        root = args.folder.resolve()
    elif args.draft and args.action in ("review", "sync"):
        root = resolve(args.draft)
    elif not args.draft and args.action == "checkout" and not args.sources:
        root = allocate()
        print("Draft ID:", root.name)
    else:
        parser.error("Use --draft ID for review/sync or --folder for a legacy project")
    if args.action == "review":
        review(root)
    elif args.action == "sync":
        from .connected import sync

        sync(root, args.origin)
    elif args.action == "checkout":
        from .connected import checkout as pull

        pull(root, args.origin, args.assay, args.sources)
    elif args.action == "init":
        initialize(root, args.title, args.sources)


if __name__ == "__main__":
    main()
