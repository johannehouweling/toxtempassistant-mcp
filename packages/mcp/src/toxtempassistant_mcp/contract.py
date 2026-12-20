"""Personal API wire contract, independent of package and questionnaire versions."""

from datetime import datetime

import httpx
from toxtempassistant_core.problems import Problem

API_VERSION = 1
VERSION_HEADER = "X-TTA-MCP-Version"


def mismatch(version: object) -> Problem:
    if type(version) is int and version > API_VERSION:
        action = "Tell the researcher to update ToxTempAssistant MCP from https://github.com/johannehouweling/toxtempassistant-mcp#install-once, restart the MCP connection and reconnect. Do not retry sign-in first."
    elif type(version) is int and version < API_VERSION:
        action = "Ask the site administrator to update the website before reconnecting."
    else:
        action = "Ask the administrator to check the website deployment and API version. Do not retry sign-in or change scope."
    return Problem(
        "incompatible_api_version",
        "The website and desktop MCP do not agree on the API version.",
        action,
        user=True,
    )


def check_response(response: httpx.Response) -> None:
    if response.status_code == 412:
        try:
            data = response.json()
        except ValueError:
            data = None
        raise mismatch(data.get("api_version") if isinstance(data, dict) else None)


def validate_account(data: dict) -> dict:
    version = data.get("api_version") if isinstance(data, dict) else None
    if type(version) is not int or version != API_VERSION:
        raise mismatch(version)
    permissions = data.get("permissions")
    memberships = data.get("workspaces")
    try:
        expiry = datetime.fromisoformat(data.get("expires_at", ""))
    except (ValueError, TypeError):
        expiry = None
    if (
        type(data.get("id")) is not int
        or not expiry
        or not expiry.tzinfo
        or not isinstance(permissions, dict)
        or permissions.get("read") is not True
        or not all(type(permissions.get(k)) is bool for k in ("create", "drafts"))
        or not isinstance(memberships, list)
        or not all(
            isinstance(m, dict)
            and type(m.get("id")) is int
            and isinstance(m.get("name"), str)
            and isinstance(m.get("role"), str)
            for m in memberships
        )
    ):
        raise Problem(
            "invalid_online_response",
            "The website returned an incomplete or invalid account response.",
            "Ask the site administrator to check the API deployment. Missing permissions are not read-only access.",
            user=True,
        )
    return data
