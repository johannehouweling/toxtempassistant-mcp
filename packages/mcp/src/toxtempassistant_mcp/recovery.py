"""One safe, actionable error contract for the MCP transport."""

import errno
import json
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import Tool
from toxtempassistant_core.problems import Problem


def classify(exc: Exception, tool: str) -> Problem:
    cause = exc.__cause__ if isinstance(exc, ToolError) else exc
    if isinstance(cause, Problem):
        return cause
    if isinstance(cause, (json.JSONDecodeError, KeyError, UnicodeDecodeError)):
        return Problem(
            "damaged_draft",
            "The saved draft is incomplete or unreadable.",
            "Stop editing. Ask the researcher to preserve the folder and restore a known good .tta.json backup.",
            user=True,
        )
    if isinstance(cause, PermissionError):
        return Problem(
            "permission_denied",
            "Access to local storage was denied.",
            "Ask the researcher to check read/write permissions and close locked files. Do not retry until access is restored.",
            user=True,
        )
    if isinstance(cause, OSError):
        if cause.errno == errno.ENOSPC:
            return Problem(
                "disk_full",
                "Local storage is full; the operation may be incomplete.",
                "Ask the researcher to free disk space, then inspect the draft before retrying.",
                user=True,
            )
        return Problem(
            "storage_unavailable",
            "The local file or directory could not be accessed.",
            "Ask the researcher to check that the drive is mounted and the folder exists and is writable. Check current state before retrying.",
            user=True,
        )
    return Problem(
        "unexpected_failure",
        f"{tool} failed unexpectedly ({type(cause).__name__}).",
        "Stop automatic retries. Ask the researcher to check the saved state and report the tool name and error code without sharing private documents.",
        user=True,
    )


class DesktopServer(FastMCP):
    managed = True

    async def list_tools(self) -> list[Tool]:
        tools = await super().list_tools()
        for tool in tools:
            schema = tool.inputSchema
            schema["additionalProperties"] = False
            if self.managed and "draft_id" in schema["properties"]:
                schema["properties"]["draft_id"].pop("default", None)
                required = schema.setdefault("required", [])
                if "draft_id" not in required:
                    required.append("draft_id")
        return tools

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        tools = {t.name: t.inputSchema for t in await self.list_tools()}
        try:
            if name not in tools:
                raise Problem(
                    "unknown_tool",
                    "No such tool is available in this configuration.",
                    "Refresh tools/list; choose one of: " + ", ".join(tools),
                )
            schema = tools[name]
            fields = schema["properties"]
            types = {"string": str, "boolean": bool, "integer": int}
            issues = [
                f"missing {field}"
                for field in schema.get("required", [])
                if field not in arguments
            ]
            if arguments.keys() - fields.keys():
                issues.append("unexpected field(s)")
            for field, spec in fields.items():
                if (
                    field in arguments
                    and type(arguments[field]) is not types[spec["type"]]
                ):
                    issues.append(f"{field} must be {spec['type']}")
            if issues:
                hint = (
                    "Retry with only these fields: "
                    + (", ".join(fields) or "none (use {})")
                    + "."
                )
                if "draft_id" in fields and self.managed:
                    hint += " Get draft_id from list_drafts or start_draft."
                raise Problem("invalid_arguments", "; ".join(issues), hint)
            return await super().call_tool(name, arguments)
        except (Problem, ToolError) as exc:
            problem = classify(exc, name)
            # FastMCP turns ToolError into isError=true with this JSON as text.
            raise ToolError(
                json.dumps(
                    {
                        "tool": name if name in tools else "unknown",
                        "code": problem.code,
                        "message": problem.message,
                        "next": problem.next_step,
                        "requires_user": problem.user,
                    }
                )
            ) from None
