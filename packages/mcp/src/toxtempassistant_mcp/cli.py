"""Command-line entry point for the installed desktop client."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

from toxtempassistant_core import initialize, review
from toxtempassistant_core.draft import add_sources
from toxtempassistant_core.problems import Problem


def main() -> None:
    try:
        run()
    except Problem as problem:
        raise SystemExit(f"{problem.message} {problem.next_step}") from None


def run() -> None:
    """Serve the library by default, or run a researcher-controlled command."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--version", action="version", version=version("toxtempassistant-mcp")
    )
    discovery = parser.add_mutually_exclusive_group()
    discovery.add_argument(
        "--dynamic-tools",
        dest="static_tools",
        action="store_false",
        help="Only for hosts that refresh tools after every listChanged notification",
    )
    discovery.add_argument(
        "--static-tools",
        action="store_true",
        help="Advertise all tools to caching hosts; still enforce working scope",
    )
    parser.set_defaults(static_tools=True)
    location = parser.add_mutually_exclusive_group()
    location.add_argument("--folder", type=Path)
    location.add_argument("--draft", help="Managed draft ID from drafts")
    commands = parser.add_subparsers(dest="action")
    commands.add_parser("drafts")
    commands.add_parser("config", help="Print a one-time MCP configuration")
    commands.add_parser("add").add_argument("paths", nargs="+", type=Path)
    commands.add_parser("export").add_argument("directory", type=Path)
    init = commands.add_parser("init")
    init.add_argument("title")
    init.add_argument(
        "--confirm-new", choices=["investigation", "study", "assay"], default=""
    )
    init.add_argument("sources", nargs="*")
    init.add_argument("--investigation", default="", help="New investigation title")
    init.add_argument("--study", default="", help="New study title")
    init.add_argument(
        "--investigation-id", default="", help="Existing local investigation ID"
    )
    init.add_argument(
        "--study-id", default="", help="Existing local study ID (includes investigation)"
    )
    commands.add_parser("serve")
    commands.add_parser("review")
    commands.add_parser("sync").add_argument("origin")
    listing = commands.add_parser("list")
    listing.add_argument("origin")
    checkout_parser = commands.add_parser("checkout")
    checkout_parser.add_argument("origin")
    checkout_parser.add_argument("assay", type=int)
    checkout_parser.add_argument("sources", nargs="*")
    args = parser.parse_args()
    from .library import allocate, create_local, drafts, export_to, resolve

    if args.action == "config":
        executable = sys.executable
        print(
            json.dumps(
                {
                    "mcpServers": {
                        "toxtempassistant": {
                            "command": executable,
                            "args": ["-m", "toxtempassistant_mcp"],
                            "timeout": 300,
                        }
                    }
                },
                indent=2,
            )
        )
        return

    if args.action == "drafts":
        for item in drafts():
            print(
                item["draft_id"],
                repr(item["title"]),
                item["answered"],
                "/",
                item["total"],
                json.dumps(item["isa"]),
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
        create_server(fixed, static_tools=args.static_tools).run(transport="stdio")
        return
    if args.action == "list":
        from .connected import listing as show

        show(args.origin)
        return
    if args.action in ("add", "export"):
        if not args.draft:
            parser.error("Specify --draft ID before the command")
        directory = resolve(args.draft)
        if args.action == "add":
            print(json.dumps(add_sources(directory, args.paths)))
        else:
            print(export_to(directory, args.directory))
        return
    if args.action == "init":
        if args.draft:
            parser.error("init creates a new draft; omit --draft")
        try:
            if args.folder:
                if args.investigation_id or args.study_id:
                    parser.error(
                        "Use --investigation and --study for a standalone folder"
                    )
                initialize(
                    args.folder.resolve(),
                    args.title,
                    args.sources,
                    investigation=args.investigation,
                    study=args.study,
                )
                return
            created = create_local(
                args.title,
                args.investigation,
                args.study,
                args.investigation_id,
                args.study_id,
                args.confirm_new,
            )
            if isinstance(created, dict):
                print(json.dumps(created["matches"], indent=2))
                parser.error(
                    f"Review existing {created['level']} records above. Select a parent ID or use --confirm-new {created['level']} to create separately."
                )
            root = created
        except Problem as error:
            parser.error(
                f"{error.message} Use --investigation and --study, --investigation-id and --study, or --study-id. See drafts for local IDs."
            )
        print("Draft ID:", root.name)
        add_sources(root, [Path(name) for name in args.sources])
        return
    if args.folder:
        root = args.folder.resolve()
    elif args.draft and args.action in ("review", "sync"):
        root = resolve(args.draft)
    elif not args.draft and args.action == "checkout":
        from .connected import checkout

        root = allocate()
        checkout(root, args.origin, args.assay, [])
        print("Draft ID:", root.name)
        add_sources(root, [Path(name) for name in args.sources])
        return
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


if __name__ == "__main__":
    main()
