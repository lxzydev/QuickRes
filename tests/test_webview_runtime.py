import pytest

from quickres import i18n


@pytest.mark.parametrize(("versions", "expected"), [
    ({}, False),
    ({"user": "0.0.0.0", "machine": "0.0.0.0"}, False),
    ({"user": "156.0.1234.5"}, True),
    ({"machine": "156.0.1234.5"}, True),
    ({"user": "invalid"}, False),
    ({"machine": PermissionError()}, None),
    ({"user": PermissionError(), "machine": "156.0.1234.5"}, True),
])
def test_registry_probe_checks_both_scopes(monkeypatch, versions, expected):
    from quickres import webview_runtime as runtime

    opened = []

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def open_key(hive, path, reserved, access):
        scope = "user" if hive == runtime.winreg.HKEY_CURRENT_USER else "machine"
        opened.append(scope)
        assert "F3017226-FE2A-4295-8BDF-00C3A9A7E4C5" in path
        if scope == "machine":
            assert access & runtime.winreg.KEY_WOW64_32KEY
        value = versions.get(scope, FileNotFoundError())
        if isinstance(value, OSError):
            raise value
        key = Key()
        key.value = value
        return key

    monkeypatch.setattr(runtime.winreg, "OpenKey", open_key)
    monkeypatch.setattr(runtime.winreg, "QueryValueEx", lambda key, name: (key.value, runtime.winreg.REG_SZ))
    assert runtime.has_webview2_runtime() is expected
    assert opened == (["user"] if "156.0.1234.5" == versions.get("user") else ["user", "machine"])


@pytest.mark.parametrize(("lang", "download", "labels"), [
    ("ru", True, ("\u0421\u043a\u0430\u0447\u0430\u0442\u044c", "\u0417\u0430\u043a\u0440\u044b\u0442\u044c")),
    ("en", False, ("Download", "Close")),
])
def test_missing_runtime_uses_system_language_and_opens_microsoft_only_on_download(
        monkeypatch, lang, download, labels):
    import webbrowser
    from quickres import webview_runtime as runtime

    monkeypatch.setattr(i18n, "detect_system_language", lambda: lang)
    dialogs = []
    links = []
    monkeypatch.setattr(runtime, "_ask_to_download", lambda *args: dialogs.append(args) or download)
    monkeypatch.setattr(webbrowser, "open", links.append)
    runtime.show_missing_webview2()
    assert dialogs[0][-2:] == labels
    assert "WebView2" in dialogs[0][0]
    assert links == (["https://developer.microsoft.com/microsoft-edge/webview2/#download-section"] if download else [])


def test_native_dialog_passes_custom_labels_and_defaults_to_close(monkeypatch):
    from quickres import webview_runtime as runtime

    def display(config, selected, *_):
        dialog = config._obj
        assert dialog.default_button == 2
        assert dialog.button_count == 2
        assert [(button.id, button.text) for button in dialog.buttons[:2]] == [
            (100, "Download"), (2, "Close"),
        ]
        selected._obj.value = 100
        return 0

    from types import SimpleNamespace
    monkeypatch.setattr(runtime.ctypes, "WinDLL", lambda _: SimpleNamespace(TaskDialogIndirect=display))
    assert runtime._ask_to_download("WebView2 required", "Install it", "Download", "Close")
