import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import quickres.config as config


def _use_tmp_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(config, "CONFIG_PATH", os.path.join(str(tmp_path), "config.json"))


def _make_slow_load(orig_load, delay):
    def _slow_load():
        cfg = orig_load()
        # Widen the window between the read and the write so two concurrent
        # update_config() callers are very likely to both read the same
        # pre-update snapshot when the read-modify-write isn't serialized.
        time.sleep(delay)
        return cfg

    return _slow_load


def test_concurrent_update_config_calls_do_not_lose_either_update(monkeypatch, tmp_path):
    # Regression test for the unsynchronized read-modify-write race in
    # update_config(): pywebview dispatches every JS->Python bridge call on
    # its own new thread, and set_theme/set_language/start_hotkey all call
    # update_config() with no lock. Two callers racing on separate threads
    # can each load the same stale config, apply their own single key, and
    # save -- whichever save lands last silently discards the other
    # caller's key. update_config() must serialize its whole
    # load-modify-save sequence so both updates survive.
    _use_tmp_paths(monkeypatch, tmp_path)
    config.save_config({})

    orig_load = config.load_config
    monkeypatch.setattr(config, "load_config", _make_slow_load(orig_load, 0.2))

    def _update_lang():
        config.update_config({"language": "en"})

    def _update_theme():
        config.update_config({"theme": "dark"})

    t1 = threading.Thread(target=_update_lang)
    t2 = threading.Thread(target=_update_theme)

    t1.start()
    time.sleep(0.05)  # Ensure t1 has already entered load_config's read.
    t2.start()

    t1.join(timeout=5)
    t2.join(timeout=5)
    assert not t1.is_alive()
    assert not t2.is_alive()

    final = orig_load()
    assert final.get("language") == "en"
    assert final.get("theme") == "dark"


def test_update_waits_for_an_open_config_reader(monkeypatch, tmp_path):
    _use_tmp_paths(monkeypatch, tmp_path)
    assert config.save_config({"theme": "light"})
    reader_open = threading.Event()
    release_reader = threading.Event()
    writer_started = threading.Event()
    writer_finished = threading.Event()
    load_json = config.json.load

    def hold_first_read(stream):
        if not reader_open.is_set():
            reader_open.set()
            assert release_reader.wait(timeout=5)
        return load_json(stream)

    def update():
        writer_started.set()
        try:
            return config.update_config({"theme": "dark"})
        finally:
            writer_finished.set()

    monkeypatch.setattr(config.json, "load", hold_first_read)
    with ThreadPoolExecutor(max_workers=2) as pool:
        reader = pool.submit(config.load_config)
        try:
            assert reader_open.wait(timeout=5)
            writer = pool.submit(update)
            assert writer_started.wait(timeout=5)
            finished_while_open = writer_finished.wait(timeout=0.25)
        finally:
            release_reader.set()
        assert reader.result(timeout=5) == {"theme": "light"}
        assert not finished_while_open
        assert writer.result(timeout=5) == {"theme": "dark"}
    assert config.load_config() == {"theme": "dark"}
