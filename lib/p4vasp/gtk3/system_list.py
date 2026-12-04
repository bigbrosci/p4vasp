"""Clickable list of the open systems beside the main-window model."""
import os

from p4vasp.gtk3 import Gtk
from gi.repository import Pango


def system_path(system):
    # A POSCAR system's URL is its folder; the file itself names it better.
    path=getattr(system,"poscarpath",None) or getattr(system,"URL",None)
    return str(path) if path else ""


def display_name(system,cwd=None):
    """Short label: the path relative to the start folder, else ~-collapsed."""
    path=system_path(system)
    if not path:
        name=getattr(system,"NAME",None)
        return str(name) if name else "???"
    path=os.path.abspath(path)
    cwd=os.path.abspath(cwd or os.getcwd())
    try:
        relative=os.path.relpath(path,cwd)
    except ValueError:
        relative=None
    if relative and not relative.startswith(os.pardir+os.sep) and relative!=os.pardir:
        return relative
    home=os.path.expanduser("~")
    if path==home or path.startswith(home+os.sep):
        return "~"+path[len(home):]
    return path


class SystemListPanel:
    """Lists open systems in opening order; a click activates one.

    The repository moves the active system to its front, so the order of
    first appearance is kept here to stop rows jumping under the mouse.
    """
    MIN_SYSTEMS=2

    def __init__(self,on_activate):
        self.on_activate=on_activate
        self.systems=[]
        self.rows=[]
        self.current=None
        self.context_visible=True
        self._updating=False
        self.widget=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        self.widget.set_border_width(2)
        self.header=Gtk.Label(xalign=0)
        self.header.set_margin_start(4)
        self.widget.pack_start(self.header,False,False,0)
        self.listbox=Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.set_activate_on_single_click(True)
        self.listbox.connect("row-selected",self._row_selected)
        scroll=Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_shadow_type(Gtk.ShadowType.IN)
        scroll.add(self.listbox)
        self.widget.pack_start(scroll,True,True,0)
        self.widget.set_size_request(150,-1)
        self.widget.show_all()
        self.widget.set_no_show_all(True)
        self.widget.hide()

    def update(self,systems,current=None):
        systems=list(systems)
        ids=set(map(id,systems))
        kept=[x for x in self.systems if id(x) in ids]
        known=set(map(id,kept))
        kept+=[x for x in systems if id(x) not in known]
        if list(map(id,kept))!=list(map(id,self.systems)):
            self.systems=kept
            self._rebuild()
        self.set_current(current if current is not None else (systems[0] if systems else None))
        self._update_visibility()

    def _rebuild(self):
        self._updating=True
        try:
            for row in self.listbox.get_children():
                self.listbox.remove(row)
            self.rows=[]
            for system in self.systems:
                label=Gtk.Label(label=display_name(system),xalign=0)
                label.set_ellipsize(Pango.EllipsizeMode.START)
                label.set_margin_start(4);label.set_margin_end(4)
                label.set_margin_top(3);label.set_margin_bottom(3)
                row=Gtk.ListBoxRow()
                row.add(label)
                name=getattr(system,"NAME",None)
                path=system_path(system)
                row.set_tooltip_text("\n".join(str(x) for x in (name,path) if x))
                row.show_all()
                self.listbox.add(row)
                self.rows.append(row)
        finally:
            self._updating=False
        self.header.set_markup("<b>Structures</b> (%d)"%len(self.systems))

    def set_current(self,system):
        self.current=system
        index=self.index_of(system)
        self._updating=True
        try:
            if index is None:
                self.listbox.unselect_all()
            else:
                self.listbox.select_row(self.rows[index])
        finally:
            self._updating=False

    def index_of(self,system):
        for i,x in enumerate(self.systems):
            if x is system:
                return i
        return None

    def set_context_visible(self,visible):
        self.context_visible=bool(visible)
        self._update_visibility()

    def _update_visibility(self):
        self.widget.set_visible(self.context_visible and len(self.systems)>=self.MIN_SYSTEMS)

    def _row_selected(self,_listbox,row):
        if self._updating or row is None:
            return
        index=row.get_index()
        if 0<=index<len(self.systems) and self.systems[index] is not self.current:
            self.current=self.systems[index]
            self.on_activate(self.systems[index])
