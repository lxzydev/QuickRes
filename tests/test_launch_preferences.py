from pathlib import Path

import pytest

from quickres import config, display, hotkey
from quickres.webview import bridge


@pytest.fixture
def api(tmp_path, monkeypatch):
    for name, file in (("CONFIG_PATH", "config.json"), ("PENDING_PATH", "pending.json"), ("LOG_PATH", "quickres.log")):
        monkeypatch.setattr(config, name, str(tmp_path / file))
    monkeypatch.setattr(config, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(display, "get_current_resolution", lambda: (1920, 1080))
    monkeypatch.setattr(display, "get_supported_resolutions", lambda: {(1920, 1080), (1440, 1080)})
    monkeypatch.setattr(display, "detect_gpu_vendors", lambda: {"nvidia"})
    config.update_config({"language": "en"})
    return bridge.Api()


def test_start_on_launch_uses_saved_profile_once_after_recovery(api, monkeypatch):
    config.update_config({"start_hotkey_on_launch": True, "hotkey": "F8",
                          "native_res": "1920x1080", "stretched_res": "1440x1080"})
    calls = []
    monkeypatch.setattr(api, "recover_on_boot", lambda: calls.append("recover") or {})
    monkeypatch.setattr(hotkey.HotkeyToggle, "start", lambda toggle: calls.append(toggle.key_name))

    initial = api.get_initial_state()["data"]
    assert initial["hotkey"]["running"] is True
    assert initial["hotkey_startup_error"] is None
    assert calls == ["recover", "F8"]
    assert api.get_initial_state()["data"]["hotkey"]["running"] is True
    assert calls.count("F8") == 1


@pytest.mark.parametrize("stretched", [None, "1620x1080"])
def test_failed_auto_start_preserves_profile_and_can_open_panel(api, monkeypatch, stretched):
    config.update_config({"start_hotkey_on_launch": True,
                          "native_res": "1920x1080", "stretched_res": stretched})
    monkeypatch.setattr(hotkey.HotkeyToggle, "start", lambda _: pytest.fail("profile should not be registered"))
    before = config.load_config()
    initial = api.get_initial_state()
    assert initial["ok"]
    assert initial["data"]["hotkey"]["running"] is False
    assert initial["data"]["hotkey_startup_error"]
    assert config.load_config() == before


def test_disabling_at_launch_counts_as_the_process_start(api, monkeypatch):
    config.update_config({"native_res": "1920x1080", "stretched_res": "1440x1080"})
    monkeypatch.setattr(hotkey.HotkeyToggle, "start", lambda _: pytest.fail("boot retry started the hotkey"))
    assert not api.get_initial_state()["data"]["hotkey"]["running"]
    assert api.set_launch_preference("start_hotkey_on_launch", True)["ok"]
    assert not api.get_initial_state()["data"]["hotkey"]["running"]


def test_launch_preference_writes_only_the_selected_setting(api, monkeypatch):
    from quickres import startup

    login = []
    monkeypatch.setattr(startup, "login_enabled", lambda: bool(login and login[-1]))
    monkeypatch.setattr(startup, "set_login_enabled", login.append)
    assert api.get_launch_preferences()["data"] == {
        "start_on_login": False, "start_in_tray": False,
        "minimize_to_tray": False, "start_hotkey_on_launch": False,
    }
    assert api.set_launch_preference("start_in_tray", True)["ok"]
    assert api.set_launch_preference("start_on_login", True)["ok"]
    assert not api.set_launch_preference("start_in_tray", "false")["ok"]
    assert not api.set_launch_preference("theme", True)["ok"]
    assert api.get_launch_preferences()["data"]["start_on_login"] is True
    assert config.load_config() == {"language": "en", "start_in_tray": True}
    assert login == [True]


def test_login_command_uses_the_stable_velo_stub_and_quotes_paths(tmp_path):
    from quickres import startup

    root = tmp_path / "Quick Res"
    current = root / "current"
    current.mkdir(parents=True)
    for path in (root / "QuickRes.exe", root / "Update.exe", current / "sq.version", current / "QuickRes.exe"):
        path.touch()
    assert startup.login_command(current / "QuickRes.exe", frozen=True) == f'"{root / "QuickRes.exe"}"'
    portable = tmp_path / "Portable App.exe"
    assert startup.login_command(portable, frozen=True) == f'"{portable}"'


def test_login_toggle_and_uninstall_ownership(monkeypatch, tmp_path):
    import uuid
    import winreg
    from quickres import startup

    key_name = rf"Software\QuickRes-Test-{uuid.uuid4()}"
    monkeypatch.setattr(startup, "_RUN_KEY", key_name)
    monkeypatch.setattr(startup.sys, "executable", str(tmp_path / "Quick Res.exe"))
    monkeypatch.setattr(startup.sys, "frozen", True, raising=False)

    assert not startup.login_enabled()
    startup.set_login_enabled(False)
    try:
        startup.set_login_enabled(True)
        assert startup.login_enabled()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_name) as key:
            assert winreg.QueryValueEx(key, "QuickRes") == (
                f'"{tmp_path / "Quick Res.exe"}"', winreg.REG_SZ,
            )
        startup.remove_login_entry_on_uninstall()
        assert not startup.login_enabled()
        startup.set_login_enabled(True)
        monkeypatch.setattr(startup.sys, "executable", str(tmp_path / "Another QuickRes.exe"))
        startup.remove_login_entry_on_uninstall()
        assert startup.login_enabled()
        startup.set_login_enabled(False)
        assert not startup.login_enabled()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_name)
