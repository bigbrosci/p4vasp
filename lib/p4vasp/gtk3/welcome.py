"""Welcome screen for the empty startup structure view: p4vasp-py3 logo and the daily quote.

Drawn with Cairo and Pango (no image files), so it stays sharp at any HiDPI scale.
"""
import math

import cairo
from gi.repository import Pango, PangoCairo

ACCENT = (.16, .45, .78)       # "py3" badge and cell frame
INK = (.16, .18, .22)
MUTED = (.42, .45, .50)
COPPER = (.80, .50, .25)
BLUE = (.30, .55, .85)


def _sphere(cr, x, y, r, color):
    red, green, blue = color
    gradient = cairo.RadialGradient(x-r*.3, y-r*.3, r*.05, x, y, r)
    gradient.add_color_stop_rgb(0, min(1, red*.6+.4), min(1, green*.6+.4), min(1, blue*.6+.4))
    gradient.add_color_stop_rgb(.65, red, green, blue)
    gradient.add_color_stop_rgb(1, red*.45, green*.45, blue*.45)
    cr.set_source(gradient)
    cr.arc(x, y, r, 0, 2*math.pi)
    cr.fill()


def draw_crystal(cr, cx, cy, size):
    """Body-centred cubic cell in an oblique projection, back atoms first."""
    s, d = size*.62, size*.30  # front edge, depth offset
    corner = lambda i, j, k: (cx-s/2+i*s+k*d-d/2, cy+s/2-j*s-k*d+d/2)
    edges = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
             ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
    cr.set_source_rgb(*ACCENT)
    cr.set_line_width(max(1., size*.018))
    for a, b in edges:
        cr.move_to(*corner(*a)); cr.line_to(*corner(*b))
    cr.stroke()
    radius = size*.085
    for k in (1, 0):  # back face, then centre atom, then front face
        for i in (0, 1):
            for j in (0, 1):
                _sphere(cr, *corner(i, j, k), radius, COPPER)
        if k == 1:
            _sphere(cr, *corner(.5, .5, .5), radius*1.25, BLUE)


def _layout(widget, text, size, *, bold=False, italic=False, width=None, center=True):
    layout = widget.create_pango_layout(text)
    font = Pango.FontDescription('Sans')
    font.set_absolute_size(size*Pango.SCALE)
    if bold: font.set_weight(Pango.Weight.BOLD)
    if italic: font.set_style(Pango.Style.ITALIC)
    layout.set_font_description(font)
    if width is not None:
        layout.set_width(int(width*Pango.SCALE))
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
    if center: layout.set_alignment(Pango.Alignment.CENTER)
    return layout


def _size(layout):
    w, h = layout.get_pixel_size()
    return w, h


def draw_welcome(widget, cr, quote_body='', quote_source='',
                 hint='Open a structure: File › Open, drag files here, or run p4v POSCAR'):
    """Draw logo, subtitle, daily quote and hint centred in the widget; returns the logo box."""
    width, height = widget.get_allocated_width(), widget.get_allocated_height()
    scale = max(.55, min(1.25, min(width/640., height/480.)))
    text_width = max(160., min(560.*scale, width-48.))

    title = _layout(widget, 'p4vasp', 46*scale, bold=True, center=False)
    badge = _layout(widget, 'py3', 20*scale, bold=True, center=False)
    subtitle = _layout(widget, 'VASP visualization and analysis · Python 3', 13*scale, width=text_width)
    quote = _layout(widget, quote_body, 16*scale, italic=True, width=text_width) if quote_body else None
    source = _layout(widget, quote_source, 13*scale, width=text_width) if quote_source else None
    tip = _layout(widget, hint, 12*scale, width=text_width)

    crystal = 96*scale
    tw, th = _size(title); bw, bh = _size(badge)
    pad_x, pad_y = 9*scale, 3*scale
    mark_width = crystal + 18*scale + tw + 10*scale + bw + 2*pad_x
    mark_height = max(crystal, th)
    blocks = [mark_height, 10*scale, _size(subtitle)[1]]
    if quote: blocks += [34*scale, _size(quote)[1]]
    if source: blocks += [8*scale, _size(source)[1]]
    blocks += [30*scale, _size(tip)[1]]
    top = max(12., (height-sum(blocks))/2)

    # Logo: crystal + wordmark + badge on one line.
    left = (width-mark_width)/2
    draw_crystal(cr, left+crystal/2, top+mark_height/2, crystal)
    x = left+crystal+18*scale
    cr.set_source_rgb(*INK)
    cr.move_to(x, top+(mark_height-th)/2)
    PangoCairo.show_layout(cr, title)
    bx, by = x+tw+10*scale, top+(mark_height-th)/2+th*.62-bh/2-pad_y
    w_badge, h_badge, r = bw+2*pad_x, bh+2*pad_y, (bh+2*pad_y)/2
    cr.new_sub_path()
    cr.arc(bx+w_badge-r, by+r, r, -math.pi/2, math.pi/2)
    cr.arc(bx+r, by+r, r, math.pi/2, 3*math.pi/2)
    cr.close_path()
    cr.set_source_rgb(*ACCENT); cr.fill()
    cr.set_source_rgb(1, 1, 1)
    cr.move_to(bx+pad_x, by+pad_y)
    PangoCairo.show_layout(cr, badge)
    logo = (left, top, mark_width, mark_height)

    y = top+mark_height+10*scale
    for layout, color, gap in ((subtitle, MUTED, 34*scale), (quote, INK, 8*scale), (source, MUTED, 30*scale), (tip, MUTED, 0)):
        if layout is None: continue
        cr.set_source_rgb(*color)
        cr.move_to((width-text_width)/2, y)
        PangoCairo.show_layout(cr, layout)
        y += _size(layout)[1]+gap
    return logo
