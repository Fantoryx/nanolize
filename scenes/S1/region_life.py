"""LIFE • River and crest. Four people, seven animals and three skiffs.

All motion is generated at build time. The helpers separate the anatomy,
cloth and movement of each group, with common support in region_life_tools.
All coordinates are metres, local +Y forward unless transformed via base.

Edit gait timing, performance events and seeds in caravan, herd or skiffs.
The shared human model and riding pose are in people. Coats builds the
palette and the per-animal wear and wetting masks. Tools holds the mesh
builder, joint solves and Action writer. No rig requires a script at playback.

For the crest check frames 303 and 315. The poler's loaded stroke spans
412 to 455. The ridden buffalo lifts its head during the crossing at 633.
The five travel paths and water contacts use the same survey as RIVER.
"""
import bpy
from region_life_coats import materials
from region_life_caravan import caravan
from region_life_herd import build_herd
from region_life_skiffs import skiffs


def build():
    col = bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(col)
    palette = materials()
    caravan(col, palette)
    skiffs(col, palette)
    build_herd(col, palette)
