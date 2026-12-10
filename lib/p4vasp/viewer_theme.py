"""Modern look for the Cairo structure/mode views (display only).

The palette applies only while a view keeps its built-in default colors; a
background, cell or bond color the user picked is drawn exactly as chosen.
No atom data, radius or element color is changed here.
"""

LIGHT = dict(
    background_top=(.985, .988, .995), background_bottom=(.875, .900, .940),
    cell=(.32, .38, .48, .70), outline=(0., 0., 0., .38),
    text=(.20, .24, .30), panel=(1., 1., 1., .80), panel_border=(.20, .26, .36, .16),
    accent=(.10, .52, .96), fog=.16,
)
DARK = dict(
    background_top=(.165, .180, .215), background_bottom=(.070, .078, .095),
    cell=(.66, .73, .84, .60), outline=(0., 0., 0., .62),
    text=(.86, .89, .94), panel=(.10, .11, .14, .78), panel_border=(1., 1., 1., .12),
    accent=(.30, .66, 1.), fog=.22,
)


def palette():
    """LIGHT or DARK, following Settings › General › Appearance."""
    try:
        from p4vasp.general_settings import dark_mode_active
        return DARK if dark_mode_active() else LIGHT
    except Exception:
        return LIGHT


def mix(color, other, amount):
    return tuple(a + (b - a) * amount for a, b in zip(color, other))


def shade(color, amount):
    """amount > 0 lightens toward white, < 0 darkens toward black."""
    color = tuple(color[:3])
    return mix(color, (1., 1., 1.), amount) if amount >= 0 else mix(color, (0., 0., 0.), -amount)
