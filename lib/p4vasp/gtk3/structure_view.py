"""Editable startup canvas; frequency ModeView remains display-only."""
import math
from p4vasp.gtk3 import Gtk,Gdk
from p4vasp.gtk3.mode_view import ModeView
from p4vasp.Selection import selection


def structure_data(source):
    """Make a Cartesian rendering copy and retain its selective dynamics flags."""
    from p4vasp.Structure import Structure
    from p4vasp.util import getAtomtypes
    from p4vasp.viewer_style import display_radius

    structure=Structure();structure.setStructure(source);structure.setCarthesian()
    scale=list(structure.scaling)
    if len(scale)==1 and math.isfinite(scale[0]) and scale[0]!=0:
        factor=scale[0] if scale[0]>0 else (abs(scale[0])/structure.getCellVolume())**(1./3.)
        scale=[factor]*3
    if len(scale)!=3 or any(not math.isfinite(s) or s<=0 for s in scale):
        raise ValueError('Invalid POSCAR scale')
    positions=[[p[j]*scale[j] for j in range(3)] for p in structure]
    cell=[[v[j]*scale[j] for j in range(3)] for v in structure.basis]
    symbols=[str(structure.info.getRecordForAtom(i).element).strip() for i in range(len(structure))]
    table=getAtomtypes();radii=[];colors=[]
    for symbol in symbols:
        record=table.getRecordForElement(symbol)
        radii.append(display_radius(record) if record is not None else .7)
        colors.append([record.red,record.green,record.blue] if record is not None else [1.,1.,1.])
    constrained = {i for i, flags in enumerate(structure.selective) if not all(flags)} if structure.isSelective() else set()
    return dict(symbols=symbols, positions=positions, cell=cell, radii=radii,
                colors=colors, constrained=constrained)


class StructureView(ModeView):
    def __init__(self,owner,*,editable=True):
        self.owner=owner;self.pointer=None;self.box=None
        self.editable=editable
        super().__init__()
        self.default_zoom=2.
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK|Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('enter-notify-event',self.enter)
        self.connect('leave-notify-event',self.leave)
        self.connect('key-press-event',self.key)
        self.connect('focus-out-event',self.cancel_drag)
        tooltip='X marks atoms with one or more fixed coordinates. Space toggles the atom under the pointer; Shift + left drag toggles atoms in a box; Esc clears. Left drag rotates, Ctrl + left spins, middle pans, right drag/scroll zooms.'
        if editable:
            tooltip+=' Delete removes selected atoms. Arrows move; Shift + arrows rotate.'
        self.set_tooltip_text(tooltip)

    def enter(self,widget,event):
        self.grab_focus();self.pointer=(event.x,event.y);return False

    def leave(self,*_):
        self.pointer=None;return False

    def toggle(self,indices):
        current=list(selection())
        for i in dict.fromkeys(indices):
            atom=(i,0,0,0)
            if atom in current:current.remove(atom)
            else:current.append(atom)
        selection().setSelection(current);selection().notify(self.owner)
        self.owner.notifyAtomSelection(selection(),self.owner)

    def press(self,widget,event):
        self.grab_focus();self.pointer=(event.x,event.y)
        if self.data and event.button==1 and event.state&Gdk.ModifierType.SHIFT_MASK:
            self.box=[event.x,event.y,event.x,event.y,self.get_allocated_width(),self.get_allocated_height()]
            self.queue_draw();return True
        return super().press(widget,event)

    def motion(self,widget,event):
        self.pointer=(event.x,event.y)
        if self.box is not None:
            self.box[2:4]=[event.x,event.y];self.queue_draw();return True
        return super().motion(widget,event)

    def release(self,widget,event):
        if self.box is not None and event.button==1:
            self.box[2:4]=[event.x,event.y]
            x0,y0,x1,y1,w,h=self.box;self.box=None
            if self.data and (w,h)==(self.get_allocated_width(),self.get_allocated_height()) and abs(x1-x0)>=3 and abs(y1-y0)>=3:
                left,right=sorted((x0,x1));top,bottom=sorted((y0,y1))
                picked=[]
                for i,point in zip(self.indices,self.display_positions()):
                    x,y,z=self.project(point)
                    if i not in self.hidden and 0<=x<=w and 0<=y<=h and left<=x<=right and top<=y<=bottom:picked.append(i)
                self.toggle(picked)
            self.queue_draw();return True
        return super().release(widget,event)

    def cancel_drag(self,*args):
        self.box=None
        self.queue_draw()
        return super().cancel_drag(*args)

    def key(self,widget,event):
        if event.state&(Gdk.ModifierType.CONTROL_MASK|Gdk.ModifierType.MOD1_MASK|Gdk.ModifierType.META_MASK):return False
        name=Gdk.keyval_name(event.keyval)
        if name=='Escape':
            if self.box is not None:self.box=None;self.queue_draw()
            else:
                selection().setSelection([]);selection().notify(self.owner)
                self.owner.notifyAtomSelection(selection(),self.owner)
            return True
        if self.box is not None:return True
        if not self.data:return False
        if name=='space' and self.pointer is not None:
            px,py=self.pointer;hits=[]
            for n,p in enumerate(self.display_positions()):
                x,y,z=self.project(p);i=self.indices[n]
                radius=max(2.,self.projection_scale()*max(.15,self.ball_radii[i]*self.radius_factor))
                if i not in self.hidden and (px-x)**2+(py-y)**2<=radius**2:hits.append((z,i))
            if hits:self.toggle([max(hits)[1]])
            return True
        if not self.editable:return False
        shift=bool(event.state&Gdk.ModifierType.SHIFT_MASK)
        if name=='Delete' and not shift:
            self.owner.edit('delete');return True
        if name in ('Left','Right','Up','Down'):
            horizontal=name in ('Left','Right')
            row=(1 if horizontal else 0) if shift else (0 if horizontal else 1)
            sign=-1 if name=='Left' or name==('Up' if shift else 'Down') else 1
            self.owner.edit('rotate' if shift else 'move',[sign*v for v in self.rotation[row]])
            return True
        return False

    def on_draw(self,widget,cr):
        if not self.data:
            cr.set_source_rgb(*self.background);cr.paint();return False
        super().on_draw(widget,cr)
        chosen=set(selection().getAtoms())
        cr.set_source_rgb(.1,.65,1.);cr.set_line_width(2.)
        for i,p in zip(self.indices,self.display_positions()):
            if i in chosen and i not in self.hidden:
                x,y,z=self.project(p)
                radius=max(2.,self.projection_scale()*max(.15,self.ball_radii[i]*self.radius_factor))+3
                cr.new_sub_path();cr.arc(x,y,radius,0,2*math.pi);cr.stroke()
        if self.box is not None:
            x,y,x1,y1,w,h=self.box
            if (w,h)==(self.get_allocated_width(),self.get_allocated_height()):
                cr.new_path();cr.rectangle(x,y,x1-x,y1-y);cr.stroke()
        return False
