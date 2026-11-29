"""Window shortcuts and undo scoped to the focused GTK text editor."""
from collections import deque

from p4vasp.gtk3 import Gdk, Gtk


class StructureShortcuts:
    def __init__(self, window, save, system):
        self.save = save
        self.system = system
        self.editor = None
        self.buffer = None
        self.buffer_handlers = []
        self.action_start = None
        self.text = None
        self.writing = False
        self.undo = deque(maxlen=100)
        self.redo = deque(maxlen=100)
        window.connect('set-focus', self.focus_changed)
        window.connect('key-press-event', self.key)

    def focus_changed(self, window, widget):
        if self.buffer is not None:
            for handler in self.buffer_handlers:
                self.buffer.disconnect(handler)
        self.buffer_handlers.clear()
        self.action_start = None
        self.editor = widget if isinstance(widget, (Gtk.Entry, Gtk.TextView)) and widget.get_editable() else None
        self.buffer = self.editor.get_buffer() if isinstance(self.editor, Gtk.TextView) else self.editor
        self.undo.clear()
        self.redo.clear()
        if self.buffer is not None:
            self.text = self.current_text()
            self.buffer_handlers.append(self.buffer.connect('changed', self.text_changed))
            if isinstance(self.editor, Gtk.TextView):
                self.buffer_handlers.append(self.buffer.connect('begin-user-action', self.begin_action))
                self.buffer_handlers.append(self.buffer.connect('end-user-action', self.end_action))

    def current_text(self):
        if isinstance(self.editor, Gtk.TextView):
            return self.buffer.get_text(*self.buffer.get_bounds(), True)
        return self.editor.get_text()

    def begin_action(self, buffer):
        self.action_start = self.text

    def end_action(self, buffer):
        self.record_text(self.action_start, self.text)
        self.action_start = None

    def record_text(self, previous, current):
        if not self.writing and previous is not None and previous != current:
            self.undo.append(previous)
            self.redo.clear()

    def text_changed(self, *_):
        text = self.current_text()
        if self.action_start is None:
            self.record_text(self.text, text)
        self.text = text

    def edit_text(self, redo):
        source, destination = (self.redo, self.undo) if redo else (self.undo, self.redo)
        if source:
            destination.append(self.text)
            self.writing = True
            try:
                self.buffer.set_text(source.pop())
                if isinstance(self.editor, Gtk.Entry):
                    self.editor.set_position(-1)
                else:
                    self.buffer.place_cursor(self.buffer.get_end_iter())
            finally:
                self.writing = False

    def key(self, window, event):
        from p4vasp import msg
        from p4vasp.structure_history import restore_structure
        blocked = Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.META_MASK | Gdk.ModifierType.SUPER_MASK
        if not event.state & Gdk.ModifierType.CONTROL_MASK or event.state & blocked:
            return False
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        key = Gdk.keyval_to_lower(event.keyval)
        if key == Gdk.KEY_s and not shift:
            self.save()
            return True
        if key != Gdk.KEY_z:
            return False
        if self.editor is not None and window.get_focus() is self.editor:
            self.edit_text(shift)
            return True
        local_history = getattr(window.get_focus(), 'restore_local_structure', None)
        if local_history is None:
            changed = restore_structure(self.system(), redo=shift)
        else:
            changed = local_history(redo=shift)
        if shift:
            msg().status('Structure edit redone.' if changed else 'No structure edit to redo.')
        else:
            msg().status('Structure edit undone.' if changed else 'No structure edit to undo.')
        return True
