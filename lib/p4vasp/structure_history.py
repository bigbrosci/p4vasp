"""Five committed geometry changes per open system."""
from collections import deque
from contextlib import contextmanager
from functools import wraps

from p4vasp.Structure import Structure


def _state(structure):
    return (
        tuple(structure.scaling), tuple(tuple(v) for v in structure.basis),
        structure.coordinates or 'Direct', structure.comment, structure.name or '',
        tuple(tuple(v) for v in structure),
        None if structure.selective is None else tuple(tuple(flags) for flags in structure.selective),
        tuple(tuple(row) for row in structure.info.atomtypes),
    )


class StructureHistory:
    def __init__(self, structure):
        self.structure = structure
        self.undo = deque(maxlen=5)
        self.redo = deque(maxlen=5)
        self.recording = False

    def snapshot(self):
        from p4vasp.Selection import selection
        return Structure(self.structure), tuple(selection())

    def record(self, before):
        if _state(before[0]) != _state(self.structure):
            self.undo.append(before)
            self.redo.clear()

    def restore(self, redo=False):
        source, destination = (self.redo, self.undo) if redo else (self.undo, self.redo)
        if not source:
            return False
        from p4vasp.Selection import selection
        destination.append(self.snapshot())
        structure, selected = source.pop()
        self.structure.setStructure(structure)
        selection().setSelection(selected)
        return True


def history_for(system, structure, *, create=False):
    if system is None or structure is None:
        return None
    history = getattr(system, '_structure_history', None)
    if history is None or history.structure is not structure:
        if not create:
            return None
        history = system._structure_history = StructureHistory(structure)
    return history


@contextmanager
def structure_edit(system, structure):
    history = history_for(system, structure, create=True)
    if history is None or history.recording:
        yield
        return
    before = history.snapshot()
    history.recording = True
    try:
        yield
    finally:
        history.recording = False
        history.record(before)


def record_structure_edit(method):
    """Wrap commands that commit edits to an applet's initial structure."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        system = self.system
        with structure_edit(system, system.INITIAL_STRUCTURE if system is not None else None):
            return method(self, *args, **kwargs)
    return wrapped


def restore_structure(system, *, redo=False):
    history = history_for(system, system.INITIAL_STRUCTURE if system is not None else None)
    if history is None or not history.restore(redo):
        return False
    from p4vasp.applet import applets
    from p4vasp.Selection import selection
    for applet in list(applets()):
        if getattr(applet, 'system', None) is system:
            applet.updateSystem()
    selection().notify(None)
    return True
