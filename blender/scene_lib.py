"""Blender template library (runs INSIDE Blender via bpy).

Deterministic, tested building blocks. Every preset name in presets.json maps to exactly one
function here. The LLM never writes bpy; it writes a shot list that these functions execute.

Coordinates: Z up, characters face -Y (toward camera side), floor at z=0, back wall at y=+3.
Targets Blender 4.2 LTS .. 5.x; version-sensitive calls are guarded.
"""
import math
import random

import bpy
from mathutils import Vector

# ── palettes ────────────────────────────────────────────────────
PALETTES = {
    "warm":   {"wall": (0.93, 0.80, 0.66), "floor": (0.55, 0.36, 0.22), "accent": (0.85, 0.42, 0.25), "prop": (0.95, 0.92, 0.86)},
    "cool":   {"wall": (0.72, 0.82, 0.90), "floor": (0.40, 0.45, 0.52), "accent": (0.25, 0.50, 0.80), "prop": (0.90, 0.93, 0.96)},
    "pastel": {"wall": (0.97, 0.86, 0.90), "floor": (0.86, 0.80, 0.92), "accent": (0.60, 0.85, 0.80), "prop": (1.00, 0.97, 0.88)},
    "neon":   {"wall": (0.10, 0.08, 0.18), "floor": (0.06, 0.06, 0.10), "accent": (0.95, 0.20, 0.75), "prop": (0.20, 0.90, 0.95)},
    "earthy": {"wall": (0.82, 0.76, 0.62), "floor": (0.42, 0.34, 0.24), "accent": (0.45, 0.55, 0.30), "prop": (0.88, 0.84, 0.74)},
    "mono":   {"wall": (0.85, 0.85, 0.85), "floor": (0.45, 0.45, 0.45), "accent": (0.20, 0.20, 0.20), "prop": (0.95, 0.95, 0.95)},
}

SKIN_TONES = [(0.96, 0.80, 0.66), (0.87, 0.67, 0.50), (0.72, 0.52, 0.36), (0.55, 0.38, 0.25), (0.40, 0.27, 0.18)]

STATE = {"table_z": 0.9, "table_xy": (0.45, 1.0), "chars": {}, "product": None, "product_size": 0.15}


# ── basics ──────────────────────────────────────────────────────
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, color, roughness=0.55, metallic=0.0, emission=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = getattr(m, "node_tree", None)
    if nt:
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*color, 1.0)
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = metallic
            if emission:
                for key in ("Emission Color", "Emission"):
                    if key in bsdf.inputs:
                        bsdf.inputs[key].default_value = (*color, 1.0)
                        break
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = emission
    return m


def _assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def _smooth(obj):
    try:
        for p in obj.data.polygons:
            p.use_smooth = True
    except Exception:
        pass


def add_box(name, loc, size, mat, bevel=0.02, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        try:
            mod.affect = "EDGES"
        except Exception:
            pass
    _assign(o, mat)
    if parent:
        o.parent = parent
    return o


def add_cyl(name, loc, r, h, mat, parent=None, verts=32, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    _assign(o, mat)
    _smooth(o)
    if parent:
        o.parent = parent
    return o


def add_sphere(name, loc, r, mat, scale=(1, 1, 1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    _assign(o, mat)
    _smooth(o)
    if parent:
        o.parent = parent
    return o


def add_empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


# ── environments ────────────────────────────────────────────────
def _room(pal, wall_mat=None):
    wall = wall_mat or make_material("wall", pal["wall"], 0.9)
    floor = make_material("floor", pal["floor"], 0.6)
    add_box("floor", (0, 0.5, -0.05), (10, 8, 0.1), floor, bevel=0)
    add_box("wall_back", (0, 3.05, 2.0), (10, 0.1, 4.2), wall, bevel=0)
    add_box("wall_left", (-3.6, 0.5, 2.0), (0.1, 8, 4.2), wall, bevel=0)
    return wall, floor


def _hero_surface(pal, top_z, size=(1.8, 0.8)):
    m = make_material("surface", pal["prop"], 0.4)
    x, y = 0.45, 1.0
    add_box("hero_surface", (x, y, top_z / 2), (size[0], size[1], top_z), m)
    STATE["table_z"], STATE["table_xy"] = top_z, (x, y)


def build_environment(preset, palette, seed=0):
    rnd = random.Random(seed)
    pal = PALETTES.get(palette, PALETTES["warm"])
    accent = make_material("accent", pal["accent"], 0.5)
    prop = make_material("prop", pal["prop"], 0.5)
    dark = make_material("dark", (0.08, 0.08, 0.09), 0.4)
    if preset in ("studio_white", "studio_gradient"):
        col = (0.95, 0.95, 0.95) if preset == "studio_white" else pal["wall"]
        m = make_material("cyc", col, 0.8)
        add_box("floor", (0, 0.5, -0.05), (12, 10, 0.1), m, bevel=0)
        add_box("wall_back", (0, 3.05, 2.5), (12, 0.1, 5.2), m, bevel=0)
        add_cyl("pedestal", (0.45, 1.0, 0.45), 0.35, 0.9, prop)
        STATE["table_z"], STATE["table_xy"] = 0.9, (0.45, 1.0)
        return
    _room(pal)
    if preset == "kitchen":
        _hero_surface(pal, 0.92, (2.6, 0.7))
        for i in range(3):
            add_box(f"cabinet_{i}", (-0.5 + i * 0.9, 2.75, 2.1), (0.85, 0.5, 0.8), accent)
        add_box("fridge", (2.4, 2.2, 1.0), (0.9, 0.8, 2.0), prop)
        add_cyl("kettle", (-0.4, 1.05, 1.05), 0.09, 0.22, accent)
    elif preset == "bedroom":
        _hero_surface(pal, 0.55, (0.6, 0.5))
        add_box("bed", (-1.8, 1.6, 0.28), (2.0, 1.7, 0.55), prop)
        add_box("pillow", (-1.8, 2.25, 0.62), (1.2, 0.35, 0.15), accent)
        add_box("wardrobe", (2.3, 2.6, 1.1), (1.3, 0.7, 2.2), accent)
    elif preset == "hostel_room":
        _hero_surface(pal, 0.75, (1.1, 0.6))
        for z in (0.4, 1.6):
            add_box(f"bunk_{z}", (-2.0, 1.8, z), (1.0, 2.0, 0.15), prop)
        for x in (-2.45, -1.55):
            add_box(f"post_{x}", (x, 0.85, 1.0), (0.06, 0.06, 2.0), dark, bevel=0)
        add_box("locker", (2.4, 2.6, 0.9), (0.6, 0.5, 1.8), accent)
    elif preset == "office_desk":
        _hero_surface(pal, 0.75, (1.6, 0.75))
        add_box("monitor", (0.6, 1.25, 1.1), (0.7, 0.04, 0.42), dark)
        add_box("monitor_stand", (0.6, 1.3, 0.85), (0.08, 0.08, 0.2), dark)
        add_box("chair", (0.4, 0.2, 0.5), (0.55, 0.55, 0.1), accent)
        add_box("shelf", (-2.0, 2.8, 1.6), (1.4, 0.3, 0.05), prop)
    elif preset == "living_room":
        _hero_surface(pal, 0.45, (1.0, 0.6))
        add_box("sofa_base", (-1.6, 2.0, 0.25), (2.2, 0.9, 0.5), accent)
        add_box("sofa_back", (-1.6, 2.45, 0.7), (2.2, 0.2, 0.6), accent)
        add_box("tv", (1.8, 2.95, 1.4), (1.4, 0.05, 0.8), dark)
    elif preset == "balcony_rain":
        _hero_surface(pal, 0.7, (0.7, 0.7))
        for i in range(12):
            add_box(f"rail_{i}", (-3 + i * 0.55, 2.6, 0.5), (0.04, 0.04, 1.0), dark, bevel=0)
        add_box("rail_top", (0, 2.6, 1.0), (6.5, 0.06, 0.06), dark, bevel=0)
        for i in range(3):
            add_cyl(f"pot_{i}", (-2.2 + i * 0.6, 2.2, 0.2), 0.16, 0.4, accent)
            add_sphere(f"plant_{i}", (-2.2 + i * 0.6, 2.2, 0.6), 0.25, make_material(f"leaf{i}", (0.2, 0.5, 0.25)))
    elif preset == "cafe":
        _hero_surface(pal, 0.75, (0.8, 0.8))
        for i, (x, y) in enumerate([(-1.8, 2.0), (2.0, 2.2), (-1.2, -0.2)]):
            add_cyl(f"table_{i}", (x, y, 0.37), 0.4, 0.05 + 0.7, prop)
        add_box("counter", (0, 2.7, 0.55), (3.0, 0.5, 1.1), accent)
    elif preset == "car_interior":
        _hero_surface(pal, 0.85, (1.6, 0.5))
        add_box("seat_back", (-0.6, 0.0, 1.0), (0.6, 0.15, 0.9), dark)
        add_box("seat", (-0.6, 0.35, 0.5), (0.6, 0.6, 0.2), dark)
        add_cyl("steering", (-0.6, 0.9, 1.15), 0.2, 0.04, dark, rot=(math.radians(70), 0, 0))
    else:
        _hero_surface(pal, 0.9)
    for i in range(rnd.randint(1, 3)):  # small clutter for variety
        add_box(f"clutter_{i}", (-1.2 + rnd.random() * 0.6, 1.1 + rnd.random() * 0.2, STATE["table_z"] + 0.05),
                (0.12, 0.12, 0.1), accent)


# ── lighting ────────────────────────────────────────────────────
def _area(name, loc, energy, color, size=2.0):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color, ld.size = energy, color, size
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0.4, 1.0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def _world(color, strength=0.6):
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    try:
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        bg.inputs[0].default_value = (*color, 1.0)
        bg.inputs[1].default_value = strength
    except Exception:
        w.color = color


def build_lighting(preset):
    presets = {
        "warm_evening": [((-2.5, -2.0, 3.0), 600, (1.0, 0.82, 0.62)), ((2.5, -1.0, 2.5), 250, (1.0, 0.7, 0.5))],
        "bright_day":   [((-2.0, -2.5, 3.5), 900, (1.0, 0.98, 0.95)), ((2.5, -1.5, 3.0), 500, (0.95, 0.97, 1.0))],
        "cool_night":   [((-2.0, -2.0, 3.0), 350, (0.6, 0.72, 1.0)), ((1.5, 0.5, 1.5), 120, (1.0, 0.75, 0.5))],
        "studio_soft":  [((-2.0, -2.5, 3.0), 700, (1, 1, 1)), ((2.5, -2.0, 2.5), 450, (1, 1, 1)), ((0, 2.5, 3.0), 300, (1, 1, 1))],
        "dramatic_rim": [((2.5, 2.0, 2.5), 800, (1.0, 0.85, 0.7)), ((-2.0, -2.5, 2.0), 150, (0.7, 0.8, 1.0))],
        "rainy_blue":   [((-2.0, -2.0, 3.0), 400, (0.62, 0.74, 0.95)), ((2.0, 1.0, 2.0), 120, (0.9, 0.9, 1.0))],
    }
    for i, (loc, e, col) in enumerate(presets.get(preset, presets["studio_soft"])):
        _area(f"light_{i}", loc, e, col, size=2.5)
    world = {"cool_night": (0.03, 0.04, 0.08), "rainy_blue": (0.10, 0.13, 0.18), "dramatic_rim": (0.02, 0.02, 0.03)}
    _world(world.get(preset, (0.35, 0.35, 0.38)), 0.5)


# ── characters (stylized placeholder figures; swap for licensed rigs later) ──
MARKS = {"left": (-0.85, 1.0), "center": (0.0, 0.9), "right": (0.95, 1.0), "floor_front": (0.0, 0.2)}


def mark_location(mark):
    if mark == "table":
        x, y = STATE["table_xy"]
        return Vector((x, y - 0.05, STATE["table_z"]))
    if mark == "hand_c1" and "c1" in STATE["chars"]:
        r = STATE["chars"]["c1"]["root"].location
        return Vector((r.x - 0.32, r.y - 0.18, 1.0))
    x, y = MARKS.get(mark, MARKS["center"])
    return Vector((x, y, 0.0))


def build_character(cid, outfit, seed=0):
    rnd = random.Random(f"{cid}{seed}")
    skin = make_material(f"{cid}_skin", rnd.choice(SKIN_TONES), 0.6)
    cloth = make_material(f"{cid}_cloth", tuple(outfit), 0.7)
    pants = make_material(f"{cid}_pants", (0.12, 0.13, 0.18), 0.7)
    hair = make_material(f"{cid}_hair", (0.05, 0.04, 0.035), 0.5)
    eye = make_material(f"{cid}_eye", (0.02, 0.02, 0.02), 0.3)
    root = add_empty(f"{cid}_root")
    for sx in (-0.1, 0.1):
        add_cyl(f"{cid}_leg{sx}", (sx, 0, 0.36), 0.075, 0.72, pants, parent=root)
    add_sphere(f"{cid}_torso", (0, 0, 1.04), 0.25, cloth, scale=(1.0, 0.75, 1.45), parent=root)
    head = add_sphere(f"{cid}_head", (0, 0, 1.62), 0.2, skin, parent=root)
    add_sphere(f"{cid}_hair", (0, 0.03, 1.7), 0.205, hair, scale=(1.02, 1.0, 0.72), parent=root)
    for sx in (-0.07, 0.07):
        add_sphere(f"{cid}_eye{sx}", (sx, -0.18, 1.64), 0.028, eye, parent=root)
    arms = {}
    for side, sx in (("R", -0.29), ("L", 0.29)):
        sh = add_empty(f"{cid}_shoulder{side}", (sx, 0, 1.32), parent=root)
        add_cyl(f"{cid}_arm{side}", (0, 0, -0.27), 0.055, 0.55, cloth, parent=sh)
        add_sphere(f"{cid}_hand{side}", (0, 0, -0.57), 0.06, skin, parent=sh)
        arms[side] = sh
    STATE["chars"][cid] = {"root": root, "head": head, "arms": arms}
    return root


# ── product ─────────────────────────────────────────────────────
def build_product(hint, color, size_cm, glb=""):
    s = max(size_cm, 3) / 100.0
    STATE["product_size"] = s
    root = add_empty("product_root")
    mat = make_material("product_mat", tuple(color), 0.35, 0.1)
    accent = make_material("product_accent", (0.9, 0.9, 0.92), 0.3, 0.3)
    if glb:
        try:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=glb)
            new = [o for o in bpy.data.objects if o not in before]
            meshes = [o for o in new if o.type == "MESH"]
            pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
            if pts:
                mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
                mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
                k = s / max((mx - mn).length, 1e-6)
                for o in new:
                    if o.parent is None:
                        o.parent = root
                        o.scale = o.scale * k
                        o.location = (o.location - Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))) * k
                STATE["product"] = root
                return root
        except Exception as e:
            print(f"[scene_lib] glb import failed, using parametric model: {e}")
    if hint == "box":
        add_box("p_body", (0, 0, s * 0.25), (s, s * 0.7, s * 0.5), mat, bevel=s * 0.06, parent=root)
    elif hint == "bottle":
        add_cyl("p_body", (0, 0, s * 0.4), s * 0.17, s * 0.8, mat, parent=root)
        add_cyl("p_cap", (0, 0, s * 0.88), s * 0.08, s * 0.16, accent, parent=root)
    elif hint == "cylinder":
        add_cyl("p_body", (0, 0, s * 0.5), s * 0.3, s, mat, parent=root)
    elif hint == "flat":
        add_box("p_body", (0, 0, s * 0.04), (s, s * 0.6, s * 0.08), mat, bevel=s * 0.03, parent=root)
    elif hint == "sphere":
        add_sphere("p_body", (0, 0, s * 0.5), s * 0.5, mat, parent=root)
    elif hint == "cable":
        bpy.ops.mesh.primitive_torus_add(major_radius=s * 0.35, minor_radius=s * 0.035, location=(0, 0, s * 0.04))
        o = bpy.context.active_object
        _assign(o, mat)
        _smooth(o)
        o.parent = root
    else:  # device
        add_box("p_body", (0, 0, s * 0.5), (s * 0.55, s * 0.12, s), mat, bevel=s * 0.05, parent=root)
        screen = make_material("p_screen", (0.35, 0.7, 1.0), 0.2, 0.0, emission=2.0)
        add_box("p_screen", (0, -s * 0.061, s * 0.52), (s * 0.45, s * 0.005, s * 0.8), screen, bevel=0, parent=root)
    STATE["product"] = root
    return root


# ── animation ───────────────────────────────────────────────────
def _kf(obj, path, frame, value):
    setattr(obj, path, value)
    obj.keyframe_insert(data_path=path, frame=frame)


def animate_character(cid, anim, f0, f1, mark):
    c = STATE["chars"][cid]
    root, (armR, armL), head = c["root"], (c["arms"]["R"], c["arms"]["L"]), c["head"]
    base = mark_location(mark)
    n = max(f1 - f0, 1)
    _kf(root, "location", f0, base.copy())
    _kf(root, "rotation_euler", f0, (0, 0, 0))
    for a in (armR, armL):
        _kf(a, "rotation_euler", f0, (0, 0, 0))
    if anim == "idle":
        for i in range(0, n + 1, 12):
            _kf(root, "location", f0 + i, base + Vector((0, 0, 0.015 * math.sin(i / 6))))
    elif anim == "frustrated_shake":
        _kf(armR, "rotation_euler", f0 + 4, (0, math.radians(35), 0))
        _kf(armL, "rotation_euler", f0 + 4, (0, math.radians(-35), 0))
        for i in range(0, n + 1, 4):
            _kf(root, "rotation_euler", f0 + i, (0, 0, math.radians(12 * (1 if (i // 4) % 2 else -1))))
    elif anim == "happy_jump":
        for k, i in enumerate(range(0, n + 1, max(n // 4, 2))):
            _kf(root, "location", f0 + i, base + Vector((0, 0, 0.3 if k % 2 else 0)))
        _kf(armR, "rotation_euler", f0 + 5, (0, math.radians(150), 0))
        _kf(armL, "rotation_euler", f0 + 5, (0, math.radians(-150), 0))
    elif anim == "sad_slump":
        _kf(root, "rotation_euler", f0 + min(12, n), (math.radians(-10), 0, 0))
        _kf(root, "location", f0 + min(12, n), base + Vector((0, 0, -0.04)))
    elif anim == "surprised_lean":
        _kf(root, "rotation_euler", f0 + min(6, n), (math.radians(12), 0, 0))
        _kf(armR, "rotation_euler", f0 + min(6, n), (0, math.radians(60), 0))
        _kf(armL, "rotation_euler", f0 + min(6, n), (0, math.radians(-60), 0))
    elif anim in ("walk_in", "walk_out"):
        start = base + Vector((-2.5, 0, 0)) if anim == "walk_in" else base
        end = base if anim == "walk_in" else base + Vector((2.5, 0, 0))
        for i in range(0, n + 1, 4):
            t = i / n
            p = start.lerp(end, t) + Vector((0, 0, 0.03 * abs(math.sin(i / 4 * math.pi / 2))))
            _kf(root, "location", f0 + i, p)
            sw = math.radians(25 * math.sin(i / 4 * math.pi / 2))
            _kf(armR, "rotation_euler", f0 + i, (sw, 0, 0))
            _kf(armL, "rotation_euler", f0 + i, (-sw, 0, 0))
    elif anim == "reach_pick":
        _kf(armR, "rotation_euler", f0 + n // 2, (math.radians(-75), 0, 0))
        _kf(armR, "rotation_euler", f1, (math.radians(-60), 0, 0))
    elif anim == "point":
        _kf(armR, "rotation_euler", f0 + min(8, n), (math.radians(-90), 0, math.radians(-15)))
    elif anim == "nod":
        for i in range(0, n + 1, 6):
            _kf(head, "rotation_euler", f0 + i, (math.radians(12 if (i // 6) % 2 else 0), 0, 0))
    elif anim == "shrug":
        mid = f0 + n // 2
        _kf(armR, "rotation_euler", mid, (0, math.radians(30), 0))
        _kf(armL, "rotation_euler", mid, (0, math.radians(-30), 0))
        _kf(root, "location", mid, base + Vector((0, 0, 0.04)))
        _kf(root, "location", f1, base)


def animate_product(anim, f0, f1, mark):
    p = STATE["product"]
    if p is None:
        return
    s = STATE["product_size"]
    base = mark_location(mark)
    n = max(f1 - f0, 1)
    vis = anim != "hidden"
    for o in [p] + list(p.children_recursive):
        o.hide_render = not vis
        o.hide_viewport = not vis
    _kf(p, "location", f0, base.copy())
    _kf(p, "rotation_euler", f0, (0, 0, 0))
    _kf(p, "scale", f0, (1, 1, 1))
    if anim == "spin_hero":
        _kf(p, "location", f0 + n // 3, base + Vector((0, 0, s * 0.3)))
        _kf(p, "rotation_euler", f1, (0, 0, math.radians(360)))
    elif anim == "pop_in":
        _kf(p, "scale", f0, (0.01, 0.01, 0.01))
        _kf(p, "scale", f0 + 6, (1.15, 1.15, 1.15))
        _kf(p, "scale", f0 + 10, (1, 1, 1))
    elif anim == "slide_in":
        _kf(p, "location", f0, base + Vector((max(s * 6, 0.8), 0, 0)))
        _kf(p, "location", f0 + int(n * 0.4), base)
    elif anim == "float_glow":
        for i in range(0, n + 1, 8):
            _kf(p, "location", f0 + i, base + Vector((0, 0, s * 0.4 + s * 0.1 * math.sin(i / 8))))
        _kf(p, "rotation_euler", f1, (0, 0, math.radians(90)))
    elif anim == "use_demo":
        for i in range(0, n + 1, 5):
            k = 1 if (i // 5) % 2 else -1
            _kf(p, "rotation_euler", f0 + i, (0, math.radians(6 * k), 0))
            _kf(p, "scale", f0 + i, (1.04, 1.04, 1.04) if k > 0 else (1, 1, 1))
    elif anim == "drop_in":
        _kf(p, "location", f0, base + Vector((0, 0, 1.2)))
        _kf(p, "location", f0 + 8, base)
        _kf(p, "location", f0 + 11, base + Vector((0, 0, s * 0.3)))
        _kf(p, "location", f0 + 14, base)


# ── camera ──────────────────────────────────────────────────────
def target_point(target):
    if target in STATE["chars"]:
        return STATE["chars"][target]["root"].matrix_world.translation + Vector((0, 0, 1.25))
    if target == "product" and STATE["product"] is not None:
        return STATE["product"].matrix_world.translation + Vector((0, 0, STATE["product_size"] * 0.5))
    return Vector((0.0, 1.0, 1.0))


def build_camera(preset, target, f0, f1):
    bpy.context.scene.frame_set(f0)
    T = target_point(target)
    close = max(STATE["product_size"] * 7, 0.55) if target == "product" else 1.6
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    aim = add_empty("cam_target", T)
    con = cam.constraints.new("TRACK_TO")
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    lens, a, b = 35, None, None
    if preset == "wide_establish":
        lens, a, b = 20, Vector((0, -4.8, 1.7)), Vector((0.25, -4.6, 1.65))
        aim.location = Vector((0, 1.2, 1.0))
    elif preset == "static_medium":
        lens, a = 32, T + Vector((0, -close * 1.6, 0.25))
    elif preset == "push_in_closeup":
        lens, a, b = 45, T + Vector((0, -close * 1.7, 0.3)), T + Vector((0, -close * 0.9, 0.12))
    elif preset == "pull_out_reveal":
        lens, a, b = 40, T + Vector((0, -close * 0.8, 0.1)), T + Vector((0, -close * 2.2, 0.5))
    elif preset == "orbit_hero":
        lens = 45
        r = close * 1.3
        for i in range(0, f1 - f0 + 1, 3):
            ang = math.radians(-120 + 60 * i / max(f1 - f0, 1))
            cam.location = T + Vector((r * math.cos(ang), r * math.sin(ang), close * 0.35))
            cam.keyframe_insert("location", frame=f0 + i)
    elif preset == "low_angle_hero":
        lens, a, b = 28, T + Vector((0.3, -close * 1.4, -0.35)), T + Vector((0.15, -close * 1.25, -0.3))
    elif preset == "over_shoulder":
        c = target_point("c1") if "c1" in STATE["chars"] else T
        lens, a, b = 35, c + Vector((-0.45, -0.75, 0.25)), c + Vector((-0.38, -0.7, 0.22))
    elif preset == "top_down":
        lens, a = 30, T + Vector((0, -0.05, close * 1.8))
    elif preset in ("dolly_left", "dolly_right"):
        d = -0.6 if preset == "dolly_left" else 0.6
        lens, a, b = 35, T + Vector((-d, -close * 1.6, 0.3)), T + Vector((d, -close * 1.6, 0.3))
    if a is not None:
        cam.location = a
        cam.keyframe_insert("location", frame=f0)
        if b is not None:
            cam.location = b
            cam.keyframe_insert("location", frame=f1)
    cam_data.lens = lens
    cam_data.clip_start = 0.01
    return cam


# ── render settings ─────────────────────────────────────────────
def configure_render(res, fps, engine, quality, draft_scale, frames):
    sc = bpy.context.scene
    items = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    want = "EEVEE" if engine == "eevee" else "CYCLES"
    sc.render.engine = next((i for i in items if want in i), items[0])
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = draft_scale if quality == "draft" else 100
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        if "EEVEE" in sc.render.engine:
            sc.eevee.taa_render_samples = 16 if quality == "draft" else 64
        else:
            sc.cycles.samples = 24 if quality == "draft" else 160
            sc.cycles.use_denoising = True
    except Exception:
        pass
    try:
        sc.render.use_motion_blur = quality != "draft"
    except Exception:
        pass
