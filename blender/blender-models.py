# Builds the cars and dinosaurs for Dino river race and exports them as .glb
# Run: python models.py OUTDIR   (with the bpy module installed)
# Coordinates below are written in the game's space: x right, y up, z forward.
import bpy, bmesh, math, sys, os
from mathutils import Vector, Euler, Quaternion

OUT = sys.argv[-1] if len(sys.argv) > 1 else '.'

def B(x, y, z):  # game (y-up, z-forward) -> Blender (z-up); glTF export maps it back
    return Vector((x, -z, y))

G=lambda x,y,z:(x,y,z)
CONV=None
def grot(rot):
    from mathutils import Matrix
    C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
    return C@Euler(rot,'XYZ').to_matrix()@C.inverted()

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

MATS = {}
def mat(name, rgb, rough=0.55, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*srgb(rgb), 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    MATS[name] = m
    return m

def srgb(h):
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

def link(o, parent=None):
    bpy.context.collection.objects.link(o)
    if parent: o.parent = parent
    return o

def empty(name, pos=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    link(e, parent)
    e.location = B(*pos) if parent is None else B(*pos)
    return e

def finish(o, m, smooth=True, angle=50):
    if m: o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o

def apply_mods(o):
    bpy.context.view_layer.objects.active = o
    for md in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)

def from_bm(name, bm, parent, pos):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); link(o, parent); o.location = B(*pos)
    return o

def rbox(name, size, pos, m, parent, bevel=0.25, seg=3, top=1.0, topz=0.0):
    """Rounded box. size=(w,h,d) in game axes. top scales the upper face (taper), topz shifts it forward."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    w, h, d = size
    for v in bm.verts:
        x, y, z = v.co.x * w, v.co.y * d, v.co.z * h   # blender y = -game z
        if v.co.z > 0:
            x *= top; y = y * top - topz
        v.co = Vector((x, y, z))
    o = from_bm(name, bm, parent, pos)
    if bevel:
        md = o.modifiers.new('bev', 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'NONE'
        apply_mods(o)
    return finish(o, m)

def sphere(name, pos, scale, m, parent, seg=20):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(8, seg // 2), radius=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[2], v.co.z * scale[1]))
    o = from_bm(name, bm, parent, pos)
    return finish(o, m)

def cone(name, pos, r, h, m, parent, rot=(0, 0, 0), seg=12):
    """Cone pointing along game +y, then rotated by rot (game euler, radians)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=0.0, depth=h)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=grot(rot))
    o = from_bm(name, bm, parent, pos)
    return finish(o, m, smooth=False)

def wheel(name, r, w, pos, parent):
    g = empty(name, pos, parent)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=r, radius2=r, depth=w)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler((0, math.pi / 2, 0)).to_matrix())
    t = from_bm(name + '_tyre', bm, g, (0, 0, 0))
    md = t.modifiers.new('bev', 'BEVEL'); md.width = r * 0.28; md.segments = 4; md.limit_method = 'NONE'; apply_mods(t)
    finish(t, mat('Tyre', 0x1e1e22, 0.9))
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r * 0.55, radius2=r * 0.55, depth=w + 0.06)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler((0, math.pi / 2, 0)).to_matrix())
    h = from_bm(name + '_hub', bm, g, (0, 0, 0)); finish(h, mat('Hub', 0xe8e8ee, 0.3, 0.6))
    for k in range(5):
        a = k / 5 * math.tau
        b = rbox(name + f'_bolt{k}', (w + 0.1, r * 0.12, r * 0.12), (0, math.sin(a) * r * 0.3, math.cos(a) * r * 0.3), mat('Bolt', 0x888890, 0.4, 0.8), g, bevel=0.02, seg=1)
    return g

# ---------------- metaball helpers (for soft, toy-like dinosaurs) ----------------
def meta(name, parent, elems, res=0.35, m=None, pos=(0, 0, 0)):
    """elems: list of (type, game_pos, radius, size(x,y,z) or None, game_euler or None)"""
    mb = bpy.data.metaballs.new(name)
    mb.resolution = res; mb.render_resolution = res; mb.threshold = 0.6
    for t, p, r, s, rot in elems:
        e = mb.elements.new(type=t)
        e.co = B(*p); e.radius = r * 1.62
        if s: e.size_x, e.size_y, e.size_z = s[0], s[2], s[1]
        if rot: e.rotation = grot(rot).to_quaternion()
    o = bpy.data.objects.new(name + '_mb', mb); link(o)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(deps))
    bpy.data.objects.remove(o)
    ob = bpy.data.objects.new(name, me); link(ob, parent)
    # shift so the object's origin is at pos (pivot) while the mesh stays where it was
    off = B(*pos)
    for v in me.vertices: v.co -= off
    ob.location = Vector()
    return finish(ob, m)

def chain(pts, r0, r1, step=0.6):
    """balls along a polyline from radius r0 to r1"""
    out = []
    segs = [(Vector(pts[i]), Vector(pts[i + 1])) for i in range(len(pts) - 1)]
    total = sum((b - a).length for a, b in segs); d = 0
    for a, b in segs:
        L = (b - a).length; n = max(1, int(L / step))
        for k in range(n):
            t = k / n; p = a.lerp(b, t); f = (d + L * t) / total
            out.append(('BALL', tuple(p), r0 + (r1 - r0) * f, None, None))
        d += L
    out.append(('BALL', tuple(pts[-1]), r1, None, None))
    return out

def eyes(parent, x, y, z, s, look=0.5):
    for sd in (-1, 1):
        sphere('eye', (sd * x, y, z), (s, s, s), mat('EyeWhite', 0xffffff, 0.25), parent, 16)
        sphere('pupil', (sd * (x + s * 0.45 * look * 2), y + s * 0.12, z + s * 0.55), (s * .55, s * .55, s * .55), mat('Pupil', 0x101014, 0.15), parent, 14)
        sphere('shine', (sd * (x + s * 0.55), y + s * 0.45, z + s * 0.75), (s * .16, s * .16, s * .16), mat('EyeWhite', 0xffffff, 0.25), parent, 8)

def place(root, local):
    """position for a child given in game coords relative to root origin (root at world origin)"""
    return local

def export(path, roots):
    bpy.ops.object.select_all(action='DESELECT')
    for r in roots:
        r.select_set(True)
        for c in r.children_recursive: c.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLTF_SEPARATE', use_selection=True, export_apply=True,
                              export_yup=True, export_materials='EXPORT', export_extras=False)

# =================================================================== CARS
def car_common(root, body, shape, wr, wx, wz, ww):
    for nm, x, z in (('WheelFL', -wx, wz), ('WheelFR', wx, wz), ('WheelBL', -wx, -wz), ('WheelBR', wx, -wz)):
        wheel(nm, wr, ww, (x, wr, z), root)

def build_cars():
    roots = []
    glass = mat('Glass', 0x9fe6ff, 0.08, 0.1); dark = mat('Trim', 0x2a2a30, 0.6); light = mat('Lamp', 0xfff6c0, 0.2)
    skin = mat('Skin', 0xffcfa0, 0.6); helmet = mat('Helmet', 0xffffff, 0.3); red = mat('Tail', 0xff3030, 0.3)
    body = mat('Body', 0xffffff, 0.35)
    def driver(root, y, z, s=1.0):
        sphere('Head', (0, y, z), (0.5 * s, 0.52 * s, 0.5 * s), skin, root)
        sphere('HelmetTop', (0, y + 0.16 * s, z - 0.05), (0.56 * s, 0.45 * s, 0.56 * s), helmet, root)
    # ---- race car: low wedge, big spoiler, side pods
    r = empty('race'); roots.append(r)
    rbox('Body', (3.0, 0.8, 5.8), (0, 0.95, 0), body, r, bevel=0.35)
    rbox('Nose', (2.2, 0.55, 1.8), (0, 1.0, 2.6), body, r, bevel=0.25, top=0.8, topz=-0.3)
    for sd in (-1, 1): rbox('Pod', (0.7, 0.6, 3.0), (sd * 1.55, 0.9, -0.4), body, r, bevel=0.25)
    rbox('Canopy', (1.9, 0.75, 2.2), (0, 1.65, -0.5), glass, r, bevel=0.35, top=0.7, topz=-0.2)
    driver(r, 1.85, -0.6)
    rbox('Wing', (3.7, 0.2, 1.0), (0, 2.25, -2.75), body, r, bevel=0.08)
    for sd in (-1, 1): rbox('Strut', (0.2, 0.9, 0.5), (sd * 1.1, 1.75, -2.75), dark, r, bevel=0.06)
    for sd in (-1, 1):
        sphere('Lamp', (sd * 0.75, 1.0, 3.45), (0.3, 0.2, 0.08), light, r)
        rbox('TailL', (0.5, 0.2, 0.1), (sd * 1.0, 1.05, -2.92), red, r, bevel=0.04)
    rbox('Stripe', (0.6, 0.05, 5.0), (0, 1.36, 0.2), mat('Stripe', 0xffffff, 0.4), r, bevel=0.02)
    car_common(r, body, 'race', 0.75, 1.7, 2.0, 0.8)
    # ---- monster truck
    r = empty('monster'); roots.append(r)
    rbox('Chassis', (2.4, 0.5, 4.6), (0, 2.1, 0), dark, r, bevel=0.15)
    rbox('Body', (3.2, 1.2, 5.2), (0, 2.9, 0), body, r, bevel=0.35)
    rbox('Cab', (2.7, 1.2, 2.5), (0, 4.0, -0.4), body, r, bevel=0.3, top=0.88)
    rbox('Wind', (2.3, 0.9, 0.2), (0, 4.0, 0.83), glass, r, bevel=0.08)
    for sd in (-1, 1): rbox('SideWin', (0.1, 0.8, 1.6), (sd * 1.3, 4.05, -0.4), glass, r, bevel=0.05)
    driver(r, 4.0, -0.5)
    rbox('Bull', (3.0, 0.35, 0.35), (0, 2.5, 2.75), dark, r, bevel=0.12)
    for sd in (-1, 1):
        sphere('Lamp', (sd * 1.0, 3.05, 2.6), (0.35, 0.28, 0.1), light, r)
        rbox('RoofLamp', (0.4, 0.3, 0.3), (sd * 0.5, 4.75, 0.5), light, r, bevel=0.1)
        for z in (-1.6, 1.6): rbox('Shock', (0.25, 1.5, 0.25), (sd * 1.25, 2.0, z), mat('Spring', 0xffd400, 0.4, 0.3), r, bevel=0.08)
    car_common(r, body, 'monster', 1.45, 1.95, 1.9, 1.1)
    # ---- jungle jeep: boxy, open top, roll cage, spare tyre, snorkel
    r = empty('jeep'); roots.append(r)
    rbox('Body', (3.2, 1.3, 5.0), (0, 1.55, 0), body, r, bevel=0.3)
    rbox('Hood', (3.0, 0.3, 1.8), (0, 2.25, 1.5), body, r, bevel=0.15)
    rbox('Grille', (2.0, 0.8, 0.12), (0, 1.6, 2.52), dark, r, bevel=0.05)
    rbox('Wind', (2.8, 1.05, 0.12), (0, 2.85, 0.75), glass, r, bevel=0.06)
    rbox('WindFrame', (3.0, 0.15, 0.2), (0, 3.4, 0.75), dark, r, bevel=0.05)
    for sd in (-1, 1):
        rbox('Bar', (0.18, 1.8, 0.18), (sd * 1.42, 3.05, -1.3), dark, r, bevel=0.06)
        rbox('Arch', (0.18, 1.2, 0.18), (sd * 1.42, 2.8, 0.75), dark, r, bevel=0.06)
        sphere('Lamp', (sd * 1.05, 1.85, 2.55), (0.36, 0.36, 0.12), light, r)
        rbox('Fender', (0.5, 0.25, 1.6), (sd * 1.75, 1.95, 1.8), dark, r, bevel=0.1)
        rbox('Fender2', (0.5, 0.25, 1.6), (sd * 1.75, 1.95, -1.8), dark, r, bevel=0.1)
    rbox('TopBar', (3.0, 0.18, 0.18), (0, 3.95, -1.3), dark, r, bevel=0.06)
    rbox('Seat', (2.4, 0.9, 0.5), (0, 2.6, -1.2), mat('Seat', 0x6b4a2a, 0.8), r, bevel=0.15)
    driver(r, 2.95, -0.45)
    sp = wheel('Spare', 0.85, 0.5, (0, 2.0, -2.85), r); sp.rotation_euler = (0, 0, math.pi / 2)
    rbox('Snorkel', (0.25, 2.2, 0.25), (1.5, 3.0, 0.9), dark, r, bevel=0.08)
    car_common(r, body, 'jeep', 0.95, 1.75, 1.8, 0.75)
    # ---- dino car: rounded body, spikes, tail and googly eyes
    r = empty('dino'); roots.append(r)
    rbox('Body', (3.2, 1.15, 5.4), (0, 1.15, 0), body, r, bevel=0.45, seg=4)
    rbox('Cab', (2.6, 1.0, 2.6), (0, 2.15, -0.4), glass, r, bevel=0.35, top=0.85)
    rbox('Roof', (2.8, 0.35, 2.8), (0, 2.75, -0.4), body, r, bevel=0.15)
    driver(r, 2.2, -0.3)
    spk = mat('Spikes', 0xffe066, 0.45)
    for k in range(7):
        s = 1 - k * 0.07
        y = 3.4 if k < 3 else 2.15 - (k - 3) * 0.12
        cone('Spike', (0, y, 0.6 - k * 0.85), 0.45 * s, 1.2 * s, spk, r, rot=(-0.3, 0, 0))
    m = meta('Tail', r, chain([G(0, 1.3, -2.4), G(0, 1.5, -3.8), G(0, 1.9, -5.0)], 0.75, 0.25, 0.3), res=0.15, m=body)
    for sd in (-1, 1):
        sphere('EyeW', (sd * 0.95, 1.55, 2.6), (0.45, 0.45, 0.45), mat('EyeWhite', 0xffffff, 0.25), r)
        sphere('EyeP', (sd * 0.95, 1.6, 2.95), (0.22, 0.22, 0.22), mat('Pupil', 0x101014, 0.15), r)
        sphere('Nostril', (sd * 0.35, 1.25, 2.72), (0.1, 0.08, 0.05), dark, r)
    rbox('Smile', (1.2, 0.08, 0.06), (0, 0.85, 2.72), dark, r, bevel=0.02)
    car_common(r, body, 'dino', 0.78, 1.6, 1.8, 0.62)
    export(os.path.join(OUT, 'cars.gltf'), roots)

# =================================================================== DINOSAURS
def build_dinos():
    roots = []
    belly = lambda h: mat('Belly%x' % h, h, 0.7)
    # ---- long-neck (sauropod). Neck pivot "Neck" at (0,8.5,4.5)
    r = empty('longneck'); roots.append(r)
    skin = mat('LongneckSkin', 0xffffff, 0.65)   # tinted per dino in game
    els = [('ELLIPSOID', G(0, 7, 0), 4.2, (1, 0.82, 1.55), None)]
    for x, z in ((-2.2, -3.2), (2.2, -3.2), (-2.2, 3.2), (2.2, 3.2)):
        els += chain([G(x, 6, z), G(x, 0.9, z)], 1.35, 1.25, 0.5)
    els += chain([G(0, 7, -5), G(0, 5.5, -10), G(0, 3, -15), G(0, 2, -18)], 2.4, 0.4, 0.6)
    meta('Body', r, els, res=0.45, m=skin)
    nk = empty('Neck', (0, 8.5, 4.5), r)
    ne = chain([G(0, 8.5, 4.5), G(0, 13, 6.2), G(0, 17, 7.3), G(0, 18.6, 8.4)], 1.9, 1.05, 0.45)
    ne += [('ELLIPSOID', G(0, 18.9, 9.0), 1.55, (0.95, 0.8, 1.4), None)]
    meta('NeckMesh', nk, ne, res=0.3, m=skin, pos=(0, 8.5, 4.5))
    eyes(nk, 1.25, 19.5 - 8.5, 9.4 - 4.5, 0.5)
    for sd in (-1, 1): sphere('Cheek', (sd * 1.2, 18.6 - 8.5, 9.9 - 4.5), (0.35, 0.25, 0.2), mat('Cheek', 0xff8fa8, 0.7), nk, 10)
    def make_trex(name, scary):
        # ---- T-rex: legs "LegL"/"LegR" pivot at hips, "Head" pivot, "Jaw" inside head
        r = empty(name); roots.append(r)
        skin = mat('RexSkin', 0xffffff, 0.6); bel = mat('RexBelly', 0xfff3dc, 0.7)
        els = [('ELLIPSOID', G(0, 7.2, 0.3), 3.0, (0.9, 0.95, 1.5), (-0.25, 0, 0))]
        els += chain([G(0, 7.4, -3), G(0, 7.6, -7), G(0, 7.8, -10.5), G(0, 8.2, -13)], 2.3, 0.35, 0.5)
        els += chain([G(0, 9.0, 3.0), G(0, 10.2, 4.0)], 1.9, 1.7, 0.4)
        meta('Body', r, els, res=0.3, m=skin)
        meta('Tummy', r, [('ELLIPSOID', G(0, 6.6, 1.6), 2.2, (0.75, 0.9, 1.1), (-0.3, 0, 0))], res=0.3, m=bel)
        for sd in (-1, 1):
            a = chain([G(sd * 2.0, 7.2, 3.2), G(sd * 2.2, 6.5, 4.2), G(sd * 2.1, 6.4, 4.9)], 0.45, 0.3, 0.25)
            meta('Arm' + ('L' if sd < 0 else 'R'), r, a, res=0.12, m=skin)
        hd = empty('Head', (0, 10.5, 4.0), r)
        he = [('ELLIPSOID', G(0, 11.0, 5.7), 2.0, (0.75, 0.62, 1.15), None), ('ELLIPSOID', G(0, 11.4, 4.5), 1.9, (0.8, 0.8, 0.8), None)]
        meta('Skull', hd, he, res=0.2, m=skin, pos=(0, 10.5, 4.0))
        if not scary:
            eyes(hd, 1.45, 12.4 - 10.5, 5.0 - 4.0, 0.62)
        else:
            for sd in (-1, 1):
                sphere('eye', (sd * 1.4, 1.8, 0.9), (0.55, 0.55, 0.55), mat('EyeYellow', 0xffd23a, 0.25), hd, 16)
                sphere('slit', (sd * 1.78, 1.82, 1.15), (0.1, 0.42, 0.18), mat('Pupil', 0x101014, 0.15), hd, 12)
                b = rbox('Brow', (0.75, 0.32, 1.5), (sd * 1.25, 2.3, 1.1), mat('Brow', 0x2a3a1a, 0.7), hd, bevel=0.1)
                b.rotation_euler = grot((0, 0, -sd * 0.0)).to_euler(); b.rotation_euler[1] = sd * 0.6
        tx = (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0) if scary else (-0.9, -0.45, 0.0, 0.45, 0.9)
        tr, th = (0.22, 0.8) if scary else (0.16, 0.45)
        for x in tx:
            cone('Tooth', (x * 0.85, 10.15 - 10.5, 7.3 - 4.0 - abs(x) * 0.55), tr, th, mat('Tooth', 0xffffff, 0.3), hd, rot=(math.pi, 0, 0), seg=6)
        if scary:
            for sd in (-1, 1):
                for k in range(3):
                    cone('SideTooth', (sd * 1.05, 10.15 - 10.5, 6.3 - 4.0 - k * 0.7), 0.2, 0.7, mat('Tooth', 0xffffff, 0.3), hd, rot=(math.pi, 0, 0), seg=6)
        jaw = empty('Jaw', (0, 10.3 - 10.5, 4.4 - 4.0), hd)
        meta('JawMesh', jaw, [('ELLIPSOID', G(0, 9.6, 6.0), 1.7, (0.72, 0.38, 1.1), None)], res=0.15, m=bel, pos=(0, 10.3, 4.4))
        if scary:
            for x in (-0.8, -0.4, 0.0, 0.4, 0.8):
                cone('LowTooth', (x * 0.9, 9.95 - 10.3, 7.0 - 4.4 - abs(x) * 0.5), 0.18, 0.6, mat('Tooth', 0xffffff, 0.3), jaw, seg=6)
        for sd, nm in ((-1, 'LegL'), (1, 'LegR')):
            lg = empty(nm, (sd * 1.9, 6.5, -0.5), r)
            le = [('ELLIPSOID', G(sd * 1.9, 5.6, -0.3), 1.8, (0.7, 1.15, 0.95), None)]
            le += chain([G(sd * 1.9, 4.2, -0.6), G(sd * 1.9, 2.2, -0.9), G(sd * 1.9, 0.8, -0.2)], 0.95, 0.7, 0.3)
            le += [('ELLIPSOID', G(sd * 1.9, 0.45, 0.7), 0.9, (0.9, 0.45, 1.5), None)]
            meta(nm + 'Mesh', lg, le, res=0.2, m=skin, pos=(sd * 1.9, 6.5, -0.5))
            if scary:
                for cx in (-0.45, 0.0, 0.45):
                    cone('Claw', (cx, 0.35 - 6.5, 2.35), 0.18, 0.7, mat('Claw', 0xf4ecd8, 0.4), lg, rot=(math.pi / 2, 0, 0), seg=6)
        spm = mat('RexSpots', 0x000000, 0.7)
        ridge = mat('RidgeDark', 0x3a2a1a, 0.5) if scary else mat('Ridge', 0xffd23a, 0.5)
        for k, (z, y) in enumerate(((1.8, 10.6), (-0.4, 10.3), (-2.6, 9.9), (-4.8, 9.5), (-7.0, 9.1), (-9.2, 8.6), (-11.2, 8.4))):
            sz = (1.0 - k * 0.08) * (1.4 if scary else 1.0)
            cone('Ridge', (0, y + 0.3 * sz, z), 0.45 * sz, 1.3 * sz, ridge, r, rot=(-0.35, 0, 0), seg=6)
    make_trex('trex', False)
    make_trex('trexScary', True)
    # ---- triceratops: "Head" pivot
    r = empty('trike'); roots.append(r)
    skin = mat('TrikeSkin', 0xffffff, 0.6)
    els = [('ELLIPSOID', G(0, 3.8, 0), 3.0, (0.95, 0.78, 1.45), None)]
    for x, z in ((-1.8, -2.4), (1.8, -2.4), (-1.8, 2.4), (1.8, 2.4)):
        els += chain([G(x, 3, z), G(x, 0.6, z)], 1.0, 0.95, 0.4)
    els += chain([G(0, 3.5, -3.5), G(0, 2.8, -6), G(0, 2.2, -8)], 1.5, 0.3, 0.4)
    meta('Body', r, els, res=0.3, m=skin)
    hd = empty('Head', (0, 3.4, 4.0), r)
    meta('Face', hd, [('ELLIPSOID', G(0, 3.5, 5.2), 1.8, (0.85, 0.8, 1.15), None), ('ELLIPSOID', G(0, 3.0, 6.6), 1.0, (0.8, 0.75, 1.0), None)], res=0.2, m=skin, pos=(0, 3.4, 4.0))
    fr = mat('Frill', 0xffb13b, 0.55)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=3.0, radius2=3.0, depth=0.35)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=grot((-1.1, 0, 0)))
    f = from_bm('Frill', bm, hd, (0, 1.5, -0.2)); finish(f, fr)
    md = f.modifiers.new('bev', 'BEVEL'); md.width = 0.15; md.segments = 3; apply_mods(f)
    for k in range(9):
        a = math.pi * (k / 8)
        sphere('FrillDot', (math.cos(a) * 2.9, 1.5 + math.sin(a) * 2.6 * 0.9, -0.55 - math.sin(a) * 1.0), (0.32, 0.32, 0.32), mat('FrillDot', 0xff6a3a, 0.5), hd, 10)
    horn = mat('Horn', 0xfff6e0, 0.4)
    for sd in (-1, 1): cone('Horn', (sd * 0.75, 1.3, 2.1), 0.3, 2.4, horn, hd, rot=(1.1, 0, 0))
    cone('NoseHorn', (0, 0.4, 3.3), 0.25, 1.1, horn, hd, rot=(1.2, 0, 0))
    eyes(hd, 1.35, 0.8, 1.6, 0.48)
    # ---- stegosaurus
    r = empty('stego'); roots.append(r)
    skin = mat('StegoSkin', 0xffffff, 0.6); pl = mat('Plates', 0xff8a3b, 0.5)
    els = [('ELLIPSOID', G(0, 4.2, 0), 2.8, (0.85, 0.95, 1.75), None)]
    for x, z in ((-1.6, -2.8), (1.6, -2.8), (-1.6, 2.6), (1.6, 2.6)):
        els += chain([G(x, 3, z), G(x, 0.6, z)], 0.95, 0.9, 0.4)
    els += chain([G(0, 3.6, 4), G(0, 2.9, 5.8)], 1.2, 0.9, 0.3)
    els += chain([G(0, 4, -4), G(0, 3.4, -7), G(0, 3.2, -9)], 1.6, 0.3, 0.4)
    meta('Body', r, els, res=0.3, m=skin)
    eyes(r, 0.95, 3.3, 5.9, 0.36)
    for k in range(-4, 5):
        z = k * 1.05; h = 2.6 - abs(k) * 0.22
        y = 4.2 + 2.6 * math.sqrt(max(0, 1 - (z / 5.4) ** 2)) + h * 0.2
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=h * 0.55, radius2=0, depth=h)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler((0, 0, math.pi / 4)).to_matrix())
        for v in bm.verts: v.co.x *= 0.18
        p = from_bm('Plate', bm, r, (0, y, z)); finish(p, pl, smooth=False)
        md = p.modifiers.new('bev', 'BEVEL'); md.width = 0.08; md.segments = 2; apply_mods(p)
    for sd in (-1, 1):
        for zz in (-8.0, -8.8): cone('TailSpike', (sd * 0.5, 3.6, zz), 0.15, 1.3, horn, r, rot=(0, 0, -sd * 1.2), seg=6)
    # ---- pterodactyl: "WingL"/"WingR" pivots
    r = empty('ptero'); roots.append(r)
    skin = mat('PteroSkin', 0xffffff, 0.6); memb = mat('Membrane', 0xffffff, 0.7)
    meta('Body', r, [('ELLIPSOID', G(0, 0, 0), 0.9, (0.9, 0.85, 2.2), None), ('ELLIPSOID', G(0, 0.45, 2.1), 0.7, (0.9, 0.9, 1.4), None)], res=0.1, m=skin)
    cone('Beak', (0, 0.3, 3.4), 0.3, 1.8, mat('Beak', 0xffc23b, 0.4), r, rot=(math.pi / 2, 0, 0), seg=10)
    cone('Crest', (0, 0.85, 1.4), 0.25, 1.7, skin, r, rot=(-1.2, 0, 0), seg=8)
    eyes(r, 0.62, 0.8, 2.4, 0.24)
    for sd, nm in ((-1, 'WingL'), (1, 'WingR')):
        w = empty(nm, (sd * 0.6, 0.2, 0), r)
        bm = bmesh.new()
        vs = [bm.verts.new(B(*p)) for p in ((0, 0, 1.4), (sd * 3.5, 0.3, 1.0), (sd * 7.5, 0, -0.2), (sd * 3.2, 0, -0.9), (0, 0, -1.2))]
        bm.faces.new(vs if sd > 0 else vs[::-1])
        bmesh.ops.triangulate(bm, faces=bm.faces)
        o = from_bm(nm + 'Mesh', bm, w, (0, 0, 0)); finish(o, memb, smooth=False)
        md = o.modifiers.new('sol', 'SOLIDIFY'); md.thickness = 0.12; apply_mods(o)
    export(os.path.join(OUT, 'dinos.gltf'), roots)

clear(); build_cars()
MATS.clear(); clear(); build_dinos()
print('done')
