"""One personal desktop grant per HTTPS origin, only in a native OS vault."""

import json
import re
from datetime import UTC, datetime

import keyring
from keyring.backend import KeyringBackend
from keyring.backends.chainer import ChainerBackend

SERVICE = "toxtempassistant-mcp"
NATIVE = {
    "keyring.backends.macOS.Keyring",
    "keyring.backends.Windows.WinVaultKeyring",
    "keyring.backends.SecretService.Keyring",
    "keyring.backends.libsecret.Keyring",
    "keyring.backends.kwallet.DBusKeyring",
}


def native_backend() -> KeyringBackend | None:
    backend = keyring.get_keyring()
    candidates = backend.backends if isinstance(backend, ChainerBackend) else [backend]
    for item in candidates:
        cls = type(item)
        if f"{cls.__module__}.{cls.__name__}" in NATIVE:
            return item
    return None


class Vault:
    """Do not open the OS vault until the user requests an online operation."""

    def __init__(self, origin: str):
        self.origin = origin
        self.loaded = False
        self.remembered = False
        self.storage = "session"

    def restore(self) -> str:
        if self.loaded:
            return ""
        self.loaded = True
        try:
            backend = native_backend()
            if backend is None:
                return ""
            raw = backend.get_password(SERVICE, self.origin)
            self.storage = "persistent"
            if not raw:
                return ""
            record = json.loads(raw)
            if datetime.fromisoformat(record["expires_at"]) <= datetime.now(UTC):
                backend.delete_password(SERVICE, self.origin)
                return ""
            value = record["grant"]
            if isinstance(value, str) and re.fullmatch(
                r"tta_mcp_[A-Za-z0-9_-]{1,120}", value
            ):
                self.remembered = True
                return value
        except Exception:  # noqa: BLE001 - native backends raise platform-specific errors
            return ""
        return ""

    def save(self, grant: str, expires_at: str) -> None:
        if self.storage != "persistent":
            return
        try:
            if datetime.fromisoformat(expires_at) <= datetime.now(UTC):
                return
            backend = native_backend()
            if backend is not None:
                backend.set_password(
                    SERVICE,
                    self.origin,
                    json.dumps({"grant": grant, "expires_at": expires_at}),
                )
                self.remembered = True
            else:
                self.storage = "session"
        except Exception:  # noqa: BLE001 - never fall back to a file or expose native errors
            self.remembered = False
            self.storage = "session"

    def forget(self, expected: str = "") -> bool:
        # Never restore a stale entry after a failed delete in this process.
        self.loaded = True
        self.remembered = False
        try:
            backend = native_backend()
            if backend is None:
                return False
            saved = backend.get_password(SERVICE, self.origin)
            if saved and (not expected or json.loads(saved)["grant"] == expected):
                backend.delete_password(SERVICE, self.origin)
            return True
        except Exception:  # noqa: BLE001 - report incomplete deletion without secret details
            return False
