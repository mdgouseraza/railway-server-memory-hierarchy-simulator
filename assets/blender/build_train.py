# COA PBL hero train — procedural Blender build -> GLB for Three.js
# Run:  blender --background --python build_train.py -- <out.blend> <out.glb>
# Conventions: metres, Z-up. Train length along Y, NOSE toward -Y,
# coaches trail toward +Y. Lateral = X. Wheel axle along X.
import bpy, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
BLEND_OUT = argv[0] if len(argv) > 0 else "train.blend"
GLB_OUT = argv[1] if len(argv) > 1 else "train.glb"

def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
clean()

# ---------- materials (sRGB hex -> linear for Principled Base Color) ----------
def lin(hexs):
    h = hexs.lstrip('#')
    return tuple(((int(h[i:i+2], 16) / 255) ** 2.2) for i in (0, 2, 4)) + (1.0,)

def mat(name, hexs, metallic=0.6, rough=0.4, emission=None, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(hexs)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emission:
        b.inputs["Emission Color"].default_value = lin(emission)
        b.inputs["Emission Strength"].default_value = estr
    return m

LOCO   = mat("LocoBlue",  "#1d3a6e", .75, .32)
LOCO_D = mat("LocoDark",  "#142544", .7,  .4)
CREAM  = mat("Cream",     "#e8e0cc", .35, .5)
COACH  = mat("CoachBlue", "#274b8f", .6,  .38)
COACH2 = mat("CoachBlue2","#31548f", .55, .42)
ROOF   = mat("RoofGrey",  "#9aa7bd", .8,  .3)
AMBER  = mat("Amber",     "#ffb347", .4,  .45, "#ff9d2e", .25)
WIN    = mat("Window",    "#ffd9a0", .1,  .4, "#ffc873", 1.6)
WIND   = mat("WindowDim", "#33456e", .2,  .5, "#223a66", .6)
WHEEL  = mat("Wheel",     "#1a1d26", .9,  .35)
FRAME  = mat("Frame",     "#10131c", .5,  .7)
DOOR   = mat("Door",      "#d8cfb8", .4,  .5)
STEEL  = mat("Steel",     "#8b95a8", .9,  .3)

# ---------- helpers ----------
def box(name, loc, dims, material, bevel=0.0, parent=None):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object; o.name = name
    o.scale = (dims[0]/2, dims[1]/2, dims[2]/2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material: o.data.materials.append(material)
    if bevel > 0:
        mod = o.modifiers.new("bev", 'BEVEL'); mod.width = bevel; mod.segments = 2
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="bev")
    if parent: o.parent = parent
    return o

def cyl(name, loc, radius, depth, material, rot=None, verts=16, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    o = bpy.context.object; o.name = name
    if rot: o.rotation_euler = rot
    if material: o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def sphere(name, loc, r, material, scale=(1,1,1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=r, location=loc)
    o = bpy.context.object; o.name = name
    o.scale = scale
    if material: o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    if parent: o.parent = parent
    return o

AXLE_Z = 0.46          # wheel radius — wheels touch z=0 (rail top plane)
GAUGE_X = 0.85        # wheel centre offset (lateral)

def wheelset(name, y, parent):
    """One axle: two wheels (x=±GAUGE_X), cylinder axis -> X."""
    for side, sx in (("L", -GAUGE_X), ("R", GAUGE_X)):
        w = cyl(f"Wheel_{name}_{side}", (sx, y, AXLE_Z), 0.46, 0.14, WHEEL,
                rot=(0, math.radians(90), 0), verts=14, parent=parent)
        # hub cap
        cyl(f"Hub_{name}_{side}", (sx * 1.01, y, AXLE_Z), 0.16, 0.16, FRAME,
            rot=(0, math.radians(90), 0), verts=10, parent=parent)
    # axle
    cyl(f"Axle_{name}", (0, y, AXLE_Z), 0.07, GAUGE_X * 2 + 0.1, FRAME,
        rot=(0, math.radians(90), 0), verts=8, parent=parent)

# ================= LOCOMOTIVE (hood unit, WDG-inspired — NOT a replica) ======
LOCO_Y0, LOCO_Y1 = -9.0, 9.0     # 18 m
loco = bpy.data.objects.new("Loco", None); bpy.context.collection.objects.link(loco)

# underframe + fuel tank
box("Loco_Frame",   (0, 0, 0.55), (2.7, 17.6, 0.5), FRAME, 0.05, loco)
box("Loco_Tank",    (0, -1.0, 0.85), (2.4, 7.5, 0.7), LOCO_D, 0.08, loco)
# long bonnet (hood) — cab sits at rear (+Y)
box("Loco_Hood",    (0, -3.6, 2.15), (2.9, 11.4, 2.6), LOCO, 0.09, loco)
box("Loco_HoodTop", (0, -3.6, 3.55), (2.6, 10.6, 0.35), LOCO_D, 0.06, loco)
# sloped nose
nose = box("Loco_Nose", (0, -8.9, 2.0), (2.7, 1.4, 2.2), LOCO, 0.1, loco)
nose.rotation_euler[0] = math.radians(-18)
# cab
box("Loco_Cab",     (0, 5.4, 2.9), (3.05, 6.6, 3.3), LOCO, 0.08, loco)
box("Loco_CabTop",  (0, 5.4, 4.75), (3.15, 6.8, 0.28), ROOF, 0.05, loco)
# cab window band (both sides) + front windshield
box("Loco_CabWinL", (-1.54, 5.4, 3.35), (0.06, 5.4, 0.75), WIND, 0.02, loco)
box("Loco_CabWinR", ( 1.54, 5.4, 3.35), (0.06, 5.4, 0.75), WIND, 0.02, loco)
box("Loco_Windshield", (0, 8.62, 3.3), (1.9, 0.08, 0.8), WIND, 0.02, loco)
# chimney + dome + sandpipe (stepping detail)
cyl("Loco_Chimney", (0, -6.6, 4.1), 0.2, 1.1, LOCO_D, verts=14, parent=loco)
cyl("Loco_ChimCap", (0, -6.6, 4.72), 0.26, 0.12, STEEL, verts=14, parent=loco)
sphere("Loco_Dome", (0, -3.4, 3.95), 0.4, CREAM, (1, 1.55, 1), loco)
cyl("Loco_Sand", (-0.8, -5.4, 3.85), 0.12, 0.9, STEEL, verts=10, parent=loco)
# headlight housings + emissive lenses (both sides of nose)
for sx in (-0.85, 0.85):
    cyl(f"Loco_Lamp_{'L' if sx<0 else 'R'}", (sx, -9.55, 1.35), 0.22, 0.3, FRAME,
        rot=(math.radians(90), 0, 0), verts=14, parent=loco)
    sphere(f"Loco_LampGlow_{'L' if sx<0 else 'R'}", (sx, -9.78, 1.35), 0.17, WIN,
           (0.5, 1, 1), loco)
# waist stripe + side steps
box("Loco_Stripe", (0, -3.6, 1.15), (2.96, 10.8, 0.3), AMBER, 0.03, loco)
for sx in (-1.55, 1.55):
    box(f"Loco_Step_{'L' if sx<0 else 'R'}", (sx, 5.4, 0.9), (0.5, 4.5, 0.12), FRAME, 0.02, loco)
# cowcatcher (angled plate at nose)
catch = box("Loco_Cowcatcher", (0, -9.7, 0.6), (2.6, 1.0, 0.9), FRAME, 0.05, loco)
catch.rotation_euler[0] = math.radians(28)
# buffer beams + rear coupler
box("Loco_Buffers", (0, 8.95, 0.9), (2.4, 0.4, 0.7), FRAME, 0.04, loco)
box("Loco_Coupler", (0, 9.15, 0.75), (0.5, 0.5, 0.4), FRAME, 0.03, loco)
# loco wheelsets: 6 axles
for i, ay in enumerate([-7.2, -4.8, -2.4, 0.0, 2.4, 4.8]):
    wheelset(f"L{i}", ay, loco)
# side rods hint: thin boxes along each side at axle height
for sx in (-1.0, 1.0):
    box(f"Loco_Rod_{'L' if sx<0 else 'R'}", (sx, -1.2, 0.95), (0.06, 9.6, 0.16), WHEEL, 0.01, loco)

# ================= COACHES (ICF-inspired passenger coaches) ================
COACH_LEN, GAP = 20.0, 1.4
coach_y = [LOCO_Y1 + GAP + COACH_LEN/2,
           LOCO_Y1 + GAP + COACH_LEN + GAP + COACH_LEN/2,
           LOCO_Y1 + GAP + 2*(COACH_LEN + GAP) + COACH_LEN/2]
for ci, cy in enumerate(coach_y):
    cname = f"Coach{ci+1}"
    body_mat = COACH if ci % 2 == 0 else COACH2
    win_mat  = WIN if ci != 1 else WIND
    root = bpy.data.objects.new(cname, None); bpy.context.collection.objects.link(root)
    root.location = (0, cy, 0)
    # body + roof + underframe
    box(f"{cname}_Body", (0, 0, 2.35), (3.05, COACH_LEN - 0.6, 3.1), body_mat, 0.07, root)
    box(f"{cname}_Roof", (0, 0, 4.05), (2.85, COACH_LEN - 1.0, 0.42), ROOF, 0.12, root)
    box(f"{cname}_Frame", (0, 0, 0.55), (2.7, COACH_LEN - 1.2, 0.5), FRAME, 0.04, root)
    # window band both sides (lit) + door panels at ends
    for sx, tag in ((-1.55, "L"), (1.55, "R")):
        box(f"{cname}_WinBand_{tag}", (sx, 0, 2.9), (0.05, COACH_LEN - 2.2, 0.8), win_mat, 0.02, root)
        for wy in (-COACH_LEN/2 + 1.2, COACH_LEN/2 - 1.2):
            box(f"{cname}_Door_{tag}_{wy:+.0f}", (sx * 1.005, wy, 1.9), (0.06, 1.1, 2.3), DOOR, 0.02, root)
    # waist stripe
    for sx in (-1.55, 1.55):
        box(f"{cname}_Stripe_{'L' if sx<0 else 'R'}", (sx, 0, 1.35), (0.05, COACH_LEN - 0.8, 0.28), AMBER, 0.02, root)
    # gangway bellows at both ends
    for ey in (-COACH_LEN/2 - 0.15, COACH_LEN/2 + 0.15):
        box(f"{cname}_Gang_{ey:+.0f}", (0, ey, 2.4), (2.4, 0.5, 2.4), FRAME, 0.08, root)
    # bogies: 2 per coach, 2 axles each
    for bi, by in enumerate([-6.0, 6.0]):
        bogie = bpy.data.objects.new(f"{cname}_Bogie{bi}", None)
        bpy.context.collection.objects.link(bogie)
        bogie.location = (0, cy + by, 0)
        box(f"{cname}_BogFr{bi}", (0, 0, 0.75), (2.2, 3.2, 0.5), FRAME, 0.05, bogie)
        for ai, ay in enumerate([-1.4, 1.4]):
            wheelset(f"{cname}B{bi}A{ai}", ay, bogie)

# ================= ANCHOR EMPTIES (for Three.js lights/effects) =============
empty("Headlight", (-0.85, -10.0, 1.35), loco)
empty("Chimney",   (0, -6.6, 5.0), loco)
empty("TailLight", (0, coach_y[-1] + COACH_LEN/2 + 0.3, 2.2))

# ---------- save .blend + export GLB ----------
bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
bpy.ops.export_scene.gltf(
    filepath=GLB_OUT, export_format='GLB', export_apply=True,
    export_yup=True, export_animations=False, export_skins=False,
    export_image_format='NONE')
print("TRAIN_BUILD_OK", BLEND_OUT, GLB_OUT, os.path.getsize(GLB_OUT), "bytes")
