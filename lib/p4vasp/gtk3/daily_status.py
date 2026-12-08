"""Idle daily quote with task/error text taking priority in the same footer.

While the empty startup view shows the quote under the logo, the footer leaves it out
(set_in_footer(False)); task and error text still appear in the footer.
"""
import sys
from p4vasp.gtk3 import GLib
from gi.repository import Pango
from p4vasp.daily_quotes import load_quotes, load_schedule, quote_for_day

_current = None


def current():
    """The main window's DailyStatus, or None (tests, other tools)."""
    return _current


class DailyStatus:
    def __init__(self, label):
        global _current
        # Quartz is not a Fontconfig backend; do not use its known-unsafe Fc path.
        if sys.platform != 'darwin':
            from p4vasp.gtk3.community import load_chinese_font
            load_chinese_font()
        self.label = label
        self.records = load_quotes()
        self.schedule = load_schedule()
        self.idle = True
        self.in_footer = True
        self.quote_body = self.quote_source = self.quote_details = ''
        self.listeners = []
        _current = self
        label.set_line_wrap(True)
        label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        label.set_selectable(True)
        label.set_width_chars(1)
        label.set_xalign(0)
        label.set_margin_start(8); label.set_margin_end(8)
        label.set_margin_top(4); label.set_margin_bottom(4)
        self.refresh()
        self.timer = GLib.timeout_add_seconds(60, self.refresh)
        label.connect('destroy', self.destroyed)

    def refresh(self, today=None):
        quote = quote_for_day(self.records, today, schedule=self.schedule)
        source = (' — '+quote['source']) if quote.get('language') == 'en' else (' ——《'+quote['source']+'》')
        text = quote['text']+source
        details = [text]
        if quote.get('publish_date'):
            details.append(quote['publish_date'])
            if quote['work']:
                details.append(f"{quote['work']}, {quote['locator']} (tr. {quote['translator']})")
            details.append(quote['reflection_question'])
        if quote['url']:
            details.append(quote['url'])
        changed = (quote['text'], source.strip()) != (self.quote_body, self.quote_source)
        self.quote_body, self.quote_source, self.quote_details = quote['text'], source.strip(), '\n'.join(details)
        if self.idle:
            self.label.set_text(text if self.in_footer else '')
            self.label.set_tooltip_text(self.quote_details if self.in_footer else None)
        if changed:
            for listener in list(self.listeners): listener()
        return True

    def set_in_footer(self, in_footer):
        """False while the startup view shows the quote under the logo."""
        if bool(in_footer) == self.in_footer: return
        self.in_footer = bool(in_footer)
        if self.idle: self.refresh()

    def status(self, text):
        self.idle = text.strip().upper() in ('', 'OK')
        if self.idle: self.refresh()
        else:
            self.label.set_text(text)
            self.label.set_tooltip_text(text)
        self.label.show()

    def error(self, text):
        self.status('ERROR: '+text)

    def destroyed(self, *_):
        global _current
        if _current is self: _current = None
        self.listeners = []
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
