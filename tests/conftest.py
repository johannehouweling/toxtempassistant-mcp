"""Tests never read or modify a developer's desktop keyring."""

import pytest


@pytest.fixture(autouse=True)
def no_desktop_keyring(monkeypatch):
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    monkeypatch.setattr("keyring.get_keyring", lambda: None)
