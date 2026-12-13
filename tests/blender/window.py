"""Check the real Blender event loop in a disposable virtual display."""

import importlib
import os
import socket
import subprocess
import time
import traceback
from pathlib import Path

import bpy

folder = Path(os.environ["SCULTA_EVIDENCE"])
prefs = bpy.context.preferences
prefs.view.language = "zh_HANS"
prefs.view.use_translate_new_dataname = True
prefs.view.show_splash = False
assert bpy.ops.extensions.package_install_files(
    filepath=os.environ["SCULTA_TEST_ZIP"], repo="user_default", enable_on_install=True,
) == {"FINISHED"}
addon = importlib.import_module("bl_ext.user_default.sculta_blender.addon")
settings = addon.preferences()
settings.executable = os.environ["SCULTA_ENGINE"]
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    settings.port = sock.getsockname()[1]
assert bpy.ops.sculta.engine(action="START") == {"FINISHED"}


def exercise():
    runtime = addon.RUNTIME
    while not runtime.connected:
        yield
    bpy.data.objects["Cube"].hide_set(True)
    area = next(area for area in bpy.context.screen.areas if area.type == "VIEW_3D")
    space = area.spaces.active
    space.show_region_ui = True
    space.region_3d.view_distance = 3
    space.region_3d.view_location = (0, 0, 0.375)
    yield
    sidebar = next(region for region in area.regions if region.type == "UI")
    sidebar.active_panel_category = addon.ScultaPanel.bl_category
    area.tag_redraw()
    assert bpy.ops.sculta.create(kind="BOX") == {"FINISHED"}
    root = addon.active_root(bpy.context)
    for width in (1000, 1250):
        root.sculta.width = width
        while not runtime.status.get(root[addon.MODEL_ID], "").startswith("已就绪"):
            yield
        bpy.context.view_layer.update()
        part, = addon.parts_for(root)
        assert abs(part.dimensions.x * 1000 - width) < 0.1 and part.visible_get()
    for _ in range(3):
        yield
    assert sidebar.active_panel_category == addon.ScultaPanel.bl_category
    # The OpenGL back buffer can be blank after a swap on software-rendered X11.
    path = folder / "window.png"
    subprocess.run(["import", "-window", "root", str(path)], timeout=15, check=True)
    image = bpy.data.images.load(str(path))
    try:
        # Sample the red channel across the screen to reject empty or solid frames.
        pixels = image.pixels[:][::64]
        assert max(pixels) - min(pixels) > 0.3 and sum(p > 0.01 for p in pixels) > len(pixels) // 5
    finally:
        bpy.data.images.remove(image)
    (folder / "window.txt").write_text("Blender event loop: 1000 -> 1250 mm OK", encoding="utf-8")


steps = exercise()
deadline = time.monotonic() + 60


def check():
    try:
        assert bpy.app.timers.is_registered(addon._timer), "Sculta timer stopped"
        if time.monotonic() > deadline:
            raise TimeoutError((addon.RUNTIME.connection, addon.RUNTIME.status))
        next(steps)
        return 0.2
    except StopIteration:
        print("SCULTA WINDOW PASSED", flush=True)
    except Exception:
        traceback.print_exc()
    bpy.ops.sculta.engine(action="STOP")
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(check, first_interval=1)
