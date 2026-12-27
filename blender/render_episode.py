"""Procedural portrait 3D shot renderer for Viettoon Studio.

Run by Blender:
  blender -b --python blender/render_episode.py -- project.json 0 output_dir preview

The renderer intentionally uses simple low-poly geometry so it can work on
consumer laptops without a dedicated AI video GPU. It is not a text-to-video
foundation model and the result is stylized procedural animation.
"""
import bpy
import hashlib
import json
import math
import os
import random
import sys
from mathutils import Vector

def arg_values():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) < 4:
        raise SystemExit("Expected: project.json episode_index output_dir preview|final")
    return args[0], int(args[1]), args[2], args[3]

def wipe_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)

def mat(name, color, roughness=0.78, metallic=0.0):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return material

def assign(obj, material):
    if material:
        obj.data.materials.append(material)
    return obj

def sphere(name, location, scale, material, parent=None, segments=12, rings=8):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    assign(obj, material)
    if parent:
        obj.parent = parent
    return obj

def cube(name, location, scale, material, parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    assign(obj, material)
    if bevel > 0:
        mod = obj.modifiers.new("Soft edges", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        obj.modifiers.new("Weighted corners", "WEIGHTED_NORMAL")
    if parent:
        obj.parent = parent
    return obj

def cone(name, location, radius, depth, material, parent=None, vertices=8):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=0.0, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    assign(obj, material)
    if parent:
        obj.parent = parent
    return obj

def cylinder_between(name, start, end, radius, material, parent=None, vertices=8):
    direction = Vector(end) - Vector(start)
    midpoint = (Vector(start) + Vector(end)) / 2
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=direction.length, location=midpoint)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    assign(obj, material)
    if parent:
        obj.parent = parent
    return obj

def stable_color(text):
    digest = hashlib.md5(str(text).encode("utf-8")).hexdigest()
    hue = int(digest[:4], 16) / 65535.0
    # Saturated, friendly cartoon colors.
    import colorsys
    return colorsys.hsv_to_rgb(hue, 0.52, 0.88)

def make_root(name, x):
    root = bpy.data.objects.new(name + "_root", None)
    bpy.context.collection.objects.link(root)
    root.location = (x, 0, 0)
    return root

def make_eyes(root, z=2.0, y=-0.52, spacing=0.18):
    white = mat("Eye white", (0.97, 0.96, 0.88))
    black = mat("Pupils", (0.025, 0.025, 0.035))
    for side in (-1, 1):
        sphere("Eye", (side * spacing, y, z), (0.105, 0.055, 0.13), white, root)
        sphere("Pupil", (side * spacing, y - 0.052, z), (0.045, 0.035, 0.07), black, root)

def build_onion(root, character):
    body_color = stable_color(character.get("name", "onion"))
    body = mat("Onion skin", (0.58 + body_color[0] * 0.25, 0.24 + body_color[1] * 0.35, 0.30 + body_color[2] * 0.32))
    green = mat("Onion leaves", (0.16, 0.48, 0.20))
    stem = mat("Onion stem", (0.42, 0.30, 0.13))
    dark = mat("Mouth", (0.08, 0.035, 0.04))
    sphere("Onion body", (0, 0, 1.25), (0.78, 0.62, 1.02), body, root, 16, 10)
    cone("Onion tip", (0, 0, 2.15), 0.30, 0.62, stem, root)
    for i, offset in enumerate((-0.23, 0, 0.23)):
        leaf = cone("Green sprout", (offset, 0.03, 2.55 + (i % 2) * 0.18), 0.12, 0.72, green, root)
        leaf.rotation_euler[1] = offset * 2.0
    make_eyes(root, 1.48, -0.58, 0.19)
    sphere("Smile", (0, -0.635, 1.18), (0.12, 0.035, 0.045), dark, root)

def build_pig(root, character):
    pink = mat("Pig pink", (0.91, 0.43, 0.49))
    pale = mat("Pig snout", (1.0, 0.66, 0.68))
    dark = mat("Pig eyes", (0.04, 0.025, 0.03))
    sphere("Pig body", (0, 0, 1.15), (0.83, 0.53, 0.61), pink, root)
    sphere("Pig head", (0, -0.06, 1.88), (0.57, 0.50, 0.55), pink, root)
    sphere("Pig snout", (0, -0.54, 1.72), (0.30, 0.10, 0.20), pale, root)
    for x in (-0.11, 0.11):
        sphere("Nostril", (x, -0.63, 1.73), (0.035, 0.022, 0.055), dark, root)
    for x in (-0.34, 0.34):
        ear = cone("Pig ear", (x, -0.02, 2.34), 0.20, 0.48, pink, root)
        ear.rotation_euler[1] = x * 1.5
    make_eyes(root, 1.98, -0.49, 0.20)
    for x in (-0.48, 0.48):
        for y in (-0.22, 0.28):
            cylinder_between("Pig leg", (x, y, 0.15), (x * 0.9, y, 0.83), 0.12, pink, root)

def build_humanoid(root, character):
    main_color = stable_color(character.get("name", "hero"))
    outfit = mat("Character outfit", main_color)
    skin = mat("Character skin", (0.86, 0.61, 0.43))
    hair = mat("Character hair", (0.10, 0.065, 0.045))
    shoe = mat("Character shoes", (0.10, 0.12, 0.16))
    sphere("Torso", (0, 0, 1.20), (0.48, 0.34, 0.70), outfit, root)
    sphere("Head", (0, -0.02, 2.10), (0.43, 0.40, 0.48), skin, root)
    sphere("Hair", (0, 0.03, 2.38), (0.43, 0.39, 0.25), hair, root)
    make_eyes(root, 2.12, -0.39, 0.15)
    for side in (-1, 1):
        cylinder_between("Arm", (side * 0.39, 0, 1.62), (side * 0.62, -0.02, 1.04), 0.13, skin, root)
        cylinder_between("Leg", (side * 0.20, 0.02, 0.18), (side * 0.20, 0.02, 0.73), 0.15, outfit, root)
        sphere("Shoe", (side * 0.20, -0.10, 0.12), (0.21, 0.29, 0.11), shoe, root)

def build_character(character, x):
    name = character.get("name", "Nhân vật")
    description = (name + " " + character.get("appearance", "") + " " + character.get("role", "")).lower()
    root = make_root(name, x)
    if any(token in description for token in ("hành", "onion", "củ")):
        build_onion(root, character)
    elif any(token in description for token in ("lợn", "heo", "pig")):
        build_pig(root, character)
    else:
        build_humanoid(root, character)
    return root

def build_tree(x, y, scale=1.0):
    trunk = mat("Tree trunk", (0.30, 0.17, 0.09))
    foliage = mat("Tree foliage", (0.15, 0.38, 0.21))
    cylinder_between("Tree trunk", (x, y, 0), (x, y, 1.3 * scale), 0.16 * scale, trunk)
    for z, s in ((1.15, 0.8), (1.75, 0.62), (2.25, 0.4)):
        cone("Tree crown", (x, y, z * scale), s * scale, 1.25 * scale, foliage)

def build_props(props, location_text):
    text = (" ".join(str(p) for p in props) + " " + location_text).lower()
    crate = mat("Wood", (0.43, 0.25, 0.12))
    gold = mat("Golden prop", (0.95, 0.63, 0.13), metallic=0.12)
    teal = mat("Teal prop", (0.08, 0.42, 0.43))
    if any(k in text for k in ("rừng", "forest", "cây", "vườn", "garden")):
        build_tree(-3.0, 1.3, 1.0)
        build_tree(3.1, 2.0, 0.8)
        build_tree(-2.6, 3.5, 0.75)
    if any(k in text for k in ("chợ", "market", "quầy", "phố", "street")):
        cube("Market stall", (0, 2.8, 1.0), (3.8, 1.0, 1.6), crate)
        cube("Awning", (0, 2.1, 2.0), (4.2, 1.5, 0.35), gold)
        for x in (-2.0, 2.0):
            cylinder_between("Stall post", (x, 2.2, 0.0), (x, 2.2, 2.4), 0.07, crate)
    if any(k in text for k in ("nhà", "house", "cửa", "phòng", "room")):
        cube("Small house", (0, 3.4, 1.15), (3.0, 1.5, 2.3), teal)
        roof = cone("House roof", (0, 3.4, 2.75), 2.0, 1.2, gold, vertices=4)
        roof.rotation_euler[2] = math.radians(45)
    if any(k in text for k in ("bản đồ", "map", "thư", "letter", "giấy")):
        cube("Mystery note", (1.7, -0.1, 0.55), (0.65, 0.06, 0.85), gold)
    if any(k in text for k in ("đèn", "lantern", "light", "tinh thể", "crystal")):
        sphere("Mystery glow", (-1.7, -0.1, 0.65), (0.27, 0.27, 0.42), gold)
    if any(k in text for k in ("hộp", "box", "thùng", "crate")):
        cube("Story crate", (2.1, 0.4, 0.48), (0.9, 0.9, 0.9), crate, bevel=0.08)
    if any(k in text for k in ("nấm", "mushroom")):
        cylinder_between("Mushroom stem", (-2.0, 0.8, 0), (-2.0, 0.8, 0.9), 0.16, mat("Mushroom stem", (0.9, 0.83, 0.66)))
        sphere("Mushroom cap", (-2.0, 0.8, 1.1), (0.65, 0.57, 0.35), mat("Mushroom cap", (0.72, 0.16, 0.12)))

def setup_world(mood, location_text):
    mood = (mood or "").lower()
    loc = (location_text or "").lower()
    if any(k in mood + loc for k in ("đêm", "dark", "bí ẩn", "mystery", "hang")):
        sky = (0.035, 0.055, 0.12, 1)
        ground_color = (0.07, 0.11, 0.17)
    elif any(k in mood + loc for k in ("rừng", "forest", "vườn")):
        sky = (0.30, 0.53, 0.67, 1)
        ground_color = (0.19, 0.38, 0.19)
    elif any(k in mood + loc for k in ("vui", "happy", "sáng", "chợ")):
        sky = (0.44, 0.70, 0.90, 1)
        ground_color = (0.38, 0.55, 0.28)
    else:
        sky = (0.32, 0.48, 0.68, 1)
        ground_color = (0.25, 0.34, 0.28)
    world = bpy.data.worlds.new("Story world") if not bpy.data.worlds else bpy.data.worlds[0]
    bpy.context.scene.world = world
    world.color = sky[:3]
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = sky
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
    ground = mat("Ground", ground_color)
    cube("Ground platform", (0, 2, -0.28), (18, 20, 0.5), ground)
    back = mat("Far background", (sky[0] * 0.9, sky[1] * 0.9, sky[2] * 0.9))
    cube("Backdrop", (0, 8.0, 4.0), (22, 0.3, 12), back)

def setup_camera():
    bpy.ops.object.camera_add(location=(0, -15.5, 5.1))
    camera = bpy.context.object
    camera.name = "Portrait camera"
    target = Vector((0, 0.7, 1.55))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 7.4
    bpy.context.scene.camera = camera
    return camera

def setup_lights():
    bpy.ops.object.light_add(type="AREA", location=(-5, -7, 9))
    key = bpy.context.object
    key.data.energy = 1350
    key.data.shape = "DISK"
    key.data.size = 7
    key.rotation_euler = (Vector((0, 0, 1)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.light_add(type="AREA", location=(5, 1, 6))
    fill = bpy.context.object
    fill.data.energy = 650
    fill.data.size = 5
    fill.rotation_euler = (Vector((0, 0, 1)) - fill.location).to_track_quat("-Z", "Y").to_euler()

def build_shot(project, shot, shot_number, outpath, profile):
    wipe_scene()
    scene = bpy.context.scene
    style = project.get("visual_bible", {}).get("style", "3D cartoon")
    random.seed(shot_number * 17 + 19)
    mood = shot.get("mood", "adventure")
    location = shot.get("location", "Khu phố")
    setup_world(mood, location)
    setup_lights()
    camera = setup_camera()

    cast = project.get("characters", [])
    requested = shot.get("characters", [])
    chosen = []
    for ref in requested:
        match = next((c for c in cast if c.get("id") == ref or c.get("name") == ref), None)
        if match and match not in chosen:
            chosen.append(match)
    if not chosen:
        chosen = cast[:2]
    chosen = chosen[:3]
    roots = []
    spacing = 2.0 if len(chosen) > 1 else 0
    for i, character in enumerate(chosen):
        x = (i - (len(chosen) - 1) / 2) * spacing
        roots.append(build_character(character, x))
    build_props(shot.get("props", []), location)

    # Small background forms give depth without heavy assets.
    hill_a = mat("Hill", (0.16, 0.30, 0.24))
    for x, y, scale in ((-5, 5, 1.8), (4.8, 5.8, 1.4), (-4, 7, 1.2)):
        cone("Distant hill", (x, y, 0.1), scale, scale * 2.1, hill_a, vertices=7)

    fps = 8 if profile == "preview" else 12
    res_x, res_y = (270, 480) if profile == "preview" else (540, 960)
    duration = max(4, min(18, int(shot.get("duration_seconds", 8))))
    frames = fps * duration
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4 if profile == "preview" else 8
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = frames
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "REALTIME"
    scene.render.filepath = outpath
    scene.render.use_file_extension = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(2, min(8, (os.cpu_count() or 4) - 1))
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1

    # Gentle character motion plus a camera push-in over each shot.
    for idx, root in enumerate(roots):
        x0 = root.location.x
        root.location.x = x0 - 0.22
        root.keyframe_insert(data_path="location", frame=1)
        root.location.x = x0 + 0.22
        root.keyframe_insert(data_path="location", frame=frames)
        root.location.z = 0
        root.keyframe_insert(data_path="location", frame=1)
        root.location.z = 0.10
        root.keyframe_insert(data_path="location", frame=max(2, frames // 2))
        root.location.z = 0
        root.keyframe_insert(data_path="location", frame=frames)
        root.rotation_euler[2] = -0.08
        root.keyframe_insert(data_path="rotation_euler", frame=1)
        root.rotation_euler[2] = 0.08
        root.keyframe_insert(data_path="rotation_euler", frame=frames)
    camera.data.ortho_scale = 7.6
    camera.data.keyframe_insert(data_path="ortho_scale", frame=1)
    camera.data.ortho_scale = 7.0 if "close" in str(shot.get("camera", "")).lower() else 7.4
    camera.data.keyframe_insert(data_path="ortho_scale", frame=frames)
    scene.frame_set(1)
    bpy.ops.render.render(animation=True)
    print("Rendered shot", shot_number, outpath, "style:", style)

def main():
    project_file, episode_index, output_dir, profile = arg_values()
    profile = profile if profile in {"preview", "final"} else "preview"
    with open(project_file, "r", encoding="utf-8") as file:
        project = json.load(file)
    episodes = project.get("episodes", [])
    if episode_index < 0 or episode_index >= len(episodes):
        raise SystemExit("Episode index out of range.")
    episode = episodes[episode_index]
    shots = episode.get("scenes", []) or [{
        "duration_seconds": 8, "location": "Khu phố kỳ lạ",
        "action": episode.get("summary", ""), "characters": [],
        "props": [], "mood": "mystery", "camera": "wide"
    }]
    os.makedirs(output_dir, exist_ok=True)
    for index, shot in enumerate(shots, 1):
        path = os.path.join(output_dir, "shot_" + str(index).zfill(2) + ".mp4")
        build_shot(project, shot, index, path, profile)
    print("Viettoon Blender render complete.")

if __name__ == "__main__":
    main()
