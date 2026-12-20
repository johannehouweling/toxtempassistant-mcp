"""One safe, actionable error contract for the MCP transport."""

import errno
import json
from typing import Any

from mcp.server import NotificationOptions
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.stdio import stdio_server
from mcp.types import Tool
from toxtempassistant_core.problems import Problem

from .working import CONTROLS, WorkingContext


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
    static_tools = False
    working: WorkingContext

    async def run_stdio_async(self) -> None:
        options = self._mcp_server.create_initialization_options(
            notification_options=NotificationOptions(
                tools_changed=self.managed and not self.static_tools
            )
        )
        async with stdio_server() as (reader, writer):
            await self._mcp_server.run(reader, writer, options)

    async def list_tools(self) -> list[Tool]:
        tools = await self.all_tools()
        # Cline can retain the initial catalog for the entire stdio session.
        if self.managed and not self.static_tools:
            try:
                params = self._mcp_server.request_context.session.client_params
            except LookupError:
                params = None
            if params and params.clientInfo.name.casefold().startswith("cline"):
                self.static_tools = True
        if not self.managed or self.static_tools:
            return tools
        available = self.working.available()
        return [tool for tool in tools if tool.name in available]

    async def all_tools(self) -> list[Tool]:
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
        tools = {t.name: t.inputSchema for t in await self.all_tools()}
        before = self.working.available()
        try:
            if self.managed and name in tools and name not in before:
                scope = self.working.scope
                if scope == "online" and name in ("open_assay", "list_assays"):
                    raise Problem(
                        "not_connected",
                        "Online access has not been verified.",
                        "Use get_connection_status, then connect_account with consent. Stay online.",
                    )
                raise Problem(
                    "out_of_scope",
                    f"Tool unavailable. Working scope: {scope}.",
                    "Call get_working_context. Use only available_actions. Never switch to work around a missing capability. Select a scope only if undecided or explicitly requested.",
                )
            if name not in tools:
                raise Problem(
                    "unknown_tool",
                    "No such tool is available in this configuration.",
                    "Refresh tools/list; choose one of: "
                    + ", ".join(sorted(before if self.managed else tools)),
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
            tracked = self.managed and name not in CONTROLS
            if tracked:
                self.working.busy += 1
            try:
                return await super().call_tool(name, arguments)
            finally:
                if tracked:
                    self.working.busy -= 1
                if (
                    self.managed
                    and not self.static_tools
                    and before != self.working.available()
                ):
                    try:
                        session = self._mcp_server.request_context.session
                    except LookupError:
                        pass  # Direct Python caller, not a protocol session.
                    else:
                        await session.send_tool_list_changed()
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
