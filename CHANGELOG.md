# Changelog

## 1.4.1

### Changed

- The Updates dialog shows what changed in the new version before you download it, with Download and Cancel buttons and a link to the matching GitHub release.
- QuickRes can still download an update if its release notes are unavailable.

### Fixed

- QuickRes starts with default settings when its configuration file is damaged or has the wrong format. An invalid language setting falls back to the Windows language.
- If the window fails to open, the error shows where to find the startup log. QuickRes asks you to install WebView2 only when it confirms the runtime is missing.
- Rapid clicks on the update buttons no longer start duplicate checks or downloads.

## 1.4.0

### Added

- Save driver-supported custom resolutions and reuse them in Quick Resolutions and both hotkey lists. Saving keeps your current display mode. Presets survive restarts and can be removed, and QuickRes checks that a mode is still supported when you apply it or start a hotkey.
- Open QuickRes when you sign in to Windows, start in the system tray, send the window to the tray when minimized, or start the last saved hotkey profile when QuickRes opens. Each setting is off by default. Use the tray icon to restore the window or exit QuickRes.
- Check for Microsoft Edge WebView2 Runtime before opening the app. If it is missing, a native dialog in English or Russian explains why it is required and offers the official download page.

### Changed

- Increased the size of text, buttons, and resolution cards inside the window.
- Reduced the size of the startup page by removing unused embedded fonts.
- Added a Discord support link to the project README.

### Fixed

- The window uses the selected theme while the WebView initializes and waits for the page before showing, avoiding the white startup flash.
- New hotkey profiles choose driver-supported resolutions by default. Existing profiles keep their saved choices.
- Background settings reads can no longer interrupt config saves on Windows. The hotkey lists recover a saved preset if the original response is lost.
- Removing a preset clears its favorite entry and keeps keyboard focus in the resolution list or search field.
