"""Entry point executed by Blender:

  blender -b --factory-startup -noaudio --python build_scene.py -- \
      --shotlist runs/<id>/shots.json --shot s3 --out runs/<id>/render/draft/s3 \
      --quality draft|final --engine eevee --draft-scale 50 [--keyframes-only] [--save-blend]

One process renders ONE shot (the harness runs several in parallel). Frames are written as PNGs;
the harness encodes them with ffmpeg (robust across Blender versions)."""
import argparse
import json
import os
import sys
import traceback
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import scene_lib as L  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--shotlist", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--quality", default="draft")
    ap.add_argument("--engine", default="eevee")
    ap.add_argument("--draft-scale", type=int, default=50)
    ap.add_argument("--keyframes-only", action="store_true")
    ap.add_argument("--save-blend", action="store_true")
    a = ap.parse_args(argv)

    sl = json.load(open(a.shotlist, encoding="utf-8"))
    shot = next(s for s in sl["shots"] if s["id"] == a.shot)
    fps = sl.get("fps", 30)
    frames = max(int(round((shot["t"][1] - shot["t"][0]) * fps)), 2)
    # deterministic across processes (Python's hash() is randomized per process)
    seed = zlib.crc32(json.dumps(sl["environment"], sort_keys=True).encode()) % 10000

    L.reset_scene()
    env = sl["environment"]
    L.build_environment(env["preset"], env["palette"], seed)
    L.build_lighting(env["lighting"])
    for c in sl.get("characters", []):
        if c["id"] in shot["blocking"]:
            L.build_character(c["id"], c.get("outfit_color", [0.2, 0.45, 0.85]), seed)
    p = sl["product"]
    if "product" in shot["blocking"]:
        L.build_product(p.get("model_hint", "box"), p.get("color", [0.1, 0.1, 0.1]), p.get("size_cm", 15), p.get("glb", ""))

    acts = {x["actor"]: x["anim"] for x in shot["actions"]}
    # characters first: product marks like hand_c1 depend on character positions
    for actor, mark in shot["blocking"].items():
        if actor in L.STATE["chars"]:
            L.animate_character(actor, acts.get(actor, "idle"), 1, frames, mark)
    if "product" in shot["blocking"]:
        L.animate_product(acts.get("product", "sit"), 1, frames, shot["blocking"]["product"])

    L.build_camera(shot["camera"]["preset"], shot["camera"].get("target", "scene"), 1, frames)
    L.configure_render(sl.get("resolution", [1080, 1920]), fps, a.engine, a.quality, a.draft_scale, frames)

    os.makedirs(a.out, exist_ok=True)
    sc = bpy.context.scene
    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.out, f"{a.shot}.blend"))
    if a.keyframes_only:
        for f in sorted({1, frames // 2, frames}):
            sc.frame_set(f)
            sc.render.filepath = os.path.join(a.out, f"key_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(a.out, "frame_")
        bpy.ops.render.render(animation=True)
    print(f"[build_scene] OK shot={a.shot} frames={frames}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    try:
        main(argv)
    except Exception:
        traceback.print_exc()
        print("[build_scene] FAILED")
        sys.exit(1)
