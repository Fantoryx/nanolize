"""Luca's measurements in metres. All designs share this single rest mesh."""
import os
import sys
sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
import humankit as hk
import base as B
SEED=91246
CASUAL='male_casualsuit06'
SHOES='shoes03'
NAME='BOY_Luca'
def actor():
    return hk.make(NAME,dict(sex='male',age=8.4,height=B.HEIGHT['BOY'],weight=.404,muscle=.37,seed=SEED,
        face_strength=.44,face=dict(head_width=.08,eye_size=.08,eye_open=.06,eye_spacing=.06,
        eye_slant=.10,ear_wing=.36,ear_size=.08,cheek_volume=.28,nose_length=-.23,nose_depth=-.16,
        nose_width=-.12,nose_tip=.30,nose_tip_width=-.11,chin_width=-.12,jaw_width=-.1,
        mouth_width=.12,mouth_corners=.08,upper_lip=.08,neck_width=-.15),
        hair=dict(style='short',colour='blond',length=.029,top=1.88,lift=.38,frizz=.16,clump=.53,strands=35500),
        brow_colour='dark_blond',eyes='grey',clothes=[CASUAL],shoes=SHOES))
