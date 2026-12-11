"""Sidebar AI chat page: summary/full/INCAR options, lazy INCAR, Refresh and native clipboard."""
from pathlib import Path
from p4vasp.gtk3 import Gtk, Gdk
from testChatContext import structure

assert Gtk.init_check()[0]
import os, tempfile, time
from p4vasp import scheduler
from p4vasp.applet import getAppletFrame
root = Path(__file__).resolve().parents[1]
os.chdir(tempfile.mkdtemp(prefix='ai chat ')); sys_argv = ['p4v.py']
import sys
sys.argv = sys_argv
ns = {'__name__': 'chat_context_frame_test'}
exec(compile((root/'p4v.py').read_text().split('\nschedule(init())')[0], str(root/'p4v.py'), 'exec'), ns)
errors = []
old_error = ns['FrameMessageDriver'].error
def error(self, text): errors.append(text); old_error(self, text)
ns['FrameMessageDriver'].error = error
ns['schedule'](ns['init']())
def pump(until=lambda: True, timeout=10):
    end = time.monotonic()+timeout
    while time.monotonic() < end:
        for _ in range(40):
            next(scheduler())
            if Gtk.events_pending(): Gtk.main_iteration()
        if until(): return
        time.sleep(.01)
    raise AssertionError('GUI wait timed out')
pump(lambda: not len(scheduler()))
frame = getAppletFrame()
calls = []
class System:
    INITIAL_STRUCTURE = structure()
    def require(self, required, callback):   # SystemPM interface used by Applet.setSystem
        pass
    @property
    def INCAR(self):
        calls.append(1); return 'ISPIN = 2\nNELM = 500'
system = System()
before = system.INITIAL_STRUCTURE.toString()
try:
    # Sidebar: "AI chat" sits right after Analysis, before Models, with a vector tile icon.
    labels = [item.get_label() for item in frame.toolbar.get_children() if isinstance(item, Gtk.ToolButton)]
    assert labels.index('AI chat') == labels.index('Analysis') + 1 == labels.index('Models') - 1, labels
    edit = [item.get_label() for item in frame.getMenuItem(['Edit']).get_submenu().get_children()]
    assert 'AI chat' in edit and 'Copy for ChatGPT...' not in edit, edit
    button = frame.xml.get_widget('astart p4vasp.applet.ChatContextApplet.ChatContextApplet')
    button.emit('clicked'); pump()
    applet = frame.embedded_applet
    assert type(applet).__name__ == 'ChatContextApplet', applet
    page = applet.page
    assert page.get_mapped() and page.copy_button.get_mapped() and page.preview.get_mapped()
    assert page.text.startswith('Please help me'), page.text   # whatever is active at startup
    applet.setSystem(system); pump()
    assert not calls and not page.full.get_active() and not page.incar.get_active()
    assert 'Atoms: 3' in page.text and '0.123456789' not in page.text
    buffer = page.preview.get_buffer()
    assert buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False) == page.text
    page.incar.set_active(True)
    assert calls == [1] and 'ISPIN = 2' in page.text
    page.full.set_active(True)
    assert 'Selective' in page.text and 'F F F' in page.text
    page.incar.set_active(False); page.incar.set_active(True)
    assert calls == [1]
    page.copy_button.clicked()
    assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() == page.text
    assert page.status.get_text().startswith('Copied')
    # Refresh re-reads the system; INCAR is read again only because it is ticked.
    page.reload_button.clicked(); pump()
    assert calls == [1, 1] and 'ISPIN = 2' in page.text
    assert system.INITIAL_STRUCTURE.toString() == before
    frame.root_window.resize(1000, 700); frame.root_window.show_all(); pump()
    for _ in range(20): pump(); time.sleep(.01)
    window = frame.root_window.get_window()
    if window is not None and Path('/tmp').is_dir():
        Gdk.pixbuf_get_from_window(window, 0, 0, window.get_width(), window.get_height()).savev('/tmp/p4vasp-ai-chat.png', 'png', [], [])
    assert not errors, errors
finally:
    frame.root_window.destroy()
print('PASS sidebar AI chat page, summary/full options, lazy INCAR, refresh, native clipboard and unchanged source')
