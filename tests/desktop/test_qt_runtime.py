"""Tests for Qt plugin path configuration before QApplication."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from core.qt_runtime import (
    _clear_macos_hidden_flags,
    _is_macos_hidden,
    configure_qt_plugin_environment,
)


def test_configure_qt_plugin_environment_sets_platform_plugin_path(
    monkeypatch,
) -> None:
    """macOS cocoa launches require QT_QPA_PLATFORM_PLUGIN_PATH to be populated."""
    monkeypatch.delenv("QT_PLUGIN_PATH", raising=False)
    monkeypatch.delenv("QT_QPA_PLATFORM_PLUGIN_PATH", raising=False)
    monkeypatch.delenv("DYLD_FRAMEWORK_PATH", raising=False)

    resolved = configure_qt_plugin_environment()

    assert resolved is True
    plugin_path = Path(os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"])
    assert plugin_path.name == "platforms"
    assert plugin_path.is_dir()
    assert os.environ["QT_PLUGIN_PATH"]
    if os.environ.get("DYLD_FRAMEWORK_PATH"):
        assert Path(os.environ["DYLD_FRAMEWORK_PATH"]).is_dir()


def test_configure_qt_plugin_environment_respects_existing_paths(
    monkeypatch,
) -> None:
    """Existing environment values are not overwritten."""
    monkeypatch.setenv("QT_QPA_PLATFORM_PLUGIN_PATH", "/custom/platforms")
    monkeypatch.setenv("DYLD_FRAMEWORK_PATH", "/custom/lib")

    configure_qt_plugin_environment()

    assert os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] == "/custom/platforms"
    assert os.environ["DYLD_FRAMEWORK_PATH"] == "/custom/lib"


@pytest.mark.skipif(sys.platform != "darwin", reason="UF_HIDDEN is a macOS file flag")
def test_clear_macos_hidden_flags_unhides_plugin_dylibs(tmp_path: Path) -> None:
    """Qt QDir skips UF_HIDDEN files, so cocoa plugins must not stay hidden."""
    plugin = tmp_path / "libqcocoa.dylib"
    plugin.write_bytes(b"")
    os.chflags(plugin, plugin.stat().st_flags | stat.UF_HIDDEN)
    assert _is_macos_hidden(plugin) is True

    cleared = _clear_macos_hidden_flags(tmp_path)

    assert cleared == 1
    assert _is_macos_hidden(plugin) is False
