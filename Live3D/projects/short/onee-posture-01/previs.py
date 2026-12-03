"""Render the two matched camera comparisons with an existing Blender install."""

from pathlib import Path

import bpy
from mathutils import Vector


OUT = Path(__file__).resolve().parent / "refs" / "previs"
WOOD = (0.15, 0.07, 0.035)
WINE = (0.26, 0.05, 0.075)
AMBER = (0.72, 0.35, 0.087)
FIGURE = (0.19, 0.24, 0.32)
FACE = (0.60, 0.36, 0.26)


def paint(color):
    obj = bpy.context.object
    obj.color = (*color, 1)
    material = bpy.data.materials.new("Previs")
    material.diffuse_color = obj.color
    obj.data.materials.append(material)
    return obj


def box(location, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    paint(color).dimensions = size


def joint(location, scale, color):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=location)
    paint(color).scale = scale


def limb(start, end, radius, color):
    start, end = Vector(start), Vector(end)
    direction = end - start
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=16, radius=radius, depth=direction.length, location=(start + end) / 2
    )
    paint(color).rotation_euler = direction.to_track_quat("Z", "Y").to_euler()


def set_layout():
    box((0, 0, -0.08), (5.2, 8, 0.15), WOOD)
    box((-1.99, 3.4, 1.35), (1.22, 0.18, 2.7), WINE)
    box((0.90, 3.4, 1.35), (3.4, 0.18, 2.7), WINE)
    box((2.6, -0.2, 1.35), (0.18, 7.0, 2.7), WINE)
    box((-1.08, 3.4, 2.49), (0.88, 0.18, 0.43), WINE)
    box((-1.08, 3.54, 1.1), (0.9, 0.14, 2.2), AMBER)
    box((1.2, 0.02, 0.51), (0.78, 3.5, 1.02), WOOD)
    box((1.2, 0.02, 1.06), (0.91, 3.62, 0.09), WOOD)
    box((0.51, -0.35, 0.71), (0.40, 0.40, 0.08), WINE)
    for x in (0.35, 0.67):
        for y in (-0.51, -0.19):
            box((x, y, 0.34), (0.05, 0.05, 0.68), WOOD)
    joint((1.07, -0.6, 1.21), (0.10, 0.10, 0.09), AMBER)
    joint((0.89, -0.22, 1.14), (0.04, 0.04, 0.055), WINE)
    box((0.98, 0.04, 1.12), (0.14, 0.12, 0.017), FIGURE)


def mannequin(x, y, seated, slouch, in_stride):
    hip_height = 0.83 if seated else 0.91
    lean = 0.21 if slouch else 0.02
    shoulder_height = hip_height + (0.40 if slouch else 0.46)
    hip, chest = (x, y, hip_height), (x, y - lean, shoulder_height)
    limb(hip, chest, 0.13, FIGURE)
    joint(chest, (0.21, 0.12, 0.13), FIGURE)
    neck = (x, y - lean * 1.25, shoulder_height + 0.10)
    head = (x, neck[1] - (0.065 if slouch else 0), neck[2] + 0.11)
    limb(chest, neck, 0.058, FACE)
    joint(head, (0.105, 0.085, 0.13), FACE)
    joint((x + 0.104, head[1], head[2] - 0.064), (0.027, 0.026, 0.041), WINE)
    for side in (-1, 1):
        shoulder = (x + side * 0.19, chest[1], shoulder_height)
        elbow = (x + side * 0.23, chest[1] - 0.04, shoulder_height - 0.26)
        hand = (x + side * 0.21, elbow[1] - 0.08, elbow[2] - 0.21)
        limb(shoulder, elbow, 0.045, FIGURE)
        limb(elbow, hand, 0.036, FIGURE)
        step = (0.14 if slouch else 0.25) * side if in_stride else 0
        knee = (x + side * 0.11, y - (0.32 if seated else step / 2), 0.54)
        foot = (knee[0], y - (0.31 if seated else step), 0.08)
        limb((knee[0], y, hip_height), knee, 0.075, FIGURE)
        limb(knee, foot, 0.059, FIGURE)
        joint((foot[0], foot[1] - 0.05, 0.06), (0.063, 0.12, 0.053), FIGURE)


def render(name, stage, slouch):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    set_layout()
    if stage == "seat":
        mannequin(0.51, -0.35, True, slouch, False)
        location, target, lens = (-0.86, -2.69, 1.41), (0.57, -0.55, 1.23), 50
    else:
        x, y = (-1.07, 2.8) if stage == "threshold" else (-0.08, 0.36)
        mannequin(x, y, False, slouch, stage == "aisle")
        location, target, lens = (0.27, -4.5, 1.15), (-0.44, 0.72, 1.0), 35
    bpy.ops.object.camera_add(location=location)
    camera = bpy.context.object
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 27
    scene = bpy.context.scene
    scene.camera = camera
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 1344
    scene.render.resolution_percentage = 50
    scene.render.fps = 24
    scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


OUT.mkdir(parents=True, exist_ok=True)
for identifier, position, slouched in (
    ("03a_slouch_threshold", "threshold", True),
    ("03b_slouch_aisle", "aisle", True),
    ("06a_upright_threshold", "threshold", False),
    ("06b_upright_aisle", "aisle", False),
    ("04_slouch_seat", "seat", True),
    ("07_upright_seat", "seat", False),
):
    render(identifier, position, slouched)
