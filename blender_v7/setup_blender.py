"""One-time Blender setup. Run headless:
    blender --background --factory-startup --python blender_v7/setup_blender.py

Installs + enables every add-on in blender_v7/addons/ (.py or add-on .zip),
sets GPU compute (OPTIX, CUDA fallback) and saves user preferences.
Non-add-on zips (e.g. face packs) are skipped here; see install_rig_addon.py.
"""
import os
import sys
import zipfile

import addon_utils
import bpy

ADDONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "addons")


def is_addon(path):
    if path.endswith(".py"):
        return True
    with zipfile.ZipFile(path) as z:
        return any(n.lower().endswith("__init__.py") and n.count("/") == 1 for n in z.namelist())


def install(path):
    before = {m.__name__ for m in addon_utils.modules(refresh=True)}
    bpy.ops.preferences.addon_install(filepath=path, overwrite=True)
    after = {m.__name__ for m in addon_utils.modules(refresh=True)}
    new = after - before
    # overwrite of an already-installed add-on: match by file stem / zip top folder
    if not new:
        stem = os.path.splitext(os.path.basename(path))[0]
        if path.endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                stem = z.namelist()[0].split("/")[0]
        new = {stem} & after
    for mod in new:
        addon_utils.enable(mod, default_set=True, persistent=True)
        ok = addon_utils.check(mod)[1]
        print(f"[setup] addon {mod}: {'ENABLED' if ok else 'FAILED'}")
        if not ok:
            sys.exit(f"could not enable {mod}")
    return new


def setup_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            print(f"[setup] GPU {kind}: {[d.name for d in gpus]}")
            return kind
    print("[setup] WARNING: no OPTIX/CUDA device found, CPU only")
    return None


def main():
    for name in sorted(os.listdir(ADDONS)):
        p = os.path.join(ADDONS, name)
        if name.endswith((".py", ".zip")) and is_addon(p):
            install(p)
    setup_gpu()
    bpy.context.preferences.use_preferences_save = True
    bpy.ops.wm.save_userpref()
    print("[setup] user preferences saved")


if __name__ == "__main__":
    main()
