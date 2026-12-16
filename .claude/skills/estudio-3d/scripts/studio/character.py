"""character: a procedural mascot puppet built from simple parts, and the acting helpers to animate it.

The puppet is a hierarchy of pivots (empties) with geometry parented to them, so every part animates with plain
location/rotation/scale keys: no armature, nothing to break, fully scriptable.

  ch = mascot('doug', color='#c98b5b', style='fur')       # style: plush | vinyl | clay | fur
  ch.root     whole character (move/turn it; origin at the feet)
  ch.body     body pivot at the feet: squash & stretch, lean, breathe
  ch.eyes     [L, R] eyeballs (the iris is painted on, so ROTATING the eyeball moves the pupil)
  ch.look     empty the eyes track: move it and the eyes follow (look_at)
  ch.lids     [L, R] upper eyelids (blink)
  ch.arms     [L, R] shoulder pivots (wave, gesture)   ch.feet [L, R]   ch.mouth (smile, talk)
Acting rules from the brief, as helpers: eyes lead and the body follows ~4 frames later (eyes_then_body),
blink every 2.5-4.5 s and on head turns (auto_blinks), never perfectly still (breathe), overshoot on arrival.
"""
import math
import bpy
import bmesh
from mathutils import Matrix, Vector

from .core import empty, mesh_object, link, rgb, sec, fps
from . import materials as M
from . import shapes as SH
from . import motion as mo


class Puppet:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def parts(self):
        return [o for o in self.root.children_recursive]


def _eye_material(iris_color, name):
    """Eyeball material: white sclera, iris + pupil painted where the local -Y axis points (the eye's 'front')."""
    m = M.eye_white(name)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = M.node(m, 'ShaderNodeTexCoord', (-1200, 300))
    nrm = M.node(m, 'ShaderNodeVectorMath', (-1000, 300), operation='NORMALIZE')
    M.wire(m, tc, 'Object', nrm, 0)
    dot = M.node(m, 'ShaderNodeVectorMath', (-800, 300), operation='DOT_PRODUCT')
    dot.inputs[1].default_value = (0, -1, 0)
    M.wire(m, nrm, 'Vector', dot, 0)
    cr = M.node(m, 'ShaderNodeValToRGB', (-550, 300))
    els = cr.color_ramp.elements
    els[0].position, els[0].color = 0.0, rgb('#f7f5f2')
    els[1].position, els[1].color = 1.0, rgb('#020202')
    for pos, col in ((0.80, '#f7f5f2'), (0.815, iris_color), (0.93, iris_color), (0.945, '#020202')):
        e = els.new(pos)
        e.color = rgb(col)
    cr.color_ramp.interpolation = 'LINEAR'
    M.wire(m, dot, 'Value', cr, 'Fac')
    M.wire(m, cr, 'Color', b, 'Base Color')
    return m


def _hemisphere(name, radius, thickness=0.01):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=radius)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-5], context='VERTS')
    ob = mesh_object(name, bm)
    s = ob.modifiers.new('Solidify', 'SOLIDIFY')
    s.thickness = thickness
    s.offset = 1
    return ob


def mascot(name='mascote', color='#ff8a5b', height=1.0, style='vinyl', eye_color='#3b2a1e', belly=None,
           location=(0, 0, 0), eyes=0.17, arms=True, feet=True, mouth=True, fur_length=None, coll=None, seed=3):
    """Build a cute bean-shaped mascot `height` metres tall. style: vinyl (glossy toy) | plush (felt) |
    clay (plasticine) | fur (real particle hair, see fur()). belly: optional lighter colour patch."""
    coll = coll or name
    h = height
    r = h * 0.36
    root = empty(name, location, h * 0.3, 'CIRCLE', coll=coll)
    root.rotation_euler = (0, 0, 0)
    body = empty(name + '_corpo', (0, 0, 0), h * 0.1, coll=coll, parent=root)
    mat = {'vinyl': lambda: M.plastic(color, 0.28, coat=1.0, name=name + '_pele'),
           'plush': lambda: M.plush(color, name=name + '_pele'),
           'clay': lambda: M.clay(color, name=name + '_pele'),
           'fur': lambda: M.plush(color, name=name + '_pele')}[style]()
    shell = SH.capsule(r, h * 0.92, mat, coll=coll, name=name + '_casca')
    for v in shell.data.vertices:  # bean: wider at the bottom, slightly flattened front-to-back
        t = v.co.z / (h * 0.92)
        k = 1.0 + 0.12 * (1 - t) - 0.06 * t
        v.co.x *= k
        v.co.y *= k * 0.9
    shell.parent = body
    SH.subsurf(shell, 1, 2)
    if belly:
        bm = SH.sphere(r * 0.72, M.principled(name + '_barriga', belly, 0.5 if style != 'plush' else 0.9,
                                               sheen=1.0 if style in ('plush', 'fur') else 0.0),
                       location=(0, -r * 0.42, h * 0.33), scale=(1.0, 0.45, 1.15), coll=coll, name=name + '_barriga')
        bm.parent = body
    # eyes: two eyeballs on sockets, tracking a shared look target
    look = empty(name + '_olhar', (location[0], location[1] - 3.0, location[2] + h * 0.62), h * 0.08, 'SPHERE', coll=coll)
    eye_r = h * eyes * 0.5
    eyes_l = []
    lids = []
    eye_mat = _eye_material(eye_color, name + '_olho')
    lid_mat = mat
    for side in (-1, 1):
        sock = empty(f'{name}_orbita_{"E" if side < 0 else "D"}', (side * r * 0.42, -r * 0.80, h * 0.64), eye_r,
                     coll=coll, parent=body)
        eb = SH.sphere(eye_r, eye_mat, coll=coll, name=f'{name}_olho_{"E" if side < 0 else "D"}')
        eb.parent = sock
        eb.location = (0, 0, 0)
        c = eb.constraints.new('DAMPED_TRACK')
        c.target = look
        c.track_axis = 'TRACK_NEGATIVE_Y'
        lid = _hemisphere(f'{name}_palpebra_{"E" if side < 0 else "D"}', eye_r * 1.07, eye_r * 0.08)
        M.assign(lid, lid_mat)
        lid.parent = sock
        lid.rotation_euler = (math.radians(-38), 0, 0)
        link(lid, coll)
        eyes_l.append(eb)
        lids.append(lid)
    mouth_ob = None
    if mouth:
        pts = [(math.sin(a) * r * 0.22, -r * 0.93 + abs(math.sin(a)) * r * 0.05, h * 0.47 - math.cos(a) * r * 0.08 + r * 0.08)
               for a in [math.radians(x) for x in range(-60, 61, 10)]]
        mouth_ob = SH.tube(pts, h * 0.012, M.principled(name + '_boca', '#2a1210', 0.4), coll=coll, name=name + '_boca')
        mouth_ob.parent = body
    arm_p = []
    if arms:
        for side in (-1, 1):
            sh = empty(f'{name}_ombro_{"E" if side < 0 else "D"}', (side * r * 0.95, 0, h * 0.42), h * 0.06, coll=coll, parent=body)
            arm = SH.capsule(h * 0.06, h * 0.30, mat, coll=coll, name=f'{name}_braco_{"E" if side < 0 else "D"}', on_floor=False)
            arm.parent = sh
            arm.location = (side * h * 0.05, 0, -h * 0.12)
            arm.rotation_euler = (0, math.radians(-side * 18), 0)
            arm_p.append(sh)
    feet_l = []
    if feet:
        for side in (-1, 1):
            ft = SH.sphere(h * 0.11, mat, location=(side * r * 0.45, -r * 0.25, h * 0.03), scale=(1.0, 1.35, 0.55),
                           coll=coll, name=f'{name}_pe_{"E" if side < 0 else "D"}')
            ft.parent = root
            feet_l.append(ft)
    ch = Puppet(name=name, root=root, body=body, shell=shell, eyes=eyes_l, lids=lids, look=look, arms=arm_p,
                feet=feet_l, mouth=mouth_ob, height=h, material=mat, style=style)
    if style == 'fur':
        fur(shell, length=fur_length or h * 0.035, color=color, seed=seed)
        for a in arm_p:
            for c in a.children:
                fur(c, length=(fur_length or h * 0.035) * 0.7, color=color, seed=seed + 1, density=0.4)
    return ch


# ------------------------------------------------------------------------------------------ robot
def robot(name='robo', color='#ff8a5b', height=0.15, head_color='#f1eee8', eye_color='#2b6cb0', screen_color='#101317',
          glow=None, location=(0, 0, 0), wheels=True, antenna=True, arms=True, coll=None):
    """A small cute robot `height` metres tall (default 15 cm: a desk-top crew), built from primitives and rigged
    like mascot(), so idle / look_at / eyes_then_body / blink / auto_blinks / wave / talk / turn all work on it.

    Extra handles:  ch.head (tilt/nod pivot)  ch.screen (chest screen: show the task icon, then a big "done")
    ch.hands [L, R] (empties at the hand tips: parent the robot's TOOL there)  ch.top (empty on the head: a tool
    or hat)  ch.antenna (pivot: wiggle it on stops)  ch.wheels [L, R] (spin them when it rolls: roll(ch, ...)).
    Build each robot AROUND its tool: the tool is the silhouette (a pen-arm, a camera-head, a megaphone...)."""
    coll = coll or name
    h = height
    glow = glow or color
    skin = M.plastic(color, 0.3, coat=1.0, name=name + '_casco')
    head_m = M.plastic(head_color, 0.26, coat=1.0, name=name + '_cabeca')
    dark = M.plastic('#22252b', 0.35, name=name + '_escuro')
    root = empty(name, location, h * 0.5, 'CIRCLE', coll=coll)
    body = empty(name + '_corpo', (0, 0, 0), h * 0.2, coll=coll, parent=root)
    z0 = h * 0.16 if wheels else h * 0.04
    tw, td, th = h * 0.56, h * 0.42, h * 0.36
    torso = SH.box((tw, td, th), h * 0.07, material=skin, coll=coll, name=name + '_torso')
    torso.location = (0, 0, z0)
    torso.parent = body
    SH.subsurf(torso, 1, 2)
    screen = SH.box((tw * 0.62, h * 0.02, th * 0.5), h * 0.025, material=M.plastic(screen_color, 0.12, coat=1.0,
                    name=name + '_tela'), coll=coll, name=name + '_tela', on_floor=False)
    screen.location = (0, -td / 2 - h * 0.004, z0 + th * 0.52)
    screen.parent = body
    head = empty(name + '_pescoco', (0, 0, z0 + th + h * 0.03), h * 0.12, coll=coll, parent=body)
    neck = SH.cylinder(h * 0.07, h * 0.05, h * 0.01, dark, coll=coll, name=name + '_pescoco_geo')
    neck.location = (0, 0, -h * 0.035)
    neck.parent = head
    hw, hd, hh = h * 0.62, h * 0.46, h * 0.38
    shell = SH.box((hw, hd, hh), h * 0.11, material=head_m, coll=coll, name=name + '_casca')
    shell.location = (0, 0, 0)
    shell.parent = head
    SH.subsurf(shell, 1, 2)
    look = empty(name + '_olhar', (location[0], location[1] - 3.0, location[2] + z0 + th + hh * 0.6), h * 0.08,
                 'SPHERE', coll=coll)
    eye_r = h * 0.085
    eyes_l, lids = [], []
    eye_mat = _eye_material(eye_color, name + '_olho')
    for side in (-1, 1):
        tag = 'E' if side < 0 else 'D'
        rim = SH.torus(eye_r * 1.12, eye_r * 0.16, dark, coll=coll, name=f'{name}_aro_{tag}', rotation=(90, 0, 0))
        rim.location = (side * hw * 0.24, -hd / 2 - eye_r * 0.15, hh * 0.55)
        rim.parent = head
        sock = empty(f'{name}_orbita_{tag}', (side * hw * 0.24, -hd / 2 + eye_r * 0.35, hh * 0.55), eye_r, coll=coll,
                     parent=head)
        eb = SH.sphere(eye_r, eye_mat, coll=coll, name=f'{name}_olho_{tag}')
        eb.parent = sock
        c = eb.constraints.new('DAMPED_TRACK')
        c.target = look
        c.track_axis = 'TRACK_NEGATIVE_Y'
        lid = _hemisphere(f'{name}_palpebra_{tag}', eye_r * 1.07, eye_r * 0.08)
        M.assign(lid, head_m)
        lid.parent = sock
        lid.rotation_euler = (math.radians(-38), 0, 0)
        link(lid, coll)
        eyes_l.append(eb)
        lids.append(lid)
    pts = [(math.sin(a) * hw * 0.12, -hd / 2 - h * 0.004, hh * 0.24 - math.cos(a) * h * 0.02 + h * 0.02)
           for a in [math.radians(x) for x in range(-60, 61, 15)]]
    mouth = SH.tube(pts, h * 0.008, M.principled(name + '_boca', '#1d1f24', 0.4), coll=coll, name=name + '_boca')
    mouth.parent = head
    top = empty(name + '_topo', (0, 0, hh), h * 0.06, coll=coll, parent=head)
    ant = None
    if antenna:
        ant = empty(name + '_antena', (hw * 0.18, 0, hh - h * 0.01), h * 0.05, coll=coll, parent=head)
        stick = SH.cylinder(h * 0.008, h * 0.14, 0, dark, coll=coll, name=name + '_antena_haste')
        stick.parent = ant
        tip = SH.sphere(h * 0.025, M.emission(glow, 6.0, name=name + '_antena_luz'), coll=coll, name=name + '_antena_luz')
        tip.location = (0, 0, h * 0.15)
        tip.parent = ant
    arm_p, hands = [], []
    if arms:
        for side in (-1, 1):
            tag = 'E' if side < 0 else 'D'
            sh = empty(f'{name}_ombro_{tag}', (side * (tw / 2 + h * 0.02), 0, z0 + th * 0.78), h * 0.05, coll=coll,
                       parent=body)
            arm = SH.capsule(h * 0.035, h * 0.22, skin, coll=coll, name=f'{name}_braco_{tag}', on_floor=False)
            arm.location = (side * h * 0.025, 0, -h * 0.09)
            arm.rotation_euler = (0, math.radians(-side * 12), 0)
            arm.parent = sh
            hand = empty(f'{name}_mao_{tag}', (side * h * 0.05, 0, -h * 0.2), h * 0.04, coll=coll, parent=sh)
            arm_p.append(sh)
            hands.append(hand)
    wheel_l = []
    if wheels:
        for side in (-1, 1):
            tag = 'E' if side < 0 else 'D'
            w = SH.cylinder(h * 0.1, h * 0.07, h * 0.012, M.rubber('#2b2d31', name=f'{name}_pneu_{tag}'), coll=coll,
                            name=f'{name}_roda_{tag}', on_floor=False)
            hub = SH.cylinder(h * 0.045, h * 0.075, h * 0.006, M.plastic(glow, 0.3, name=f'{name}_cubo_{tag}'),
                              coll=coll, name=f'{name}_cubo_{tag}', on_floor=False)
            spoke = SH.box((h * 0.012, h * 0.15, h * 0.076), 0, material=hub.active_material, coll=coll,
                           name=f'{name}_raio_{tag}', on_floor=False)   # a visible spoke, so the spin reads
            for part in (w, hub, spoke):    # axle along X baked into the mesh: spin = rotation_euler[0]
                part.data.transform(Matrix.Rotation(math.radians(90), 4, 'Y'))
            w.location = (side * tw * 0.42, 0, h * 0.1)
            w.parent = root
            hub.parent = w
            spoke.parent = w
            wheel_l.append(w)
    ch = Puppet(name=name, root=root, body=body, shell=shell, head=head, eyes=eyes_l, lids=lids, look=look,
                arms=arm_p, hands=hands, feet=wheel_l, wheels=wheel_l, mouth=mouth, screen=screen, top=top,
                antenna=ant, height=h, material=skin, style='robot')
    return ch


def roll(ch, start, end, f0, f1, ease='inout'):
    """Drive a wheeled robot from start to end: moves the root, turns it to face the way, spins the wheels by the
    distance travelled, and rocks the body back on start / forward on the stop (weight)."""
    a, b = Vector(start), Vector(end)
    d = b - a
    heading = math.atan2(d.x, -d.y) if d.length > 1e-6 else mo.value_at(ch.root, 'rotation_euler', f0, 2)
    mo.key(ch.root, 'rotation_euler', f0, heading, 2)
    mo.move(ch.root, a, b, f0, f1, ease)
    if ch.wheels:
        r = ch.height * 0.1
        turns = d.length / r
        for w in ch.wheels:
            w0 = mo.value_at(w, 'rotation_euler', f0, 0)
            mo.tween(w, 'rotation_euler', w0, w0 + turns, f0, f1, ease, 0)
    lean = math.radians(7)
    mo.key(ch.body, 'rotation_euler', f0, 0, 0)
    mo.key(ch.body, 'rotation_euler', f0 + 5, lean, 0)        # body lags back as it sets off
    mo.key(ch.body, 'rotation_euler', max(f0 + 6, f1 - 6), 0, 0)
    mo.spring_to(ch.body, 'rotation_euler', -lean, 0, f1, 18, 2.4, 0.4, index=0)   # tips forward on the stop
    return f1


# ------------------------------------------------------------------------------------------ fur
def fur(ob, length=0.03, color='#c98b5b', tip=None, density=1.0, parents=None, children=None, clump=0.25,
        roughness=0.06, kink=0.0, seed=1, radius=0.0012, preview=False):
    """Real hair (Cycles curves) via a particle system: parents x children strands. density 1.0 on a ~1 m mascot
    ~ 2 million rendered strands (the brief's Doug had 2.17 M). preview=True renders ~1/10 for fast tests.
    tip: tip colour (two-tone fur reads richer). Hair follows the mesh, so it squashes and stretches with it."""
    mod = ob.modifiers.new('Pelo', 'PARTICLE_SYSTEM')
    ps = mod.particle_system
    ps.seed = seed
    st = ps.settings
    st.type = 'HAIR'
    st.use_advanced_hair = True
    area = sum(p.area for p in ob.data.polygons) * (ob.scale.x * ob.scale.y)
    n_par = parents or int(max(2000, min(60000, 9000 * area * density)))
    st.count = n_par
    st.hair_length = length
    st.emit_from = 'FACE'
    st.use_emit_random = True
    st.child_type = 'INTERPOLATED'
    kids = children or int(max(10, min(200, 2_000_000 * density / n_par)))
    if preview:
        kids = max(4, kids // 10)
    st.rendered_child_count = kids
    for prop in ('child_nbr', 'child_percent', 'display_percentage'):
        if hasattr(st, prop):
            try:
                setattr(st, prop, 10 if prop != 'display_percentage' else 20)
            except Exception:
                pass
    st.clump_factor = clump
    st.roughness_1 = roughness
    st.roughness_1_size = 1.0
    st.roughness_endpoint = roughness * 0.5
    st.kink = 'CURL' if kink else 'NO'
    if kink:
        st.kink_amplitude = kink
    st.root_radius = 1.0
    st.tip_radius = 0.15
    st.radius_scale = radius
    st.display_step = 3
    st.render_step = 4
    st.use_hair_bspline = True
    mat = M.hair(color, name=ob.name + '_pelo')
    if tip:
        nt = mat.node_tree
        h = next(n for n in nt.nodes if n.type == 'BSDF_HAIR_PRINCIPLED')
        info = M.node(mat, 'ShaderNodeHairInfo', (-700, 200))
        cr = M.node(mat, 'ShaderNodeValToRGB', (-450, 200))
        cr.color_ramp.elements[0].color = rgb(color)
        cr.color_ramp.elements[1].color = rgb(tip)
        M.wire(mat, info, 'Intercept', cr, 'Fac')
        M.wire(mat, cr, 'Color', h, 'Color')
    ob.data.materials.append(mat)
    st.material = len(ob.data.materials)
    sc = bpy.context.scene
    if hasattr(sc, 'cycles_curves'):
        sc.cycles_curves.shape = 'THICK'
        sc.cycles_curves.subdivisions = 2
    return ps


# ------------------------------------------------------------------------------------------ acting
def look_at(ch, point, frame, frames=4, ease='out'):
    """Saccade: the eyes jump to a new point in a few frames (eyes are fast)."""
    p0 = mo.value_at(ch.look, 'location', frame)
    mo.move(ch.look, p0, Vector(point), frame, frame + frames, ease)
    return frame + frames


def turn(ch, degrees, frame, frames=12, part=None):
    """Turn the whole character (or a part) around Z with overshoot."""
    ob = part or ch.root
    r0 = mo.value_at(ob, 'rotation_euler', frame, 2)
    mo.key(ob, 'rotation_euler', frame, r0, 2)
    mo.spring_to(ob, 'rotation_euler', r0, r0 + math.radians(degrees), frame, frames + 12, 2.0, 0.45, index=2)
    return frame + frames


def eyes_then_body(ch, point, frame, delay=4, body_frames=14):
    """The brief's rule: eyes lead, body follows `delay` frames later and settles with overshoot.
    Blinks on the turn (a blink sells a head turn)."""
    look_at(ch, point, frame, 4)
    blink(ch, frame + 1)
    pos = mo.value_at(ch.root, 'location', frame)
    if ch.root.parent:
        pos = ch.root.parent.matrix_world @ pos
    d = Vector(point) - pos
    target = math.atan2(d.x, -d.y)          # rotation that points the character's front (-Y) at the point
    r0 = mo.value_at(ch.root, 'rotation_euler', frame + delay, 2)
    delta = math.atan2(math.sin(target - r0), math.cos(target - r0))
    mo.key(ch.root, 'rotation_euler', frame + delay, r0, 2)
    # the body turns most of the way; eyes (already there) cover the rest
    mo.spring_to(ch.root, 'rotation_euler', r0, r0 + delta * 0.7, frame + delay, body_frames + 10, 1.8, 0.5, index=2)
    return frame + delay + body_frames


def blink(ch, frame, close=2, hold=1, opening=4, amount=1.0):
    """Close in 2 frames, hold 1, open in 4 (fast down, slower up)."""
    for lid in ch.lids:
        o = math.radians(-38)
        c = o + math.radians(128) * amount
        mo.key(lid, 'rotation_euler', frame, (o, 0, 0))
        mo.key(lid, 'rotation_euler', frame + close, (c, 0, 0), interp='LINEAR')
        mo.key(lid, 'rotation_euler', frame + close + hold, (c, 0, 0))
        mo.key(lid, 'rotation_euler', frame + close + hold + opening, (o, 0, 0))
    return frame + close + hold + opening


def auto_blinks(ch, f0=None, f1=None, every=(2.5, 4.5), seed=5, avoid=()):
    """Natural blinks spread over a shot (random but seeded). avoid: frames that must stay open (eyes-wide beats)."""
    import random
    sc = bpy.context.scene
    f0 = sc.frame_start if f0 is None else f0
    f1 = sc.frame_end if f1 is None else f1
    r = random.Random(seed)
    f = f0 + int(r.uniform(0.6, 1.5) * fps())
    made = []
    while f < f1 - 8:
        if all(abs(f - a) > 10 for a in avoid):
            blink(ch, f)
            made.append(f)
            if r.random() < 0.15:  # occasional double blink
                blink(ch, f + 9)
        f += int(r.uniform(*every) * fps())
    return made


def wave(ch, side=1, frame=1, cycles=3, speed=7, raise_frames=8):
    """Raise an arm and wave (side 1 = character's left from camera = +X)."""
    sh = ch.arms[0 if side < 0 else 1]
    # rotation about Y that swings the arm up and OUT: ~125 deg keeps the hand clear of a round head
    # (straight up, ~170 deg, hides the arm inside the silhouette of an egg-shaped body)
    up = math.radians(-125) * side
    r0 = mo.value_at(sh, 'rotation_euler', frame, 1)
    mo.anticipate(sh, 'rotation_euler', r0, up, frame, frame + raise_frames, 0.1, index=1)
    f = frame + raise_frames
    for i in range(cycles):
        mo.key(sh, 'rotation_euler', f + i * speed, up + math.radians(18) * side, 1)
        mo.key(sh, 'rotation_euler', f + i * speed + speed // 2, up - math.radians(14) * side, 1)
    end = f + cycles * speed
    mo.key(sh, 'rotation_euler', end, up, 1)
    mo.tween(sh, 'rotation_euler', up, r0, end + 4, end + 16, 'inout', 1)
    return end + 16


def talk(ch, f0, f1, rate=7, seed=2, amount=0.9):
    """Lip flap for voice-over (mouth opens/closes ~rate times per second, seeded). Align f0/f1 to the VO lines."""
    import random
    if not ch.mouth:
        return
    r = random.Random(seed)
    s0 = ch.mouth.scale.copy()
    f = f0
    while f < f1:
        mo.key(ch.mouth, 'scale', f, (s0.x, s0.y, s0.z * (1 + amount * r.uniform(0.4, 1.0))))
        f += max(2, int(fps() / rate * r.uniform(0.6, 1.3)))
        mo.key(ch.mouth, 'scale', f, s0)
        f += max(2, int(fps() / rate * r.uniform(0.4, 0.9)))
    mo.key(ch.mouth, 'scale', f1, s0)


def idle(ch, f0=None, f1=None, breathe_amount=0.018, sway=0.6):
    """Never dead still: breathing + a faint sway on the body pivot + natural blinks."""
    mo.breathe(ch.body, f0, f1, breathe_amount)
    mo.noise(ch.body, 'rotation_euler', 1, math.radians(sway), 60, f0, f1, seed=4)
    auto_blinks(ch, f0, f1)
