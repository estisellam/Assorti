"""Locate bundled Qt plugins and configure process environment before QApplication."""

from __future__ import annotations

import importlib.util
import logging
import os
import stat
import sys
from pathlib import Path

logger = logging.getLogger("desktop.qt")

# Finder UF_HIDDEN; Qt's QDir skips these files, so cocoa appears missing.
_UF_HIDDEN = getattr(stat, "UF_HIDDEN", 0x8000)


def configure_qt_plugin_environment() -> bool:
    """Set QT plugin and framework paths if they are not already defined.

    Must run before importing PySide6.QtWidgets so macOS can load the cocoa plugin.
    Returns True when a platforms directory was resolved.
    """
    spec = importlib.util.find_spec("PySide6")
    if spec is None or spec.origin is None:
        _log_qt_error(
            "PySide6 is not installed in this Python environment. "
            "Install it with: pip install PySide6"
        )
        return False

    package_root = Path(spec.origin).resolve().parent
    plugins_dir, lib_dir = _resolve_qt_plugin_paths(package_root)
    platforms_dir = plugins_dir / "platforms" if plugins_dir is not None else None

    if plugins_dir is None or platforms_dir is None or not platforms_dir.is_dir():
        _log_qt_error(
            "Could not locate Qt platform plugins under "
            f"{package_root}. Set QT_QPA_PLATFORM_PLUGIN_PATH to the "
            "directory that contains libqcocoa.dylib (macOS) or "
            "libqxcb.so (Linux)."
        )
        return False

    os.environ.setdefault("QT_PLUGIN_PATH", str(plugins_dir))
    os.environ.setdefault("QT_QPA_PLATFORM_PLUGIN_PATH", str(platforms_dir))

    if sys.platform == "darwin" and lib_dir is not None and lib_dir.is_dir():
        os.environ.setdefault("DYLD_FRAMEWORK_PATH", str(lib_dir))
        existing_library = os.environ.get("DYLD_LIBRARY_PATH", "")
        if str(lib_dir) not in existing_library.split(":"):
            os.environ["DYLD_LIBRARY_PATH"] = (
                f"{lib_dir}:{existing_library}" if existing_library else str(lib_dir)
            )

    if sys.platform == "darwin":
        cleared = _clear_macos_hidden_flags(plugins_dir)
        if cleared:
            logger.info(
                "Cleared macOS hidden flags on %d Qt plugin path(s) so Qt can load cocoa",
                cleared,
            )

    cocoa_plugin = platforms_dir / "libqcocoa.dylib"
    if sys.platform == "darwin" and not cocoa_plugin.exists():
        _log_qt_error(
            f"Qt cocoa platform plugin was not found at {cocoa_plugin}. "
            "Reinstall PySide6 or point QT_QPA_PLATFORM_PLUGIN_PATH at the "
            "correct platforms directory."
        )
        return False

    if sys.platform == "darwin" and _is_macos_hidden(cocoa_plugin):
        _log_qt_error(
            f"Qt cannot see {cocoa_plugin.name} because it is marked hidden. "
            f"Run: chflags -R nohidden '{plugins_dir}'"
        )
        return False

    logger.info("Qt platform plugins: %s", platforms_dir)
    return True


def _resolve_qt_plugin_paths(package_root: Path) -> tuple[Path | None, Path | None]:
    plugin_candidates = (
        package_root / "Qt" / "plugins",
        package_root / "Qt6" / "plugins",
        package_root / "plugins",
    )
    lib_candidates = (
        package_root / "Qt" / "lib",
        package_root / "Qt6" / "lib",
        package_root / "lib",
    )
    plugins_dir = next(
        (path for path in plugin_candidates if (path / "platforms").is_dir()),
        None,
    )
    lib_dir = next((path for path in lib_candidates if path.is_dir()), None)
    return plugins_dir, lib_dir


def _is_macos_hidden(path: Path) -> bool:
    if sys.platform != "darwin":
        return False
    try:
        return bool(path.stat().st_flags & _UF_HIDDEN)
    except OSError:
        return False


def _clear_macos_hidden_flags(root: Path) -> int:
    """Clear UF_HIDDEN so Qt's QDir enumerates plugin dylibs.

    pip-installed files under Documents are often marked hidden. Qt then
    reports that cocoa cannot be found even though libqcocoa.dylib exists.
    """
    if sys.platform != "darwin" or not root.exists():
        return 0

    cleared = 0
    for path in [root, *root.rglob("*")]:
        try:
            flags = path.stat().st_flags
        except OSError:
            continue
        if not flags & _UF_HIDDEN:
            continue
        try:
            os.chflags(path, flags & ~_UF_HIDDEN)
        except OSError as exc:
            logger.warning("Could not clear macOS hidden flag on %s: %s", path, exc)
            continue
        cleared += 1
    return cleared


def _log_qt_error(message: str) -> None:
    logger.error(message)
    print(f"ERROR desktop.qt: {message}", file=sys.stderr)
