from types import SimpleNamespace

import pytest

from quickres.webview import app


class Event:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def fire(self):
        for handler in self.handlers:
            handler()


@pytest.mark.parametrize("icon_ok", [True, False])
def test_silent_launch_only_hides_if_tray_is_available(monkeypatch, icon_ok):
    monkeypatch.setattr(app.config, "load_config", lambda: {"start_in_tray": True})
    window = SimpleNamespace(events=SimpleNamespace(before_show=Event(), loaded=Event(),
                             resized=Event(), closing=Event()), native=None)
    calls = []
    window.show = lambda: calls.append("show")
    window.run_js = lambda script: None

    def show_icon():
        calls.append("icon")
        return icon_ok

    monkeypatch.setattr(app, "WindowsTray", lambda _: SimpleNamespace(show_icon=show_icon, close=lambda: calls.append("close")), raising=False)

    def create(*args, **kwargs):
        window.hidden = kwargs.get("hidden", False)
        assert window.hidden is True
        return window

    def start():
        window.events.before_show.fire()
        assert window.hidden is True
        window.events.loaded.fire()
        window.events.closing.fire()

    app.run_app(create_window_fn=create, start_fn=start)
    assert calls == (["icon", "close"] if icon_ok else ["icon", "show", "close"])


def test_minimize_is_conditional_and_icon_precedes_hiding(monkeypatch):
    from quickres.webview.tray import WindowsTray
    from quickres import config

    settings = {}
    calls = []
    form = SimpleNamespace(WindowState="Minimized", Resize=Event(), Hide=lambda: calls.append("hide"))
    tray = WindowsTray(SimpleNamespace(native=form))
    monkeypatch.setattr(config, "load_config", lambda: settings)
    monkeypatch.setattr(tray, "show_icon", lambda: calls.append("icon") or True)
    form.Resize.fire()
    assert calls == []
    settings["minimize_to_tray"] = True
    form.Resize.fire()
    assert calls == ["icon", "hide"]
    monkeypatch.setattr(tray, "show_icon", lambda: False)
    form.Resize.fire()
    assert calls == ["icon", "hide"]


@pytest.mark.parametrize(("theme", "color"), [("dark", "#08080a"), ("light", "#f4f4f2")])
def test_normal_start_waits_for_loaded_content_and_matches_theme(monkeypatch, theme, color):
    monkeypatch.setattr(app.config, "load_config", lambda: {"theme": theme})
    calls = []
    window = SimpleNamespace(events=SimpleNamespace(before_show=Event(), loaded=Event(),
                             closing=Event(), resized=Event()), native=None)
    window.show = lambda: calls.append("show")
    window.run_js = lambda script: calls.append(script)
    monkeypatch.setattr(app, "WindowsTray", lambda _: SimpleNamespace(close=lambda: None))

    def create(*args, **kwargs):
        assert kwargs["hidden"] is True
        assert kwargs["background_color"] == color
        return window

    def start():
        window.events.before_show.fire()
        assert calls == []
        window.events.loaded.fire()
        window.events.loaded.fire()
        assert theme in calls[0]
        assert calls.count("show") == 1
        window.events.closing.fire()

    app.run_app(create_window_fn=create, start_fn=start)
