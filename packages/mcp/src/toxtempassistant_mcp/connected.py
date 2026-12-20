"""Shared HTTPS client and terminal-only checkout and write operations."""

import json
import sys
from getpass import getpass
from pathlib import Path

import httpx
from toxtempassistant_core import initialize, load, report, write

from .contract import API_VERSION, VERSION_HEADER, check_response, validate_account


def read(api: httpx.Client, path: str) -> dict:
    response = api.get(path)
    check_response(response)
    data = response.raise_for_status().json()
    return validate_account(data) if path == "me/" else data


def validate_origin(origin: str) -> httpx.URL:
    url = httpx.URL(origin)
    if (
        url.scheme != "https"
        or not url.host
        or url.path != "/"
        or url.userinfo
        or url.query
        or url.fragment
    ):
        raise ValueError("Supply the HTTPS origin of your ToxTempAssistant installation")
    return url


def client(origin: str) -> httpx.Client:
    """Authenticate only to an explicit HTTPS origin provided by the researcher."""
    url = validate_origin(origin)
    if not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal for connected commands")
    grant = getpass(f"Enter personal grant from {url.join('/account/mcp/')}: ")
    return api_client(origin, grant)


def api_client(origin: str, grant: str) -> httpx.Client:
    url = validate_origin(origin)
    return httpx.Client(
        base_url=url.join("/api/preview/mcp/"),
        timeout=30,
        headers={"Authorization": f"Bearer {grant}", VERSION_HEADER: str(API_VERSION)},
    )


def listing(origin: str) -> None:
    """Display the signed-in account, memberships and assay choices."""
    with client(origin) as api:
        for path in ("me/", "assays/"):
            sys.stdout.write(
                json.dumps(
                    read(api, path),
                    indent=2,
                )
                + "\n"
            )


def checkout(root: Path, origin: str, assay: int, sources: list[str]) -> None:
    """Initialize a connected folder, retaining no credential."""
    with client(origin) as api:
        user = read(api, "me/")
        data = read(api, f"assays/{assay}/")
    data.update(origin=origin.rstrip("/"), user=user["id"])
    initialize(root, data["title"], sources, data)
    sys.stdout.write("Web review: " + data["origin"] + data["review"] + "\n")


def payload(state: dict) -> dict:
    """Explicit allowlist. Local review, quotations and source metadata stay here."""
    remote = state["remote"]
    if not remote:
        raise ValueError("Local-only draft: no server destination")
    changes = {}
    for key, answer in state["answers"].items():
        old = remote["answers"].get(key, {})
        abstained = answer["status"] == "not_in_sources"
        if old.get("text") == answer["text"] and old.get("abstained") == abstained:
            continue
        changes[key] = {
            "text": answer["text"],
            "abstained": abstained,
            "revision": old.get("revision"),
        }
    return {"template": remote["template"], "changes": changes}


def sync(root: Path, origin: str) -> None:
    """Confirm the exact outgoing payload, and advance only submitted revisions."""
    state = load(root)
    body = payload(state)
    remote = state["remote"]
    if origin.rstrip("/") != remote["origin"]:
        raise ValueError("Use the original checkout server")
    if not body["changes"]:
        sys.stdout.write("No changes.\n")
        return
    if report(root, state)["invalid"]:
        raise ValueError("Resolve invalid evidence before syncing")
    with client(origin) as api:
        me = read(api, "me/")
        if me["id"] != remote["user"] or not me["permissions"]["drafts"]:
            raise ValueError("Use the original account with draft permission")
        sys.stdout.write(f"Send to {origin} assay {remote['id']} as user {me['id']}:\n")
        sys.stdout.write(json.dumps(body, indent=2) + "\n")
        if (
            input("Answers may disclose confidential data. Type SEND to upload: ")
            != "SEND"
        ):
            return
        response = api.post(f"assays/{remote['id']}/sync/", json=body)
        check_response(response)
        if response.status_code == 409:
            sys.stderr.write(json.dumps(response.json()) + "\nNo changes applied.\n")
            raise SystemExit(1)
        revisions = response.raise_for_status().json()["revisions"]
    latest = load(root)
    for key, change in body["changes"].items():
        latest["remote"]["answers"][key] = {
            **change,
            "revision": revisions[key],
            "accepted": False,
            "linked": False,
        }
    write(root / ".tta.json", json.dumps(latest))
    sys.stdout.write(
        "Drafts saved. Web review: " + remote["origin"] + remote["review"] + "\n"
    )
