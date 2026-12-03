"""Fast Windows WebView2 Runtime detection and a native missing-runtime dialog."""

import ctypes
import winreg

_RUNTIME_KEY = r"Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
_DOWNLOAD_URL = "https://developer.microsoft.com/microsoft-edge/webview2/#download-section"


def has_webview2_runtime() -> bool | None:
    """Return None if the registry could not establish whether the runtime is present."""
    unreadable = False
    for hive, view in ((winreg.HKEY_CURRENT_USER, 0), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY)):
        try:
            with winreg.OpenKey(hive, _RUNTIME_KEY, 0, winreg.KEY_READ | view) as key:
                version, _ = winreg.QueryValueEx(key, "pv")
        except FileNotFoundError:
            continue
        except OSError:
            unreadable = True
            continue
        parts = version.split(".") if isinstance(version, str) else ()
        if len(parts) == 4 and all(part.isdecimal() for part in parts) and any(int(part) for part in parts):
            return True
    return None if unreadable else False


def _ask_to_download(title, message, download_label, close_label):
    from ctypes import wintypes

    class Button(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("id", ctypes.c_int), ("text", wintypes.LPCWSTR)]

    class Dialog(ctypes.Structure):
        _pack_ = 1
        _fields_ = [
            ("size", wintypes.UINT),
            ("parent", wintypes.HWND),
            ("instance", wintypes.HINSTANCE),
            ("flags", ctypes.c_int),
            ("common_buttons", ctypes.c_int),
            ("title", wintypes.LPCWSTR),
            ("icon", ctypes.c_void_p),
            ("instruction", wintypes.LPCWSTR),
            ("content", wintypes.LPCWSTR),
            ("button_count", wintypes.UINT),
            ("buttons", ctypes.POINTER(Button)),
            ("default_button", ctypes.c_int),
            ("radio_count", wintypes.UINT),
            ("radios", ctypes.POINTER(Button)),
            ("default_radio", ctypes.c_int),
            ("verification_text", wintypes.LPCWSTR),
            ("expanded_info", wintypes.LPCWSTR),
            ("expanded_control_text", wintypes.LPCWSTR),
            ("collapsed_control_text", wintypes.LPCWSTR),
            ("footer_icon", ctypes.c_void_p),
            ("footer_text", wintypes.LPCWSTR),
            ("callback", ctypes.c_void_p),
            ("callback_data", ctypes.c_ssize_t),
            ("width", wintypes.UINT),
        ]

    download_id, close_id = 100, 2  # IDCANCEL also handles Escape and the title-bar close button.
    buttons = (Button * 2)(Button(download_id, download_label), Button(close_id, close_label))
    dialog = Dialog(
        size=ctypes.sizeof(Dialog), flags=0x8, title="QuickRes", icon=0xFFFE,
        instruction=title, content=message, button_count=len(buttons), buttons=buttons,
        default_button=close_id,
    )
    selected = ctypes.c_int()
    try:
        display = ctypes.WinDLL("comctl32").TaskDialogIndirect
        display.argtypes = (ctypes.POINTER(Dialog), ctypes.POINTER(ctypes.c_int), ctypes.c_void_p, ctypes.c_void_p)
        display.restype = ctypes.c_long
        if display(ctypes.byref(dialog), ctypes.byref(selected), None, None) >= 0:
            return selected.value == download_id
    except (AttributeError, OSError):
        pass

    # Legacy common-controls fallback. Keep the download URL available without WebView2.
    text = f"{title}\n\n{message}\n\n{download_label}: {_DOWNLOAD_URL}"
    return ctypes.windll.user32.MessageBoxW(None, text, "QuickRes", 0x114) == 6


def show_missing_webview2():
    from quickres import i18n

    lang = i18n.detect_system_language()
    if _ask_to_download(
        i18n.t("startup_webview2_title", lang=lang),
        i18n.t("startup_webview2_message", lang=lang),
        i18n.t("startup_download", lang=lang),
        i18n.t("startup_close", lang=lang),
    ):
        import webbrowser

        webbrowser.open(_DOWNLOAD_URL)
