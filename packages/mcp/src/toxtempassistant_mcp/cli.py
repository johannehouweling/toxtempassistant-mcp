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
    parser.add_argument("--folder", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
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
    if args.action == "list":
        from .connected import listing as show

        show(args.origin)
        return
    if not args.folder:
        parser.error("--folder is required for this command")
    root = args.folder.resolve()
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
    else:
        from .server import create_server

        create_server(root).run(transport="stdio")


if __name__ == "__main__":
    main()
