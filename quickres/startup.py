"""Per-user Windows login registration and QuickRes launch preferences."""

import subprocess
import sys
import winreg
from pathlib import Path

CONFIG_OPTIONS = ("start_in_tray", "minimize_to_tray", "start_hotkey_on_launch")
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALUE_NAME = "QuickRes"


def login_command(executable, *, frozen):
    executable = Path(executable)
    if not frozen:
        windowless = executable.with_name("pythonw.exe")
        return subprocess.list2cmdline([
            str(windowless if windowless.is_file() else executable),
            str(Path(__file__).resolve().parents[1] / "main.py"),
        ])
    current = executable.parent
    root = current.parent
    stub = root / executable.name
    if (current.name.casefold() == "current" and (current / "sq.version").is_file()
            and (root / "Update.exe").is_file() and stub.is_file()):
        executable = stub
    return subprocess.list2cmdline([str(executable)])


def login_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            command, kind = winreg.QueryValueEx(key, _VALUE_NAME)
            return kind == winreg.REG_SZ and bool(command)
    except FileNotFoundError:
        return False


def set_login_enabled(enabled):
    if enabled:
        command = login_command(sys.executable, frozen=getattr(sys, "frozen", False))
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, _VALUE_NAME, 0, winreg.REG_SZ, command)
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, _VALUE_NAME)
    except FileNotFoundError:
        pass


def remove_login_entry_on_uninstall(*_args):
    """Leave a registration owned by another QuickRes installation intact."""
    command = login_command(sys.executable, frozen=True)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            registered, kind = winreg.QueryValueEx(key, _VALUE_NAME)
            if kind == winreg.REG_SZ and registered == command:
                winreg.DeleteValue(key, _VALUE_NAME)
    except FileNotFoundError:
        pass
    except OSError as exc:
        from quickres.config import log_msg

        log_msg(f"Could not remove QuickRes login entry during uninstall: {exc}")
