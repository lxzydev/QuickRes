"""Use the existing pywebview WinForms UI thread for the notification icon."""

from quickres import config, i18n


class WindowsTray:
    def __init__(self, window):
        self.form = window.native
        self.icon = None
        self.menu = None
        self.image = None
        self.form.Resize += self._on_resize

    def show_icon(self):
        if self.icon is None:
            # WinForms and System.Drawing are already loaded by the window backend.
            from System.Drawing import Icon
            from System.Windows.Forms import ContextMenuStrip, MouseButtons, NotifyIcon

            self.image = Icon(config.resource_path("icon.ico"))
            self.menu = ContextMenuStrip()
            open_item = self.menu.Items.Add(i18n.t("tray_open"))
            exit_item = self.menu.Items.Add(i18n.t("tray_exit"))
            open_item.Click += lambda *_: self._restore()
            exit_item.Click += lambda *_: self.form.Close()

            def localize_menu(*_):
                open_item.Text = i18n.t("tray_open")
                exit_item.Text = i18n.t("tray_exit")

            self.menu.Opening += localize_menu
            self.icon = NotifyIcon()
            self.icon.Text = "QuickRes"
            self.icon.Icon = self.image
            self.icon.ContextMenuStrip = self.menu

            def on_click(_sender, event):
                if event.Button == MouseButtons.Left:
                    self._restore()

            self.icon.MouseClick += on_click
        self.icon.Visible = True
        return True

    def _on_resize(self, *_):
        if str(self.form.WindowState) != "Minimized":
            return
        if config.load_config().get("minimize_to_tray") is True:
            if config.call_logged(self.show_icon, on_error="Show QuickRes tray icon"):
                self.form.Hide()

    def _restore(self):
        from System.Windows.Forms import FormWindowState

        self.form.Show()
        if self.form.WindowState == FormWindowState.Minimized:
            self.form.WindowState = FormWindowState.Normal
        self.form.Activate()
        self.icon.Visible = False

    def close(self):
        if self.icon is not None:
            self.icon.Visible = False
            self.icon.Dispose()
        if self.menu is not None:
            self.menu.Dispose()
        if self.image is not None:
            self.image.Dispose()
