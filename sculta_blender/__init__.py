# SPDX-License-Identifier: GPL-3.0-or-later
"""Sculta Blender extension. Pure Python modules can also run outside Blender."""

__version__ = "0.1.0"


def register():
    from . import addon

    addon.register()


def unregister():
    from . import addon

    addon.unregister()
