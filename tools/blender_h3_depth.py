"""Blender のショットを H3 用の無音 24 fps 深度 MP4 に書き出す。"""

import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="新規 MP4 のパス")
    parser.add_argument("--near", type=float, required=True, help="白にする距離（Blender 単位）")
    parser.add_argument("--far", type=float, required=True, help="黒にする距離（Blender 単位）")
    parser.add_argument("--start", type=int, help="最初のフレーム。既定はシーンの開始フレーム")
    parser.add_argument("--frames", type=int, default=124, help="書き出すフレーム数。H3 の 17n+5 に合わせる")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background:
        parser.error("Blender を --background で起動してください")
    if not (math.isfinite(args.near) and math.isfinite(args.far) and 0 <= args.near < args.far):
        parser.error("0 ≤ --near < --far の有限値を指定してください")
    if args.frames < 5 or (args.frames - 5) % 17:
        parser.error("--frames は 17n+5（124、141 など）を指定してください")

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        parser.error("ffmpeg が PATH にありません")
    out = args.out.expanduser().resolve()
    if out.suffix.lower() != ".mp4" or out.exists() or not out.parent.is_dir():
        parser.error("既存のディレクトリ内に、新規の .mp4 を指定してください")

    scene = bpy.context.scene
    render = scene.render
    first = scene.frame_start if args.start is None else args.start
    last = first + args.frames - 1
    if not scene.camera or first < scene.frame_start or last > scene.frame_end:
        parser.error("カメラのあるシーンで、書き出し範囲をシーンの開始・終了内に収めてください")
    if render.fps != 24 or not math.isclose(render.fps_base, 1.0):
        parser.error("シーンを 24 fps に設定し、動きと尺を確認してから実行してください")
    if render.engine not in ("CYCLES", "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        parser.error("レンダーエンジンを EEVEE または Cycles にしてください")

    view_layer = bpy.context.view_layer
    view_layer.use_pass_z = True
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    layers.layer = view_layer.name
    levels = tree.nodes.new("CompositorNodeMapRange")
    levels.use_clamp = True
    levels.inputs["From Min"].default_value = args.near
    levels.inputs["From Max"].default_value = args.far
    levels.inputs["To Min"].default_value = 1.0
    levels.inputs["To Max"].default_value = 0.0
    composite = tree.nodes.new("CompositorNodeComposite")
    tree.links.new(layers.outputs["Depth"], levels.inputs["Value"])
    tree.links.new(levels.outputs[0], composite.inputs["Image"])

    render.use_motion_blur = False
    render.use_sequencer = False
    render.use_compositing = True
    render.use_multiview = False
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    for camera in bpy.data.cameras:
        camera.dof.use_dof = False
    scene.frame_start, scene.frame_end, scene.frame_step = first, last, 1

    with tempfile.TemporaryDirectory(prefix=".h3-depth-", dir=out.parent) as temporary:
        folder = Path(temporary)
        render.filepath = str(folder / "frame-######")
        render.use_file_extension = True
        bpy.ops.render.render(animation=True)
        frames = sorted(folder.glob("frame-*.png"))
        if len(frames) != args.frames:
            raise RuntimeError(f"{args.frames} 枚の予定に対し {len(frames)} 枚しかありません")
        video = folder / "depth.mp4"
        subprocess.run(
            [ffmpeg, "-v", "error", "-framerate", "24", "-start_number", str(first), "-i", str(folder / "frame-%06d.png"),
             "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(video)],
            check=True,
        )
        out.hardlink_to(video)
    print(f"{out}（{args.frames} フレーム、24 fps）", flush=True)


if __name__ == "__main__":
    main()
