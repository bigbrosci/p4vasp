#!/usr/bin/python3

#  p4vasp is a GUI-program and a library for processing outputs of the
#  Vienna Ab-inition Simulation Package (VASP)
#  (see http://cms.mpi.univie.ac.at/vasp/Welcome.html)
#
#  Copyright (C) 2003  Orest Dubay <odubay@users.sourceforge.net>
#
#  This program is free software; you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation; either version 2 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#   You should have received a copy of the GNU General Public License
#  along with this program; if not, write to the Free Software
#  Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  USA


from p4vasp.structure_history import record_structure_edit, structure_edit
from p4vasp.util import ParseException
from p4vasp import *
from p4vasp.store import *
from p4vasp.applet.Applet import *
from p4vasp.Structure import *
from p4vasp.SystemPM import *
import p4vasp.Selection
from p4vasp import gtk3 as gtk
from p4vasp.gtk3 import Gdk, GLib, Gtk, gobject
from p4vasp.gtk3 import pango

class StructureTreeModel(gtk.GenericTreeModel):
    def __init__(self,a):
        '''constructor for the model.'''
        gtk.GenericTreeModel.__init__(self)
        self.a=a
        self.struct=Structure()

    def getStructure(self):
        return self.a.getCurrentStructure()
#      return self.struct
    def setStructure(self,s=None):
        pass

    # the implementations for TreeModel methods are prefixed with on_
    def on_get_flags(self):
        '''returns the GtkTreeModelFlags for this particular type of model'''
        return gtk.TREE_MODEL_LIST_ONLY
    def on_get_n_columns(self):
        '''returns the number of columns in the model'''
        return 8
    def on_get_column_type(self, index):
        '''returns the type of a column in the model'''
        if index in [0,1]:
            return gobject.TYPE_STRING
        if index in [2,3,4]:
            return gobject.TYPE_FLOAT
        if index in [5,6,7]:
            return gobject.TYPE_BOOLEAN
        return gobject.TYPE_STRING

    def on_get_path(self, node):
        '''returns the tree path (a tuple of indices at the various
        levels) for a particular node.'''
        return (node,)
    def on_get_iter(self, path):
        '''returns the node corresponding to the given path.  In our
        case, the node is the path'''
        return path[0]
    def on_get_value(self, node, column):
        '''returns the value stored in a particular column for the node'''
#       print "get value",node,column
        s=self.getStructure()
        if s is None or len(s)==0 or node>=len(s):
            return None
        if column==0:
            return node
        elif column==1:
            try:
                e=s.getRecordForAtom(node).element
                if e not in [None,""]:
                    return s.getRecordForAtom(node).element
            except:
                pass
            return "#%d"%(s.speciesIndex(node))

        elif column in [2,3,4]:
            return s[node][column-2]
        elif column in [5,6,7]:
            if s.isSelective():
                return s.selective[node][column-5]
            else:
                return None
        return "???"
    def on_iter_next(self, node):
        '''returns the next node at this level of the tree'''
        node+=1
        try:
            if node<len(self.getStructure()):
                return node
        except:
            pass
        return None
    def on_iter_children(self, node):
        '''returns the first child of this node'''
        if node == None: # top of tree
            return 0 if self.getStructure() is not None and len(self.getStructure()) else None
        return None
    def on_iter_has_child(self, node):
        '''returns true if this node has children'''
        return 0
    def on_iter_n_children(self, node):
        '''returns the number of children of this node'''
        return 0
    def on_iter_nth_child(self, node, n):
        '''returns the nth child of this node'''
        return None
    def on_iter_parent(self, node):
        '''returns the parent of this node'''
        return None

#    def update_all_cb(self,m,path,iter,l):
##      print "update",path
#      l1,l2=l
#      p=path[0]
#      if p<min(l1,l2):
#        print "changed", p
#        self.row_changed(path,iter)
#      else:
#        print "inserted", p
#        self.row_inserted(path,iter)
#
#    def update_all(self,l1,l2):
#      self.foreach(self.update_all_cb,(l1,l2))

class BuilderApplet(Applet,p4vasp.Selection.SelectionListener):
    menupath=["Edit","Builder"]
    def __init__(self):
        Applet.__init__(self)
        self.gladefile="builder.glade"
        self.gladename="applet_frame"
        self.noselflag=0
        self.no_coord_upd=0
        self.text_dirty=False
#    self.gladename="None"

#  def notifyAtomSelection(self,sel,origin):
#    if not self.noselflag:
#      print "notify",sel
#      self.treeselect.unselect_all()
#      for x in sel.getAtoms():
#        print "x",x
#        self.treeselect.select_path((x,))
    def setSystem(self, system):
        if not self.pin_status and system is not self.system:
            self.text_dirty = False
        super().setSystem(system)

    def updateSystem(self,x=None):
        self.updateStructure()
    def updateStructure(self):
#    print "update"
#    print "a"
#    print self.getCurrentStructure().basis
        s=self.getCurrentStructure()
        self.no_coord_upd=1
        if s is not None:
            self.selective_button.set_active(s.isSelective())
            if s.isCarthesian():
                self.carthesian_button.set_active(True)
            else:
                self.direct_button.set_active(True)
            if self.table_button.get_active():
                for i in range(3):
                    for j in range(3):
                        self.xml.get_widget("a%d%d"%(i+1,j+1)).set_text(str(s.basis[i][j]))
                self.updateTableModel()
                self.treeview.show_all()
#       self.model.setStructure(s)
            elif not self.text_dirty:
                self.textview.get_buffer().set_text(s.toString())
        else:
            if self.table_button.get_active():
                for i in range(3):
                    for j in range(3):
                        self.xml.get_widget("a%d%d"%(i+1,j+1)).set_text("")
                self.updateTableModel()
                self.treeview.show_all()
#       self.model.setStructure(s)
            elif not self.text_dirty:
                self.textview.get_buffer().set_text("")
#    systemlist().notifySystemChanged()
        self.no_coord_upd=0

    def updateTableModel(self):
        model=StructureTreeModel(self)
        if not getattr(self,'model_owner',None) or not hasattr(self,'selection_handler'):
            self.treeview.set_model(model)
            return
        with self.treeselect.handler_block(self.selection_handler):
            self.treeview.set_model(model)
        self.notifyAtomSelection(p4vasp.Selection.selection(),self)

    def notifyAtomSelection(self,sel,origin):
        if not getattr(self,'model_owner',None) or not hasattr(self,'selection_handler') or self.panel is None:
            return
        model=self.treeview.get_model()
        with self.treeselect.handler_block(self.selection_handler):
            self.treeselect.unselect_all()
            if model is not None:
                for index in set(sel.getAtoms()):
                    if 0<=index<model.iter_n_children(None):
                        self.treeselect.select_path(gtk.Gtk.TreePath.new_from_indices([index]))


    def getCurrentStructure(self):
        s=getCurrentSystemPM()
        if s is not None:
            return s.INITIAL_STRUCTURE

    def initUI(self):
        self.text_editor=self.xml.get_widget("text_editor")
        self.textview=self.xml.get_widget("textview")
        self.table_editor=self.xml.get_widget("table_editor")
        self.text_button=self.xml.get_widget("text_button")
        self.table_button=self.xml.get_widget("table_button")
        self.direct_button=self.xml.get_widget("direct_button")
        self.carthesian_button=self.xml.get_widget("carthesian_button")
        self.selective_button=self.xml.get_widget("selective_button")
        self.xml.get_widget("specie_entry").set_tooltip_text("Zero-based species index")
        self.editor_frame=self.xml.get_widget("editor_frame")
        self.header_table=self.xml.get_widget("table1")
        if self.header_table is not None:
            self.header_table.set_size_request(-1,92)
        self.carthesian_button.join_group(self.direct_button)
        self.text_button.join_group(self.table_button)
        self.direct_button.set_active(1)
        self.table_button.set_active(1)
        # Parent show_all() calls must not reveal the inactive editor.
        # Both views are controlled explicitly by the view radio buttons.
        self.text_editor.set_no_show_all(True)
        self.table_editor.set_no_show_all(True)
        self.text_editor.hide()
        self.table_editor.show()
        if hasattr(self.table_editor, "set_hexpand"):
            self.table_editor.set_hexpand(True)
        if hasattr(self.table_editor, "set_vexpand"):
            self.table_editor.set_vexpand(True)
        self.model=StructureTreeModel(self)
        self.treeview,self.treeviewscrolled=self.make_treeview(self.model,self.xml.get_widget("treeview"))
        self.table_editor.pack_start(self.treeviewscrolled,True,True,0)
        self.textview.get_buffer().connect("changed",self.on_textbuff_changed_handler)
        self.textview.connect("focus-out-event", self.on_textview_focus_out)
        for i in range(3):
            for j in range(3):
                self.xml.get_widget("a%d%d"%(i+1,j+1)).connect("activate",self.edited_b_h,i,j)
        self.updateStructure()
#    style=self.textview.get_style()
#    fd=style.font_desc
#    fd.set_family("serif,monospaced")
#    fd.set_style(pango.STYLE_ITALIC)
#    self.textview.set_style(style)
        self.treeselect=self.treeview.get_selection()
        self.treeselect.set_mode(gtk.SELECTION_MULTIPLE)
        self.selection_handler=self.treeselect.connect("changed",self.treeselect_h)
        targets = [Gtk.TargetEntry.new("application/x-p4vasp-build-rows", Gtk.TargetFlags.SAME_WIDGET, 0)]
        self.drag_rows = None
        self.drag_scroll_id = None
        self.treeview.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.MOVE)
        self.treeview.drag_dest_set(Gtk.DestDefaults(0), targets, Gdk.DragAction.MOVE)
        self.treeview.connect("drag-begin", self.begin_row_drag)
        self.treeview.connect("drag-end", self.end_row_drag)
        self.treeview.connect("drag-leave", self.clear_row_drop)
        self.treeview.connect("drag-motion", self.highlight_row_drop)
        self.treeview.connect("drag-drop", self.drop_rows)
        self.treeview.connect("destroy", self.clear_row_drop, None, 0)
        if getattr(self,'model_owner',None):
            self.compactHostedPanel()
        self.notifyAtomSelection(p4vasp.Selection.selection(),self)

    def compactHostedPanel(self):
        if getattr(self,'_compact_panel',False):return
        from p4vasp.gtk3.model_panels import compact_builder
        compact_builder(self)
        self._compact_panel=True

    def begin_row_drag(self, view, context):
        model, paths = self.treeselect.get_selected_rows()
        rows = [path.get_indices()[0] for path in paths]
        self.drag_rows = (model, rows) if rows else None

    def end_row_drag(self, view, context):
        self.drag_rows = None
        self.clear_row_drop(view, context, 0)

    def clear_row_drop(self, view, context, time):
        if self.drag_scroll_id is not None:
            GLib.source_remove(self.drag_scroll_id)
            self.drag_scroll_id = None
        if not view.in_destruction():
            view.set_drag_dest_row(None, Gtk.TreeViewDropPosition.BEFORE)

    def scroll_row_drag(self, view):
        context, x, y = self.drag_pointer
        dest = self.row_drop_location(view, context, x, y)
        if dest is None:
            self.drag_scroll_id = None
            return False
        adjustment = view.get_vadjustment()
        _, bin_y = view.convert_widget_to_bin_window_coords(x, y)
        if bin_y < 24:
            adjustment.set_value(adjustment.get_value() - 12)
        elif y > view.get_allocated_height() - 24:
            adjustment.set_value(adjustment.get_value() + 12)
        view.set_drag_dest_row(*dest)
        return True

    def row_drop_location(self, view, context, x, y):
        if (self.drag_rows is None or self.drag_rows[0] is not view.get_model()
                or Gtk.drag_get_source_widget(context) is not view):
            return None
        dest = view.get_dest_row_at_pos(x, y)
        if dest is None:
            _, bin_y = view.convert_widget_to_bin_window_coords(x, y)
            if bin_y < 0:
                return None
            path = Gtk.TreePath.new_from_indices([len(view.get_model()) - 1])
            return path, Gtk.TreeViewDropPosition.AFTER
        path, position = dest
        if position == Gtk.TreeViewDropPosition.INTO_OR_BEFORE:
            position = Gtk.TreeViewDropPosition.BEFORE
        elif position == Gtk.TreeViewDropPosition.INTO_OR_AFTER:
            position = Gtk.TreeViewDropPosition.AFTER
        return path, position

    def highlight_row_drop(self, view, context, x, y, time):
        dest = self.row_drop_location(view, context, x, y)
        if dest is None:
            self.clear_row_drop(view, context, time)
            return False
        view.set_drag_dest_row(*dest)
        self.drag_pointer = context, x, y
        if self.drag_scroll_id is None:
            self.drag_scroll_id = GLib.timeout_add(50, self.scroll_row_drag, view)
        Gdk.drag_status(context, Gdk.DragAction.MOVE, time)
        return True

    def drop_rows(self, view, context, x, y, time):
        dest = self.row_drop_location(view, context, x, y)
        if dest is None:
            return False
        path, position = dest
        index = path.get_indices()[0] + (position == Gtk.TreeViewDropPosition.AFTER)
        self.clear_row_drop(view, context, time)
        try:
            moved_to = self.move_atom_rows(self.drag_rows[1], index)
            if moved_to is not None:
                view.scroll_to_cell(Gtk.TreePath.new_from_indices([moved_to]))
        except ValueError as error:
            msg().error(str(error))
            Gtk.drag_finish(context, False, False, time)
        else:
            Gtk.drag_finish(context, True, False, time)
        return True

    def move_atom_rows(self, rows, index):
        system = getCurrentSystemPM()
        structure = self.getCurrentStructure()
        selected = set(rows)
        remaining = [i for i in range(len(structure)) if i not in selected]
        index -= sum(i < index for i in selected)
        order = remaining[:index] + sorted(selected) + remaining[index:]
        if order == list(range(len(structure))):
            return
        new_indices = {old: new for new, old in enumerate(order)}
        selection = p4vasp.Selection.selection()
        with structure_edit(system, structure):
            structure.reorderAtoms(order)
            selection.setSelection([(new_indices[i], x, y, z) for i, x, y, z in selection if i in new_indices])
        systemlist().notifySystemChanged()
        selection.notify(self)
        self.notifyAtomSelection(selection, self)
        return index

    def treeselect_h(self,ts):
        self.noselflag=1
        l=[]
        ts.selected_foreach(lambda m,p,i,l:l.append(p[0]),l)
        try:
          newspec = self.getCurrentStructure().speciesIndex(max(l))
          self.xml.get_widget("specie_entry").set_text(str(newspec))
        except:
          pass
        p4vasp.Selection.selection().setSelection(l)
        p4vasp.Selection.selection().notify(self)
        self.noselflag=0
    @record_structure_edit
    def edited_b_h(self,w,i,j):
#    print "e",i,j
        s=self.model.getStructure()
        s.basis[i][j]=float(eval(w.get_text()))
        systemlist().notifySystemChanged()
    @record_structure_edit
    def edited_h(self,renderer,path,txt,model,column):
#    print "edited",path,txt,column
        s=model.getStructure()
        if s:
            s[int(path)][column]=float(eval(txt))
        systemlist().notifySystemChanged()
    @record_structure_edit
    def edited_spec_h(self,renderer,path,txt,model):
#    print "edited",path,txt,column
        s=model.getStructure()
        if txt is not None and len(strip(txt)) and strip(txt).isalpha():
            s.info.getRecordForAtom(int(path)).element=txt
        systemlist().notifySystemChanged()
    @record_structure_edit
    def toggled_h(self,renderer,path,model,column):
#    print "toggled",path,column
        s=model.getStructure()
        if s:
            if s.isSelective():
                s.selective[int(path)][column]=not s.selective[int(path)][column]
                systemlist().notifySystemChanged()

    def make_treeview(self,model,view):
        # Create the view itself.
        if view is None:
            view = gtk.TreeView(model)
        renderer = gtk.CellRendererText()
        column = gtk.TreeViewColumn("Atom (0-based)", renderer, text=0)
        column.set_resizable(0)
        view.append_column(column)

        renderer = gtk.CellRendererText()
        column = gtk.TreeViewColumn("Spec.", renderer, text=1)
        renderer.set_property("editable",1)
        renderer.connect("edited",self.edited_spec_h,model)
        column.set_resizable(0)
        view.append_column(column)

        renderer = gtk.CellRendererText()
        renderer.set_property("editable",1)
        renderer.connect("edited",self.edited_h,model,0)
        column = gtk.TreeViewColumn("X", renderer, text=2)
        column.set_resizable(1)
        view.append_column(column)

        renderer = gtk.CellRendererText()
        renderer.set_property("editable",1)
        renderer.connect("edited",self.edited_h,model,1)
        column = gtk.TreeViewColumn("Y", renderer, text=3)
        column.set_resizable(1)
        view.append_column(column)

        renderer = gtk.CellRendererText()
        renderer.set_property("editable",1)
        renderer.connect("edited",self.edited_h,model,2)
        column = gtk.TreeViewColumn("Z", renderer, text=4)
#    column.set_property("sizing",gtk.TREE_VIEW_COLUMN_AUTOSIZE)
        column.set_resizable(1)
        view.append_column(column)

        renderer = gtk.CellRendererToggle()
#    renderer.set_property("editable",1)
        renderer.set_property("activatable",True)
        renderer.set_property("xalign",0.0)
#    renderer.set_property("active",5)
        renderer.connect("toggled",self.toggled_h,model,0)
        column = gtk.TreeViewColumn("SX", renderer)
        column.set_resizable(False)
        column.add_attribute(renderer,"active",5)
        view.append_column(column)

        renderer = gtk.CellRendererToggle()
#    renderer.set_property("editable",1)
#    renderer.set_property("active",6)
        renderer.set_property("activatable",True)
        renderer.set_property("xalign",0.0)
        renderer.connect("toggled",self.toggled_h,model,1)
        column = gtk.TreeViewColumn("SY", renderer)
#   column.set_resizable(False)
        column.add_attribute(renderer,"active",6)
        view.append_column(column)

        renderer = gtk.CellRendererToggle()
#    renderer.set_property("editable",1)
        renderer.set_property("activatable",True)
        renderer.set_property("xalign",0.0)
        renderer.connect("toggled",self.toggled_h,model,2)
        column = gtk.TreeViewColumn("SZ", renderer)
#    column.set_property("fixed-width",20)
#    column.set_property("sizing",gtk.TREE_VIEW_COLUMN_FIXED)
        column.set_resizable(False)
        column.add_attribute(renderer,"active",7)
        view.append_column(column)

        view.show()

        # Create scrollbars around the view.
        scrolled = gtk.ScrolledWindow()
        scrolled.set_policy(gtk.POLICY_AUTOMATIC,gtk.POLICY_AUTOMATIC)
        scrolled.set_shadow_type(gtk.SHADOW_IN)
        scrolled.set_size_request(-1,220)
        scrolled.add(view)
        scrolled.show()

        return view,scrolled

    def textview2struct(self):
        if not self.text_dirty:
            return True
        structure = self.getCurrentStructure()
        if structure is None:
            return False
        buffer = self.textview.get_buffer()
        text = buffer.get_text(*buffer.get_bounds(), True)
        parsed = Structure()
        try:
            parsed.parse(text)
        except ParseException as error:
            msg().error(str(error))
            return False
        except Exception:
            msg().exception()
            return False
        with structure_edit(getCurrentSystemPM(), structure):
            structure.setStructure(parsed)
        self.text_dirty = False
        systemlist().notifySystemChanged()
        msg().status("OK")
        return True

    def on_view_button_toggled_handler(self,w,*arg):
        if self.no_coord_upd or not w.get_active():
            return
        if w is self.table_button and self.text_dirty and not self.textview2struct():
            self.text_button.set_active(True)
            return
        self.text_editor.set_visible(w is self.text_button)
        self.table_editor.set_visible(w is self.table_button)
        self.updateStructure()

    @record_structure_edit
    def on_coord_button_toggled_handler(self,w,*arg):
        structure = self.getCurrentStructure()
        if self.no_coord_upd or not w.get_active() or structure is None or not self.textview2struct():
            return
        if self.direct_button.get_active():
            structure.setDirect()
        else:
            structure.setCarthesian()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_selective_button_toggled_handler(self,w,*arg):
        structure = self.getCurrentStructure()
        if self.no_coord_upd or structure is None or not self.textview2struct():
            return
        structure.setSelective(self.selective_button.get_active())
        systemlist().notifySystemChanged()

    def on_textbuff_changed_handler(self,w,*arg):
        if not self.no_coord_upd:
            self.text_dirty = True

    def on_textview_focus_out(self, widget, event):
        self.textview2struct()
        return False

    @record_structure_edit
    def on_new_specie_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.appendAtomOfNewSpecie((0.0,0.0,0.0))
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_new_atom_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        spec=self.xml.get_widget("specie_entry").get_text()
        try:
            specie = int(spec)
        except:
            specie = len(s.info)-1
        specie=max(0,specie)
        s.appendAtom(specie,(0.0,0.0,0.0))
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_del_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.remove(p4vasp.Selection.selection().getAtoms())
        p4vasp.Selection.selection().setSelection([])
        p4vasp.Selection.selection().notify(self)
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_sel_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.setSelective()
        for i in p4vasp.Selection.selection().getAtoms():
            if i<len(s):
                s.selective[i]=(1,1,1)
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_unsel_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.setSelective()
        for i in p4vasp.Selection.selection().getAtoms():
            if i<len(s):
                s.selective[i]=(0,0,0)
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_rescale_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.correctScaling()
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_cuc_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.toCenteredUnitCell()
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_tuc_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.toUnitCell()
        self.updateStructure()
        systemlist().notifySystemChanged()

    @record_structure_edit
    def on_remove_duplicate_button_clicked_handler(self,w,*arg):
        s=self.getCurrentStructure()
        s.removeDuplicate()
        self.updateStructure()
        systemlist().notifySystemChanged()

BuilderApplet.store_profile=AppletProfile(BuilderApplet,tagname="Builder")
