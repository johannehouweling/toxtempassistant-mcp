"""Session-local navigation. Availability is not a substitute for Django permissions."""

from dataclasses import dataclass, field

from toxtempassistant_core.problems import Problem

CONTROLS = {"get_working_context", "set_working_scope"}
LOCAL = {
    "list_drafts",
    "open_draft",
    "start_draft",
    "search_isa",
    "select_sources",
    "check_sources",
    "remove_source",
    "review_draft",
    "get_template",
    "read_source",
    "save_answer",
    "check_draft",
    "export_draft",
}
ACCOUNT = {"get_connection_status", "disconnect_account"}
BROWSE = {"list_assays", "open_assay"}


@dataclass
class WorkingContext:
    scope: str = "undecided"
    account: dict = field(default_factory=dict)
    origin: str = ""
    selection: dict = field(default_factory=dict)
    busy: int = 0
    signin_pending: bool = False
    checkout: str = ""
    editable: bool = False
    awaiting: bool = False

    def available(self) -> set[str]:
        if self.scope == "local":
            return CONTROLS | LOCAL
        if self.scope == "online":
            tools = CONTROLS | ACCOUNT
            if not self.account:
                return tools | {"connect_account"}
            if self.awaiting:
                return tools | {"check_online_write"}
            if self.checkout:
                return tools | {
                    "select_sources",
                    "check_sources",
                    "remove_source",
                    "get_template",
                    "read_source",
                    "save_answer",
                    "check_draft",
                    "submit_online_answers",
                    "discard_online_work",
                }
            tools |= BROWSE
            if self.account.get("isa"):
                tools |= {"list_online_isa", "change_online_access"}
                if self.account.get("create"):
                    tools.add("create_online_record")
                if self.account.get("drafts") and self.editable:
                    tools.add("prepare_online_assay")
            return tools
        return CONTROLS.copy()

    def describe(self) -> dict:
        result: dict = {
            "scope": self.scope,
            "available_actions": sorted(self.available()),
            "selection": self.selection.copy(),
        }
        if self.scope == "undecided":
            result["next"] = (
                "Use set_working_scope with the requested scope. Ask local or online only if unclear. Do not inspect either library yet."
            )
        elif self.scope == "local":
            result["next"] = (
                "Stay local. Use list_drafts or search_isa; show all candidates and confirm non-exact choices. Never invent parents or set confirm_new without approval. Use explicit draft IDs."
            )
        else:
            result["connection"] = {
                "origin": self.origin,
                "verified": bool(self.account),
                "pending": self.signin_pending,
                **self.account,
            }
            result["capabilities"] = {
                "browse": "list_assays" in self.available(),
                "create_assay": "create_online_record" in self.available(),
                "write_answers": self.editable and self.account.get("drafts") is True,
                "draft_grant": self.account.get("drafts") is True,
            }
            if self.checkout:
                result["draft_id"] = self.checkout
            result["creation_url"] = self.origin + "/assay/create/"
            result["next"] = (
                "Sign-in pending. Continue get_connection_status without waiting for a chat reply."
                if self.signin_pending
                else "Call check_online_write to collect browser approval."
                if self.awaiting
                else "Use the online draft_id for sources and proposals. Submit with submit_online_answers."
                if self.checkout
                else "Use list_online_isa for creation or open_assay for drafting. If grant rights are missing, offer change_online_access with consent. Website permissions still apply."
                if self.account.get("isa")
                else "This website supports browsing only through MCP. Use creation_url or review_url if permitted."
                if self.account
                else "Stay online. Call get_connection_status before asking to connect. Never request credentials or suggest switching scopes."
            )
        return result

    def choose(self, scope: str, explicit_switch: bool) -> dict:
        if scope not in ("online", "local"):
            raise Problem(
                "invalid_scope",
                "Unknown working scope.",
                "Use local or online as requested; ask only if unclear.",
                user=True,
            )
        if scope != self.scope:
            if self.scope != "undecided" and not explicit_switch:
                raise Problem(
                    "scope_confirmation_required",
                    f"Working scope remains {self.scope}.",
                    "Only after a researcher explicitly requests a switch, repeat set_working_scope with explicit_switch=true. Otherwise continue the original task.",
                )
            if self.busy:
                raise Problem(
                    "scope_busy",
                    "An operation is still running.",
                    "Wait for the current tool call to finish before switching.",
                )
            self.scope = scope
            self.selection.clear()
            self.account.clear()
        return self.describe()
