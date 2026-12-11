"""App-wide modern look: Adwaita light/dark plus data/theme/p4vasp.css.

Settings › General › Appearance chooses light, dark or system and an accent
color (blue, pink, purple, green, orange, teal). Only colors,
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

# Accent colors (Settings › General › Appearance › Accent color): accent,
# selection tint and a faint tint of the sidebar and window chrome.
ACCENT_COLORS = {
    'blue': dict(light=dict(), dark=dict()),
    'pink': dict(light=dict(accent='#e0457b', accent_soft='rgba(224,69,123,0.16)', sidebar='#f9e4ed', chrome='#fdf3f7'),
                 dark=dict(accent='#ff7aa8', accent_soft='rgba(255,122,168,0.22)', sidebar='#2b2227', chrome='#33292f')),
    'purple': dict(light=dict(accent='#8a4fe0', accent_soft='rgba(138,79,224,0.16)', sidebar='#ede6fa', chrome='#f7f4fd'),
                   dark=dict(accent='#b38bff', accent_soft='rgba(179,139,255,0.22)', sidebar='#26232e', chrome='#2d2a35')),
    'green': dict(light=dict(accent='#23a15a', accent_soft='rgba(35,161,90,0.16)', sidebar='#e3f3e9', chrome='#f3faf6'),
                  dark=dict(accent='#4fd08a', accent_soft='rgba(79,208,138,0.22)', sidebar='#212823', chrome='#28302a')),
    'orange': dict(light=dict(accent='#e8771a', accent_soft='rgba(232,119,26,0.16)', sidebar='#faeadb', chrome='#fdf7f0'),
                   dark=dict(accent='#ffa24c', accent_soft='rgba(255,162,76,0.22)', sidebar='#2a2520', chrome='#322b25')),
    'teal': dict(light=dict(accent='#0f9aa8', accent_soft='rgba(15,154,168,0.16)', sidebar='#e1f2f4', chrome='#f2fafb'),
                 dark=dict(accent='#3fd0dc', accent_soft='rgba(63,208,220,0.22)', sidebar='#202729', chrome='#272f31')),
}

_providers = []
_system_prefers_dark = None
_original_theme = None


def css_path():
    from p4vasp import p4vasp_home
    return os.path.join(p4vasp_home, 'data', 'theme', 'p4vasp.css')


def color_definitions(mode, accent='blue'):
    colors = dict(COLORS[mode])
    colors.update(ACCENT_COLORS.get(accent, ACCENT_COLORS['blue'])[mode])
    return ''.join('@define-color p4v_%s %s;\n' % item for item in colors.items())


def apply(screen=None):
    """Install (or refresh) the theme for the default screen. Safe to call again."""
    from p4vasp.general_settings import dark_mode_active, accent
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
        provider.load_from_data((color_definitions(mode, accent()) + text).encode('utf-8'))
    except Exception:
        # A broken style sheet must never stop p4vasp from starting.
        provider = Gtk.CssProvider(); provider.load_from_data(color_definitions(mode, accent()).encode('utf-8'))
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
