"""Embedded visual projection of the STM applet's computed charge plane."""
from itertools import product
from math import sqrt

from p4vasp.gtk3.structure_view import StructureView, structure_data
from p4vasp.gtk3.structure_window import Navigator
from p4vasp.matrix import Vector


class STMNavigator(Navigator):
    def getPerspective(self):
        return self.window.view.perspective

    def setPerspective(self, value):
        self.window.view.perspective = bool(value)
        self.window.redraw()


class STMView(StructureView):
    def __init__(self, owner):
        super().__init__(owner, editable=False)
        self.default_zoom = 1.
        self.show_cell = False
        self.wrap_positions = False
        self.perspective = False
        self.plane = None
        self.sample_key = None
        self.samples = None

    def set_scene(self, cell, structure):
        if cell is None:
            self.data = None
            self.queue_draw()
            return
        data = (structure_data(structure) if structure is not None else
                dict(cell=cell, positions=[], symbols=[], radii=[], colors=[]))
        # Keep atom overlay, cell, and charge plane in the same coordinates.
        if self.data and data['cell'] == self.data['cell']:
            camera = self.center, self.extent, self.zoom, self.pan
            self.set_data(data)
            self.center, self.extent, self.zoom, self.pan = camera
        else:
            self.set_data(data)

    def fit(self, points=None):
        points = list(self.display_positions() if points is None else points)
        if self.plane is not None:
            owner = self.owner
            normal = Vector(owner.b1).cross(Vector(owner.b2)).normal()
            for x,y,value in product((0,owner.sd.n1),(0,owner.sd.n2),(owner.minimum,owner.maximum)):
                points.append(Vector(owner.origin)+x*Vector(owner.b1)+y*Vector(owner.b2)
                              +value*owner.sd.scale*Vector(normal))
        elif not points:
            points = [[0,0,0],*self.data['cell']]
        super().fit(points)

    def project(self, point):
        x,y,z = super().project(point)
        if self.perspective:
            cx = self.get_allocated_width()/2+self.pan[0]
            cy = self.get_allocated_height()/2-self.pan[1]
            distance = max(1.,2*self.extent)
            perspective = distance/max(distance*.25,distance-z)
            x,y = cx+(x-cx)*perspective,cy+(y-cy)*perspective
        return x,y,z

    def extra_objects(self):
        if self.plane is None:
            return
        owner = self.owner
        nx,ny = self.plane.sizeX(),self.plane.sizeY()
        repeats_x,repeats_y = owner.sd.n1,owner.sd.n2
        # Bound visual tessellation only; the native grid and its statistics stay intact.
        limit = max(2,int(sqrt(4096/(repeats_x*repeats_y))))
        sx,sy = min(nx,limit),min(ny,limit)
        if not sx or not sy:
            return
        key = sx,sy
        if self.sample_key!=key:
            self.samples = [[self.plane.get((i*nx//sx)%nx,(j*ny//sy)%ny)
                             for j in range(sy+1)] for i in range(sx+1)]
            self.sample_key = key
        b1,b2 = Vector(owner.b1),Vector(owner.b2)
        normal = owner.sd.scale*b1.cross(b2).normal()
        low,high = (owner.hi,owner.lo) if owner.inv else (owner.lo,owner.hi)
        levels = [[owner.clamp.f((value-low)/(high-low)) if high!=low else .5
                   for value in row] for row in self.samples]
        relief = [[(i/sx)*b1+(j/sy)*b2+normal*self.samples[i][j]
                   for j in range(sy+1)] for i in range(sx+1)]
        for ix,iy in product(range(repeats_x),range(repeats_y)):
            origin = Vector(owner.origin)+ix*b1+iy*b2
            vertices = [[self.project(origin+point) for point in row] for row in relief]
            for i,j in product(range(sx),range(sy)):
                for triangle in (((i,j),(i+1,j),(i+1,j+1)),((i,j),(i+1,j+1),(i,j+1))):
                    points = [vertices[x][y] for x,y in triangle]
                    depth = sum(point[2] for point in points)/3
                    gray = max(0.,min(1.,sum(levels[x][y] for x,y in triangle)/3))
                    yield depth,'surface',(points,gray)

    def on_draw(self, widget, cr):
        super().on_draw(widget,cr)
        if self.plane is None and (not self.data or not self.positions):
            cr.set_source_rgb(.35,.35,.35)
            cr.move_to(16,28)
            cr.show_text('Load PARCHG to view STM data.')
        return False
