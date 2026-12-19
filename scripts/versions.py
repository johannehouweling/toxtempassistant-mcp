"""Validate both package versions and maintain the exact core dependency pin."""

import argparse
import tomllib
from pathlib import Path

CORE = Path("packages/core/pyproject.toml")
MCP = Path("packages/mcp/pyproject.toml")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sync", action="store_true", help="Update the pin during release"
    )
    parser.add_argument("--tag", help="Require this Git tag to match both packages")
    args = parser.parse_args()
    version = tomllib.loads(CORE.read_text())["project"]["version"]
    text = MCP.read_text()
    client = tomllib.loads(text)["project"]
    if client["version"] != version or (args.tag and args.tag != f"v{version}"):
        raise SystemExit("Core, client and release tag versions must agree")
    prefix = "toxtempassistant-core=="
    pins = [dep for dep in client["dependencies"] if dep.startswith(prefix)]
    if len(pins) != 1 or text.count(pins[0]) != 1:
        raise SystemExit("Expected exactly one core version pin")
    if pins[0] != prefix + version:
        if not args.sync:
            raise SystemExit("Client must depend on this exact version of core")
        MCP.write_text(text.replace(pins[0], prefix + version))
    print(version)


if __name__ == "__main__":
    main()
