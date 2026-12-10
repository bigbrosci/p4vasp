"""App-wide modern look: Adwaita light/dark plus data/theme/p4vasp.css.

Settings › General › Appearance chooses light, dark or system. Only colors,
corners and spacing change; layouts, widget names and behavior stay the same.
"""
import os

from p4vasp.gtk3 import Gtk, Gdk

COLORS = {
    'light': dict(accent='#1a85f2', accent_soft='rgba(26,133,242,0.16)', sidebar='#eef1f6',
                  chrome='#f6f7f9', border='rgba(20,40,70,0.12)', hover='rgba(20,40,70,0.08)',
                  text='#1f2633', text_soft='#4a5566'),
    'dark': dict(accent='#4ca8ff', accent_soft='rgba(76,168,255,0.22)', sidebar='#22252b',
                 chrome='#2a2d33', border='rgba(255,255,255,0.10)', hover='rgba(255,255,255,0.08)',
                 text='#e6e9ef', text_soft='#aab2bf'),
}

_providers = []
_system_prefers_dark = None
_original_theme = None


def css_path():
    from p4vasp import p4vasp_home
    return os.path.join(p4vasp_home, 'data', 'theme', 'p4vasp.css')


def color_definitions(mode):
    return ''.join('@define-color p4v_%s %s;\n' % item for item in COLORS[mode].items())


def apply(screen=None):
    """Install (or refresh) the theme for the default screen. Safe to call again."""
    from p4vasp.general_settings import dark_mode_active
    global _system_prefers_dark, _original_theme
    screen = screen or Gdk.Screen.get_default()
    if screen is None:
        return None
    settings = Gtk.Settings.get_default()
    if _system_prefers_dark is None and settings is not None:
        # Remember what the platform asked for before p4vasp overrides it.
        _system_prefers_dark = bool(settings.get_property('gtk-application-prefer-dark-theme'))
    system_prefers_dark(refresh=True)
    mode = 'dark' if dark_mode_active() else 'light'
    if settings is not None:
        if _original_theme is None:
            _original_theme = settings.get_property('gtk-theme-name') or 'Adwaita'
        # Not every installed theme has a dark variant (or is installed at all);
        # GTK's built-in Adwaita always has both, so dark mode uses it.
        settings.set_property('gtk-theme-name', 'Adwaita' if mode == 'dark' else _original_theme)
        settings.set_property('gtk-application-prefer-dark-theme', mode == 'dark')
    for provider in _providers:
        Gtk.StyleContext.remove_provider_for_screen(screen, provider)
    _providers.clear()
    provider = Gtk.CssProvider()
    try:
        with open(css_path(), encoding='utf-8') as handle:
            text = handle.read()
    except OSError:
        text = ''
    try:
        provider.load_from_data((color_definitions(mode) + text).encode('utf-8'))
    except Exception:
        # A broken style sheet must never stop p4vasp from starting.
        provider = Gtk.CssProvider(); provider.load_from_data(color_definitions(mode).encode('utf-8'))
    Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _providers.append(provider)
    return mode


_platform_dark = None


def system_prefers_dark(refresh=False):
    """Platform dark mode (cached; apply() refreshes it): GTK, macOS, Windows or GNOME."""
    global _platform_dark
    if _platform_dark is None or refresh:
        _platform_dark = bool(_system_prefers_dark) or _query_platform_dark()
    return _platform_dark


def _query_platform_dark():
    import sys
    import subprocess
    try:
        if sys.platform == 'darwin':
            out = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'],
                                 capture_output=True, text=True, timeout=2)
            return out.stdout.strip().lower() == 'dark'
        if sys.platform.startswith('win'):
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize')
            return winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] == 0
        out = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'],
                             capture_output=True, text=True, timeout=2)
        return 'dark' in out.stdout
    except Exception:
        return False


def mark(widget, *classes):
    """Add p4vasp style classes to a widget (no effect on layout)."""
    if widget is not None:
        context = widget.get_style_context()
        for name in classes:
            context.add_class(name)
    return widget
