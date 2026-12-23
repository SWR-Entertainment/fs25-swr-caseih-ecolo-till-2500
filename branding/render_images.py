"""Renders the README / website images from caseIH_ecoloTil2500.blend. Never saves the .blend.

Usage (from the repo root):
  blender -b caseIH_ecoloTil2500.blend -P branding/render_images.py -- [--out DIR] [--scale 100] [--samples 160] [--only a,b]
"""
import argparse, math, os, re, sys
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="docs/images")
ap.add_argument("--scale", type=int, default=100)
ap.add_argument("--samples", type=int, default=160)
ap.add_argument("--only", default="")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
out = os.path.abspath(a.out)
os.makedirs(out, exist_ok=True)

scene = bpy.context.scene
objs = bpy.data.objects
ROWS = [f"rowUnit_{i:02d}" for i in range(1, 8)]
# x positions per spacing: rows step, side offset, gauge wheel, parking stand (from the mod XML)
SPACING = {30: (.762, 0, 1.905, 1.143), 40: (1.016, .762, 2.54, 1.524)}


def configure(shank="parabolic", spacing=30, mount="spring"):
    for o in scene.objects:
        n = o.name
        if o.type == "LIGHT" and not n.startswith("studio"):
            o.hide_render = True
        if n.startswith(("collision", "support_col")) or n == "ecoloTil2500_main" or "workLight" in n or "staticLight_work" in n:
            o.hide_render = True
        if n.startswith("frame_beams_"):
            o.hide_render = n != f"frame_beams_{spacing}"
        if re.match(r"rowUnit_\d\d", n) and o.type == "MESH":
            in_spring = in_shear = False
            p = o.parent
            while p:
                in_spring |= p.name.endswith("_springReset")
                in_shear |= p.name.endswith("_shearBolt")
                p = p.parent
            hide = (in_spring and mount != "spring") or (in_shear and mount != "shear")
            m = re.search(r"_shank(SB)?_(parabolic|mrd|noTill)$", n)
            o.hide_render = hide or bool(m and m.group(2) != shank)
    step, side, wheel, stand = SPACING[spacing]
    for i, n in enumerate(ROWS):
        objs[n].location.x = (i - 3) * step
    for s, d in (("L", 1), ("R", -1)):
        objs[f"side_{s}"].location.x = d * side
        objs[f"gaugeWheel_{s}"].location.x = d * wheel
        objs[f"parkingStand_{s}"].location.x = d * stand
    bpy.context.view_layer.update()


configure()
lo = min((o.matrix_world @ Vector(c)).z for o in scene.objects
         if o.type == "MESH" and not o.hide_render for c in o.bound_box)
print("FLOOR", lo)

# Studio: seamless backdrop floor, soft area lights
floor_mat = bpy.data.materials.new("studio_floor")
floor_mat.use_nodes = True
b = next(n for n in floor_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
b.inputs["Base Color"].default_value = (.36, .37, .39, 1)
b.inputs["Roughness"].default_value = .55
# round cyclorama: flat floor that curves up into a wall, so there is no horizon line from any angle
prof = [(0, 0), (14, 0)] + [(14 + 9 * math.sin(t * math.pi / 48), 9 - 9 * math.cos(t * math.pi / 48)) for t in range(1, 25)] + [(23, 16)]
SEG = 128
verts = [(R * math.cos(2 * math.pi * k / SEG), R * math.sin(2 * math.pi * k / SEG), z + lo - .002) for R, z in prof[1:] for k in range(SEG)]
faces = [tuple(range(SEG))] + [(j * SEG + k, j * SEG + (k + 1) % SEG, (j + 1) * SEG + (k + 1) % SEG, (j + 1) * SEG + k)
                               for j in range(len(prof) - 2) for k in range(SEG)]
me = bpy.data.meshes.new("studio_floor")
me.from_pydata(verts, [], faces)
me.polygons.foreach_set("use_smooth", [False] + [True] * (len(faces) - 1))
me.materials.append(floor_mat)
floor = objs.new("studio_floor", me)
scene.collection.objects.link(floor)

world = bpy.data.worlds.new("studio_world")
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (.62, .65, .70, 1)
bg.inputs[1].default_value = .55
scene.world = world


def area(name, loc, target, size, power):
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.energy = "DISK", size, power
    o = objs.new(name, d)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


area("studio_front", (5, -7, 6), (0, 0, .7), 4, 900)
area("studio_back", (-5, 7, 6), (0, 0, .7), 4, 900)
area("studio_top", (0, 0, 7), (0, 0, 0), 6, 500)

cam = objs.new("studio_cam", bpy.data.cameras.new("studio_cam"))
scene.collection.objects.link(cam)
scene.camera = cam

r = scene.render
r.engine = "CYCLES"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    for t in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            pr.compute_device_type = t
        except TypeError:
            continue
        pr.get_devices()
        gpu = [d for d in pr.devices if d.type == t]
        if gpu:
            for d in pr.devices:
                d.use = d.type == t
            scene.cycles.device = "GPU"
            print("GPU", t, [d.name for d in gpu])
            break
except Exception as e:
    print("GPU unavailable, using CPU:", e)
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass

HD, CARD, WIDE = (2560, 1440), (1600, 1200), (2560, 960)
# name: (camera position, look-at, lens mm, size, transparent, config)
SHOTS = {
    "hero": ((5.6, -7.2, 3.1), (.33, 0, .8), 54, HD, False, {}),
    "hero_transparent": ((5.6, -7.2, 3.1), (.33, 0, .8), 54, HD, True, {}),
    "rear": ((-5.4, 7.4, 2.7), (-.1, .1, .8), 58, HD, False, {}),
    "side": ((12, .5, 1.5), (0, 0, .9), 95, HD, False, {}),
    "detail_rows": ((-4.4, 3.7, 1.35), (-1.45, .3, .62), 50, HD, False, {}),
    "shank_parabolic": ((-4.3, 2.5, .75), (-2.29, .4, .5), 50, CARD, False, {}),
    "shank_mrd": ((-4.3, 2.5, .75), (-2.29, .4, .5), 50, CARD, False, {"shank": "mrd"}),
    "shank_no_till": ((-4.3, 2.5, .75), (-2.29, .4, .5), 50, CARD, False, {"shank": "noTill"}),
    "mount_spring_reset": ((-.9, 3.3, 1.75), (-.4, .5, .72), 50, CARD, False, {}),
    "mount_shear_bolt": ((-.9, 3.3, 1.75), (-.4, .5, .72), 50, CARD, False, {"mount": "shear"}),
    "spacing_30in": ((0, 11.5, 2.8), (0, 0, .85), 50, WIDE, False, {}),
    "spacing_40in": ((0, 11.5, 2.8), (0, 0, .85), 50, WIDE, False, {"spacing": 40}),
}
only = [s for s in a.only.split(",") if s]
for name, (loc, target, lens, size, alpha, cfg) in SHOTS.items():
    if only and name not in only:
        continue
    configure(**cfg)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    r.resolution_x, r.resolution_y = size
    r.resolution_percentage = a.scale
    r.film_transparent = alpha
    floor.hide_render = alpha
    r.image_settings.file_format = "PNG" if alpha else "JPEG"
    r.image_settings.color_mode = "RGBA" if alpha else "RGB"
    r.image_settings.quality = 92
    r.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)
