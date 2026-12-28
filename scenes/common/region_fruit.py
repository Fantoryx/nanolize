"""FRUIT — The one pear, the two straight cuts, and the journey back to the child.

Global motion comes from base.py, including the extra shutter frames.
Geometry in region_fruit_* uses millimetres, exported to Blender as metres.
The knife track also drives local flesh compression, juice transfer to oak
and the pressure line in the skin. All three are baked during construction.
"""
import base as B

def build():
    B.collection('FRUIT')
    if B.STATE!='D': return
    from region_fruit_pear import pear
    from region_fruit_knife import knife
    from region_fruit_board import board
    board()
    pear()
    knife()
