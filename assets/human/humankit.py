# SPDX-License-Identifier: GPL-3.0-or-later
"""humankit: believable, distinct, clothed, rigged people for Blender 4.5 (headless, --factory-startup).

A thin layer over MPFB 2.0.18 (the MakeHuman add-on, GPL-3.0-or-later) and CC0 MakeHuman asset packs that lie beside
this file (mpfb/, data/). See docs/assets.md. This file is GPL-3.0-or-later like the add-on it drives;
pictures rendered with it carry no obligation.

    import os, sys; sys.path.insert(0, os.path.join(os.environ["FILM_ROOT"], "assets", "human")); import humankit as hk
    arm = hk.make("anna", dict(sex="female", age=30, hair=dict(style="bun", colour="brown"),
                               clothes=["toigo_shift_dress"], shoes="toigo_flats"))
"""
import bpy, os, sys, json, math, time, zlib, gzip, tempfile
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.bvhtree import BVHTree

HERE = os.environ.get("HUMANKIT_ROOT") or os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
REPO = "hkrepo"
PKG = "bl_ext.%s.mpfb" % REPO
VERSION = "1.2"
_S = {}            # MPFB services, filled by boot()
VERBOSE = False


def _log(*a):
    if VERBOSE:
        print("[humankit]", *a)


# ------------------------------------------------------------------------------------------------------------ boot
def boot():
    """Register MPFB from the folder of this file (no preferences, no installed extension needed). Idempotent;
    call it again after bpy.ops.wm.read_factory_settings() / read_homefile(): make() does so by itself."""
    prefs = bpy.context.preferences
    if _S.get("ok") and PKG in prefs.addons and getattr(sys.modules.get(PKG), "__addon_enabled__", False):
        return _S
    import addon_utils, importlib
    # MPFB writes logs, a config and a cache below Blender's user folder: send them to a temporary folder
    # (HUMANKIT_HOME overrides) so that nothing depends on, or is left in, the session's home.
    udir = os.environ.get("HUMANKIT_HOME") or _S.get("udir")
    if not udir:
        udir = tempfile.mkdtemp(prefix="humankit-")
    os.makedirs(udir, exist_ok=True)
    _S["udir"] = udir
    old = os.environ.get("BLENDER_USER_RESOURCES")
    os.environ["BLENDER_USER_RESOURCES"] = udir
    try:
        repo = next((r for r in prefs.extensions.repos if r.module == REPO), None)
        if repo is None:
            repo = prefs.extensions.repos.new(name="humankit", module=REPO, custom_directory=HERE, remote_url="")
        repo.enabled = True
        mod = addon_utils.enable(PKG, default_set=True, persistent=True)
        if mod is None:
            raise RuntimeError("humankit: MPFB could not be enabled from " + HERE)
    finally:
        if old is None:
            os.environ.pop("BLENDER_USER_RESOURCES", None)
        else:
            os.environ["BLENDER_USER_RESOURCES"] = old
    sv = importlib.import_module(PKG + ".services")
    _S.update(ok=True, mod=mod, sv=sv, Human=sv.HumanService, Target=sv.TargetService, Location=sv.LocationService,
              Object=sv.ObjectService, Log=sv.LogService)
    _S["Mhclo"] = importlib.import_module(PKG + ".entities.clothes.mhclo").Mhclo
    try:
        sv.LogService.set_default_log_level(2)          # warnings and errors only
        for lg in sv.LogService.get_loggers().values():
            lg.set_level(2)
    except Exception:
        pass
    try:
        mod.set_preference("mpfb_second_root", DATA)
        sv.LocationService.update_second_root()
    except Exception as e:
        _log("second root not set:", e)
    return _S


# ------------------------------------------------------------------------------------------------------- catalogue
_KINDS = ("skins", "clothes", "hair", "eyebrows", "eyelashes", "teeth", "tongue", "eyes")


def catalogue(kind=None):
    """Names that really exist in data/: catalogue() -> {kind: [names]}, catalogue("clothes") -> [names]."""
    out = {}
    for k in _KINDS:
        d = os.path.join(DATA, k)
        names = []
        if os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                p = os.path.join(d, n)
                if os.path.isdir(p) and any(f.endswith((".mhclo", ".mhmat", ".proxy")) for f in os.listdir(p)):
                    names.append(n)
        out[k] = names
    out["eye_colours"] = sorted(f[:-6] for f in os.listdir(os.path.join(DATA, "eyes", "materials")) if f.endswith(".mhmat"))
    out["hair_styles"] = sorted(HAIR_STYLES)
    out["hair_colours"] = sorted(HAIR_COLOURS)
    out["beards"] = sorted(BEARDS)
    out["patterns"] = sorted(PATTERNS)
    return out[kind] if kind else out


def _asset(kind, name, ext=".mhclo"):
    d = os.path.join(DATA, kind, name)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(ext):
                return os.path.join(d, f)
    raise KeyError("humankit: no %s named %r (hk.catalogue(%r) lists them)" % (kind, name, kind))


def _mhmat(path):
    """key -> value of a .mhmat file (texture paths made absolute)."""
    out = {}
    base = os.path.dirname(path)
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("//"):
                continue
            k, _, v = line.partition(" ")
            if k.lower().endswith("texture"):
                v = os.path.join(base, v.strip())
            out.setdefault(k, v.strip())
    return out


# ---------------------------------------------------------------------------------------------------- small maths
def _np_co(me):
    n = len(me.vertices)
    a = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", a)
    return a.reshape(n, 3).astype(np.float64)


def _vgroups(obj, names):
    """{name: weights array} for the vertex groups asked for (missing ones: zeros)."""
    n = len(obj.data.vertices)
    idx = {}
    out = {}
    for nm in names:
        out[nm] = np.zeros(n, np.float32)
        g = obj.vertex_groups.get(nm)
        if g is not None:
            idx[g.index] = out[nm]
    if idx:
        for v in obj.data.vertices:
            for ge in v.groups:
                a = idx.get(ge.group)
                if a is not None:
                    a[v.index] = ge.weight
    return out


def _unit(v, axis=-1):
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-12)


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-12), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _age_param(years):
    years = float(min(max(years, 1.0), 90.0))
    return (years - 1.0) / 48.0 if years < 25 else 0.5 + (years - 25.0) / 130.0


def _default_height(sex, years):
    # median stature (WHO/CDC growth tables to 18, adults after), metres
    boys = [(1, .76), (2, .88), (3, .96), (4, 1.03), (5, 1.10), (6, 1.16), (7, 1.22), (8, 1.28), (9, 1.33), (10, 1.38), (11, 1.43),
            (12, 1.49), (13, 1.56), (14, 1.64), (15, 1.70), (16, 1.73), (17, 1.75), (18, 1.76), (60, 1.76), (90, 1.71)]
    girls = [(1, .74), (2, .86), (3, .95), (4, 1.02), (5, 1.09), (6, 1.15), (7, 1.21), (8, 1.27), (9, 1.33), (10, 1.38), (11, 1.44),
             (12, 1.51), (13, 1.57), (14, 1.60), (15, 1.62), (16, 1.63), (17, 1.63), (18, 1.63), (60, 1.63), (90, 1.58)]
    def f(t):
        return float(np.interp(years, [a for a, _ in t], [h for _, h in t]))
    return f(girls) * (1 - sex) + f(boys) * sex


# ---------------------------------------------------------------------------------------------------- face shapes
# axis -> (target for negative values, target for positive values); "l-"/"r-" pairs are applied to both sides
_T = "mpfb/data/targets/"
FACE_AXES = {
    "head_fat": ("head/head-fat-decr", "head/head-fat-incr"),
    "head_width": ("head/head-scale-horiz-decr", "head/head-scale-horiz-incr"),
    "head_height": ("head/head-scale-vert-decr", "head/head-scale-vert-incr"),
    "head_depth": ("head/head-scale-depth-decr", "head/head-scale-depth-incr"),
    "forehead_height": ("forehead/forehead-scale-vert-decr", "forehead/forehead-scale-vert-incr"),
    "forehead_bulge": ("forehead/forehead-nubian-decr", "forehead/forehead-nubian-incr"),
    "temple": ("forehead/forehead-temple-decr", "forehead/forehead-temple-incr"),
    "brow_height": ("eyebrows/eyebrows-trans-down", "eyebrows/eyebrows-trans-up"),
    "brow_angle": ("eyebrows/eyebrows-angle-down", "eyebrows/eyebrows-angle-up"),
    "eye_size": ("eyes/?-eye-scale-decr", "eyes/?-eye-scale-incr"),
    "eye_spacing": ("eyes/?-eye-trans-in", "eyes/?-eye-trans-out"),
    "eye_height": ("eyes/?-eye-trans-down", "eyes/?-eye-trans-up"),
    "eye_slant": ("eyes/?-eye-corner2-down", "eyes/?-eye-corner2-up"),
    "eye_bags": ("eyes/?-eye-bag-decr", "eyes/?-eye-bag-incr"),
    "eye_fold": ("eyes/?-eye-eyefold-down", "eyes/?-eye-eyefold-up"),
    "eye_open": ("eyes/?-eye-height2-decr", "eyes/?-eye-height2-incr"),
    "nose_width": ("nose/nose-scale-horiz-decr", "nose/nose-scale-horiz-incr"),
    "nose_length": ("nose/nose-scale-vert-decr", "nose/nose-scale-vert-incr"),
    "nose_depth": ("nose/nose-scale-depth-decr", "nose/nose-scale-depth-incr"),
    "nose_hump": ("nose/nose-hump-decr", "nose/nose-hump-incr"),
    "nose_tip": ("nose/nose-point-down", "nose/nose-point-up"),
    "nose_tip_width": ("nose/nose-point-width-decr", "nose/nose-point-width-incr"),
    "nostrils": ("nose/nose-nostrils-width-decr", "nose/nose-nostrils-width-incr"),
    "nose_bridge": ("nose/nose-width2-decr", "nose/nose-width2-incr"),
    "nose_curve": ("nose/nose-curve-concave", "nose/nose-curve-convex"),
    "nose_volume": ("nose/nose-volume-decr", "nose/nose-volume-incr"),
    "mouth_width": ("mouth/mouth-scale-horiz-decr", "mouth/mouth-scale-horiz-incr"),
    "mouth_height": ("mouth/mouth-trans-down", "mouth/mouth-trans-up"),
    "upper_lip": ("mouth/mouth-upperlip-volume-decr", "mouth/mouth-upperlip-volume-incr"),
    "lower_lip": ("mouth/mouth-lowerlip-volume-decr", "mouth/mouth-lowerlip-volume-incr"),
    "mouth_corners": ("mouth/mouth-angles-down", "mouth/mouth-angles-up"),
    "philtrum": ("mouth/mouth-philtrum-volume-decr", "mouth/mouth-philtrum-volume-incr"),
    "chin_width": ("chin/chin-width-decr", "chin/chin-width-incr"),
    "chin_height": ("chin/chin-height-decr", "chin/chin-height-incr"),
    "chin_forward": ("chin/chin-prominent-decr", "chin/chin-prominent-incr"),
    "jaw_width": ("chin/chin-bones-decr", "chin/chin-bones-incr"),
    "jaw_drop": ("chin/chin-jaw-drop-decr", "chin/chin-jaw-drop-incr"),
    "chin_cleft": ("chin/chin-cleft-decr", "chin/chin-cleft-incr"),
    "cheek_bones": ("cheek/?-cheek-bones-decr", "cheek/?-cheek-bones-incr"),
    "cheek_volume": ("cheek/?-cheek-volume-decr", "cheek/?-cheek-volume-incr"),
    "cheek_inner": ("cheek/?-cheek-inner-decr", "cheek/?-cheek-inner-incr"),
    "ear_size": ("ears/?-ear-scale-decr", "ears/?-ear-scale-incr"),
    "ear_wing": ("ears/?-ear-wing-decr", "ears/?-ear-wing-incr"),
    "ear_lobe": ("ears/?-ear-lobe-decr", "ears/?-ear-lobe-incr"),
    "neck_width": ("neck/neck-scale-horiz-decr", "neck/neck-scale-horiz-incr"),
    "neck_length": ("neck/neck-scale-vert-decr", "neck/neck-scale-vert-incr"),
    "double_chin": ("neck/neck-double-decr", "neck/neck-double-incr"),
}
HEAD_SHAPES = ("oval", "round", "rectangular", "square", "triangular", "invertedtriangular", "diamond")
# how far the random draw may go per axis (most at 1; a few are strong and are held back)
_AXIS_GAIN = {"head_width": .6, "head_height": .6, "head_depth": .6, "eye_spacing": .5, "eye_height": .5, "eye_size": .6,
              "mouth_height": .5, "neck_length": .5, "chin_cleft": .5, "double_chin": .4, "eye_bags": .6, "ear_wing": .7,
              "forehead_bulge": .6, "jaw_drop": .6, "eye_open": .5}


def face_from_seed(seed, strength=1.0):
    """The face parameters a seed stands for: {axis: -1..1, "head_shape": (name, weight)}."""
    rng = np.random.default_rng(int(seed) & 0xffffffff)
    out = {}
    for ax in sorted(FACE_AXES):
        v = float(np.clip(rng.normal(0.0, 0.45), -1, 1)) * _AXIS_GAIN.get(ax, 1.0) * strength
        out[ax] = round(v, 3)
    out["head_shape"] = (HEAD_SHAPES[int(rng.integers(len(HEAD_SHAPES)))], round(float(rng.uniform(0.25, 0.75)) * strength, 3))
    return out


def _face_targets(face):
    """[(absolute target path, weight)] of a face dict."""
    out = []
    for ax, v in face.items():
        if ax == "head_shape":
            name, w = v
            if w > 0.01:
                out.append((os.path.join(HERE, _T, "head/head-%s.target.gz" % name), float(w)))
            continue
        if ax not in FACE_AXES:
            raise KeyError("humankit: unknown face axis %r (hk.FACE_AXES lists them)" % ax)
        v = float(v)
        if abs(v) < 0.02:
            continue
        t = FACE_AXES[ax][1 if v > 0 else 0]
        for side in (("l", "r") if "?" in t else ("",)):
            out.append((os.path.join(HERE, _T, t.replace("?", side) + ".target.gz"), min(abs(v), 1.5)))
    return out


# ----------------------------------------------------------------------------------------------------------- make
SPEC_DEFAULTS = dict(
    sex="female",          # "female" | "male" | 0..1 (0 female, 1 male)
    age=30,                # years, 1..90 (children work: MakeHuman's child proportions)
    height=None,           # metres; None: the median for the age and sex
    weight=0.5,            # 0 thin .. 1 heavy
    muscle=0.5,            # 0 .. 1
    proportions=0.5,       # 0 uncommon .. 1 idealised
    bust=0.5,              # women: cup size 0..1
    ethnicity="caucasian", # "caucasian" | "asian" | "african" | {"caucasian": .5, "african": .5}
    skin=None,             # a name of hk.catalogue("skins"); None: chosen from sex, age, ethnicity
    skin_tone=1.0,         # multiplies the skin's albedo (0.6 darker .. 1.2 lighter)
    seed=None,             # None: derived from the name; fixes face, hair strands, everything random
    face=None,             # {axis: -1..1} of hk.FACE_AXES, laid over the face the seed gives
    face_strength=1.0,     # 0: the average face of the macro settings; 1: default variety
    eyes="brown",          # hk.catalogue("eye_colours")
    brows="strands",       # "strands" | a name of hk.catalogue("eyebrows") | None
    brow_colour=None,      # None: from the hair colour
    lashes="eyelashes01",  # a name of hk.catalogue("eyelashes") | None
    teeth="teeth_base",
    hair="short",          # style name | {"style":, "colour":, "length":, "part":, "grey":, "strands":} | {"mesh": name} | None
    beard=None,            # "stubble" | "short" | "full" | "moustache" | "goatee" | {"style":, "colour":, "length":}
    clothes=(),            # names of hk.catalogue("clothes") or {"asset": name, "colour":, "pattern":, ...} (see restyle)
    shoes=None,            # the same, one item
    expressions=True,      # load the 52 face units (ARKit names) as shape keys
    subdiv=1,              # render subdivision of body and clothes
    look=1,                # 1: the look frozen on 2026-12-24 13:45 PST (same name + spec = same person); higher: opt-in
)


def _norm_spec(name, spec):
    s = dict(SPEC_DEFAULTS)
    for k, v in (spec or {}).items():
        if k not in s:
            raise KeyError("humankit.make: unknown spec field %r; fields: %s" % (k, ", ".join(sorted(s))))
        s[k] = v
    sx = s["sex"]
    s["sex"] = {"female": 0.0, "f": 0.0, "woman": 0.0, "girl": 0.0, "male": 1.0, "m": 1.0, "man": 1.0, "boy": 1.0}.get(sx, sx)
    s["sex"] = float(s["sex"])
    if s["seed"] is None:
        s["seed"] = zlib.crc32(name.encode("utf-8"))
    e = s["ethnicity"]
    if isinstance(e, str):
        e = {e: 1.0}
    tot = sum(e.values()) or 1.0
    s["ethnicity"] = {k: float(e.get(k, 0.0)) / tot for k in ("asian", "caucasian", "african")}
    if s["height"] is None:
        s["height"] = _default_height(s["sex"], s["age"])
    if isinstance(s["hair"], str):
        s["hair"] = {"style": s["hair"]}
    if isinstance(s["beard"], str):
        s["beard"] = {"style": s["beard"]}
    return s


def _auto_skin(s):
    eth = max(s["ethnicity"], key=lambda k: s["ethnicity"][k])
    band = "young" if s["age"] < 40 else ("middleage" if s["age"] < 58 else "old")
    # children get the young female skin: the male pictures have a beard shadow painted in
    return "%s_%s_%s" % (band, eth, "female" if (s["sex"] < 0.5 or s["age"] < 14) else "male")


def _build_body(name, s, scale):
    S = _S
    macro = S["Target"].get_default_macro_info_dict()
    kid = float(np.clip((13.0 - s["age"]) / 6.0, 0.0, 1.0))       # children: slighter than MakeHuman's middle setting
    macro.update(gender=s["sex"], age=_age_param(s["age"]), muscle=float(s["muscle"]) * (1 - 0.45 * kid),
                 weight=float(s["weight"]) * (1 - 0.25 * kid),
                 proportions=float(s["proportions"]), height=0.5, cupsize=float(s["bust"]), firmness=0.5)
    macro["race"] = dict(s["ethnicity"])
    base = S["Human"].create_human(mask_helpers=True, detailed_helpers=True, extra_vertex_groups=True, feet_on_ground=True,
                                   scale=scale, macro_detail_dict=macro)
    base.name = name + ".body"
    child = float(np.clip((14.0 - s["age"]) / 8.0, 0.0, 1.0))
    face = face_from_seed(s["seed"], s["face_strength"] * (1.0 - 0.6 * child))
    if child > 0:          # a child's face: slim, small nose and jaw, no hump, large eyes; less of the random head shape
        for ax, v in (("cheek_volume", -0.1), ("nose_length", -0.35), ("nose_hump", -0.4), ("nose_depth", -0.2),
                      ("nose_width", -0.15), ("jaw_width", -0.5), ("chin_height", -0.2), ("chin_width", -0.3),
                      ("eye_size", 0.4), ("head_fat", -0.65), ("forehead_height", 0.2), ("mouth_width", -0.1),
                      ("double_chin", -0.5), ("neck_width", -0.35), ("mouth_corners", 0.9), ("lower_lip", -0.6),
                      ("upper_lip", -0.3)):
            face[ax] = round(float(np.clip(face.get(ax, 0.0) * 0.5 + v * child, -1, 1)), 3)
        face["head_shape"] = (face["head_shape"][0], round(face["head_shape"][1] * (1.0 - 0.7 * child), 3))
    face.update(s["face"] or {})
    for path, w in _face_targets(face):
        S["Target"].load_target(base, path, weight=w)
    S["Target"].bake_targets(base)
    return base, face


def make(name, spec=None):
    """Make one person; returns the armature object (bones of MakeHuman's default rig, rest pose: A-pose, facing -Y,
    feet on Z=0 at the object's origin). Deterministic for a given name and spec. See README.md for the fields."""
    t0 = time.time()
    boot()
    S = _S
    s = _norm_spec(name, spec)
    _RIGS.pop(name, None)                 # a new person of an old name starts without the old one's goals
    _GOALS.pop(name, None)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    # pass 1 at MakeHuman's own size, to measure; pass 2 at the size that gives the height asked for
    base, face = _build_body(name, s, 0.1)
    co = _np_co(base.data)
    body_w = _vgroups(base, ["body"])["body"] > 0.5
    h0 = co[body_w, 2].max() - co[body_w, 2].min()
    k = s["height"] / h0
    if abs(k - 1.0) > 0.002:
        me = base.data
        bpy.data.objects.remove(base)
        bpy.data.meshes.remove(me)
        base, face = _build_body(name, s, 0.1 * k)
    arm = S["Human"].add_builtin_rig(base, "default", import_weights=True)
    parts = {"body": base}
    scale = 0.1 * k

    def add(kind, mhclo, key):
        o = S["Human"].add_mhclo_asset(mhclo, base, asset_type=kind, subdiv_levels=0, material_type="MAKESKIN")
        parts[key] = o
        o["hk_mhclo"] = os.path.relpath(mhclo, HERE)
        return o

    eyes = add("Eyes", _asset("eyes", "high-poly"), "eyes")
    if s["teeth"]:
        add("Teeth", _asset("teeth", s["teeth"]), "teeth")
    add("Tongue", _asset("tongue", "tongue01"), "tongue")
    if s["lashes"]:
        add("Eyelashes", _asset("eyelashes", s["lashes"]), "lashes")
    if s["brows"] and s["brows"] != "strands":
        add("Eyebrows", _asset("eyebrows", s["brows"]), "brows")
    garments = []
    items = list(s["clothes"] or [])
    if s["shoes"]:
        items.append(s["shoes"])
    for it in items:
        it = {"asset": it} if isinstance(it, str) else dict(it)
        o = add("Clothes", _asset("clothes", it["asset"]), "clothes:" + it["asset"])
        _garment_material(o, _asset("clothes", it["asset"]))
        if s["subdiv"]:
            m = o.modifiers.new("Subdivision", "SUBSURF")
            m.levels = 0
            m.render_levels = int(s["subdiv"])
        garments.append((o, it))
    hair = s["hair"]
    if hair and hair.get("mesh"):
        add("Hair", _asset("hair", hair["mesh"]), "hair_mesh")
    # feet (or soles) on Z = 0
    low = 1e9
    for key, o in parts.items():
        c = _np_co(o.data)
        if key == "body":
            c = c[body_w]
        low = min(low, c[:, 2].min())
    T = Matrix.Translation((0, 0, -low))
    for o in parts.values():
        o.data.transform(T, shape_keys=True)
    arm.data.transform(T)
    arm.location = (0, 0, 0)
    if s["subdiv"]:
        m = base.modifiers.new("Subdivision", "SUBSURF")
        m.levels = 0
        m.render_levels = int(s["subdiv"])
    base.add_rest_position_attribute = True
    _surface_uv(base)
    # face units as shape keys
    if s["expressions"]:
        _load_face_units(base, scale, [parts[k_] for k_ in ("teeth", "tongue", "lashes", "brows") if k_ in parts])
    # strands: scalp hair, brows, beard
    rng_seed = int(s["seed"])
    hair_colour = (hair or {}).get("colour", "brown")
    if hair and not hair.get("mesh") and hair.get("style", "short") not in ("bald", "none"):
        parts["hair"] = _hair_object(name + ".hair", base, arm, hair, rng_seed, s)
    if s["brows"] == "strands":
        parts["brows"] = _brow_object(name + ".brows", base, arm, s["brow_colour"] or hair_colour, rng_seed + 1, s)
    if s["beard"]:
        bd = dict(s["beard"])
        bd.setdefault("colour", hair_colour)
        parts["beard"] = _beard_object(name + ".beard", base, arm, bd, rng_seed + 2, s)
    # names, collection, record
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    for key, o in parts.items():
        o.name = name + "." + key.replace("clothes:", "")
        o.data.name = o.name
    arm.name = name
    arm.data.name = name + ".rig"
    for o in [arm] + list(parts.values()):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    arm["hk_spec"] = json.dumps({k_: v for k_, v in s.items()}, default=str)
    arm["hk_face"] = json.dumps(face)
    arm["hk_parts"] = json.dumps({k_: o.name for k_, o in parts.items()})
    arm["hk_height"] = float(s["height"])
    arm["hk_version"] = VERSION
    arm.show_in_front = False
    arm.data.display_type = "STICK"
    for b in arm.pose.bones:
        b.rotation_mode = "QUATERNION"
    # materials
    skin = s["skin"] or _auto_skin(s)
    _skin_masks(base, arm, eyes, s, parts.get("hair"))
    _skin_materials(name, base, _mhmat(_asset("skins", skin, ".mhmat")), s, hair)
    _eye_materials(name, eyes, s["eyes"])
    for key in ("teeth", "tongue"):
        if key in parts:
            _mouth_material(parts[key], key)
    if "lashes" in parts:
        _lash_material(name, parts["lashes"], 0.5 if s["age"] < 14 else (0.6 if s["sex"] > 0.5 else 0.85))
    for o, it in garments:
        _cloth_setup(o, base, arm)
        if len(it) > 1:
            restyle(o, **{k_: v for k_, v in it.items() if k_ != "asset"})
    eyes.add_rest_position_attribute = True
    _S.setdefault("times", {})[name] = time.time() - t0
    _log(name, "made in %.1f s" % (time.time() - t0))
    return arm


def parts(arm):
    """{part: object} of a person: body, eyes, teeth, tongue, lashes, brows, hair, beard, clothes by asset name."""
    out = {}
    for k, n in json.loads(arm.get("hk_parts", "{}")).items():
        o = bpy.data.objects.get(n)
        if o is not None:
            out[k.replace("clothes:", "")] = o
    return out


def triangles(arm):
    """Render-time triangle count of a person's meshes (strands are curves and are counted apart): (triangles, strands)."""
    dg = bpy.context.evaluated_depsgraph_get()
    tris = strands = 0
    for o in parts(arm).values():
        if o.type == "MESH":
            sub = [m for m in o.modifiers if m.type == "SUBSURF"]
            old = [m.levels for m in sub]
            for m in sub:
                m.levels = m.render_levels
            dg.update()
            me = o.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            tris += len(me.loop_triangles)
            o.evaluated_get(dg).to_mesh_clear()
            for m, l in zip(sub, old):
                m.levels = l
        elif o.type == "CURVES":
            strands += len(o.data.curves)
    return tris, strands


# ------------------------------------------------------------------------------------------------------ materials
def _nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    return nt, nt.nodes, nt.links


def _image(path, colorspace="sRGB"):
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


_HAIR_RGB = {"black": (0.02, 0.015, 0.012), "dark_brown": (0.05, 0.03, 0.02), "brown": (0.10, 0.06, 0.035),
             "light_brown": (0.17, 0.11, 0.06), "dark_blond": (0.26, 0.18, 0.10), "blond": (0.40, 0.29, 0.16),
             "light_blond": (0.52, 0.42, 0.26), "platinum": (0.66, 0.58, 0.45), "auburn": (0.16, 0.06, 0.03),
             "red": (0.28, 0.09, 0.035), "ginger": (0.40, 0.16, 0.06), "grey": (0.42, 0.42, 0.43), "white": (0.75, 0.75, 0.75)}


def _skin_masks(base, arm, eyes, s, hair_obj):
    """Per-vertex maps the skin shader reads (two float colour attributes on the body):
    hk_mask1 = (oil: forehead, nose, chin; red: cheeks, nose tip, ears, knuckles, elbows, knees; wet: lid rims; scalp)
    hk_mask2 = (crease: finger joints; coordinate along the finger; distance to the nearest tendon; wrinkle zone)."""
    me = base.data
    co = _np_co(me)
    n = len(co)
    a = np.empty(n * 3, np.float32)
    me.vertex_normals.foreach_get("vector", a)
    nrm = a.reshape(n, 3).astype(np.float64)
    B = arm.data.bones

    def Hd(b):
        return np.array(B[b].head_local)
    rig = _rig(arm)
    names = [x for S in "LR" for nm in _FINGERS for x in rig.fingers[S][nm]] + ["wrist.L", "wrist.R"] + \
            [b.name for b in B if b.name.startswith("metacarpal")]
    g = _vgroups(base, ["lips", "ears", "body"] + names)
    body = g["body"] > 0.5
    eL, eR = Hd("eye.L"), Hd("eye.R")
    E = (eL + eR) / 2
    k = abs(eL[0]) / 0.0293

    def blob(c, sig):
        d = co - np.asarray(c, np.float64)
        return np.exp(-(d * d).sum(1) / (2 * sig * sig))
    lips = co[g["lips"] > 0.5]
    lip_top, lip_bot, mouth = lips[:, 2].max(), lips[:, 2].min(), lips.mean(0)
    mid = body & (np.abs(co[:, 0]) < 0.004 * k) & (co[:, 2] > lip_top) & (co[:, 2] < E[2])
    i = np.where(mid)[0]
    tip = co[i[np.argmin(co[i, 1])]] if len(i) else E + np.array([0, -0.03, -0.035]) * k
    chin = np.array([0.0, mouth[1] + 0.004 * k, lip_bot - 0.028 * k])
    front = (co[:, 1] < E[1] + 0.06 * k) & (co[:, 2] > chin[2] - 0.03 * k) & body
    oil = (blob(tip + np.array([0, 0.008, 0.006]) * k, 0.016 * k) + 0.8 * blob(E + np.array([0, -0.012, 0.05]) * k, 0.034 * k)
           + 0.5 * blob(chin, 0.016 * k)) * front
    cz = E[2] - 0.036 * k
    cheeks = np.exp(-((np.abs(co[:, 0]) - (abs(eL[0]) + 0.012 * k)) ** 2 + (co[:, 2] - cz) ** 2) / (2 * (0.02 * k) ** 2)) * front
    child = float(np.clip((14.0 - s["age"]) / 8.0, 0.0, 1.0))
    red = (0.5 + 0.35 * child) * cheeks + 0.6 * blob(tip, 0.013 * k) * front + 0.75 * (g["ears"] > 0.5) + 0.25 * blob(chin, 0.016 * k) * front
    size = rig.hand["L"]["size"] / 0.095
    for S in "LR":
        red = red + 0.3 * blob(Hd("lowerarm01." + S) + np.array([0, 0.03, 0]) * size, 0.035 * size) \
                  + 0.25 * blob(Hd("lowerleg01." + S) + np.array([0, -0.05, 0]) * size, 0.045 * size)
    # lid rims: skin within a few millimetres of the eyeballs
    wet = np.zeros(n)
    ev = _np_co(eyes.data)
    for c in (eL, eR):
        near = np.where(body & (np.linalg.norm(co - c, axis=1) < 0.024 * k))[0]
        es = ev[np.linalg.norm(ev - c, axis=1) < 0.02 * k]
        if len(near) and len(es):
            d = np.sqrt(((co[near][:, None, :] - es[None]) ** 2).sum(-1)).min(1)
            wet[near] = _smooth(0.0042 * k, 0.0016 * k, d)
    # scalp under the hair: darkened towards the hair's colour, so that no bare skin shines through
    scalp = np.zeros(n)
    at = me.attributes.get("hk_scalp")
    if at is not None:
        a = np.empty(n, np.float32)
        at.data.foreach_get("value", a)
        scalp = a.astype(np.float64)
    # hands: creases at the finger joints, tendons on the back of the hand
    crease = np.zeros(n)
    fs = np.zeros(n)
    tu = np.full(n, 1.0)
    for S in "LR":
        H = rig.hand[S]
        hs = H["size"] / 0.095
        dors_hand = -np.array(H["pn0"])
        for nm in _FINGERS:
            bones = rig.fingers[S][nm]
            sel = np.zeros(n, bool)
            for b in bones:
                sel |= g[b] > 0.15
            if not sel.any():
                continue
            d0 = np.array(rig.tail[bones[2]]) - np.array(rig.head[bones[0]])
            dirn = d0 / np.linalg.norm(d0)
            dors = np.array(H["dorsal"].get(nm, Vector(dors_hand)))
            side = 0.4 + 0.6 * _smooth(-0.2, 0.4, nrm[sel] @ dors)
            c = np.zeros(sel.sum())
            for j, b in enumerate(bones):
                along = (co[sel] - np.array(rig.head[b])) @ dirn
                c = np.maximum(c, (0.7 if j == 0 else 1.0) * np.exp(-along ** 2 / (2 * (0.0042 * hs) ** 2)))
            crease[sel] = np.maximum(crease[sel], c * side)
            fs[sel] = co[sel] @ dirn
        back = (g["wrist." + S] > 0.3)
        for b in B:
            if b.name.startswith("metacarpal") and b.name.endswith("." + S):
                back |= g[b.name] > 0.3
        back &= (nrm @ dors_hand) > 0.15
        if back.any():
            W0 = np.array(H["W0"])
            P = co[back]
            best = np.full(len(P), 1.0)
            for nm in _FINGERS[1:]:
                K = np.array(H["K"][nm])
                A0 = W0 + (K - W0) * 0.12
                d = A0 - K
                L2 = float(d @ d)
                t = np.clip(((P - K) @ d) / L2, 0.0, 1.0)
                dist = np.linalg.norm(P - (K + t[:, None] * d), axis=1)
                fade = np.maximum((1 - t) ** 0.6 * _smooth(0.0, 0.1, t), 0.06)
                best = np.minimum(best, dist / fade)
            tu[back] = best
    old = float(np.clip((s["age"] - 32.0) / 40.0, 0.0, 1.0))
    wr = (0.8 * blob(E + np.array([0, -0.012, 0.05]) * k, 0.034 * k)
          + np.exp(-((np.abs(co[:, 0]) - (abs(eL[0]) + 0.021 * k)) ** 2 + (co[:, 2] - E[2]) ** 2) / (2 * (0.012 * k) ** 2))
          + 0.6 * cheeks + 0.35) * front * old
    for nm, cols in (("hk_mask1", (oil, red, wet, scalp)), ("hk_mask2", (crease, fs, tu, wr))):
        at = me.color_attributes.get(nm) or me.color_attributes.new(nm, "FLOAT_COLOR", "POINT")
        arr = np.stack([np.clip(c, 0.0, 4.0) for c in cols], 1).astype(np.float32)
        at.data.foreach_set("color", arr.ravel())


def _skin_material(mname, tex, kind="skin", tone=1.0, age=30.0, sex=0.0, hair_rgb=(0.1, 0.06, 0.035)):
    """Skin for close shots: the pack's picture as colour; subsurface scattering (random walk, skin radii); pores,
    fine relief, knuckle creases, tendons and age wrinkles as bump; oilier forehead, nose and chin; redder cheeks,
    nose, ears and knuckles; wet lid rims; lips and nails as their own materials (kind)."""
    mat = bpy.data.materials.new(mname)
    nt, N, L = _nodes(mat)

    def val(x):
        return x if hasattr(x, "is_linked") else None

    def M(op, a, b=None, c=None, clamp=False):
        m = N.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if hasattr(x, "is_linked"):
                L.new(x, m.inputs[i])
            else:
                m.inputs[i].default_value = float(x)
        return m.outputs[0]

    def mixc(blend, fac, c1, c2):
        m = N.new("ShaderNodeMixRGB")
        m.blend_type = blend
        for nm_, x in (("Fac", fac), ("Color1", c1), ("Color2", c2)):
            if hasattr(x, "is_linked"):
                L.new(x, m.inputs[nm_])
            elif nm_ == "Fac":
                m.inputs[nm_].default_value = float(x)
            else:
                m.inputs[nm_].default_value = tuple(x) + (1.0,) if len(x) == 3 else tuple(x)
        return m.outputs["Color"]

    def noise(scale, detail=3.0, vec=None, sc3=None):
        t = N.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
        v = vec or rest
        if sc3:
            mp = N.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = sc3
            L.new(v, mp.inputs["Vector"])
            v = mp.outputs["Vector"]
        L.new(v, t.inputs["Vector"])
        return t.outputs["Fac"]

    def bump(height, strength, distance, normal=None, invert=False):
        b = N.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        b.invert = invert
        L.new(height, b.inputs["Height"])
        if normal is not None:
            L.new(normal, b.inputs["Normal"])
        return b.outputs["Normal"]
    out = N.new("ShaderNodeOutputMaterial")
    p = N.new("ShaderNodeBsdfPrincipled")
    uv = N.new("ShaderNodeUVMap")
    img = N.new("ShaderNodeTexImage")
    img.image = _image(tex)
    L.new(uv.outputs["UV"], img.inputs["Vector"])
    ra = N.new("ShaderNodeAttribute")
    ra.attribute_name = "rest_position"
    rest = ra.outputs["Vector"]
    a1 = N.new("ShaderNodeAttribute")
    a1.attribute_name = "hk_mask1"
    s1 = N.new("ShaderNodeSeparateColor")
    L.new(a1.outputs["Color"], s1.inputs["Color"])
    oil, red, wet, scalp = s1.outputs[0], s1.outputs[1], s1.outputs[2], a1.outputs["Alpha"]
    a2 = N.new("ShaderNodeAttribute")
    a2.attribute_name = "hk_mask2"
    s2 = N.new("ShaderNodeSeparateColor")
    L.new(a2.outputs["Color"], s2.inputs["Color"])
    crease, fs, tu, wr = s2.outputs[0], s2.outputs[1], s2.outputs[2], a2.outputs["Alpha"]
    old = float(np.clip((age - 32.0) / 40.0, 0.0, 1.0))
    # colour
    hs = N.new("ShaderNodeHueSaturation")
    hs.label = "hk_tone"
    hs.inputs["Value"].default_value = tone * 0.93
    hs.inputs["Saturation"].default_value = 1.1 + max(0.0, 0.95 - tone) * 0.5
    L.new(img.outputs["Color"], hs.inputs["Color"])
    col = mixc("MULTIPLY", M("MULTIPLY", red, 0.5, clamp=True), hs.outputs["Color"], (1.0, 0.70, 0.66))
    var = N.new("ShaderNodeHueSaturation")
    L.new(col, var.inputs["Color"])
    L.new(M("MULTIPLY_ADD", noise(520.0, 3.0), 0.12, 0.94), var.inputs["Value"])
    col = var.outputs["Color"]
    rough, gloss, sss, bstr = 0.48, 0.0, 1.0, 1.0 + 0.5 * old
    if kind == "lips":
        col = mixc("MULTIPLY", 0.55 if sex < 0.5 else 0.3, col, (0.86, 0.50, 0.50))
        rough, gloss, bstr = 0.30, 0.12, 0.5
    elif kind == "nails":
        col = mixc("MULTIPLY", 0.35, col, (1.0, 0.86, 0.84))
        rough, gloss, bstr = 0.22, 0.5, 0.1
    else:
        col = mixc("MIX", M("MULTIPLY", scalp, 0.8, clamp=True), col, tuple(0.5 * x for x in hair_rgb))
    L.new(col, p.inputs["Base Color"])
    p.subsurface_method = "RANDOM_WALK_SKIN"
    p.inputs["Subsurface Weight"].default_value = sss
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.3, 0.15)
    L.new(M("MULTIPLY_ADD", M("SUBTRACT", red, 0.55, clamp=True), 0.012, 0.0021), p.inputs["Subsurface Scale"])
    p.inputs["Subsurface Anisotropy"].default_value = 0.8
    p.inputs["IOR"].default_value = 1.4
    # roughness: fine variation, oil, wet lid rims
    r = M("MULTIPLY_ADD", noise(1100.0, 4.0), 0.16, rough - 0.08)
    r = M("SUBTRACT", r, M("MULTIPLY", oil, 0.13))
    r = M("SUBTRACT", r, M("MULTIPLY", wet, 0.3))
    r = M("MAXIMUM", r, 0.1)
    L.new(r, p.inputs["Roughness"])
    L.new(M("ADD", M("MULTIPLY_ADD", oil, 0.1, gloss), M("MULTIPLY", wet, 0.6), clamp=True), p.inputs["Coat Weight"])
    p.inputs["Coat Roughness"].default_value = 0.3 if kind == "skin" else 0.12
    # bump: pores, fine relief, the picture's own relief, joints, tendons, age
    pore = N.new("ShaderNodeTexVoronoi")
    pore.inputs["Scale"].default_value = 2300.0
    L.new(rest, pore.inputs["Vector"])
    nrm_ = bump(pore.outputs["Distance"], 0.7 * bstr, 0.00028, invert=True)
    nrm_ = bump(noise(420.0, 4.0), 0.35 * bstr, 0.0005, nrm_)
    lum = N.new("ShaderNodeRGBToBW")
    L.new(img.outputs["Color"], lum.inputs["Color"])
    nrm_ = bump(lum.outputs["Val"], 0.4 * bstr, 0.0007, nrm_)
    if kind == "skin":
        stripes = M("SINE", M("MULTIPLY", fs, 2 * math.pi / 0.0015))
        nrm_ = bump(M("MULTIPLY", crease, M("MULTIPLY_ADD", stripes, 0.5, 0.5)), 1.0, 0.0005, nrm_, invert=True)
        t2 = M("DIVIDE", tu, 0.0030)
        ridge = M("POWER", 2.718281828, M("MULTIPLY", M("MULTIPLY", t2, t2), -1.0))
        nrm_ = bump(ridge, 0.8, 0.0011 * (1.0 + 0.6 * old), nrm_)
        lines = noise(1.0, 2.0, sc3=(170.0, 170.0, 950.0))
        nrm_ = bump(M("MULTIPLY", wr, lines), 1.0, 0.0009, nrm_)
    elif kind == "lips":
        sx_ = N.new("ShaderNodeSeparateXYZ")
        L.new(rest, sx_.inputs["Vector"])
        nrm_ = bump(M("SINE", M("MULTIPLY", sx_.outputs["X"], 2 * math.pi / 0.0011)), 0.5, 0.00028, nrm_)
    L.new(nrm_, p.inputs["Normal"])
    L.new(p.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _skin_materials(name, base, mh, s, hair=None):
    tex = mh.get("diffuseTexture")
    if not tex or not os.path.exists(tex):
        raise IOError("humankit: skin texture missing: %r" % tex)
    me = base.data
    me.materials.clear()
    hc = (hair or {}).get("colour") or (s.get("beard") or {}).get("colour") or "brown"
    if (hair or {}).get("style") in ("bald", "none") and (s.get("beard") or {}).get("colour"):
        hc = s["beard"]["colour"]
    rgb = _HAIR_RGB.get(hc, (0.1, 0.06, 0.035)) if isinstance(hc, str) else tuple(hc)[:3]
    gr = float((hair or {}).get("grey", 0.0) or 0.0)
    rgb = tuple(c * (1 - gr) + 0.55 * gr for c in rgb)
    kw = dict(tone=s["skin_tone"], age=float(s["age"]), sex=s["sex"], hair_rgb=rgb)
    mats = [_skin_material(name + ".skin", tex, "skin", **kw), _skin_material(name + ".lips", tex, "lips", **kw),
            _skin_material(name + ".nails", tex, "nails", **kw)]
    for m in mats:
        me.materials.append(m)
    g = _vgroups(base, ["lips", "fingernails", "toenails"])
    lips = g["lips"] > 0.5
    nails = (g["fingernails"] > 0.5) | (g["toenails"] > 0.5)
    for p in me.polygons:
        vs = p.vertices
        if all(lips[v] for v in vs):
            p.material_index = 1
        elif all(nails[v] for v in vs):
            p.material_index = 2
        else:
            p.material_index = 0


def _eye_materials(name, eyes, colour):
    """The eye proxy has an inner ball (iris and sclera picture) and an outer shell with the corneal bulge: the shell
    is a clear, wet, refracting layer with a strong highlight; shadow rays pass it so that the iris is lit; the top
    of the ball is darkened as under the upper lid."""
    mh = _mhmat(os.path.join(DATA, "eyes", "materials", colour + ".mhmat"))
    me = eyes.data
    me.materials.clear()
    co = _np_co(me)
    ball = bpy.data.materials.new(name + ".eyeball")
    nt, N, L = _nodes(ball)
    out = N.new("ShaderNodeOutputMaterial")
    p = N.new("ShaderNodeBsdfPrincipled")
    img = N.new("ShaderNodeTexImage")
    img.image = _image(mh["diffuseTexture"])
    hs = N.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = 0.75 if "brown" in colour else 0.9
    hs.inputs["Value"].default_value = 0.62 if "brown" in colour else 1.0
    L.new(img.outputs["Color"], hs.inputs["Color"])
    ra = N.new("ShaderNodeAttribute")
    ra.attribute_name = "rest_position"
    sz = N.new("ShaderNodeSeparateXYZ")
    L.new(ra.outputs["Vector"], sz.inputs["Vector"])
    zc, rad = float(co[:, 2].mean()), float(co[:, 2].max() - co[:, 2].min()) / 2
    mr = N.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = zc + 0.15 * rad
    mr.inputs["From Max"].default_value = zc + 0.75 * rad
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.4
    L.new(sz.outputs["Z"], mr.inputs["Value"])
    sh = N.new("ShaderNodeMixRGB")
    sh.blend_type = "MULTIPLY"
    sh.inputs["Fac"].default_value = 1.0
    L.new(hs.outputs["Color"], sh.inputs["Color1"])
    L.new(mr.outputs["Result"], sh.inputs["Color2"])
    L.new(sh.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.45
    p.inputs["Specular IOR Level"].default_value = 0.1
    p.subsurface_method = "RANDOM_WALK"
    p.inputs["Subsurface Weight"].default_value = 0.08
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.7, 0.6)
    p.inputs["Subsurface Scale"].default_value = 0.0006
    L.new(p.outputs["BSDF"], out.inputs["Surface"])
    cornea = bpy.data.materials.new(name + ".cornea")
    nt, N, L = _nodes(cornea)
    out = N.new("ShaderNodeOutputMaterial")
    g = N.new("ShaderNodeBsdfPrincipled")
    g.inputs["Base Color"].default_value = (1, 1, 1, 1)
    g.inputs["Transmission Weight"].default_value = 1.0
    g.inputs["Roughness"].default_value = 0.0
    g.inputs["IOR"].default_value = 1.376
    g.inputs["Specular IOR Level"].default_value = 0.5
    tr = N.new("ShaderNodeBsdfTransparent")
    lp = N.new("ShaderNodeLightPath")
    mx = N.new("ShaderNodeMixShader")
    L.new(lp.outputs["Is Shadow Ray"], mx.inputs["Fac"])
    L.new(g.outputs["BSDF"], mx.inputs[1])
    L.new(tr.outputs["BSDF"], mx.inputs[2])
    L.new(mx.outputs["Shader"], out.inputs["Surface"])
    me.materials.append(ball)
    me.materials.append(cornea)
    comp = _components(me)
    front = {}
    for c in comp:
        side = co[c, 0].mean() > 0
        y = co[c, 1].min()
        if side not in front or y < front[side][0]:
            front[side] = (y, c)
    shell = np.zeros(len(co), bool)
    for _, c in front.values():
        shell[c] = True
    for p_ in me.polygons:
        p_.material_index = 1 if shell[p_.vertices[0]] else 0
        p_.use_smooth = True
    m = eyes.modifiers.new("Subdivision", "SUBSURF")
    m.levels = 0
    m.render_levels = 1


def _components(me):
    """Loose parts of a mesh: list of vertex index arrays."""
    n = len(me.vertices)
    parent = np.arange(n)
    ne = len(me.edges)
    ev = np.empty(ne * 2, np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(ne, 2)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b in ev:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = np.array([find(i) for i in range(n)])
    return [np.where(roots == r)[0] for r in np.unique(roots)]


def _lash_material(name, obj, opacity=0.8, colour=(0.015, 0.011, 0.009)):
    """Lashes: the proxy's picture as opacity on a dark hair-like surface; they cast no shadow on the eye."""
    old = obj.data.materials[0] if obj.data.materials else None
    img = None
    if old is not None and old.node_tree:
        img = next((n.image for n in old.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image), None)
    if img is None:
        return
    mat = bpy.data.materials.new(name + ".lashes")
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = tuple(colour) + (1,)
    p.inputs["Roughness"].default_value = 0.45
    t = N.new("ShaderNodeTexImage")
    t.image = img
    m = N.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    m.name = "hk_opacity"
    m.inputs[1].default_value = opacity
    L.new(t.outputs["Alpha"], m.inputs[0])
    L.new(m.outputs[0], p.inputs["Alpha"])
    L.new(p.outputs["BSDF"], out.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.visible_shadow = False


def _mouth_material(obj, key):
    """Teeth and tongue: MPFB's picture on a glossy, slightly translucent surface."""
    mat = obj.data.materials[0] if obj.data.materials else None
    if mat is None or not mat.node_tree:
        return
    p = next((n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if p is None:
        return
    p.inputs["Roughness"].default_value = 0.22 if key == "teeth" else 0.3
    if key == "teeth" and p.inputs["Base Color"].links and not mat.node_tree.nodes.get("hk_white"):
        hs = mat.node_tree.nodes.new("ShaderNodeHueSaturation")
        hs.name = "hk_white"
        hs.inputs["Saturation"].default_value = 0.8
        hs.inputs["Value"].default_value = 1.45
        srcs = p.inputs["Base Color"].links[0].from_socket
        mat.node_tree.links.new(srcs, hs.inputs["Color"])
        mat.node_tree.links.new(hs.outputs["Color"], p.inputs["Base Color"])
    p.subsurface_method = "RANDOM_WALK"
    p.inputs["Subsurface Weight"].default_value = 0.3
    p.inputs["Subsurface Radius"].default_value = (0.8, 0.6, 0.45) if key == "teeth" else (1.0, 0.3, 0.2)
    p.inputs["Subsurface Scale"].default_value = 0.002
    p.inputs["Coat Weight"].default_value = 0.4
    p.inputs["Coat Roughness"].default_value = 0.05


# ---------------------------------------------------------------------------------------------------------- cloth
PATTERNS = ("plain", "stripes", "checks", "gingham", "dots", "floral", "denim", "knit")


def _cloth_setup(obj, base, arm):
    """Add the metric pattern UV map 'hk_metric' (u around the limb or trunk, v along it, both in metres; its seams run
    down the back and where sleeves and legs join), a part id per loose part ('hk_part': 0 upper, 1 lower) and weave
    bump + sheen to MPFB's material."""
    me = obj.data
    co = _np_co(me)
    n = len(co)
    bones = arm.data.bones

    def head(b):
        return np.array(bones[b].head_local)
    axes = {"trunk": (np.array([0.0, float(head("spine03")[1]), 0.0]), np.array([0.0, 0.0, 1.0]))}
    for sd in ("L", "R"):
        h, t = head("upperarm01." + sd), head("wrist." + sd)
        axes["arm" + sd] = (h, _unit(t - h))
        h, t = head("upperleg01." + sd), head("foot." + sd)
        axes["leg" + sd] = (h, _unit(t - h))
    keys = list(axes)
    W = _vgroups(obj, [g.name for g in obj.vertex_groups])
    score = np.zeros((n, len(keys)), np.float32)
    for gname, w in W.items():
        b = gname.lower()
        sd = "L" if gname.endswith(".L") else ("R" if gname.endswith(".R") else "")
        if sd and b.startswith(("upperarm", "lowerarm", "wrist", "finger", "metacarpal")):
            score[:, keys.index("arm" + sd)] += w
        elif sd and b.startswith(("upperleg", "lowerleg", "foot", "toe")):
            score[:, keys.index("leg" + sd)] += w
        else:
            score[:, 0] += w
    # a skirt or a dress has cloth between the legs: everything below the waist then keeps the trunk's frame
    hip_z = float(head("upperleg01.L")[2])
    size = float(head("neck01")[2]) / 1.45
    between = (np.abs(co[:, 0]) < 0.012 * size) & (co[:, 2] < hip_z - 0.2 * size)
    if between.any():
        score[:, keys.index("legL")] = 0
        score[:, keys.index("legR")] = 0
        score[:, 0] += 1e-3
    npoly = len(me.polygons)
    nl = len(me.loops)
    lv = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", lv)
    ls = np.empty(npoly, np.int32)
    lt = np.empty(npoly, np.int32)
    me.polygons.foreach_get("loop_start", ls)
    me.polygons.foreach_get("loop_total", lt)
    poly_of_loop = np.repeat(np.arange(npoly), lt)
    fscore = np.zeros((npoly, len(keys)), np.float32)
    np.add.at(fscore, poly_of_loop, score[lv])
    fframe = np.argmax(fscore, 1)
    lframe = fframe[poly_of_loop]
    ang = np.zeros(nl)
    rad = np.zeros(nl)
    vv = np.zeros(nl)
    front = np.array([0.0, -1.0, 0.0])
    for i, k_ in enumerate(keys):
        sel = lframe == i
        if not sel.any():
            continue
        o, ax = axes[k_]
        d = co[lv[sel]] - o
        v = d @ ax
        r = d - np.outer(v, ax)
        e1 = _unit(front - ax * (front @ ax))
        e2 = np.cross(ax, e1)
        ang[sel] = np.arctan2(r @ e2, r @ e1)            # 0 at the front, +-pi at the back
        rad[sel] = np.linalg.norm(r, axis=1)
        vv[sel] = v
    first = ang[ls[poly_of_loop]]
    ang = ang - 2 * math.pi * np.round((ang - first) / (2 * math.pi))
    flat = np.stack([ang * rad, vv], 1).astype(np.float32).ravel()
    uvl = me.uv_layers.new(name="hk_metric")
    if hasattr(uvl, "uv"):
        uvl.uv.foreach_set("vector", flat)
    else:
        uvl.data.foreach_set("uv", flat)
    part = np.zeros(n, np.float32)
    waist_z = float(head("spine05")[2])
    for c in _components(me):
        if co[c, 2].mean() < waist_z:
            part[c] = 1.0
    pa = me.attributes.new("hk_part", "FLOAT", "POINT")
    pa.data.foreach_set("value", part)
    mat = obj.data.materials[0] if obj.data.materials else None
    if mat is not None and mat.node_tree:
        _cloth_patch(mat)


def _principled(mat):
    return next((n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)


def _garment_material(o, mhclo):
    """MPFB leaves a garment without a material when its .mhclo names none, and with empty picture nodes when the
    .mhmat names pictures its pack does not ship: the first gets a plain material from the folder's .mhmat, the
    second are cut out (no pink, no black)."""
    me = o.data
    mat = me.materials[0] if me.materials else None
    if mat is None or not mat.use_nodes or _principled(mat) is None:
        folder = os.path.dirname(mhclo)
        cands = sorted(f for f in os.listdir(folder) if f.endswith(".mhmat"))
        mh = _mhmat(os.path.join(folder, cands[0])) if cands else {}
        mat = bpy.data.materials.new(o.name)
        nt, N, L = _nodes(mat)
        out = N.new("ShaderNodeOutputMaterial")
        p = N.new("ShaderNodeBsdfPrincipled")
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
        tex = mh.get("diffuseTexture")
        if tex and os.path.exists(tex):
            img = N.new("ShaderNodeTexImage")
            img.image = _image(tex)
            L.new(img.outputs["Color"], p.inputs["Base Color"])
        else:
            p.inputs["Base Color"].default_value = (0.5, 0.5, 0.5, 1.0)
        p.inputs["Roughness"].default_value = 0.8
        me.materials.clear()
        me.materials.append(mat)
        for poly in me.polygons:
            poly.material_index = 0
    for n in list(mat.node_tree.nodes):
        if n.bl_idname == "ShaderNodeTexImage":
            im = n.image
            if im is None or (im.source == "FILE" and not im.packed_file and not os.path.exists(bpy.path.abspath(im.filepath))):
                mat.node_tree.nodes.remove(n)


def _cloth_patch(mat, weave=0.0006, strength=0.35):
    """Weave-level bump (threads of `weave` metres) and fabric sheen on MPFB's garment material; keeps its textures."""
    nt = mat.node_tree
    N, L = nt.nodes, nt.links
    p = _principled(mat)
    if p is None or nt.nodes.get("hk_weave"):
        return
    uv = N.new("ShaderNodeUVMap")
    uv.uv_map = "hk_metric"
    uv.name = "hk_uv"
    mp = N.new("ShaderNodeMapping")
    mp.name = "hk_weave_map"
    mp.inputs["Scale"].default_value = (1.0 / weave, 1.0 / weave, 1.0)
    L.new(uv.outputs["UV"], mp.inputs["Vector"])
    w1 = N.new("ShaderNodeTexWave")
    w1.name = "hk_weave"
    w1.wave_type = "BANDS"
    w1.bands_direction = "X"
    w1.inputs["Scale"].default_value = 1.0
    w1.inputs["Distortion"].default_value = 0.6
    w1.inputs["Detail"].default_value = 1.0
    w2 = N.new("ShaderNodeTexWave")
    w2.wave_type = "BANDS"
    w2.bands_direction = "Y"
    w2.inputs["Scale"].default_value = 1.0
    w2.inputs["Distortion"].default_value = 0.6
    w2.inputs["Detail"].default_value = 1.0
    L.new(mp.outputs["Vector"], w1.inputs["Vector"])
    L.new(mp.outputs["Vector"], w2.inputs["Vector"])
    mx = N.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    L.new(w1.outputs["Fac"], mx.inputs[0])
    L.new(w2.outputs["Fac"], mx.inputs[1])
    b = N.new("ShaderNodeBump")
    b.name = "hk_weave_bump"
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = weave * 0.35
    L.new(mx.outputs["Value"], b.inputs["Height"])
    if p.inputs["Normal"].links:
        L.new(p.inputs["Normal"].links[0].from_socket, b.inputs["Normal"])
    L.new(b.outputs["Normal"], p.inputs["Normal"])
    p.inputs["Roughness"].default_value = max(p.inputs["Roughness"].default_value, 0.75)
    p.inputs["Sheen Weight"].default_value = 0.35
    p.inputs["Sheen Roughness"].default_value = 0.5
    p.inputs["Specular IOR Level"].default_value = 0.3


def _rgb(c):
    if isinstance(c, str):
        c = NAMED_COLOURS[c]
    c = tuple(float(x) for x in c)
    return (c[0], c[1], c[2], 1.0)


NAMED_COLOURS = {  # linear RGB albedo
    "white": (0.80, 0.80, 0.78), "cream": (0.78, 0.70, 0.52), "black": (0.02, 0.02, 0.022), "grey": (0.25, 0.25, 0.26),
    "charcoal": (0.06, 0.065, 0.07), "red": (0.50, 0.04, 0.035), "dark_red": (0.22, 0.02, 0.02), "blue": (0.05, 0.14, 0.42),
    "navy": (0.015, 0.03, 0.10), "light_blue": (0.30, 0.47, 0.70), "sky": (0.40, 0.58, 0.78), "green": (0.06, 0.26, 0.10),
    "dark_green": (0.025, 0.11, 0.05), "olive": (0.16, 0.17, 0.05), "yellow": (0.75, 0.55, 0.06), "mustard": (0.50, 0.33, 0.04),
    "orange": (0.70, 0.22, 0.03), "brown": (0.16, 0.08, 0.035), "tan": (0.45, 0.32, 0.18), "beige": (0.62, 0.52, 0.38),
    "pink": (0.72, 0.36, 0.42), "purple": (0.20, 0.07, 0.30), "denim": (0.06, 0.12, 0.26), "khaki": (0.42, 0.37, 0.22),
    "teal": (0.03, 0.25, 0.26), "burgundy": (0.20, 0.02, 0.05),
}


def restyle(garment, colour=None, pattern=None, colour2=None, scale=None, part=None, keep_shading=0.4, roughness=None,
            weave=None, sheen=None, angle=0.0):
    """Recolour or re-pattern a garment (an object of hk.parts(arm), or (arm, "asset name")).

    colour, colour2: a name of hk.NAMED_COLOURS or linear (r, g, b). pattern: one of hk.PATTERNS. scale: size of one
    repeat in metres (stripe pair, check, dot spacing). part: None for the whole mesh, 0 for the upper loose part
    (shirt of a suit), 1 for the lower one (trousers, skirt). keep_shading: how much of the folds painted into the
    asset's picture stays (0..1). weave: thread size in metres. Calls add up: restyle(part=0), then restyle(part=1)."""
    if isinstance(garment, tuple):
        garment = parts(garment[0])[garment[1]]
    mat = garment.data.materials[0]
    nt = mat.node_tree
    N, L = nt.nodes, nt.links
    p = _principled(mat)
    if p is None:
        raise ValueError("humankit.restyle: %s has no Principled material" % garment.name)
    if not garment.data.uv_layers.get("hk_metric"):
        raise ValueError("humankit.restyle: %s was not made by hk.make" % garment.name)
    pattern = pattern or "plain"
    if pattern not in PATTERNS:
        raise KeyError("humankit.restyle: pattern %r; known: %s" % (pattern, ", ".join(PATTERNS)))
    c1 = _rgb(colour if colour is not None else "white")
    c2 = _rgb(colour2 if colour2 is not None else "cream")
    src = p.inputs["Base Color"].links[0].from_socket if p.inputs["Base Color"].links else None
    uv = N.new("ShaderNodeUVMap")
    uv.uv_map = "hk_metric"
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(angle))
    L.new(uv.outputs["UV"], mp.inputs["Vector"])
    sc = scale

    def mixc(fac_socket):
        m = N.new("ShaderNodeMixRGB")
        m.inputs["Color1"].default_value = c1
        m.inputs["Color2"].default_value = c2
        L.new(fac_socket, m.inputs["Fac"])
        return m.outputs["Color"]

    def sep():
        s_ = N.new("ShaderNodeSeparateXYZ")
        L.new(mp.outputs["Vector"], s_.inputs["Vector"])
        return s_

    def band(sock, period, duty=0.5):
        m1 = N.new("ShaderNodeMath"); m1.operation = "DIVIDE"; m1.inputs[1].default_value = period
        L.new(sock, m1.inputs[0])
        m2 = N.new("ShaderNodeMath"); m2.operation = "FRACT"
        L.new(m1.outputs[0], m2.inputs[0])
        m3 = N.new("ShaderNodeMath"); m3.operation = "GREATER_THAN"; m3.inputs[1].default_value = duty
        L.new(m2.outputs[0], m3.inputs[0])
        return m3.outputs[0]

    if pattern == "plain":
        rgb = N.new("ShaderNodeRGB"); rgb.outputs[0].default_value = c1
        col = rgb.outputs[0]
    elif pattern == "stripes":                   # bands across the limb or trunk (rings); angle=90 for lengthwise
        col = mixc(band(sep().outputs["Y"], sc or 0.04))
    elif pattern in ("checks", "gingham"):
        s_ = sep()
        per = sc or (0.03 if pattern == "checks" else 0.012)
        a = band(s_.outputs["X"], per)
        b = band(s_.outputs["Y"], per)
        add = N.new("ShaderNodeMath"); add.operation = "ADD"
        L.new(a, add.inputs[0]); L.new(b, add.inputs[1])
        half = N.new("ShaderNodeMath"); half.operation = "MULTIPLY"; half.inputs[1].default_value = 0.5
        L.new(add.outputs[0], half.inputs[0])
        col = mixc(half.outputs[0])
        if pattern == "checks":                  # thin over-check lines of the second colour's darker shade
            thin = band(s_.outputs["X"], per * 2, 0.94)
            thin2 = band(s_.outputs["Y"], per * 2, 0.94)
            mx_ = N.new("ShaderNodeMath"); mx_.operation = "MAXIMUM"
            L.new(thin, mx_.inputs[0]); L.new(thin2, mx_.inputs[1])
            dk = N.new("ShaderNodeMixRGB"); dk.blend_type = "MULTIPLY"; dk.inputs["Color2"].default_value = (0.35, 0.35, 0.4, 1)
            L.new(mx_.outputs[0], dk.inputs["Fac"]); L.new(col, dk.inputs["Color1"])
            col = dk.outputs["Color"]
    elif pattern == "dots":
        vo = N.new("ShaderNodeTexVoronoi")
        vo.inputs["Scale"].default_value = 1.0 / (sc or 0.03)
        vo.inputs["Randomness"].default_value = 0.15
        L.new(mp.outputs["Vector"], vo.inputs["Vector"])
        th = N.new("ShaderNodeMath"); th.operation = "LESS_THAN"; th.inputs[1].default_value = 0.22
        L.new(vo.outputs["Distance"], th.inputs[0])
        col = mixc(th.outputs[0])
    elif pattern == "floral":                    # scattered five-petal flowers of colour2 with a darker eye, small leaves between
        def flowers(period, size, rnd, petals):
            scl = N.new("ShaderNodeVectorMath"); scl.operation = "SCALE"; scl.inputs["Scale"].default_value = 1.0 / period
            L.new(mp.outputs["Vector"], scl.inputs[0])
            vo = N.new("ShaderNodeTexVoronoi"); vo.voronoi_dimensions = "2D"
            vo.inputs["Scale"].default_value = 1.0; vo.inputs["Randomness"].default_value = rnd
            L.new(scl.outputs["Vector"], vo.inputs["Vector"])
            loc = N.new("ShaderNodeVectorMath"); loc.operation = "SUBTRACT"
            L.new(scl.outputs["Vector"], loc.inputs[0]); L.new(vo.outputs["Position"], loc.inputs[1])
            xyz = N.new("ShaderNodeSeparateXYZ"); L.new(loc.outputs["Vector"], xyz.inputs["Vector"])
            at = N.new("ShaderNodeMath"); at.operation = "ARCTAN2"
            L.new(xyz.outputs["Y"], at.inputs[0]); L.new(xyz.outputs["X"], at.inputs[1])
            ma = N.new("ShaderNodeMath"); ma.operation = "MULTIPLY"; ma.inputs[1].default_value = petals / 2.0
            L.new(at.outputs[0], ma.inputs[0])
            cs = N.new("ShaderNodeMath"); cs.operation = "COSINE"; L.new(ma.outputs[0], cs.inputs[0])
            ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L.new(cs.outputs[0], ab.inputs[0])
            rad = N.new("ShaderNodeMath"); rad.operation = "MULTIPLY_ADD"
            rad.inputs[1].default_value = 0.5 * size; rad.inputs[2].default_value = 0.5 * size
            L.new(ab.outputs[0], rad.inputs[0])
            ins = N.new("ShaderNodeMath"); ins.operation = "LESS_THAN"
            L.new(vo.outputs["Distance"], ins.inputs[0]); L.new(rad.outputs[0], ins.inputs[1])
            return ins.outputs[0], vo.outputs["Distance"]
        per = sc or 0.05
        f1, dist = flowers(per, 0.40, 0.75, 5)
        col = mixc(f1)
        eye = N.new("ShaderNodeMath"); eye.operation = "LESS_THAN"; eye.inputs[1].default_value = 0.09
        L.new(dist, eye.inputs[0])
        m2 = N.new("ShaderNodeMixRGB")
        m2.inputs["Color2"].default_value = tuple(0.55 * b_ + 0.1 * a_ for a_, b_ in zip(c1[:3], (0.9, 0.55, 0.1))) + (1,)
        L.new(eye.outputs[0], m2.inputs["Fac"]); L.new(col, m2.inputs["Color1"])
        f2, _d = flowers(per * 0.47, 0.22, 1.0, 2)
        only = N.new("ShaderNodeMath"); only.operation = "GREATER_THAN"       # leaves only where there is no flower
        L.new(f2, only.inputs[0]); L.new(f1, only.inputs[1])
        m3 = N.new("ShaderNodeMixRGB")
        m3.inputs["Color2"].default_value = tuple(0.45 * a_ + 0.55 * b_ for a_, b_ in zip(c1[:3], c2[:3])) + (1,)
        L.new(only.outputs[0], m3.inputs["Fac"]); L.new(m2.outputs["Color"], m3.inputs["Color1"])
        col = m3.outputs["Color"]
    elif pattern == "denim":
        c1 = _rgb(colour if colour is not None else "denim")
        ns = N.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 18.0; ns.inputs["Detail"].default_value = 6.0
        L.new(mp.outputs["Vector"], ns.inputs["Vector"])
        m = N.new("ShaderNodeMixRGB")
        m.inputs["Color1"].default_value = tuple(x * 0.65 for x in c1[:3]) + (1,)
        m.inputs["Color2"].default_value = tuple(min(1, x * 1.9 + 0.03) for x in c1[:3]) + (1,)
        L.new(ns.outputs["Fac"], m.inputs["Fac"])
        col = m.outputs["Color"]
        weave = weave or 0.0009
    elif pattern == "knit":
        rgb = N.new("ShaderNodeRGB"); rgb.outputs[0].default_value = c1
        col = rgb.outputs[0]
        weave = weave or 0.003
    # keep the asset's painted folds: multiply by the luminance of a blurred copy of its picture (folds are wide and
    # stay; a logo or a print painted into the picture is small and goes), normalised to the picture's mean
    if src is not None and keep_shading > 0:
        shade, top = src, 0.6
        tn = src.node
        if tn.bl_idname == "ShaderNodeTexImage" and tn.image is not None:
            soft_img = _soft_image(tn.image)
            if soft_img is not None:
                sn = N.new("ShaderNodeTexImage")
                sn.image = soft_img
                sn.interpolation = "Cubic"
                if tn.inputs["Vector"].links:
                    L.new(tn.inputs["Vector"].links[0].from_socket, sn.inputs["Vector"])
                shade, top = sn.outputs["Color"], float(soft_img.get("hk_mean", 0.6))
        bw = N.new("ShaderNodeRGBToBW")
        L.new(shade, bw.inputs["Color"])
        mr = N.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = max(top, 0.05)
        mr.inputs["To Min"].default_value = 1.0 - keep_shading; mr.inputs["To Max"].default_value = 1.0 + 0.25 * keep_shading
        L.new(bw.outputs["Val"], mr.inputs["Value"])
        mul = N.new("ShaderNodeMixRGB"); mul.blend_type = "MULTIPLY"; mul.inputs["Fac"].default_value = 1.0
        L.new(col, mul.inputs["Color1"]); L.new(mr.outputs["Result"], mul.inputs["Color2"])
        col = mul.outputs["Color"]
    if part is None or src is None:
        L.new(col, p.inputs["Base Color"])
    else:
        at = N.new("ShaderNodeAttribute"); at.attribute_name = "hk_part"
        eq = N.new("ShaderNodeMath"); eq.operation = "COMPARE"; eq.inputs[1].default_value = float(part); eq.inputs[2].default_value = 0.5
        L.new(at.outputs["Fac"], eq.inputs[0])
        sel = N.new("ShaderNodeMixRGB")
        L.new(eq.outputs[0], sel.inputs["Fac"]); L.new(src, sel.inputs["Color1"]); L.new(col, sel.inputs["Color2"])
        L.new(sel.outputs["Color"], p.inputs["Base Color"])
    if roughness is not None:
        p.inputs["Roughness"].default_value = roughness
    if sheen is not None:
        p.inputs["Sheen Weight"].default_value = sheen
    if weave:
        wm = N.get("hk_weave_map")
        if wm:
            wm.inputs["Scale"].default_value = (1.0 / weave, 1.0 / weave, 1.0)
            N["hk_weave_bump"].inputs["Distance"].default_value = weave * 0.35
    return mat


def _soft_image(img, n=64):
    """A 64 x 64 blurred grey copy of a garment's picture (kept in the file: packed), for the fold shading."""
    name = "hk_soft_" + img.name
    old = bpy.data.images.get(name)
    if old is not None:
        return old
    try:
        w, h = img.size
        if w < n or h < n:
            return None
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        fy, fx = h // n, w // n
        px = px[:fy * n, :fx * n]
        rgb = px[:, :, :3]
        if img.colorspace_settings.name == "sRGB":                     # to linear, as the shader will see it
            rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        lum = rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722
        al = px[:, :, 3]
        wgt = al if float(al.min()) < 0.5 else np.ones_like(al)        # outside the garment's islands: no weight
        num = (lum * wgt).reshape(n, fy, n, fx).sum((1, 3))
        den = wgt.reshape(n, fy, n, fx).sum((1, 3))
        mean = float(num.sum() / max(float(den.sum()), 1e-6))
        g = np.where(den > 0.05 * fy * fx, num / np.maximum(den, 1e-6), mean)
        for _ in range(2):                                             # a little more blur
            gp = np.pad(g, 1, mode="edge")
            g = (gp[:-2, 1:-1] + gp[2:, 1:-1] + gp[1:-1, :-2] + gp[1:-1, 2:] + 4 * g) / 8.0
        out = bpy.data.images.new(name, n, n, alpha=False)
        out.colorspace_settings.name = "Non-Color"
        rgba = np.ones((n, n, 4), np.float32)
        rgba[:, :, 0] = rgba[:, :, 1] = rgba[:, :, 2] = g
        out.pixels.foreach_set(rgba.ravel())
        out["hk_mean"] = mean
        try:
            out.pack()
        except Exception:
            pass
        return out
    except Exception:
        return None


# ------------------------------------------------------------------------------------------------------ face units
FACE_UNITS = ["browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff",
              "cheekSquintLeft", "cheekSquintRight", "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight",
              "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight",
              "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight", "jawForward", "jawLeft", "jawOpen", "jawRight",
              "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight", "mouthFunnel",
              "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker",
              "mouthRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft",
              "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight",
              "noseSneerLeft", "noseSneerRight", "tongueOut"]
_FU_CACHE = {}


def _face_unit_offsets():
    """{name: (indices, offsets in MakeHuman decimetres, Blender axes)} of data/targets/faceunits (read once)."""
    if _FU_CACHE:
        return _FU_CACHE
    d = os.path.join(DATA, "targets", "faceunits")
    for nm in FACE_UNITS:
        p = os.path.join(d, nm + ".target")
        if not os.path.exists(p):
            continue
        idx, off = [], []
        with open(p, "r") as f:
            for line in f:
                t = line.split()
                if len(t) < 4 or t[0][0] in "#\"":
                    continue
                idx.append(int(t[0]))
                off.append((float(t[1]), -float(t[3]), float(t[2])))
        _FU_CACHE[nm] = (np.array(idx, np.int64), np.array(off, np.float64))
    return _FU_CACHE


def _load_face_units(base, scale, children):
    """Shape keys of the 52 face units on the body, and their interpolation onto the proxies fitted to the face
    (teeth, tongue, lashes, mesh brows) through the proxies' own vertex mapping."""
    fu = _face_unit_offsets()
    me = base.data
    n = len(me.vertices)
    if not me.shape_keys:
        base.shape_key_add(name="Basis", from_mix=False)
    basis = _np_co(me)
    full = {}
    for nm, (idx, off) in fu.items():
        ok = idx < n
        d = np.zeros((n, 3))
        d[idx[ok]] = off[ok] * scale
        full[nm] = d
        k = base.shape_key_add(name=nm, from_mix=False)
        k.data.foreach_set("co", (basis + d).astype(np.float32).ravel())
        k.value = 0.0
    Mhclo = _S["Mhclo"]
    for ch in children:
        path = os.path.join(HERE, ch.get("hk_mhclo", ""))
        if not os.path.isfile(path):
            continue
        mh = Mhclo()
        mh.load(path)
        nv = len(ch.data.vertices)
        vi = np.zeros((nv, 3), np.int64)
        vw = np.zeros((nv, 3))
        for i, m in mh.verts.items():
            if i < nv:
                vi[i] = m["verts"]
                vw[i] = m["weights"]
        cb = _np_co(ch.data)
        made = False
        for nm, d in full.items():
            if nm.startswith("eyeLook") and ch.get("hk_mhclo", "").startswith(os.path.join("data", "eyes")):
                continue
            dd = (d[vi] * vw[:, :, None]).sum(1)
            if np.abs(dd).max() < 1e-5:
                continue
            if not made:
                if not ch.data.shape_keys:
                    ch.shape_key_add(name="Basis", from_mix=False)
                made = True
            k = ch.shape_key_add(name=nm, from_mix=False)
            k.data.foreach_set("co", (cb + dd).astype(np.float32).ravel())
            k.value = 0.0


# ----------------------------------------------------------------------------------------------------------- hair
HAIR_COLOURS = {  # name: (melanin, redness, tint)
    "black": (1.0, 0.25, None), "dark_brown": (0.86, 0.45, None), "brown": (0.72, 0.55, None), "light_brown": (0.55, 0.6, None),
    "dark_blond": (0.40, 0.5, None), "blond": (0.28, 0.45, None), "light_blond": (0.17, 0.35, None), "platinum": (0.08, 0.2, None),
    "auburn": (0.62, 0.95, None), "red": (0.48, 1.0, None), "ginger": (0.40, 1.0, None), "grey": (0.8, 0.3, (0.82, 0.82, 0.86)),
    "white": (0.0, 0.1, (0.93, 0.93, 0.95)),
}
# style -> parameters of the strand grower. Lengths in metres for an adult head (scaled by head size).
HAIR_STYLES = {
    "buzz":       dict(length=0.006, top=1.0, lift=0.9, comb="crown", bend=0.0, k=3, strands=30000, clump=0.0, frizz=0.15, radius=5.5e-5),
    "crop":       dict(length=0.018, top=1.3, lift=0.65, comb="crown", bend=0.3, k=4, strands=30000, clump=0.15, frizz=0.2, radius=5.5e-5),
    "short":      dict(length=0.034, top=1.7, lift=0.26, comb="fringe", bend=1.0, k=8, strands=44000, clump=0.35, frizz=0.08, hug=0.7,
                       guides=1600),
    "side_part":  dict(length=0.045, top=2.0, lift=0.2, comb="part", bend=1.2, k=8, strands=36000, clump=0.4, frizz=0.06, part=-0.4,
                       hug=0.7, guides=1400),
    "slick_back": dict(length=0.09, top=1.2, lift=0.18, comb="back", bend=1.0, k=9, strands=34000, clump=0.3, frizz=0.05, hug=0.8),
    "curly":      dict(length=0.055, top=1.4, lift=0.36, comb="crown", bend=0.7, k=16, strands=40000, clump=0.8, frizz=0.1,
                       curl=(0.007, 1.9), guides=2600),
    "afro":       dict(length=0.075, top=1.2, lift=1.0, comb="crown", bend=0.05, k=18, strands=38000, clump=0.5, frizz=0.35,
                       curl=(0.0035, 6.0), guides=1800, radius=4.5e-5),
    "bob":        dict(length=0.26, top=1.0, lift=0.12, comb="part", bend=3.0, k=16, strands=42000, clump=0.4, frizz=0.04, part=-0.2,
                       hug=0.9, even=True),
    "long":       dict(length=0.46, top=1.0, lift=0.12, comb="part", bend=3.0, k=22, strands=46000, clump=0.45, frizz=0.04, part=0.0,
                       hug=0.9, even=True),
    "bun":        dict(special="bun", strands=42000, k=14, clump=0.3, frizz=0.035, at="back"),
    "top_bun":    dict(special="bun", strands=42000, k=14, clump=0.3, frizz=0.035, at="crown"),
    "ponytail":   dict(special="bun", strands=42000, k=14, clump=0.3, frizz=0.035, at="back", tail=0.28),
    "balding":    dict(length=0.026, top=1.0, lift=0.16, comb="down", bend=0.8, k=6, strands=16000, clump=0.2, frizz=0.08, hug=0.8,
                       region="horseshoe"),
    "bald":       dict(),
}


def _hair_material(mname, colour, grey=0.0, rough=0.32):
    mat = bpy.data.materials.new(mname)
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    h = N.new("ShaderNodeBsdfHairPrincipled")
    if isinstance(colour, str):
        if colour not in HAIR_COLOURS:
            raise KeyError("humankit: hair colour %r; known: %s (or a linear RGB tuple)" % (colour, ", ".join(sorted(HAIR_COLOURS))))
        mel, redn, tint = HAIR_COLOURS[colour]
        if colour == "grey":             # grey hair: most strands white, the rest still dark
            grey = max(grey, 0.72)
        h.parametrization = "MELANIN"
        h.inputs["Melanin Redness"].default_value = redn
        if tint:
            h.inputs["Tint"].default_value = tuple(tint) + (1,)
        if grey > 0:                     # a share of the strands is white
            info = N.new("ShaderNodeHairInfo")
            lt = N.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = grey
            L.new(info.outputs["Random"], lt.inputs[0])
            mx = N.new("ShaderNodeMapRange")
            mx.inputs["To Min"].default_value = mel; mx.inputs["To Max"].default_value = 0.0
            L.new(lt.outputs[0], mx.inputs["Value"])
            L.new(mx.outputs["Result"], h.inputs["Melanin"])
        else:
            h.inputs["Melanin"].default_value = mel
    else:
        h.parametrization = "COLOR"
        h.inputs["Color"].default_value = _rgb(colour)
    h.inputs["Roughness"].default_value = rough
    h.inputs["Radial Roughness"].default_value = 0.45
    h.inputs["Random Color"].default_value = 0.12
    h.inputs["Random Roughness"].default_value = 0.15
    h.inputs["Coat"].default_value = 0.1
    L.new(h.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _surface_uv(base):
    """UV layer 'hk_surface' for attaching strands: the body's own UVs, with every face that is not skin (MakeHuman's
    helper geometry, whose UVs lie over the body's) collapsed to a point outside."""
    me = base.data
    if me.uv_layers.get("hk_surface"):
        return
    src_l = me.uv_layers[0]
    nl = len(me.loops)
    uv = np.empty(nl * 2, np.float32)
    (src_l.uv if hasattr(src_l, "uv") else src_l.data).foreach_get("vector" if hasattr(src_l, "uv") else "uv", uv)
    uv = uv.reshape(-1, 2)
    body = _vgroups(base, ["body"])["body"] > 0.5
    lv = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", lv)
    npoly = len(me.polygons)
    lt = np.empty(npoly, np.int32)
    me.polygons.foreach_get("loop_total", lt)
    poly_of_loop = np.repeat(np.arange(npoly), lt)
    bad = np.zeros(npoly, bool)
    np.logical_or.at(bad, poly_of_loop, ~body[lv])
    uv[bad[poly_of_loop]] = (-1.0, -1.0)
    active = me.uv_layers.active.name
    render = next((l.name for l in me.uv_layers if l.active_render), active)
    new = me.uv_layers.new(name="hk_surface", do_init=False)
    (new.uv if hasattr(new, "uv") else new.data).foreach_set("vector" if hasattr(new, "uv") else "uv", uv.ravel())
    me.uv_layers.active = me.uv_layers[active]
    me.uv_layers[render].active_render = True


def _surface_group():
    ng = bpy.data.node_groups.get("hk_follow_surface")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("hk_follow_surface", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    d = ng.nodes.new("GeometryNodeDeformCurvesOnSurface")
    ng.links.new(gi.outputs[0], d.inputs[0])
    ng.links.new(d.outputs[0], go.inputs[0])
    ng.is_modifier = True
    return ng


class _Surface:
    """The body's rest mesh as arrays: triangles, corner UVs, normals; sampling of roots inside a vertex mask."""

    def __init__(self, base):
        me = base.data
        self.base = base
        self.co = _np_co(me)
        n = len(self.co)
        nrm = np.empty(n * 3, np.float32)
        me.vertex_normals.foreach_get("vector", nrm)
        self.nrm = nrm.reshape(n, 3).astype(np.float64)
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        tv = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tv)
        tl = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("loops", tl)
        self.tv = tv.reshape(nt, 3)
        self.tl = tl.reshape(nt, 3)
        uvl = me.uv_layers.get("hk_surface") or me.uv_layers[0]
        uv = np.empty(len(me.loops) * 2, np.float32)
        if hasattr(uvl, "uv"):
            uvl.uv.foreach_get("vector", uv)
        else:
            uvl.data.foreach_get("uv", uv)
        self.uv = uv.reshape(-1, 2).astype(np.float64)
        self.uv_name = uvl.name
        a, b, c = (self.co[self.tv[:, i]] for i in range(3))
        self.area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        self.groups = _vgroups(base, ["body", "scalp", "lips", "ears"])
        self.body_tri = (self.groups["body"][self.tv] > 0.5).all(1)

    def sample(self, tri_weight, count, rng):
        """count roots on triangles drawn by weight: positions, normals, uvs, triangle ids, barycentrics."""
        w = tri_weight * self.area
        tot = w.sum()
        if tot <= 0 or count <= 0:
            z = np.zeros((0, 3))
            return z, z, np.zeros((0, 2)), np.zeros(0, np.int64), z
        t = rng.choice(len(w), size=count, p=w / tot)
        r1 = np.sqrt(rng.random(count))
        r2 = rng.random(count)
        bc = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
        P = (self.co[self.tv[t]] * bc[:, :, None]).sum(1)
        Nn = _unit((self.nrm[self.tv[t]] * bc[:, :, None]).sum(1))
        UV = (self.uv[self.tl[t]] * bc[:, :, None]).sum(1)
        return P, Nn, UV, t, bc

    def bvh(self):
        if not hasattr(self, "_bvh"):
            ok = np.where(self.body_tri)[0]
            self._bvh_tris = ok
            self._bvh = BVHTree.FromPolygons([tuple(v) for v in self.co], [tuple(int(i) for i in t) for t in self.tv[ok]])
        return self._bvh


class _Head:
    """Head frame from the scalp: an ellipsoid fitted to it, the crown, sizes; collision of strands with head and shoulders."""

    def __init__(self, surf, arm):
        sc = surf.groups["scalp"] > 0.5
        P = surf.co[sc]
        self.scalp = sc
        # least squares axis-aligned ellipsoid  A x^2 + B y^2 + C z^2 + D x + E y + F z = 1
        M = np.column_stack([P[:, 0] ** 2, P[:, 1] ** 2, P[:, 2] ** 2, P[:, 0], P[:, 1], P[:, 2]])
        sol, *_ = np.linalg.lstsq(M, np.ones(len(P)), rcond=None)
        A, B, C, D, E, F = sol
        if min(A, B, C) <= 0:
            self.c = P.mean(0)
            self.r = (P.max(0) - P.min(0)) / 2
        else:
            self.c = np.array([-D / (2 * A), -E / (2 * B), -F / (2 * C)])
            g = 1 + D * D / (4 * A) + E * E / (4 * B) + F * F / (4 * C)
            self.r = np.sqrt(g / np.array([A, B, C]))
        self.c[0] = 0.0
        self.size = float(self.r.mean() / 0.095)             # 1 for an adult head
        bones = arm.data.bones
        self.eye_z = float(bones["eye.L"].head_local[2])
        self.chin_z = float(bones["special04"].head_local[2])
        self.top_z = float(P[:, 2].max())
        self.neck = np.array(bones["neck01"].head_local)
        sh = [np.array(bones["upperarm01." + s].head_local) for s in "LR"]
        self.shoulder_z = float(sh[0][2])
        # colliders: (centre, radii)
        w = abs(sh[0][0]) * 1.15
        self.colliders = [(self.c, self.r),
                          (np.array([0, self.neck[1] + 0.01 * self.size, (self.neck[2] + self.chin_z) / 2]),
                           np.array([0.062, 0.068, 0.10]) * self.size),
                          (np.array([0, self.neck[1] + 0.02, self.shoulder_z - 0.07 * self.size]), np.array([w, 0.135 * self.size, 0.12 * self.size]))]

    def norm(self, P):
        """Positions in units of the head ellipsoid (0 centre, 1 surface)."""
        return (P - self.c) / self.r

    def tangent(self, P, G):
        """Project directions G onto the tangent plane of the ellipsoid at P."""
        n = _unit((P - self.c) / (self.r ** 2))
        t = G - n * (G * n).sum(-1, keepdims=True)
        return _unit(t), n

    def push_out(self, P, clear=0.0015, D=None, only_head=False):
        """Move points out of the colliders; returns P (and D with the inward part removed)."""
        for i, (c, r) in enumerate(self.colliders):
            if only_head and i > 0:
                break
            q = (P - c) / (r + clear)
            f = np.linalg.norm(q, axis=-1)
            ins = f < 1.0
            if ins.any():
                P = P.copy()
                P[ins] = c + (P[ins] - c) / f[ins][..., None]
                if D is not None:
                    n = _unit((P[ins] - c) / (r ** 2))
                    d = D[ins]
                    dn = (d * n).sum(-1, keepdims=True)
                    D = D.copy()
                    D[ins] = _unit(d - n * np.minimum(dn, 0.0))
        return (P, D) if D is not None else P


def _hair_region(surf, head, recede=0.0):
    """Weight 0..1 per body triangle: where scalp hair grows. MakeHuman's 'scalp' group gives the height of the
    hairline in the middle of the forehead; temples, sideburns and the nape are added by rule from the ears."""
    co = surf.co
    cen = co[surf.tv].mean(1)
    x, y, z = np.abs(cen[:, 0]), cen[:, 1], cen[:, 2]
    k = head.size
    ears = surf.groups["ears"] > 0.5
    scalp = surf.groups["scalp"] > 0.5
    sc_tri = scalp[surf.tv].all(1).astype(np.float64)
    if not ears.any():
        return sc_tri
    ec = co[ears]
    ear_top, ear_bot = float(ec[:, 2].max()), float(ec[:, 2].min())
    ear_front, ear_back = float(ec[:, 1].min()), float(ec[:, 1].max())
    ear_mid = 0.5 * (ear_top + ear_bot)
    sc = co[scalp]
    front = sc[(np.abs(sc[:, 0]) < 0.02 * k) & (sc[:, 1] < head.c[1])]
    z_hl = float(front[:, 2].min()) if len(front) else float(head.c[2] + 0.5 * head.r[2])
    lam = x / max(head.r[0], 1e-6)
    z_hl = z_hl + recede * (0.012 + 0.04 * _smooth(0.2, 0.6, lam) * (1 - _smooth(0.75, 1.0, lam))) * k
    e = 0.007 * k
    top = _smooth(z_hl - e, z_hl + e, z)
    # temple and sideburn: in front of the ear, 2 cm wide at the ear's top, 5 cm at the height of the hairline
    t = np.clip((z - ear_top) / np.maximum(z_hl - ear_top, 1e-4), 0.0, 1.0)
    y_t = ear_front - (0.016 + 0.034 * t - 0.012 * recede * t) * k
    side = _smooth(ear_mid - 0.004 * k, ear_mid + 0.008 * k, z) * _smooth(y_t - 0.012 * k, y_t + 0.002 * k, y)
    z_nape = ear_bot - (0.018 + 0.022 * (1 - np.clip(lam, 0, 1))) * k
    back = _smooth(ear_back - 0.014 * k, ear_back - 0.004 * k, y) * _smooth(z_nape - e, z_nape + 2 * e, z)
    w = np.maximum(np.maximum(top, side), back)
    ok = surf.body_tri & ~ears[surf.tv].any(1) & (z > ear_bot - 0.07 * k)
    R = np.maximum(w * ok, sc_tri * ok)
    # a soft border all around (forehead, temples, nape): there the hair is sparser, and callers make it shorter and finer
    nv = len(co)
    v, cnt = np.zeros(nv), np.zeros(nv)
    for j in range(3):
        np.add.at(v, surf.tv[:, j], R)
        np.add.at(cnt, surf.tv[:, j], 1.0)
    v = v / np.maximum(cnt, 1.0)
    e0 = np.concatenate([surf.tv[:, [0, 1]], surf.tv[:, [1, 2]], surf.tv[:, [2, 0]]])
    for _ in range(2):
        acc, deg = v.copy(), np.ones(nv)
        np.add.at(acc, e0[:, 0], v[e0[:, 1]])
        np.add.at(acc, e0[:, 1], v[e0[:, 0]])
        np.add.at(deg, e0[:, 0], 1.0)
        np.add.at(deg, e0[:, 1], 1.0)
        v = acc / deg
    return R * (0.22 + 0.78 * _smooth(0.35, 0.9, v[surf.tv].mean(1)))


def _comb_field(head, P, mode, part, rng):
    """Unit comb direction (not yet tangent) at points P for a style's comb mode."""
    q = head.norm(P)
    n = len(P)
    if mode == "crown":
        crown = head.c + head.r * _unit(np.array([0.0, 0.45, 0.9]))
        g = _unit(P - crown + rng.normal(0, 0.004, (n, 3)))
    elif mode == "fringe":                # out of a whorl at the back of the top: forward over the top, down elsewhere
        crown = head.c + head.r * _unit(np.array([0.1, 0.72, 0.68]))
        nr = _unit((P - head.c) / head.r ** 2)
        rad = P - crown
        rad = _unit(rad - nr * (rad * nr).sum(1, keepdims=True) + 1e-9)
        g = _unit(rad + 0.45 * np.cross(nr, rad))
        g = _unit(g + _smooth(0.2, -0.5, q[:, 1])[:, None] * np.array([0.22, -0.1, -0.3]))
    elif mode == "back":
        g = np.tile(np.array([0.0, 1.0, -0.35]), (n, 1))
    elif mode == "down":
        g = np.tile(np.array([0.0, 0.15, -1.0]), (n, 1))
    elif mode == "part":
        side = np.sign(q[:, 0] - part)
        side[side == 0] = 1
        front = _smooth(0.2, -0.6, q[:, 1])                     # 1 at the front of the head
        g = np.stack([side * (0.9 + 0.3 * front), 0.35 - 0.3 * front, -0.75 * np.ones(n)], 1)
    else:
        raise KeyError(mode)
    return _unit(g)


def _grow(head, P0, N0, G0, length, K, lift, bend, hug, comb, part, rng, curl=None):
    """Guide strands (m, K, 3): from roots along lift*normal + comb, bending under gravity, kept outside head and shoulders."""
    m = len(P0)
    pts = np.zeros((m, K, 3))
    pts[:, 0] = P0
    T0, n0 = head.tangent(P0, G0)
    d = _unit(N0 * lift + T0 * (1 - lift))
    seg = (length / (K - 1))[:, None]
    down = np.array([0.0, 0.0, -1.0])
    p = P0.copy()
    for k in range(1, K):
        t = k / (K - 1)
        # gravity: bend per metre of strand; stiff near the root
        d = _unit(d + down * bend * seg * 22.0 * (0.35 + 0.65 * t))
        if hug > 0:
            # keep following the head while close to it: steer along the comb field's tangent
            q = np.linalg.norm(head.norm(p), axis=1)
            near = np.clip((1.12 - q) / 0.12, 0, 1)[:, None] * hug
            G = _comb_field(head, p, comb, part, rng)
            T, _ = head.tangent(p, G)
            d = _unit(d * (1 - 0.5 * near) + T * 0.5 * near)
        p = p + d * seg
        p, d = head.push_out(p, 0.002 + 0.004 * t, d)
        pts[:, k] = p
    if curl:
        rad, turns_per_cm = curl
        e1 = _unit(np.cross(d, rng.normal(size=(m, 3))))
        e2 = np.cross(_unit(d), e1)
        ph = rng.random(m) * 2 * math.pi
        s = np.linspace(0, 1, K)[None, :] * length[:, None]            # metres along the strand
        ang = ph[:, None] + s * 100.0 * turns_per_cm * 2 * math.pi / 10.0
        amp = rad * head.size * _smooth(0.0, 0.25, np.linspace(0, 1, K))[None, :] * rng.uniform(0.7, 1.3, (m, 1))
        pts = pts + (np.cos(ang) * amp)[:, :, None] * e1[:, None, :] + (np.sin(ang) * amp)[:, :, None] * e2[:, None, :]
    return pts


def _children(roots, guides_root, guides, labels_r, labels_g, clump, frizz, length_var, rng, K, lscale=None):
    """Child strands by interpolation of the three nearest guides, drawn towards the nearest (clumps), with frizz."""
    n = len(roots)
    out = np.zeros((n, K, 3), np.float32)
    off = guides - guides[:, :1]                         # shapes relative to their roots
    t = np.linspace(0, 1, K)
    for a in range(0, n, 4000):
        r = roots[a:a + 4000]
        d2 = ((r[:, None, :] - guides_root[None, :, :]) ** 2).sum(-1)
        if labels_r is not None:
            d2 = d2 + (labels_r[a:a + 4000, None] != labels_g[None, :]) * 1.0
        kk = min(1 if clump >= 0.7 else 3, d2.shape[1])
        idx = np.argpartition(d2, kk - 1, axis=1)[:, :kk] if kk < d2.shape[1] else np.tile(np.arange(kk), (len(r), 1))
        dd = np.take_along_axis(d2, idx, 1)
        w = 1.0 / (dd + 1e-6)
        w = w / w.sum(1, keepdims=True)
        shape = (off[idx] * w[:, :, None, None]).sum(1)                 # (c, K, 3)
        near = idx[np.arange(len(r)), np.argmin(dd, 1)]
        c = r[:, None, :] + shape
        # clump: the offset from the nearest guide shrinks towards the tip
        gcurve = guides[near]
        pull = (clump * t ** 0.7)[None, :, None]
        c = gcurve + (c - gcurve) * (1 - pull)
        c[:, 0] = r
        out[a:a + 4000] = c
    # length variation: resample each strand over a shorter span
    if length_var > 0:
        f = rng.uniform(1 - length_var, 1.0, n)
        if lscale is not None:
            f = f * lscale
        pos = t[None, :] * f[:, None] * (K - 1)
        i0 = np.clip(np.floor(pos).astype(int), 0, K - 2)
        fr = (pos - i0)[:, :, None]
        ar = np.arange(n)[:, None]
        out = out[ar, i0] * (1 - fr) + out[ar, i0 + 1] * fr
    if frizz > 0:
        ln = np.linalg.norm(out[:, -1] - out[:, 0], axis=1)[:, None, None]
        wob = rng.normal(0, 1, (n, 1, 3)) * (t ** 1.5)[None, :, None] * ln * frizz * 0.35
        jit = rng.normal(0, 1, (n, K, 3)) * ln * frizz * 0.03
        jit[:, 0] = 0
        out = out + wob + jit
    return out.astype(np.float32)


def _curves_object(name, base, pts, uvs, radius_root, radius_tip, mat, rscale=None):
    """A hair Curves object that follows the deforming body surface. pts (n, K, 3) in the body's object space."""
    n, K = pts.shape[:2]
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([K] * n)
    flat = np.ascontiguousarray(pts, np.float32).ravel()
    cu.points.foreach_set("position", flat)
    t = np.linspace(0, 1, K, dtype=np.float32)
    rad = np.tile(radius_root + (radius_tip - radius_root) * t ** 1.5, n).astype(np.float32)
    if rscale is not None:
        rad = rad * np.repeat(np.asarray(rscale, np.float32), K)
    cu.points.foreach_set("radius", rad)
    a = cu.attributes.get("surface_uv_coordinate") or cu.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
    a.data.foreach_set("vector", np.ascontiguousarray(uvs, np.float32).ravel())
    cu.surface = base
    cu.surface_uv_map = (base.data.uv_layers.get("hk_surface") or base.data.uv_layers[0]).name
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = base
    md = ob.modifiers.new("hk_follow", "NODES")
    md.node_group = _surface_group()
    return ob


def _hair_object(name, base, arm, hair, seed, s):
    style = hair.get("style", "short")
    if style not in HAIR_STYLES:
        raise KeyError("humankit: hair style %r; known: %s" % (style, ", ".join(sorted(HAIR_STYLES))))
    st = dict(HAIR_STYLES[style])
    for k_ in ("length", "part", "clump", "frizz", "strands", "curl", "lift", "bend", "top", "radius", "at", "tail"):
        if hair.get(k_) is not None:
            st[k_] = hair[k_]
    rng = np.random.default_rng(seed)
    surf = _Surface(base)
    head = _Head(surf, arm)
    N = int(st.get("strands", 30000) * hair.get("density", 1.0))
    recede = hair.get("recede")                   # 0..1: the hairline moves up, most at the temples
    if recede is None:
        recede = 0.0 if (s["sex"] < 0.5 or s["age"] < 20) else min(0.25 + max(0.0, s["age"] - 30) / 80.0, 0.8)
    sc_tri = _hair_region(surf, head, float(recede))
    cen = surf.co[surf.tv].mean(1)
    q = head.norm(cen)
    if st.get("region") == "horseshoe":           # sides and back only
        sc_tri *= _smooth(0.42, 0.2, q[:, 2]) * (1 - _smooth(-0.45, -0.75, q[:, 1]) * _smooth(-0.1, 0.3, q[:, 2]))
    P, Nn, UV, tri, bc = surf.sample(sc_tri, N, rng)
    if len(P) == 0:
        raise RuntimeError("humankit: no scalp found for hair")
    r0 = st.get("radius", 6.5e-5)
    edge = np.clip(sc_tri[tri], 0.0, 1.0)             # below 1 in the band of the hairline
    baby = rng.random(len(P)) > edge ** 0.7           # there a share of the hairs is short and fine
    rscale = np.where(baby, 0.55, 1.0)
    if st.get("special") == "bun":
        pts, UV, rscale = _bun(head, surf, P, Nn, UV, st, rng, baby, rscale)
    else:
        K = int(st["k"])
        L0 = float(st["length"]) * head.size
        qz = head.norm(P)[:, 2]
        topf = 1.0 + (st.get("top", 1.0) - 1.0) * _smooth(0.25, 0.85, qz)
        if st.get("even"):
            # one cut line: strands from higher roots are longer so that all end near the same height
            length = L0 + np.maximum(0.0, (P[:, 2] - (head.c[2] - 0.2 * head.r[2]))) * 1.0
        else:
            length = L0 * topf
        nape = _smooth(-0.75, -0.35, qz)             # taper to the nape and around the ears
        if not st.get("even"):
            length = length * (0.45 + 0.55 * nape)
        length = length * rng.uniform(0.9, 1.05, len(P))
        M = min(len(P), int(st.get("guides", 900)))
        part = float(st.get("part", 0.0))
        G0 = _comb_field(head, P[:M], st["comb"], part, rng)
        guides = _grow(head, P[:M], Nn[:M], G0, length[:M], K, float(st["lift"]), float(st["bend"]), float(st.get("hug", 0.0)),
                       st["comb"], part, rng, st.get("curl"))
        lab_r = lab_g = None
        if st["comb"] == "part":
            lab_r = np.sign(head.norm(P)[:, 0] - part)
            lab_g = lab_r[:M]
        pts = _children(P, P[:M], guides, lab_r, lab_g, float(st.get("clump", 0.3)), float(st.get("frizz", 0.1)), 0.18, rng, K,
                        np.where(baby, np.clip(0.012 * head.size / np.maximum(length, 1e-4), 0.12, 0.6), 1.0))
        # scale each child to its own length (guides carry the neighbourhood's)
        flat = head.push_out(pts.reshape(-1, 3).astype(np.float64), 0.0015, only_head=False)
        pts = flat.reshape(pts.shape)
        pts[:, 0] = P
    mat = _hair_material(name, hair.get("colour", "brown"), float(hair.get("grey", 0.0)))
    ob = _curves_object(name, base, pts, UV, r0, r0 * 0.35, mat, rscale)
    # where the skin under the hair is darkened towards the hair's colour (read by the skin shader)
    cover = float(np.clip(N / 30000.0, 0.0, 1.0)) * (0.5 if style in ("buzz", "balding") else 1.0)
    v = np.zeros(len(surf.co))
    for j in range(3):
        np.maximum.at(v, surf.tv[:, j], sc_tri)
    at = base.data.attributes.get("hk_scalp") or base.data.attributes.new("hk_scalp", "FLOAT", "POINT")
    at.data.foreach_set("value", (v * cover).astype(np.float32))
    return ob


def _bun(head, surf, P, Nn, UV, st, rng, baby=None, rscale=None):
    """Hair drawn back over the head to a knot (and a tail for 'ponytail')."""
    K = int(st["k"])
    n = len(P)
    at = st.get("at", "back")
    u_b = _unit(np.array([0.0, 0.93, 0.25]) if at == "back" else np.array([0.0, 0.45, 0.9]))
    B = head.c + head.r * u_b * 1.02
    u0 = _unit(head.norm(P))
    cosang = np.clip(u0 @ u_b, -1, 1)
    ang = np.arccos(cosang)[:, None]
    baby = np.zeros(n, bool) if baby is None else baby
    rscale = np.ones(n) if rscale is None else rscale
    frac = np.where(baby, rng.uniform(0.008, 0.02, n) / np.maximum(ang[:, 0] * head.r.mean(), 0.02), 1.0)
    frac = np.clip(frac, 0.02, 1.0)[:, None]             # baby hairs at the hairline stop short of the knot
    t = np.linspace(0, 1, K)[None, :] * frac
    sa = np.sin(ang) + 1e-9
    a = np.sin((1 - t) * ang) / sa
    b = np.sin(t * ang) / sa
    u = a[:, :, None] * u0[:, None, :] + b[:, :, None] * u_b[None, None, :]
    # lift off the scalp a little in the middle of the way (layers of hair), tight at both ends
    layer = rng.uniform(0.0, 1.0, (n, 1))
    lift = 1.0 + (0.012 + 0.03 * layer) * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.8 + 0.012
    rad0 = np.linalg.norm(head.norm(P), axis=1)[:, None]          # roots are a little off the fitted ellipsoid
    rr = rad0 * (1 - t) ** 2 + lift * (1 - (1 - t) ** 2)
    pts = head.c + head.r * u * rr[:, :, None]
    pts[:, 0] = P
    # gather: strands of a neighbourhood share a lane (clumps running back)
    lane = rng.normal(0, 0.004, (n, 1, 3)) * np.sin(np.pi * t)[:, :, None]
    pts = pts + lane
    # the knot: coils around the axis through B
    nb = max(2000, n // 5)
    sel = np.argsort(ang[:, 0] + (frac[:, 0] < 0.99) * 10.0)[:nb]                 # the roots closest to the knot carry it
    R = (0.036 if at == "back" else 0.04) * head.size
    Kc = K
    ax = u_b
    e1 = _unit(np.cross(ax, np.array([1.0, 0, 0])))
    e2 = np.cross(ax, e1)
    th0 = rng.random(nb) * 2 * math.pi
    turns = rng.uniform(0.6, 1.1, nb)
    tt = np.linspace(0, 1, Kc)[None, :]
    th = th0[:, None] + tt * turns[:, None] * 2 * math.pi
    lat = rng.uniform(-1.0, 1.0, nb)[:, None] * 0.9 + 0.25 * np.sin(tt * 2 * math.pi)       # position through the coil
    rr_ = R * np.sqrt(np.clip(1 - (lat * 0.75) ** 2, 0.05, 1)) * rng.uniform(0.82, 1.0, (nb, 1))
    centre = B + ax * R * 0.55
    knot = centre[None, None, :] + (np.cos(th) * rr_)[:, :, None] * e1 + (np.sin(th) * rr_)[:, :, None] * e2 + (lat * R * 0.62)[:, :, None] * ax
    knot[:, 0] = P[sel]
    knot[:, 1] = (knot[:, 0] + knot[:, 2]) / 2 + Nn[sel] * 0.004
    out = [pts.astype(np.float32), knot.astype(np.float32)]
    uvs = [UV, UV[sel]]
    rs = [rscale, np.ones(nb)]
    tail = float(st.get("tail", 0.0))
    if tail > 0:
        nt_ = max(3000, n // 4)
        sel2 = np.argsort(ang[:, 0] + (frac[:, 0] < 0.99) * 10.0)[:nt_]
        tt2 = np.linspace(0, 1, K)[None, :]
        spread = rng.normal(0, 1, (nt_, 3)) * 0.012 * head.size
        drop = np.stack([np.zeros_like(tt2), 0.035 * np.sin(tt2 * 1.4), -tail * head.size * tt2 ** 1.15], 2)
        tl = (centre + ax * R * 0.3)[None, None, :] + drop + spread[:, None, :] * (0.3 + 1.2 * tt2[:, :, None])
        tl = tl * 1.0
        tl[:, 0] = P[sel2]
        tl[:, 1] = (tl[:, 0] + tl[:, 2]) / 2 + Nn[sel2] * 0.004
        flat = head.push_out(tl.reshape(-1, 3), 0.004)
        tl = flat.reshape(tl.shape)
        tl[:, 0] = P[sel2]
        out.append(tl.astype(np.float32))
        uvs.append(UV[sel2])
        rs.append(np.ones(nt_))
    f = float(st.get("frizz", 0.03))
    for o in out:
        o += (rng.normal(0, 1, o.shape) * 0.0012 * (f / 0.035)).astype(np.float32) * np.linspace(0, 1, K, dtype=np.float32)[None, :, None] ** 0.5
    return np.concatenate(out, 0), np.concatenate(uvs, 0), np.concatenate(rs, 0)


# ---------------------------------------------------------------------------------------------- brows and beards
BEARDS = {  # style: (length m, density per cm2, parts)
    "stubble": dict(length=0.002, strands=16000, region="beard+moustache", lift=0.7, bend=0.0, k=3),
    "short": dict(length=0.008, strands=40000, region="beard+moustache", lift=0.4, bend=0.6, k=5),
    "full": dict(length=0.018, strands=52000, region="beard+moustache", lift=0.36, bend=1.0, k=7),
    "moustache": dict(length=0.011, strands=7000, region="moustache", lift=0.22, bend=0.8, k=5),
    "goatee": dict(length=0.012, strands=12000, region="goatee+moustache", lift=0.4, bend=0.8, k=5),
}


def _face_frame(surf, arm):
    """Landmarks of the face from the mesh and the rig, for the regions of brows and beards."""
    co = surf.co
    lips = surf.groups["lips"] > 0.5
    lp = co[lips]
    bones = arm.data.bones
    f = dict(mouth_l=float(lp[:, 0].max()), mouth_r=float(lp[:, 0].min()), lip_top=float(lp[:, 2].max()), lip_bot=float(lp[:, 2].min()),
             lip_y=float(lp[:, 1].min()), mouth_z=float(lp[:, 2].mean()))
    f["eye"] = np.array(bones["eye.L"].head_local)
    f["chin_z"] = float(bones["special04"].head_local[2])
    body = surf.groups["body"] > 0.5
    mid = body & (np.abs(co[:, 0]) < 0.004 * surf_size(surf))
    front = mid & (co[:, 2] > f["lip_top"]) & (co[:, 2] < f["eye"][2])
    i = np.where(front)[0]
    tip = i[np.argmin(co[i, 1])]
    f["nose_tip"] = co[tip]
    # nose base: the highest point between lip and tip where the profile turns back in (subnasale): approximate
    f["nose_base_z"] = f["lip_top"] + 0.62 * (f["nose_tip"][2] - f["lip_top"])
    fs = max(float(f["eye"][2] - f["mouth_z"]), 0.02)             # eye to mouth: the size of this face
    low = mid & (co[:, 2] < f["lip_bot"]) & (co[:, 2] > f["lip_bot"] - 0.8 * fs) & (co[:, 1] < f["lip_y"] + 0.6 * fs)
    j = np.where(low)[0]
    chin = j[np.argmin(co[j, 2] + co[j, 1])] if len(j) else tip
    # chin: lowest point of the jaw at the front
    f["chin"] = co[chin]
    f["ear_z"] = float(co[surf.groups["ears"] > 0.5][:, 2].min()) if (surf.groups["ears"] > 0.5).any() else f["mouth_z"]
    f["ear_y"] = float(co[surf.groups["ears"] > 0.5][:, 1].mean()) if (surf.groups["ears"] > 0.5).any() else 0.0
    f["half"] = (f["mouth_l"] - f["mouth_r"]) / 2
    return f


def surf_size(surf):
    return float((surf.co[:, 2].max() - surf.co[:, 2].min()) / 1.7)


def _brow_object(name, base, arm, colour, seed, s, shape=None):
    """Brow hairs as strands: the shape comes from one of the eyebrow proxies (its picture's opacity), fitted to this face."""
    rng = np.random.default_rng(seed)
    shapes = [n_ for n_ in catalogue("eyebrows") if n_.startswith("eyebrow0")]
    shape = shape or shapes[int(rng.integers(len(shapes)))]
    mhclo = _asset("eyebrows", shape)
    proxy = _S["Human"].add_mhclo_asset(mhclo, base, asset_type="Eyebrows", subdiv_levels=0, material_type="MAKESKIN")
    pm = proxy.data
    pco = _np_co(pm)
    pm.calc_loop_triangles()
    nt = len(pm.loop_triangles)
    tv = np.empty(nt * 3, np.int32); pm.loop_triangles.foreach_get("vertices", tv); tv = tv.reshape(nt, 3)
    tl = np.empty(nt * 3, np.int32); pm.loop_triangles.foreach_get("loops", tl); tl = tl.reshape(nt, 3)
    uvl = pm.uv_layers[0]
    uv = np.empty(len(pm.loops) * 2, np.float32)
    if hasattr(uvl, "uv"):
        uvl.uv.foreach_get("vector", uv)
    else:
        uvl.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2).astype(np.float64)
    tex = _mhmat(mhclo.replace(".mhclo", ".mhmat")).get("diffuseTexture") if os.path.exists(mhclo.replace(".mhclo", ".mhmat")) else None
    if tex is None:
        d = os.path.dirname(mhclo)
        tex = next((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".png")), None)
    img = bpy.data.images.load(tex, check_existing=True)
    w_, h_ = img.size
    px = np.empty(w_ * h_ * 4, np.float32)
    img.pixels.foreach_get(px)
    alpha = px.reshape(h_, w_, 4)[:, :, 3]
    a, b, c = (pco[tv[:, i]] for i in range(3))
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    want = int(2400 * (1.25 if s["sex"] > 0.5 else 0.95))
    cand = want * 10
    t = rng.choice(nt, size=cand, p=area / area.sum())
    r1 = np.sqrt(rng.random(cand)); r2 = rng.random(cand)
    bc = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
    P = (pco[tv[t]] * bc[:, :, None]).sum(1)
    UVp = (uv[tl[t]] * bc[:, :, None]).sum(1)
    ix = np.clip((UVp[:, 0] % 1.0 * w_).astype(int), 0, w_ - 1)
    iy = np.clip((UVp[:, 1] % 1.0 * h_).astype(int), 0, h_ - 1)
    keep = rng.random(cand) < alpha[iy, ix] ** 1.5
    P, t, UVp = P[keep][:want], t[keep][:want], UVp[keep][:want]
    # direction along the brow: the proxy's u direction (dP/du of its triangle), pointing away from the nose
    e1, e2 = pco[tv[t, 1]] - pco[tv[t, 0]], pco[tv[t, 2]] - pco[tv[t, 0]]
    du1, du2 = uv[tl[t, 1]] - uv[tl[t, 0]], uv[tl[t, 2]] - uv[tl[t, 0]]
    det = du1[:, 0] * du2[:, 1] - du2[:, 0] * du1[:, 1]
    det[np.abs(det) < 1e-12] = 1e-12
    dpdu = (e1 * du2[:, 1:2] - e2 * du1[:, 1:2]) / det[:, None]
    dpdu = _unit(dpdu)
    dpdu *= np.sign(dpdu[:, 0] * P[:, 0] + 1e-9)[:, None]            # outwards
    bpy.data.objects.remove(proxy)
    bpy.data.meshes.remove(pm)
    # project onto the skin
    surf = _Surface(base)
    bvh = surf.bvh()
    R = np.zeros((len(P), 3)); Nn = np.zeros((len(P), 3)); UV = np.zeros((len(P), 2))
    ok = np.zeros(len(P), bool)
    for i in range(len(P)):
        loc, nrm, idx, dist = bvh.find_nearest(Vector(P[i]))
        if loc is None:
            continue
        tr = surf._bvh_tris[idx]
        va, vb, vc = surf.co[surf.tv[tr]]
        v0, v1, v2 = vb - va, vc - va, np.array(loc) - va
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-18:
            continue
        w1 = (d11 * d20 - d01 * d21) / den
        w2 = (d00 * d21 - d01 * d20) / den
        bcx = np.array([1 - w1 - w2, w1, w2])
        R[i] = loc
        Nn[i] = _unit((surf.nrm[surf.tv[tr]] * bcx[:, None]).sum(0))
        UV[i] = (surf.uv[surf.tl[tr]] * bcx[:, None]).sum(0)
        ok[i] = True
    R, Nn, UV, dpdu = R[ok], Nn[ok], UV[ok], dpdu[ok]
    eye = np.array(arm.data.bones["eye.L"].head_local)
    k = abs(eye[0]) / 0.0293
    x = (np.abs(R[:, 0]) - abs(eye[0])) / (0.025 * k)             # -1 at the inner end .. 1 at the tail
    up = 0.85 - 0.75 * _smooth(-1.0, 0.0, x) - 0.35 * _smooth(0.0, 1.0, x)
    g = _unit(dpdu + np.array([0, 0, 1.0])[None, :] * up[:, None])
    tdir = _unit(g - Nn * (g * Nn).sum(1, keepdims=True))
    K = 4
    L = rng.uniform(0.0055, 0.009, len(R)) * k
    d = _unit(tdir * 0.92 + Nn * 0.3)
    tt = np.linspace(0, 1, K)[None, :, None]
    pts = R[:, None, :] + d[:, None, :] * (L[:, None, None] * tt) - Nn[:, None, :] * (L[:, None, None] * 0.2 * tt ** 2)
    pts += rng.normal(0, 0.0001, pts.shape) * tt
    mat = _hair_material(name, colour, 0.0, 0.4)
    ob = _curves_object(name, base, pts.astype(np.float32), UV, 3.4e-5, 1.3e-5, mat)
    ob["hk_brow_shape"] = shape
    return ob


def _beard_object(name, base, arm, bd, seed, s):
    style = bd.get("style", "short")
    if style not in BEARDS:
        raise KeyError("humankit: beard %r; known: %s" % (style, ", ".join(sorted(BEARDS))))
    st = dict(BEARDS[style])
    if bd.get("length") is not None:
        st["length"] = bd["length"]
    rng = np.random.default_rng(seed)
    surf = _Surface(base)
    f = _face_frame(surf, arm)
    co = surf.co
    cen = co[surf.tv].mean(1)
    nrm = _unit(surf.nrm[surf.tv].mean(1))
    half = f["half"]
    k = half / 0.026
    x = np.abs(cen[:, 0])
    z = cen[:, 2]
    y = cen[:, 1]
    lips_tri = (surf.groups["lips"][surf.tv] > 0.5).any(1)
    skin = surf.body_tri & ~lips_tri
    # moustache: between the nose base and the upper lip, a little wider than the mouth
    mo = skin & (z > f["lip_top"] - 0.001 * k) & (z < f["nose_base_z"]) & (x < half * 1.25) & (y < f["lip_y"] + 0.02 * k) & (nrm[:, 1] < -0.2)
    mo_w = mo * (1 - _smooth(half * 1.0, half * 1.25, x))
    # beard: below a line from under the mouth corner up to the ear lobe; chin, jaw, under the jaw to the top of the neck
    ear_x = float(np.abs(co[surf.groups["ears"] > 0.5][:, 0]).min()) if (surf.groups["ears"] > 0.5).any() else half * 3
    tline = np.clip((x - half * 0.9) / max(ear_x - half * 0.9, 1e-3), 0, 1)
    upper = (f["mouth_z"] - 0.004 * k) * (1 - tline) + (f["ear_z"] + 0.012 * k) * tline
    lower = f["chin"][2] - (0.028 + 0.02 * tline) * k
    be = skin & (z < upper) & (z > lower) & (y < f["ear_y"] - 0.005 * k) & ((z < f["lip_bot"] - 0.002 * k) | (x > half * 0.95))
    be_w = be * _smooth(lower, lower + 0.012 * k, z) * _smooth(upper, upper - 0.008 * k, z)
    go = be & (x < half * 0.9) & (z > f["chin"][2] - 0.02 * k)
    region = st["region"].split("+")
    w = np.zeros(len(cen))
    if "beard" in region:
        w = np.maximum(w, be_w)
    if "goatee" in region:
        w = np.maximum(w, go * 1.0)
    if "moustache" in region:
        w = np.maximum(w, mo_w * 1.4)
    n = int(st["strands"] * bd.get("density", 1.0))
    P, Nn, UV, tri, bc = surf.sample(w, n, rng)
    if len(P) == 0:
        raise RuntimeError("humankit: empty beard region")
    K = int(st["k"])
    L = float(st["length"]) * k * rng.uniform(0.7, 1.1, len(P))
    over_lip = (P[:, 2] > f["lip_top"] - 0.001 * k) & (np.abs(P[:, 0]) < half * 1.3) & (P[:, 2] < f["nose_base_z"] + 0.002)
    if style != "moustache":
        L = np.where(over_lip, np.minimum(L, 0.009 * k), L)            # a beard's moustache does not hang over the mouth
    down = np.array([0.0, -0.25, -1.0])
    g = np.tile(down, (len(P), 1))
    # moustache hairs run sideways and down from the philtrum
    is_mo = (P[:, 2] > f["lip_top"] - 0.001 * k) & (np.abs(P[:, 0]) < half * 1.3) & (P[:, 2] < f["nose_base_z"] + 0.002)
    g[is_mo] = _unit(np.stack([np.sign(P[is_mo, 0]) * 0.9, -0.1 * np.ones(is_mo.sum()), -0.7 * np.ones(is_mo.sum())], 1))
    t = _unit(g - Nn * (g * Nn).sum(1, keepdims=True))
    lift = float(st["lift"])
    d = _unit(t * (1 - lift) + Nn * lift)
    tt = np.linspace(0, 1, K)[None, :, None]
    pts = P[:, None, :] + d[:, None, :] * (L[:, None, None] * tt) + np.array([0, 0, -1.0])[None, None, :] * (L[:, None, None] * 0.35 * st["bend"] * tt ** 2)
    pts += rng.normal(0, 1, pts.shape) * (L[:, None, None] * 0.06) * tt
    mat = _hair_material(name, bd.get("colour", "brown"), float(bd.get("grey", 0.0)), 0.42)
    v = np.zeros(len(co))
    for j in range(3):
        np.maximum.at(v, surf.tv[:, j], np.clip(w, 0.0, 1.0))
    v *= 0.4 if style == "stubble" else 0.75
    at = base.data.attributes.get("hk_scalp") or base.data.attributes.new("hk_scalp", "FLOAT", "POINT")
    a = np.zeros(len(co), np.float32)
    at.data.foreach_get("value", a)
    at.data.foreach_set("value", np.maximum(a, v.astype(np.float32)))
    return _curves_object(name, base, pts.astype(np.float32), UV, 8.0e-5, 4.0e-5, mat)


# ==================================================================================================== performance
# People are posed by goals, not by bone angles: hk.key(arm, frame, hand_R=..., foot_L=..., look=..., face=...) stores
# goals on a time line, hk.bake_keys(arm, a, b) solves every frame (two-bone IK for arms and legs, planted feet, head
# and eyes, fingers, face units) and writes plain FK rotation keys and shape-key keys. Nothing of humankit is needed
# to play the result back. hk.check() then measures the baked animation from Blender's own evaluated bones.
_RIGS = {}
_GOALS = {}
_FINGERS = ("thumb", "index", "middle", "ring", "pinky")
_CHANNELS = ("hips", "turn", "bow", "lean", "side", "twist", "foot_L", "foot_R", "hand_L", "hand_R", "look", "look_head",
             "head", "fingers_L", "fingers_R", "face")


def _frame(u, w):
    """Rotation matrix whose first column is unit(u) and whose third is the part of w perpendicular to u."""
    x = Vector(u).normalized()
    z = Vector(w) - x * Vector(w).dot(x)
    if z.length < 1e-9:
        z = x.orthogonal()
    z.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def _rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, Vector(axis).normalized())


def _seg_dist(p1, q1, p2, q2):
    """Shortest distance between two segments."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = d1.dot(d1), d2.dot(d2), d2.dot(r)
    if a <= 1e-12 and e <= 1e-12:
        return r.length
    if a <= 1e-12:
        s, t = 0.0, min(max(f / e, 0.0), 1.0)
    else:
        c = d1.dot(r)
        if e <= 1e-12:
            t, s = 0.0, min(max(-c / a, 0.0), 1.0)
        else:
            b = d1.dot(d2)
            den = a * e - b * b
            s = min(max((b * f - c * e) / den, 0.0), 1.0) if den > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(max(-c / a, 0.0), 1.0)
            elif t > 1.0:
                t, s = 1.0, min(max((b - c) / a, 0.0), 1.0)
    return ((p1 + d1 * s) - (p2 + d2 * t)).length


class _Rig:
    """Rest data of one person's armature: joints, hand and foot frames, finger axes, limb radii."""

    def __init__(self, arm):
        B = arm.data.bones
        self.key = (arm.data.name, len(B))
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in B}
        self.rest = {b.name: b.matrix_local.copy() for b in B}
        self.rest3 = {n: m.to_3x3() for n, m in self.rest.items()}
        self.rel = {b.name: (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local.copy() for b in B}
        self.head = {b.name: b.head_local.copy() for b in B}
        self.tail = {b.name: b.tail_local.copy() for b in B}
        self.root = next(b.name for b in B if b.parent is None)
        has = self.rest.__contains__
        self.spine = [n for n in ("spine05", "spine04", "spine03", "spine02", "spine01") if has(n)]
        self.neck = [n for n in ("neck01", "neck02", "neck03", "head") if has(n)]
        self.chest = self.spine[-1]
        self.arms, self.legs, self.fingers, self.hand, self.foot = {}, {}, {}, {}, {}
        body = parts(arm).get("body")
        co = nrm = None
        W = {}
        if body is not None:
            me = body.data
            co = _np_co(me)
            a = np.empty(len(co) * 3, np.float32)
            me.vertex_normals.foreach_get("vector", a)
            nrm = a.reshape(-1, 3).astype(np.float64)
            W = _vgroups(body, [b.name for b in B] + ["fingernails", "body"])
        self.radius = {}
        if co is not None:
            for b in B:
                w = W[b.name] > 0.5
                if w.sum() >= 6:
                    h, t = np.array(b.head_local), np.array(b.tail_local)
                    d = t - h
                    L = max(float(d @ d), 1e-12)
                    s = np.clip(((co[w] - h) @ d) / L, 0, 1)
                    self.radius[b.name] = float(np.percentile(np.linalg.norm(co[w] - (h + s[:, None] * d), axis=1), 60))
        self.height = float(arm.get("hk_height", 1.7))
        for S in "LR":
            sx = 1.0 if S == "L" else -1.0
            A = dict(clav="clavicle." + S, sh="shoulder01." + S, upper="upperarm01." + S, upper_tw="upperarm02." + S,
                     lower="lowerarm01." + S, lower_tw="lowerarm02." + S, hand="wrist." + S)
            A["a0"], A["b0"], A["c0"] = self.head[A["upper"]], self.head[A["lower"]], self.head[A["hand"]]
            A["len"] = (A["b0"] - A["a0"]).length + (A["c0"] - A["b0"]).length
            self.arms[S] = A
            Lg = dict(upper="upperleg01." + S, upper_tw="upperleg02." + S, lower="lowerleg01." + S, lower_tw="lowerleg02." + S,
                      foot="foot." + S)
            Lg["a0"], Lg["b0"], Lg["c0"] = self.head[Lg["upper"]], self.head[Lg["lower"]], self.head[Lg["foot"]]
            Lg["len"] = (Lg["b0"] - Lg["a0"]).length + (Lg["c0"] - Lg["b0"]).length
            Lg["toes"] = [n for n in self.rest if n.startswith("toe") and n.endswith("-1." + S)]
            self.legs[S] = Lg
            F = {nm: ["finger%d-%d.%s" % (i + 1, j, S) for j in (1, 2, 3)] for i, nm in enumerate(_FINGERS)}
            self.fingers[S] = F
            # hand frame: f towards the fingers, a towards the thumb side, pn out of the palm
            W0 = self.head[A["hand"]]
            K = {nm: self.head[F[nm][0]] for nm in _FINGERS}
            f0 = (K["middle"] - W0).normalized()
            a0 = (K["index"] - K["pinky"])
            a0 = (a0 - f0 * a0.dot(f0)).normalized()
            pn0 = f0.cross(a0).normalized()
            dorsal = {}
            if co is not None:
                nails = np.where((W["fingernails"] > 0.5) & (co[:, 0] * sx > 0))[0]
                if len(nails):
                    tips = np.array([self.tail[F[nm][2]] for nm in _FINGERS])
                    near = np.argmin(((co[nails][:, None, :] - tips[None]) ** 2).sum(-1), 1)
                    for i, nm in enumerate(_FINGERS):
                        sel = nails[near == i]
                        if len(sel):
                            dorsal[nm] = Vector(_unit(nrm[sel].mean(0)))
            dsum = sum((dorsal[nm] for nm in _FINGERS[1:] if nm in dorsal), Vector((0, 0, 0)))
            if dsum.length > 1e-6:
                if pn0.dot(dsum) > 0:
                    pn0 = -pn0
            elif pn0.z > 0:                              # no nails found: in the A-pose the palms face down
                pn0 = -pn0
            size = (K["middle"] - W0).length
            H = dict(W0=W0, f0=f0, a0=a0, pn0=pn0, size=size, K=K,
                     palm=W0 + (K["middle"] - W0) * 0.62 + pn0 * (0.14 * size),
                     grip=W0 + (K["middle"] - W0) * 0.9 + (K["ring"] - K["middle"]) * 0.3 + pn0 * (0.13 * size),
                     tips=self.tail[F["middle"][2]], wrist=W0)
            # finger joint axes (armature rest space) with signs calibrated: flexing moves the tip towards pn0
            ax = {}
            for nm in _FINGERS[1:]:
                d = dorsal.get(nm, -pn0)
                b1 = F[nm][0]
                dirn = (self.tail[F[nm][2]] - self.head[b1]).normalized()
                flex = dirn.cross(-d)
                flex = (flex - dirn * flex.dot(dirn)).normalized()
                if (Matrix.Rotation(0.2, 3, flex) @ dirn).dot(pn0) < dirn.dot(pn0):
                    flex = -flex
                spread = flex.cross(dirn).normalized()            # about this: sideways in the palm's plane
                if (Matrix.Rotation(0.2, 3, spread) @ dirn).dot(a0) < dirn.dot(a0):
                    spread = -spread
                ax[nm] = dict(flex=flex, spread=spread)
            t1 = F["thumb"][0]
            td = (self.tail[F["thumb"][2]] - self.head[t1]).normalized()
            dth = dorsal.get("thumb", (a0 - pn0).normalized())
            tflex = td.cross(-dth)
            tflex = (tflex - td * tflex.dot(td)).normalized()
            to_index = (K["index"] + pn0 * 0.3 * size - self.tail[F["thumb"][2]]).normalized()
            if ((Matrix.Rotation(0.3, 3, tflex) @ td) - td).dot(to_index) < 0:
                tflex = -tflex
            palmar = td.cross(pn0).normalized()                   # +: the thumb leaves the palm's plane towards pn0
            if (Matrix.Rotation(0.2, 3, palmar) @ td).dot(pn0) < td.dot(pn0):
                palmar = -palmar
            radial = Vector(pn0)                                  # +: the thumb closes on the index finger
            if (Matrix.Rotation(0.2, 3, radial) @ td).dot(f0) < td.dot(f0):
                radial = -radial
            twist = Vector(td)                                    # +: the pad turns to face the fingers
            if (Matrix.Rotation(0.2, 3, twist) @ dth).dot(a0) < dth.dot(a0):
                twist = -twist
            ax["thumb"] = dict(flex=tflex, palmar=palmar, radial=radial, twist=twist)
            H["axes"] = ax
            H["dorsal"] = dorsal
            # where a bar lies in a power grip: across the palm under the knuckles, oblique (the little finger's
            # knuckle is nearer the wrist); 'grip' is the middle of that line on the palm's skin
            Pi = W0 + (K["index"] - W0) * 0.86 + pn0 * (0.13 * size)
            Pp = W0 + (K["pinky"] - W0) * 0.86 + pn0 * (0.11 * size)
            bar = Pi - Pp
            H["bar"] = (bar - pn0 * bar.dot(pn0)).normalized()
            H["grip"] = (Pi + Pp) * 0.5
            self.hand[S] = H
            # foot frame: ground point under the ankle, heading, heel and ball pivots
            A0 = Lg["c0"]
            g0 = Vector((A0.x, A0.y, 0.0))
            heel_y, toe_y = A0.y + 0.06, A0.y - 0.17
            if co is not None:
                names = [Lg["foot"]] + [n for n in self.rest if n.startswith("toe") and n.endswith("." + S)]
                m = np.zeros(len(co), bool)
                for n_ in names:
                    m |= W[n_] > 0.4
                m &= co[:, 2] < A0.z + 0.02
                if m.sum() > 10:
                    heel_y, toe_y = float(co[m, 1].max()), float(co[m, 1].min())
            ball = [self.head[n] for n in Lg["toes"]]
            by = float(np.mean([b.y for b in ball])) if ball else A0.y - 0.6 * (A0.y - toe_y)
            bx = float(np.mean([b.x for b in ball])) if ball else A0.x
            h0 = Vector((bx - A0.x, by - A0.y, 0.0))
            h0 = h0.normalized() if h0.length > 1e-4 else Vector((0, -1, 0))
            self.foot[S] = dict(A0=A0, g0=g0, h0=h0, heel=Vector((A0.x, heel_y - 0.012, 0.0)), ball=Vector((bx, by, 0.0)),
                                toe=Vector((bx, toe_y, 0.0)), length=heel_y - toe_y)
        self.eyes = [n for n in ("eye.L", "eye.R") if has(n)]
        self.controlled = None


def _rig(arm):
    r = _RIGS.get(arm.name)
    if r is None or r.key != (arm.data.name, len(arm.data.bones)):
        r = _RIGS[arm.name] = _Rig(arm)
    return r


class _Pose:
    """Bone rotations of one moment, evaluated like Blender does (pose = parent pose x rest offset x basis)."""

    def __init__(self, rig):
        self.rig = rig
        self.q = {}
        self.off = Vector((0.0, 0.0, 0.0))        # offset of the root bone, armature space
        self._m = {}

    def mat(self, n):
        m = self._m.get(n)
        if m is None:
            r = self.rig
            p = r.parent[n]
            if p:
                m = self.mat(p) @ r.rel[n]
            else:
                m = Matrix.Translation(self.off) @ r.rest[n]
            q = self.q.get(n)
            if q is not None:
                m = m @ q.to_matrix().to_4x4()
            self._m[n] = m
        return m

    def pos(self, n):
        return self.mat(n).translation.copy()

    def base3(self, n):
        r = self.rig
        p = r.parent[n]
        return (self.mat(p) @ r.rel[n]).to_3x3() if p else r.rest3[n].copy()

    def local(self, n, quat):
        self.q[n] = quat
        self._m.clear()

    def orient(self, n, R3):
        """Give the bone this orientation in armature space."""
        self.q[n] = (self.base3(n).inverted() @ R3).to_quaternion()
        self._m.clear()

    def turn(self, n, R3):
        """Rotate the bone, and what hangs on it, by an armature-space rotation."""
        self.orient(n, R3 @ self.mat(n).to_3x3())

    def delta(self, n):
        """Rotation from rest to now, armature space."""
        return self.mat(n).to_3x3() @ self.rig.rest3[n].inverted()

    def point(self, n, p0):
        """Where a point that is rigid with bone n (given in armature rest space) is now."""
        return self.mat(n) @ (self.rig.rest[n].inverted() @ Vector(p0))


def _ik2(pose, upper, upper_tw, lower, a0, b0, c0, target, pole, rest_pole):
    """Two-bone limb: put the end joint on target, the middle joint towards pole. The hinge keeps its own plane, so
    the limb does not twist against its joint; half of the first bone's twist goes to its twist bone."""
    rig = pose.rig
    a = pose.pos(upper)
    l1, l2 = (b0 - a0).length, (c0 - b0).length
    v = Vector(target) - a
    d = v.length
    dc = min(max(d, abs(l1 - l2) * 1.05 + 1e-4), (l1 + l2) * 0.9995)
    n = v / d if d > 1e-9 else Vector((0, 0, -1))
    p = Vector(pole) - n * Vector(pole).dot(n)
    if p.length < 1e-6:
        p = n.orthogonal()
    p.normalize()
    cosA = min(max((l1 * l1 + dc * dc - l2 * l2) / (2 * l1 * dc), -1.0), 1.0)
    sinA = math.sqrt(max(0.0, 1.0 - cosA * cosA))
    b = a + (n * cosA + p * sinA) * l1
    t = a + n * dc
    m = n.cross(p)
    n0 = (c0 - a0).normalized()
    p0 = (b0 - a0) - n0 * (b0 - a0).dot(n0)
    rp = Vector(rest_pole) - n0 * Vector(rest_pole).dot(n0)
    rp.normalize()
    if p0.length < 0.01 * l1 or p0.normalized().dot(rp) < 0.3:
        p0 = rp
    m0 = n0.cross(p0.normalized())
    R1 = _frame(b - a, m) @ _frame(b0 - a0, m0).transposed()
    R2 = _frame(t - b, m) @ _frame(c0 - b0, m0).transposed()
    pose.local(upper_tw, Quaternion())
    pose.orient(upper, R1 @ rig.rest3[upper])
    try:
        sw, tw = pose.q[upper].to_swing_twist("Y")
        pose.local(upper, sw @ Quaternion((0, 1, 0), tw * 0.5))
        pose.local(upper_tw, Quaternion((0, 1, 0), tw * 0.5))
    except Exception:
        pass
    pose.orient(lower, R2 @ rig.rest3[lower])
    return t, d - dc


# ------------------------------------------------------------------------------------------------------- fingers
# degrees from the rest hand: fingers (knuckle, middle joint, end joint, spread), thumb (out of the palm's plane,
# towards the index finger, turn of the pad, middle joint, end joint)
FINGER_POSES = {
    "open": dict(index=(-4, 0, 0, 5), middle=(-4, 0, 0, 0), ring=(-4, 0, 0, -4), pinky=(-4, 0, 0, -9), thumb=(6, -14, 0, 0, 0)),
    "relaxed": dict(index=(16, 24, 12, 1), middle=(20, 28, 14, 0), ring=(24, 30, 15, -1), pinky=(28, 32, 16, -3), thumb=(14, 6, 8, 10, 12)),
    "fist": dict(index=(80, 96, 58, 0), middle=(84, 98, 60, 0), ring=(86, 98, 60, 0), pinky=(88, 96, 58, 0), thumb=(34, 22, 26, 34, 52)),
    "hold_flat": dict(index=(4, 8, 4, 5), middle=(4, 8, 4, 0), ring=(4, 8, 4, -4), pinky=(6, 8, 4, -9), thumb=(4, -22, 0, 0, 4)),
    "pinch": dict(index=(46, 40, 22, 0), middle=(60, 68, 34, 0), ring=(68, 76, 38, 0), pinky=(74, 80, 40, 0), thumb=(40, 12, 30, 22, 26)),
    "point": dict(index=(0, 2, 0, 0), middle=(84, 98, 60, 0), ring=(86, 98, 60, 0), pinky=(88, 96, 58, 0), thumb=(34, 22, 26, 34, 50)),
}
_CURL = (88.0, 100.0, 62.0)


def _finger_angles(val):
    """Any finger goal that needs no solving -> {finger: [angles]}; None if it must be solved (grip, wrap)."""
    if val is None:
        val = "relaxed"
    if isinstance(val, str):
        if val not in FINGER_POSES:
            raise KeyError("humankit: finger pose %r; known: %s, ('grip', diameter), ('wrap', object)" % (val, ", ".join(FINGER_POSES)))
        return {k: list(v) for k, v in FINGER_POSES[val].items()}
    if isinstance(val, dict) and all(k in _FINGERS for k in val) and all(isinstance(v, (list, tuple)) for v in val.values()) \
            and len(val) == 5:
        return {k: list(v) for k, v in val.items()}
    if isinstance(val, dict):
        out = _finger_angles(val.get("pose", "relaxed"))
        if out is None:
            return None
        for k, v in val.items():
            if k == "pose":
                continue
            if k == "curl":                               # all four fingers
                for nm in _FINGERS[1:]:
                    out[nm][:3] = [c * float(v) for c in _CURL]
            elif k == "spread":
                for nm, s in zip(_FINGERS[1:], (1.0, 0.0, -0.8, -1.8)):
                    out[nm][3] = s * float(v)
            elif k in _FINGERS:
                if isinstance(v, (int, float)):
                    if k == "thumb":
                        out[k] = [10 + 30 * v, 25 * v, 28 * v, 40 * v, 55 * v]
                    else:
                        out[k][:3] = [c * float(v) for c in _CURL]
                else:
                    out[k] = list(v) + out[k][len(v):]
            else:
                raise KeyError("humankit: finger goal field %r" % k)
        return out
    return None


def _apply_fingers(pose, S, ang):
    rig = pose.rig
    H = rig.hand[S]
    F = rig.fingers[S]
    for nm in _FINGERS[1:]:
        a = ang[nm]
        ax = H["axes"][nm]
        for j, b in enumerate(F[nm]):
            R = rig.rest3[b].inverted()
            q = Quaternion(R @ ax["flex"], math.radians(a[j]))
            if j == 0 and a[3]:
                q = Quaternion(R @ ax["spread"], math.radians(a[3])) @ q
            pose.q[b] = q
    a = ang["thumb"]
    ax = H["axes"]["thumb"]
    b1, b2, b3 = F["thumb"]
    R = rig.rest3[b1].inverted()
    pose.q[b1] = (Quaternion(R @ ax["radial"], math.radians(a[1])) @ Quaternion(R @ ax["palmar"], math.radians(a[0]))
                  @ Quaternion(R @ ax["twist"], math.radians(a[2])))
    pose.q[b2] = Quaternion(rig.rest3[b2].inverted() @ ax["flex"], math.radians(a[3]))
    pose.q[b3] = Quaternion(rig.rest3[b3].inverted() @ ax["flex"], math.radians(a[4]))
    pose._m.clear()


def _finger_gap(pose, S, nm, j, sdf):
    """Smallest distance between the skin of finger nm (segments j..end) and the thing, armature space."""
    rig = pose.rig
    F = rig.fingers[S][nm]
    size = rig.hand[S]["size"]
    best = 1e9
    for k in range(j, 3):
        b = F[k]
        r = rig.radius.get(b, 0.085 * size)
        h = pose.pos(b)
        t = pose.point(b, rig.tail[b])
        pts = [h + (t - h) * u for u in ((0.3, 0.55, 0.8, 1.0) if k == j else (0.0, 0.3, 0.55, 0.8, 1.0))]
        best = min(best, min(sdf(p) - r for p in pts))
    return best


def _close_hand(pose, S, sdf, start, pad=0.0008, step=2.0, free=True):
    """Close the fingers on a thing until their skin touches it: joint after joint, from the knuckle out; the thumb
    comes down from out of the palm's plane. Returns the angles and the gap left per finger (metres, negative =
    the finger is inside the thing even when straight)."""
    ang = {k: list(v) for k, v in start.items()}
    lim = (96.0, 106.0, 72.0)
    gaps = {}
    for nm in _FINGERS[1:]:
        _apply_fingers(pose, S, ang)
        if _finger_gap(pose, S, nm, 0, sdf) < pad:           # touching already: open until free (to -25 degrees)
            while ang[nm][0] > -25 and _finger_gap(pose, S, nm, 0, sdf) < pad:
                ang[nm][0] -= step
                _apply_fingers(pose, S, ang)
        for j in range(3):
            while ang[nm][j] < lim[j]:
                ang[nm][j] += step
                _apply_fingers(pose, S, ang)
                if _finger_gap(pose, S, nm, j, sdf) < pad:
                    ang[nm][j] -= step
                    break
        _apply_fingers(pose, S, ang)
        gaps[nm] = _finger_gap(pose, S, nm, 0, sdf)
        if gaps[nm] > 0.006 and free:                        # nothing there to hold: stay relaxed, not a fist
            ang[nm] = list(FINGER_POSES["relaxed"][nm])
            _apply_fingers(pose, S, ang)
            gaps[nm] = _finger_gap(pose, S, nm, 0, sdf)
    nm = "thumb"
    _apply_fingers(pose, S, ang)
    rig = pose.rig
    caps = []
    for fn in _FINGERS[1:]:
        for b in rig.fingers[S][fn]:
            caps.append((pose.pos(b), pose.point(b, rig.tail[b]), rig.radius.get(b, 0.085 * rig.hand[S]["size"])))
    thing = sdf

    def sdf(p):                                              # the thing, or a finger that already holds it
        d = thing(p)
        for a, b, r in caps:
            ab = b - a
            t = min(max((p - a).dot(ab) / max(ab.length_squared, 1e-12), 0.0), 1.0)
            d = min(d, (p - (a + ab * t)).length - r)
        return d
    if _finger_gap(pose, S, nm, 0, sdf) < pad:
        while ang[nm][0] < 80 and _finger_gap(pose, S, nm, 0, sdf) < pad:
            ang[nm][0] += step
            _apply_fingers(pose, S, ang)
    while ang[nm][0] > -12:                                  # down towards the palm
        ang[nm][0] -= step
        _apply_fingers(pose, S, ang)
        if _finger_gap(pose, S, nm, 0, sdf) < pad:
            ang[nm][0] += step
            break
    for j, i in ((1, 3), (2, 4)):
        while ang[nm][i] < (55.0, 70.0)[j - 1]:
            ang[nm][i] += step
            _apply_fingers(pose, S, ang)
            if _finger_gap(pose, S, nm, j, sdf) < pad:
                ang[nm][i] -= step
                break
    _apply_fingers(pose, S, ang)
    gaps[nm] = _finger_gap(pose, S, nm, 0, thing)
    return ang, gaps


def _grip_angles(rig, S, diameter):
    """Fingers closed on a bar of this diameter lying across the palm (computed once per hand and size)."""
    key = ("grip", S, round(float(diameter), 4))
    cache = rig.__dict__.setdefault("_grips", {})
    if key not in cache:
        H = rig.hand[S]
        r = float(diameter) / 2.0
        C = H["grip"] + H["pn0"] * r
        u = H["bar"]
        pose = _Pose(rig)

        def sdf(p):
            d = p - C
            return (d - u * d.dot(u)).length - r
        start = _finger_angles("open")
        start["thumb"] = [58.0, 4.0, 24.0, 0.0, 0.0]
        cache[key] = _close_hand(pose, S, sdf, start)[0]
    return {k: list(v) for k, v in cache[key].items()}


def _mesh_sdf(obj, Minv_arm):
    """Signed distance (armature space in, metres out) to a mesh object as it is at the current frame."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    M = obj.matrix_world
    verts = [M @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    bvh = BVHTree.FromPolygons(verts, polys)
    Mw = Minv_arm.inverted()

    def sdf(p):
        pw = Mw @ p
        loc, nrm, idx, dist = bvh.find_nearest(pw)
        if loc is None:
            return 1e9
        return -dist if (pw - loc).dot(nrm) < 0 else dist
    return sdf


# ---------------------------------------------------------------------------------------------------------- face
EXPRESSIONS = {  # name -> face units (ARKit names, hk.FACE_UNITS); weights add up and are clipped to 0..1
    "smile": dict(mouthSmileLeft=0.92, mouthSmileRight=0.92, cheekSquintLeft=0.35, cheekSquintRight=0.35, eyeSquintLeft=0.3,
                  eyeSquintRight=0.3, mouthUpperUpLeft=0.2, mouthUpperUpRight=0.2, jawOpen=0.08, mouthDimpleLeft=0.15,
                  mouthDimpleRight=0.15),
    "smile_closed": dict(mouthSmileLeft=0.72, mouthSmileRight=0.72, cheekSquintLeft=0.25, cheekSquintRight=0.25,
                         eyeSquintLeft=0.18, eyeSquintRight=0.18, mouthDimpleLeft=0.2, mouthDimpleRight=0.2),
    "squint": dict(eyeSquintLeft=1.0, eyeSquintRight=1.0, cheekSquintLeft=0.3, cheekSquintRight=0.3),
    "brow_up": dict(browInnerUp=1.0, browOuterUpLeft=1.0, browOuterUpRight=1.0),
    "brow_down": dict(browDownLeft=1.0, browDownRight=1.0),
    "jaw_open": dict(jawOpen=1.0),
    "blink": dict(eyeBlinkLeft=1.0, eyeBlinkRight=1.0),
    "surprise": dict(browInnerUp=1.0, browOuterUpLeft=1.0, browOuterUpRight=1.0, eyeWideLeft=1.0, eyeWideRight=1.0,
                     jawOpen=0.4, mouthFunnel=0.2),
    "frown": dict(mouthFrownLeft=1.0, mouthFrownRight=1.0, browDownLeft=0.5, browDownRight=0.5),
    "sad": dict(browInnerUp=0.8, mouthFrownLeft=0.6, mouthFrownRight=0.6, mouthShrugLower=0.3),
    "focus": dict(browDownLeft=0.4, browDownRight=0.4, eyeSquintLeft=0.3, eyeSquintRight=0.3, mouthPressLeft=0.3,
                  mouthPressRight=0.3),
    "pucker": dict(mouthPucker=1.0),
    "oh": dict(jawOpen=0.3, mouthFunnel=0.6),
    "sneer": dict(noseSneerLeft=1.0, noseSneerRight=1.0),
    "puff": dict(cheekPuff=1.0),
    "wide": dict(eyeWideLeft=1.0, eyeWideRight=1.0),
    "laugh": dict(mouthSmileLeft=0.95, mouthSmileRight=0.95, jawOpen=0.42, cheekSquintLeft=0.42, cheekSquintRight=0.42,
                  eyeSquintLeft=0.6, eyeSquintRight=0.6, mouthUpperUpLeft=0.4, mouthUpperUpRight=0.4, browOuterUpLeft=0.2,
                  browOuterUpRight=0.2),
    "smile_teeth": dict(mouthSmileLeft=0.95, mouthSmileRight=0.95, jawOpen=0.14, cheekSquintLeft=0.35, cheekSquintRight=0.35,
                        eyeSquintLeft=0.3, eyeSquintRight=0.3, mouthUpperUpLeft=0.5, mouthUpperUpRight=0.5,
                        mouthLowerDownLeft=0.12, mouthLowerDownRight=0.12),
}


def _face_weights(val):
    out = {}
    for k, w in (val or {}).items():
        if k in EXPRESSIONS:
            for u, x in EXPRESSIONS[k].items():
                out[u] = out.get(u, 0.0) + x * float(w)
        elif k in FACE_UNITS:
            out[k] = out.get(k, 0.0) + float(w)
        else:
            raise KeyError("humankit: expression %r; known: %s, or a face unit of hk.FACE_UNITS" % (k, ", ".join(EXPRESSIONS)))
    return out


# --------------------------------------------------------------------------------------------------------- goals
def _goals(arm):
    return _GOALS.setdefault(arm.name, {"ch": {}, "idle": [], "solved": {}, "gaps": {}, "baked": {}, "lastq": {}})


def key(arm, frame, ease="smooth", **goals):
    """Set goals of a person at a frame (see README: hips, turn, bow, lean, side, twist, foot_L/R, hand_L/R, look,
    look_head, head, fingers_L/R, face). A goal holds until its next key; between two keys it moves with `ease`
    ("smooth", "linear", "in", "out", "hold"), which belongs to the key the move arrives at. Nothing moves until
    hk.bake_keys()."""
    G = _goals(arm)
    for ch, val in goals.items():
        if ch not in _CHANNELS:
            raise KeyError("humankit.key: unknown goal %r; goals: %s" % (ch, ", ".join(_CHANNELS)))
        lst = G["ch"].setdefault(ch, [])
        lst[:] = [k for k in lst if k[0] != float(frame)]
        lst.append((float(frame), val, ease))
        lst.sort(key=lambda k: k[0])
    return arm


def clear_goals(arm, *channels):
    """Forget the goals of a person (all, or the channels named)."""
    G = _goals(arm)
    if not channels:
        _GOALS.pop(arm.name, None)
    for c in channels:
        G["ch"].pop(c, None)


def _chan(G, ch, f):
    lst = G["ch"].get(ch)
    if not lst:
        return None, None, 0.0, None, None
    k0 = k1 = None
    for k in lst:
        if k[0] <= f:
            k0 = k
        else:
            k1 = k
            break
    if k0 is None:
        return k1[1], k1[1], 0.0, k1[0], k1[0]
    if k1 is None:
        return k0[1], k0[1], 0.0, k0[0], k0[0]
    t = (f - k0[0]) / (k1[0] - k0[0])
    e = k1[2]
    if e == "smooth":
        t = t * t * (3 - 2 * t)
    elif e == "hold":
        t = 0.0
    elif e == "in":
        t = t * t
    elif e == "out":
        t = 1 - (1 - t) ** 2
    return k0[1], k1[1], t, k0[0], k1[0]


def _is_obj(v):
    return isinstance(v, bpy.types.Object)


def _has_obj(v):
    if _is_obj(v):
        return True
    if isinstance(v, dict):
        return any(_has_obj(x) for x in v.values())
    if isinstance(v, (tuple, list)):
        return any(_has_obj(x) for x in v)
    return False


def _world_point(v):
    """(x, y, z) | object | (object, point in its own space) | a person (the middle of the eyes) -> world point."""
    if _is_obj(v):
        if v.type == "ARMATURE" and v.get("hk_version"):
            return point(v, "eyes")
        return v.matrix_world.translation.copy()
    if isinstance(v, (tuple, list)) and len(v) == 2 and _is_obj(v[0]):
        if isinstance(v[1], str):
            return point(v[0], v[1])
        return v[0].matrix_world @ Vector(v[1])
    v = Vector(v)
    return v.to_3d() if len(v) == 2 else v


def _world_dir(v):
    if isinstance(v, (tuple, list)) and len(v) == 2 and _is_obj(v[0]):
        return (v[0].matrix_world.to_3x3() @ Vector(v[1])).normalized()
    return Vector(v).normalized()


def _lerp(a, b, t):
    return a + (b - a) * t


def _foot_resolve(rig, S, val, Mi):
    """A foot goal -> ground point under the ankle, heading angle, heel and toe lift, knee hint (armature space)."""
    Ft = rig.foot[S]
    out = dict(g=Ft["g0"].copy(), psi=0.0, heel=0.0, toe=0.0, knee=None)
    if val is None or (isinstance(val, str) and val == "rest"):
        return out
    if not isinstance(val, dict):
        val = dict(at=val)
    if val.get("at") is not None:
        out["g"] = Mi @ _world_point(val["at"])
    if val.get("dir") is not None:
        d = val["dir"]
        d = Vector((math.cos(math.radians(d)), math.sin(math.radians(d)), 0.0)) if isinstance(d, (int, float)) else _world_dir(d)
        d = Mi.to_3x3() @ d
        out["psi"] = math.degrees(math.atan2(d.x, -d.y))        # from the rest forward axis (0, -1, 0): toe-out is kept
    out["psi"] += float(val.get("yaw", 0.0)) * (1.0 if S == "L" else -1.0)
    out["heel"] = float(val.get("heel", 0.0))
    out["toe"] = float(val.get("toe", 0.0))
    if val.get("knee") is not None:
        out["knee"] = Mi @ _world_point(val["knee"])
    return out


def _foot_frame(rig, S, r):
    """-> ankle position, rotation of the foot from rest, lateral axis, heading."""
    Ft = rig.foot[S]
    Rz = _rot((0, 0, 1), r["psi"])
    h = Rz @ Ft["h0"]
    lat = Vector((0, 0, 1)).cross(h)
    g = r["g"]

    def flat(p):
        return g + Rz @ (p - Ft["g0"])
    Rt = _rot(lat, -r["toe"])
    Rh = _rot(lat, r["heel"])
    Hp, Bp = flat(Ft["heel"]), flat(Ft["ball"])
    a = Hp + Rt @ (flat(Ft["A0"]) - Hp)
    Bp2 = Hp + Rt @ (Bp - Hp)
    a = Bp2 + Rh @ (a - Bp2)
    return a, Rh @ Rt @ Rz, lat, h


_HAND_PRESETS = {"down": dict(rel=(0.15, 0.03, -0.945), part="wrist"),
                 "front": dict(rel=(-0.12, 0.42, -0.62), part="wrist"),
                 "hip": dict(rel=(0.16, -0.02, -0.52), part="wrist", elbow_rel=(1.0, 0.6, -0.2))}


def _arm_apply(pose, S, wrist, R, pole):
    rig = pose.rig
    A = rig.arms[S]
    for b in (A["clav"], A["sh"], A["upper_tw"], A["lower_tw"]):
        if b in rig.rest:
            pose.q.pop(b, None)
    pose._m.clear()
    ch, sh = pose.pos(A["clav"]), pose.pos(A["upper"])
    v = wrist - sh
    up = pose.delta(rig.chest) @ Vector((0, 0, 1))
    elev = math.degrees(math.asin(min(max(v.normalized().dot(up), -1.0), 1.0))) if v.length > 1e-6 else -90.0
    w = max(float(_smooth(0.0, 60.0, elev)), 0.7 * float(_smooth(0.9, 1.02, v.length / A["len"])))
    if w > 0.01:
        q = (sh - ch).rotation_difference(wrist - ch)
        ang = min(q.angle * 0.45, math.radians(26.0) * w)
        pose.turn(A["clav"], Quaternion(q.axis, ang).to_matrix())
    t, miss = _ik2(pose, A["upper"], A["upper_tw"], A["lower"], A["a0"], A["b0"], A["c0"], wrist, pole, (0.0, 1.0, -0.2))
    Rw = R @ rig.rest3[A["hand"]]
    pose.orient(A["hand"], Rw)
    try:
        sw, tw = pose.q[A["hand"]].to_swing_twist("Y")
        if abs(tw) > 0.03:
            pose.local(A["lower_tw"], Quaternion((0, 1, 0), tw * 0.6))
            pose.orient(A["hand"], Rw)
    except Exception:
        pass
    return miss


def _hand_resolve(pose, S, val, Mi):
    """A hand goal -> where the wrist goes, the hand's rotation from rest, the elbow hint (armature space)."""
    rig = pose.rig
    A, H = rig.arms[S], rig.hand[S]
    sx = 1.0 if S == "L" else -1.0
    D = pose.delta(rig.chest)
    sh = pose.pos(A["upper"])
    if isinstance(val, str):
        if val not in _HAND_PRESETS:
            raise KeyError("humankit: hand goal %r; known: rest, %s, a point, an object, or a dict" % (val, ", ".join(_HAND_PRESETS)))
        val = _HAND_PRESETS[val]
    elif not isinstance(val, dict):
        val = dict(at=val)
    wrap = float(val.get("wrap", 0.0) or 0.0)
    part = val.get("part", "grip" if wrap else ("wrist" if "rel" in val else "palm"))
    if "rel" in val:
        r = val["rel"]
        target = sh + D @ Vector((sx * r[0], -r[1], r[2])) * A["len"]
    else:
        target = Mi @ _world_point(val["at"])
    Mi3 = Mi.to_3x3()
    palm = (Mi3 @ _world_dir(val["palm"])).normalized() if val.get("palm") is not None else None
    fing = (Mi3 @ _world_dir(val["fingers"])).normalized() if val.get("fingers") is not None else None
    if val.get("axis") is not None and palm is not None and fing is None:
        # a bar through the fist: its direction, thumb end first; with the palm's facing this fixes the hand
        ax = (Mi3 @ _world_dir(val["axis"])).normalized()
        fing = (_frame(ax, palm) @ _frame(H["bar"], H["pn0"]).transposed()) @ H["f0"]
    if val.get("elbow") is not None:
        pole = Mi @ _world_point(val["elbow"]) - sh
    elif val.get("elbow_rel") is not None:
        e = val["elbow_rel"]
        pole = D @ Vector((sx * e[0], -e[1], e[2]))
    else:
        pole = D @ Vector((sx * 0.45, 0.55, -1.0))
    F0 = _frame(H["f0"], H["pn0"])
    ref0 = H[part] - H["W0"]
    fore0 = (A["c0"] - A["b0"]).normalized()
    R = (fore0.rotation_difference((target - sh).normalized() if (target - sh).length > 1e-6 else fore0)).to_matrix()

    def constrain(R2):
        if palm is not None and fing is not None:
            return _frame(fing - palm * fing.dot(palm), palm) @ F0.transposed()
        if palm is not None:
            f = R2 @ H["f0"]
            return _frame(f - palm * f.dot(palm), palm) @ F0.transposed()
        if fing is not None:
            return _frame(fing, R2 @ H["pn0"]) @ F0.transposed()
        return R2
    R = constrain(R)
    wrist = target
    for _i in range(1 if (palm is not None and fing is not None) else 3):
        wrist = target - R @ ref0 - (R @ H["pn0"]) * (wrap * 0.5)
        _arm_apply(pose, S, wrist, R, pole)
        R = constrain(pose.delta(A["lower"]))
    wrist = target - R @ ref0 - (R @ H["pn0"]) * (wrap * 0.5)
    return dict(wrist=wrist, R=R.to_quaternion(), pole=pole, part=part, target=target, explicit="rel" not in val)


def _idle_values(G, f, fps, rig):
    out = dict(breath=0.0, sway=Vector((0, 0, 0)), head=Vector((0, 0, 0)), blink=0.0)
    for Ld in G["idle"]:
        if not (Ld["a"] <= f <= Ld["b"]):
            continue
        t = (f - Ld["a"]) / fps
        ph = Ld["ph"]
        e = min(1.0, (f - Ld["a"]) / (0.4 * fps) + 0.0, (Ld["b"] - f) / (0.4 * fps) + 0.0) if Ld["b"] > Ld["a"] else 1.0
        e = max(0.0, e)
        T = Ld["T"]
        out["breath"] += Ld["breath"] * e * math.sin(2 * math.pi * t / T + ph[0])
        s = Ld["sway"] * e
        out["sway"] += Vector((0.004 * (math.sin(2 * math.pi * t / 5.3 + ph[1]) + 0.5 * math.sin(2 * math.pi * t / 2.9 + ph[2])),
                               0.003 * math.sin(2 * math.pi * t / 4.1 + ph[3]), 0.0)) * s
        out["head"] += Vector((0.9 * math.sin(2 * math.pi * t / 6.1 + ph[4]) + 0.4 * math.sin(2 * math.pi * t / 2.3 + ph[5]),
                               0.5 * math.sin(2 * math.pi * t / 4.7 + ph[6]), 0.0)) * s
        for tb in Ld["blinks"]:
            d = t - tb
            if -0.09 <= d <= 0.16:
                out["blink"] = max(out["blink"], Ld["blink"] * (1 + d / 0.09 if d < 0 else 1 - d / 0.16))
    return out


def idle(arm, start, end, breath=1.0, sway=1.0, blink=1.0, seed=None):
    """Life on top of the goals between two frames: breathing, a small sway of hips and head, blinks. Hands and
    feet on targets stay there."""
    G = _goals(arm)
    rng = np.random.default_rng(zlib.crc32(arm.name.encode()) if seed is None else seed)
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    blinks, t = [], float(rng.uniform(0.6, 2.5))
    while t < (end - start) / fps:
        blinks.append(t)
        t += float(rng.uniform(2.2, 5.5))
    h = _rig(arm).height
    G["idle"].append(dict(a=float(start), b=float(end), breath=float(breath), sway=float(sway), blink=float(blink),
                          ph=[float(x) for x in rng.uniform(0, 2 * math.pi, 8)], blinks=blinks,
                          T=float(rng.uniform(3.2, 4.2)) * (0.7 + 0.3 * min(1.0, h / 1.7))))
    return arm


def _solve(arm, rig, G, f, fps, fingers=True):
    """All goals at frame f -> a _Pose, the face-unit weights, and what check() needs."""
    Mw = arm.matrix_world.copy()
    Mi = Mw.inverted()
    pose = _Pose(rig)
    info = {}
    idl = _idle_values(G, f, fps, rig)

    def num(ch, default):
        v0, v1, t, _a, _b = _chan(G, ch, f)
        if v0 is None:
            return default
        if isinstance(default, float):
            return _lerp(float(v0), float(v1), t)
        return Vector(v0).lerp(Vector(v1), t)
    hips = num("hips", Vector((0.0, 0.0, 0.0)))
    turn, bow, lean, side, twist = (num(c, 0.0) for c in ("turn", "bow", "lean", "side", "twist"))
    # pelvis: turns about the middle of the hip joints
    R = _rot((0, 0, 1), turn) @ _rot((1, 0, 0), bow) @ _rot((0, 1, 0), side * 0.25)
    pv = (rig.legs["L"]["a0"] + rig.legs["R"]["a0"]) * 0.5
    h0 = rig.head[rig.root]
    pose.off = Vector((hips.x, -hips.y, hips.z)) + idl["sway"] + (pv - h0) - R @ (pv - h0)
    pose.turn(rig.root, R)
    n = len(rig.spine)
    for i, b in enumerate(rig.spine):
        D = pose.delta(rig.parent[b])
        br = -0.9 * idl["breath"] if i >= n - 2 else 0.0
        Rl = _rot((0, 0, 1), twist / n) @ _rot((1, 0, 0), lean / n + br) @ _rot((0, 1, 0), side * 0.75 / n)
        pose.turn(b, D @ Rl @ D.transposed())
    # feet: planted where their goals say; the hips come down if a leg would have to stretch
    feet = {}
    for S in "LR":
        v0, v1, t, _a, _b = _chan(G, "foot_" + S, f)
        r0 = _foot_resolve(rig, S, v0, Mi)
        r1 = r0 if v1 is v0 else _foot_resolve(rig, S, v1, Mi)
        r = dict(g=r0["g"].lerp(r1["g"], t), psi=_lerp(r0["psi"], r1["psi"], t), heel=_lerp(r0["heel"], r1["heel"], t),
                 toe=_lerp(r0["toe"], r1["toe"], t), knee=r1["knee"] if t > 0.5 else r0["knee"])
        feet[S] = (r,) + _foot_frame(rig, S, r)
    drop = 0.0
    for S in "LR":
        Lg = rig.legs[S]
        v = pose.pos(Lg["upper"]) - feet[S][1]
        Lmax = Lg["len"] * 0.998
        if v.length > Lmax:
            hh = v.x * v.x + v.y * v.y
            drop = max(drop, v.z - math.sqrt(Lmax * Lmax - hh) if Lmax * Lmax > hh else v.z)
    if drop > 0:
        pose.off.z -= drop
        pose._m.clear()
    info["hip_drop"] = drop
    fwd = pose.delta(rig.root) @ Vector((0, -1, 0))
    for S in "LR":
        Lg = rig.legs[S]
        r, ankle, Rf, lat, hd = feet[S]
        sx = 1.0 if S == "L" else -1.0
        pole = (r["knee"] - pose.pos(Lg["upper"])) if r["knee"] is not None else (hd * 0.7 + fwd * 0.3 + lat * 0.12 * sx)
        _ik2(pose, Lg["upper"], Lg["upper_tw"], Lg["lower"], Lg["a0"], Lg["b0"], Lg["c0"], ankle, pole, (0.0, -1.0, 0.0))
        pose.q.pop(Lg["lower_tw"], None)
        pose.orient(Lg["foot"], Rf @ rig.rest3[Lg["foot"]])
        for tb in Lg["toes"]:
            pose.q.pop(tb, None)
        if abs(r["heel"]) > 0.01:
            pose._m.clear()
            for tb in Lg["toes"]:
                pose.turn(tb, _rot(lat, -r["heel"]))
    # arms
    for S in "LR":
        A = rig.arms[S]
        v0, v1, t, _a, _b = _chan(G, "hand_" + S, f)
        if v0 is None:
            v0 = v1 = "down"
        if v0 == "rest" and v1 == "rest":
            continue
        w0 = _hand_resolve(pose, S, "down" if v0 == "rest" else v0, Mi)
        w1 = w0 if (v1 is v0 or t <= 0.0) else _hand_resolve(pose, S, "down" if v1 == "rest" else v1, Mi)
        if w1 is w0:
            wrist, Rq, pole = w0["wrist"], w0["R"], w0["pole"]
        else:
            for b in (A["clav"],):
                pose.q.pop(b, None)
            pose._m.clear()
            sh = pose.pos(A["upper"])
            d0, d1 = w0["wrist"] - sh, w1["wrist"] - sh
            dirn = d0.normalized().slerp(d1.normalized(), t, d0.normalized().lerp(d1.normalized(), t))
            wrist = sh + dirn * _lerp(d0.length, d1.length, t)
            Rq = w0["R"].slerp(w1["R"], t)
            pole = w0["pole"].lerp(w1["pole"], t)
        miss = _arm_apply(pose, S, wrist, Rq.to_matrix(), pole)
        if w1 is w0 and w0["explicit"]:
            info["hand_" + S] = (w0["part"], tuple(Mw @ w0["target"]))
    # head and eyes
    v0, v1, t, _a, _b = _chan(G, "look", f)
    p0 = Mi @ _world_point(v0) if v0 is not None else None
    p1 = p0 if v1 is v0 else (Mi @ _world_point(v1) if v1 is not None else None)
    if p0 is not None and p1 is not None:
        pt, w = p0.lerp(p1, t), 1.0
    elif p1 is not None:
        pt, w = p1, t
    elif p0 is not None:
        pt, w = p0, 1.0 - t
    else:
        pt, w = None, 0.0
    extra = num("head", Vector((0.0, 0.0, 0.0))) + idl["head"]
    share = num("look_head", 0.6)
    D = pose.delta(rig.chest)
    yaw = pitch = 0.0
    hb = rig.neck[-1]
    if pt is not None and rig.eyes:
        E = sum((pose.point(hb, rig.head[e]) for e in rig.eyes), Vector((0, 0, 0))) / len(rig.eyes)
        gl = D.transposed() @ (pt - E).normalized()
        yaw = math.degrees(math.atan2(gl.x, -gl.y)) * share * w
        pitch = math.degrees(math.asin(min(max(gl.z, -1.0), 1.0))) * share * w
    yaw = min(max(yaw, -75.0), 75.0) + extra.x
    pitch = min(max(pitch, -45.0), 50.0) + extra.y
    wts = (0.2, 0.2, 0.2, 0.4)[-len(rig.neck):]
    tot = sum(wts)
    for b, wi in zip(rig.neck, wts):
        Rl = _rot((0, 0, 1), yaw * wi / tot) @ _rot((1, 0, 0), -pitch * wi / tot) @ _rot((0, 1, 0), extra.z * wi / tot)
        pose.turn(b, D @ Rl @ D.transposed())
    shp = {}
    if pt is not None and w > 0:
        Hd = pose.delta(hb)
        for e in rig.eyes:
            base = pose.base3(e)
            fw = (base @ rig.rest3[e].inverted()) @ Vector((0, -1, 0))
            des = (pt - pose.pos(e)).normalized()
            q = fw.rotation_difference(des)
            ang = min(q.angle, math.radians(36.0)) * w
            q = Quaternion(q.axis, ang)
            pose.orient(e, q.to_matrix() @ base)
            vl = Hd.transposed() @ (q @ fw)
            ey = math.degrees(math.atan2(vl.x, -vl.y))
            ep = math.degrees(math.asin(min(max(vl.z, -1.0), 1.0)))
            sd = "Left" if e.endswith(".L") else "Right"
            out_ = ey if sd == "Left" else -ey
            shp["eyeLookUp" + sd] = max(ep, 0.0) / 30.0
            shp["eyeLookDown" + sd] = max(-ep, 0.0) / 30.0
            shp["eyeLookOut" + sd] = max(out_, 0.0) / 40.0
            shp["eyeLookIn" + sd] = max(-out_, 0.0) / 40.0
    # fingers
    if fingers:
        for S in "LR":
            v0, v1, t, fa, fb = _chan(G, "fingers_" + S, f)
            a0 = _fingers_resolved(G, rig, S, v0, fa)
            a1 = a0 if v1 is v0 else _fingers_resolved(G, rig, S, v1, fb)
            ang = {k: [_lerp(x, y, t) for x, y in zip(a0[k], a1[k])] for k in a0}
            _apply_fingers(pose, S, ang)
    # face
    v0, v1, t, _a, _b = _chan(G, "face", f)
    w0 = _face_weights(v0)
    w1 = w0 if v1 is v0 else _face_weights(v1)
    for k in set(w0) | set(w1):
        shp[k] = shp.get(k, 0.0) + _lerp(w0.get(k, 0.0), w1.get(k, 0.0), t)
    if idl["blink"] > 0:
        for k in ("eyeBlinkLeft", "eyeBlinkRight"):
            shp[k] = max(shp.get(k, 0.0), idl["blink"])
    shp = {k: min(max(v, 0.0), 1.0) for k, v in shp.items()}
    return pose, shp, info


def _fingers_resolved(G, rig, S, val, frame):
    if isinstance(val, str) and val in ("fist", "point"):
        a = _grip_angles(rig, S, 0.017)
        if val == "point":
            a["index"] = list(FINGER_POSES["point"]["index"])
        return a
    a = _finger_angles(val)
    if a is not None:
        return a
    if isinstance(val, (tuple, list)) and val and val[0] == "grip":
        return _grip_angles(rig, S, val[1])
    if isinstance(val, (tuple, list)) and val and val[0] == "wrap":
        a = G["solved"].get((S, frame))
        if a is not None:
            return a
        return _finger_angles("relaxed")
    raise ValueError("humankit: finger goal %r" % (val,))


class _Quiet:
    """While goals are solved or checked nothing is rendered: switch the people's deformation off so that changing
    the frame costs almost nothing."""

    def __enter__(self):
        self.saved = []
        for a in bpy.data.objects:
            if a.type == "ARMATURE" and a.get("hk_version"):
                for o in parts(a).values():
                    for m in o.modifiers:
                        if m.type in ("ARMATURE", "NODES") and m.show_viewport:
                            m.show_viewport = False
                            self.saved.append(m)
        return self

    def __exit__(self, *a):
        for m in self.saved:
            try:
                m.show_viewport = True
            except Exception:
                pass
        return False


def _controlled(rig):
    if rig.controlled is None:
        names = [rig.root] + rig.spine + rig.neck + rig.eyes
        for S in "LR":
            A, Lg = rig.arms[S], rig.legs[S]
            names += [A[k] for k in ("clav", "upper", "upper_tw", "lower", "lower_tw", "hand")]
            names += [Lg[k] for k in ("upper", "upper_tw", "lower", "lower_tw", "foot")] + Lg["toes"]
            for nm in _FINGERS:
                names += rig.fingers[S][nm]
        rig.controlled = [n for n in names if n in rig.rest]
    return rig.controlled


def _write(arm, rig, G, pose, shp, f, units):
    pb = arm.pose.bones
    last = G["lastq"]
    for n in _controlled(rig):
        q = pose.q.get(n)
        q = Quaternion() if q is None else q.copy()
        p = last.get(n)
        if p is not None and q.dot(p) < 0:
            q.negate()
        last[n] = q
        b = pb[n]
        b.rotation_quaternion = q
        b.keyframe_insert("rotation_quaternion", frame=f)
    b = pb[rig.root]
    b.location = rig.rest3[rig.root].inverted() @ pose.off
    b.keyframe_insert("location", frame=f)
    if units:
        for o in parts(arm).values():
            sk = getattr(o.data, "shape_keys", None) if o.type == "MESH" else None
            if not sk:
                continue
            for u in units:
                kb = sk.key_blocks.get(u)
                if kb is not None:
                    kb.value = shp.get(u, 0.0)
                    kb.keyframe_insert("value", frame=f)


def bake_keys(arm, start=None, end=None, step=1):
    """Solve the goals of a person for the frames start..end and write them as rotation keys on the bones and value
    keys on the face units (one key per frame: nothing is left to interpolation, motion blur included). Call it again
    after changing goals; it overwrites its own keys. Returns the number of frames written."""
    scene = bpy.context.scene
    rig = _rig(arm)
    G = _goals(arm)
    if start is None:
        start = scene.frame_current
    if end is None:
        end = start
    frames = list(range(int(start), int(end) + 1, max(1, int(step))))
    if frames[-1] != int(end):
        frames.append(int(end))
    fps = scene.render.fps / scene.render.fps_base
    moving = any(_has_obj(k[1]) for lst in G["ch"].values() for k in lst) or bool(arm.animation_data and arm.animation_data.action
                                                                                  and arm.parent is None and _obj_animated(arm)) or arm.parent is not None
    cur = scene.frame_current
    units = set()
    for k in G["ch"].get("face", []):
        units |= set(_face_weights(k[1]))
    if G["ch"].get("look"):
        units |= {"eyeLook%s%s" % (d, s) for d in ("Up", "Down", "In", "Out") for s in ("Left", "Right")}
    if any(Ld["blink"] > 0 for Ld in G["idle"]):
        units |= {"eyeBlinkLeft", "eyeBlinkRight"}
    old_units = G.setdefault("units", set())
    new_units = units - old_units
    units |= old_units
    G["units"] = units
    if new_units and G["baked"]:
        # units first used now were at 0 on the frames baked before: key that, or those frames would follow the new keys
        fr = set(frames)
        for o in parts(arm).values():
            sk = getattr(o.data, "shape_keys", None) if o.type == "MESH" else None
            if not sk:
                continue
            for u in new_units:
                kb = sk.key_blocks.get(u)
                if kb is not None:
                    for f0 in G["baked"]:
                        if f0 not in fr:
                            kb.value = 0.0
                            kb.keyframe_insert("value", frame=f0)
    G["lastq"] = {}
    with _Quiet():
        bpy.context.view_layer.update()
        for S in "LR":
            for fk, val, _e in G["ch"].get("fingers_" + S, []):
                if isinstance(val, (tuple, list)) and val and val[0] == "wrap":
                    scene.frame_set(int(fk))
                    pose, _shp, _info = _solve(arm, rig, G, fk, fps, fingers=False)
                    start_a = _finger_angles("open")
                    start_a["thumb"] = [58.0, 4.0, 24.0, 0.0, 0.0]
                    ang, gaps = _close_hand(pose, S, _mesh_sdf(val[1], arm.matrix_world.inverted()), start_a,
                                            pad=val[2] if len(val) > 2 else 0.0008)
                    G["solved"][(S, fk)] = ang
                    G["gaps"][(S, fk)] = gaps
        for f in frames:
            if moving:
                scene.frame_set(f)
            pose, shp, info = _solve(arm, rig, G, float(f), fps)
            _write(arm, rig, G, pose, shp, f, units)
            G["baked"][f] = info
    scene.frame_set(cur)
    return len(frames)


def _obj_animated(o):
    try:
        act = o.animation_data.action
        fcs = act.fcurves if hasattr(act, "fcurves") else []
        return any(fc.data_path in ("location", "rotation_euler", "rotation_quaternion", "scale") for fc in fcs)
    except Exception:
        return True


def pose(arm, frame=None, **goals):
    """Goals for one still: key them at the frame (default: the current one) and bake that frame."""
    f = bpy.context.scene.frame_current if frame is None else frame
    key(arm, f, **goals)
    bake_keys(arm, f, f)
    return arm


def place(arm, location=None, facing=None, toward=None, frame=None):
    """Stand a person somewhere: location (x, y[, z]) of the point between the feet; facing in degrees counted from +X
    towards +Y (the rest pose faces -Y = -90), or toward=(x, y), a point to face. frame: also key it."""
    if location is not None:
        arm.location = Vector(location).to_3d()
    if toward is not None:
        d = Vector(toward).to_3d() - arm.location
        facing = math.degrees(math.atan2(d.y, d.x))
    if facing is not None:
        arm.rotation_mode = "XYZ"
        arm.rotation_euler = (0.0, 0.0, math.radians(facing + 90.0))
    if frame is not None:
        arm.keyframe_insert("location", frame=frame)
        arm.keyframe_insert("rotation_euler", frame=frame)
    bpy.context.view_layer.update()
    return arm


def point(arm, name):
    """World position of a landmark of the person as posed at the current frame: eyes, head, mouth, chest, hips,
    hand_L/R (palm), grip_L/R, tips_L/R, wrist_L/R, foot_L/R (ground point under the ankle)."""
    rig = _rig(arm)
    pb = arm.pose.bones
    Mw = arm.matrix_world

    def P(bone, p0):
        return Mw @ (pb[bone].matrix @ (rig.rest[bone].inverted() @ Vector(p0)))
    hb = rig.neck[-1]
    if name == "eyes":
        return sum((P(hb, rig.head[e]) for e in rig.eyes), Vector((0, 0, 0))) / max(1, len(rig.eyes))
    if name == "head":
        return P(hb, (rig.head[hb] + rig.tail[hb]) * 0.5)
    if name == "mouth":
        e = sum((rig.head[x] for x in rig.eyes), Vector((0, 0, 0))) / max(1, len(rig.eyes))
        return P(hb, e + Vector((0, -0.035, -0.068)) * (rig.height / 1.7) ** 0.5)
    if name == "chest":
        return P(rig.chest, rig.head[rig.chest])
    if name == "hips":
        return P(rig.root, (rig.legs["L"]["a0"] + rig.legs["R"]["a0"]) * 0.5)
    part, _, S = name.partition("_")
    if S in ("L", "R"):
        if part == "foot":
            return P(rig.legs[S]["foot"], rig.foot[S]["g0"])
        key_ = {"hand": "palm"}.get(part, part)
        if key_ in ("palm", "grip", "tips", "wrist"):
            return P(rig.arms[S]["hand"], rig.hand[S][key_])
    raise KeyError("humankit.point: %r" % name)


# ---------------------------------------------------------------------------------------------------------- walk
def walk(arm, start, steps=4, step=None, frames_per_step=None, direction=None, to=None, first="L", stop=True, arms=1.0,
         lift=None, lean=3.0):
    """Key a walk as goals, one key per frame, from frame `start`: `steps` steps (the last one closes the feet when
    stop=True) of length `step` metres (default 0.35 x height), each taking `frames_per_step` frames (default about
    half a second), along `direction` (degrees from +X towards +Y, or a vector; default: where the person faces) or
    straight to the point `to` (then the number and length of the steps follow from the distance). The feet are
    planted by construction; hips, pelvis, spine and arms move with them (arms=0 leaves the hands to your own goals).
    Returns the frame at which the person stands again. Bake afterwards."""
    scene = bpy.context.scene
    rig = _rig(arm)
    G = _goals(arm)
    bpy.context.view_layer.update()
    Mw = arm.matrix_world.copy()
    Mi = Mw.inverted()
    Mw3, Mi3 = Mw.to_3x3(), Mi.to_3x3()
    fps = scene.render.fps / scene.render.fps_base
    h = rig.height
    S_len = float(step) if step else 0.35 * h
    Tp = float(frames_per_step) if frames_per_step else float(max(8, int(round(fps * 0.5 * (h / 1.7) ** 0.5))))
    Z = Vector((0, 0, 1))
    cur = {}
    for S in "LR":
        v0, v1, t, _a, _b = _chan(G, "foot_" + S, start)
        r = _foot_resolve(rig, S, v1 if t >= 0.5 else v0, Mi)
        cur[S] = dict(p=Mw @ r["g"], d=(Mw3 @ (_rot(Z, r["psi"]) @ Vector((0, -1, 0)))).normalized())

    def val(ch, default):
        v0, v1, t, _a, _b = _chan(G, ch, start)
        if v0 is None:
            return default
        return float(v1 if t >= 0.5 else v0) if isinstance(default, float) else Vector(v1 if t >= 0.5 else v0)
    hips0, turn0, twist0, lean0 = val("hips", Vector((0, 0, 0))), val("turn", 0.0), val("twist", 0.0), val("lean", 0.0)
    pv = (rig.legs["L"]["a0"] + rig.legs["R"]["a0"]) * 0.5
    P0w = Mw @ (pv + Vector((hips0.x, -hips0.y, hips0.z)))
    facing = (Mw3 @ (_rot(Z, turn0) @ Vector((0, -1, 0))))
    facing.z = 0
    facing.normalize()
    c0 = (cur["L"]["p"] + cur["R"]["p"]) * 0.5
    steps = int(steps)
    if to is not None:
        d = Vector(to).to_3d() - c0
        d.z = 0
        dirw = d.normalized()
        n = max(1, int(round(d.length / S_len)))
        S_len = d.length / n
        steps = n + 1 if stop else n
    elif direction is not None:
        dirw = Vector((math.cos(math.radians(direction)), math.sin(math.radians(direction)), 0.0)) \
            if isinstance(direction, (int, float)) else Vector(direction).to_3d()
        dirw.z = 0
        dirw.normalize()
    else:
        dirw = facing.copy()
    latw = Z.cross(dirw)
    hw = abs((cur["L"]["p"] - cur["R"]["p"]).dot(latw)) * 0.5
    hw0 = abs(rig.foot["L"]["g0"].x - rig.foot["R"]["g0"].x) * 0.5
    if hw < 0.3 * hw0:
        hw = hw0
    hw_walk = min(hw, hw0) * 0.8
    dturn = math.degrees(math.atan2(facing.x * dirw.y - facing.y * dirw.x, facing.dot(dirw)))
    seq = []
    pos = {S: cur[S]["p"].copy() for S in "LR"}
    s_of = {S: (pos[S] - c0).dot(dirw) for S in "LR"}
    foot = first
    for k in range(steps):
        other = "R" if foot == "L" else "L"
        closing = stop and k == steps - 1 and steps > 1
        s_new = s_of[other] if closing else s_of[other] + S_len
        sx = 1.0 if foot == "L" else -1.0
        p_new = c0 + dirw * s_new + latw * (sx * (hw if closing and steps <= 1 else hw_walk))
        p_new.z = pos[foot].z
        t0 = start + k * Tp
        seq.append(dict(S=foot, sx=sx, p0=pos[foot].copy(), p1=p_new, ta=t0 + 0.10 * Tp, tb=t0 + 0.92 * Tp, tm=t0 + 0.51 * Tp,
                        s_stance=s_of[other], k=k, closing=closing, d0=cur[foot]["d"].copy()))
        pos[foot] = p_new
        s_of[foot] = s_new
        cur[foot]["d"] = dirw.copy()
        foot = other
    end = start + steps * Tp + 0.3 * Tp
    f0, f1 = int(math.ceil(start)), int(math.ceil(end))
    fr = np.arange(f0, f1 + 1, dtype=np.float64)
    s_h0, l_h0 = (P0w - c0).dot(dirw), (P0w - c0).dot(latw)
    kt = [float(start)] + [e["tm"] for e in seq] + [float(end)]
    ks = [s_h0] + [e["s_stance"] + 0.12 * S_len + s_h0 for e in seq] + [0.5 * (s_of["L"] + s_of["R"]) + s_h0]
    kl = [l_h0] + [l_h0 - e["sx"] * 0.3 * hw_walk for e in seq] + [l_h0]
    win = max(3, int(Tp * 0.6) | 1)

    def smooth_track(vals):
        a = np.interp(fr, kt, vals)
        pad = win // 2
        a = np.concatenate([np.full(pad, a[0]), a, np.full(pad, a[-1])])
        return np.convolve(a, np.ones(win) / win, mode="valid")
    s_h, l_h = smooth_track(ks), smooth_track(kl)
    lift = float(lift) if lift else 0.075 * h / 1.7
    bob = 0.022 * h / 1.7
    amp = 20.0 * float(arms)
    base = Vector(_HAND_PRESETS["down"]["rel"])

    def sm(x):
        x = min(max(x, 0.0), 1.0)
        return x * x * (3 - 2 * x)
    for i, f in enumerate(fr):
        env = min(sm((f - start) / (0.5 * Tp)), sm((end - f) / (0.6 * Tp)))
        e_now = seq[min(max(int((f - start) // Tp), 0), steps - 1)]
        osc = math.sin(math.pi * (f - e_now["tm"]) / Tp) if f < start + steps * Tp else 0.0
        if e_now["closing"]:
            osc *= 0.5
        yawp = -e_now["sx"] * 4.0 * osc * env
        goals = dict(turn=turn0 + dturn * sm((f - start) / Tp) + yawp, twist=twist0 - 1.3 * yawp, lean=lean0 + lean * env)
        dz = -bob * math.sin(math.pi * ((f - start) / Tp - 0.51)) ** 2 * env
        Pw = c0 + dirw * float(s_h[i]) + latw * float(l_h[i])
        Pw.z = P0w.z + dz
        d = Mi @ Pw - pv
        goals["hips"] = (d.x, -d.y, d.z)
        for S in "LR":
            p, dr, heel, toe = None, None, 0.0, 0.0
            for e in seq:
                if e["S"] != S:
                    continue
                th_off = 14.0 if e["k"] == 0 else (20.0 if e["closing"] else 30.0)
                th_str = 0.0 if e["closing"] else 12.0
                if f < e["ta"] - 0.3 * Tp:
                    if p is None:
                        p, dr = e["p0"], e["d0"]
                    break
                if f <= e["ta"]:
                    p, dr, heel = e["p0"], e["d0"], th_off * sm((f - (e["ta"] - 0.3 * Tp)) / (0.3 * Tp))
                    break
                if f < e["tb"]:
                    u = (f - e["ta"]) / (e["tb"] - e["ta"])
                    eh = u - math.sin(2 * math.pi * u) / (2 * math.pi)
                    p = e["p0"].lerp(e["p1"], eh) + Z * (lift * math.sin(math.pi * u) ** 0.9)
                    dr = e["d0"].slerp(dirw, eh, dirw)
                    heel = th_off * (1 - sm(u / 0.55))
                    toe = th_str * sm((u - 0.5) / 0.5)
                    break
                p, dr = e["p1"], dirw
                toe = th_str * (1 - sm((f - e["tb"]) / (0.14 * Tp)))
            if p is None:
                p, dr = pos[S], cur[S]["d"]
            goals["foot_" + S] = dict(at=tuple(p), dir=tuple(dr), heel=heel, toe=toe)
            if amp:
                sxS = 1.0 if S == "L" else -1.0
                phi = math.radians(amp) * (-e_now["sx"] * osc * env) * sxS
                r = 1.0 - 0.07 * max(0.0, math.sin(phi)) / max(math.sin(math.radians(amp)), 1e-3)
                goals["hand_" + S] = dict(rel=(base.x, (base.y * math.cos(phi) - base.z * math.sin(phi)) * r,
                                               (base.y * math.sin(phi) + base.z * math.cos(phi)) * r), part="wrist")
        key(arm, int(f), ease="linear", **goals)
    return f1


def retarget(*a, **k):
    """Not provided. The mocap library (assets/mocap, CMU BVH) is not wired to this rig: goals (hk.key, hk.walk)
    cover walking, reaching, carrying and handing over with planted feet, which a retargeted clip would not keep
    without the same foot solver. See README.md."""
    raise NotImplementedError("humankit.retarget is not provided: use hk.key / hk.walk goals (see README.md)")


# --------------------------------------------------------------------------------------------------------- check
_LIMITS = dict(elbow=150.0, knee=150.0, wrist=85.0, neck=85.0, spine_bend=65.0, spine_twist=55.0, hip_flex=130.0,
               hip_ext=35.0, hip_abd=60.0, ankle_up=35.0, ankle_down=60.0, finger=118.0, shoulder_behind=0.0)


def check(arm, frames=None, floor=0.0, verbose=True):
    """Measure a person's baked animation from Blender's own evaluated bones over `frames` (default: the scene's
    range): joints beyond human limits, sliding of planted feet (a heel or ball within 8 mm of the floor in two
    consecutive frames must not move), distance between hands and their targets, limbs passing through the body
    (capsule test: hints, not proof), and for ("wrap", object) grips the gap between finger skin and the thing.
    Prints a short table and returns the numbers as a dict."""
    scene = bpy.context.scene
    rig = _rig(arm)
    G = _goals(arm)
    frames = list(frames) if frames is not None else list(range(scene.frame_start, scene.frame_end + 1))
    cur = scene.frame_current
    viol, hints, slide = {}, {}, {S: dict(frames=0, max=0.0, sum=0.0) for S in "LR"}
    herr = {S: [] for S in "LR"}
    grips = {}
    lowest = 1e9
    prev = None
    hh = rig.height

    def flag(name, f, value, limit):
        v = viol.setdefault(name, dict(frames=0, worst=value, at=f, limit=limit))
        v["frames"] += 1
        if abs(value) > abs(v["worst"]):
            v["worst"], v["at"] = value, f

    def ang(a, b):
        return math.degrees(a.angle(b, 0.0))
    with _Quiet():
        for f in frames:
            scene.frame_set(f)
            Mw = arm.matrix_world.copy()
            Mw3 = Mw.to_3x3()
            pb = arm.pose.bones

            def J(n):
                return Mw @ pb[n].matrix.translation

            def P(n, p0):
                return Mw @ (pb[n].matrix @ (rig.rest[n].inverted() @ Vector(p0)))

            def D(n):
                return Mw3 @ pb[n].matrix.to_3x3() @ rig.rest3[n].inverted()
            Dp, Dc, Dh = D(rig.root), D(rig.chest), D(rig.neck[-1])
            up, fwd = Vector((0, 0, 1)), Vector((0, -1, 0))
            a_ = ang(Dp @ up, Dc @ up)
            if a_ > _LIMITS["spine_bend"]:
                flag("spine bend", f, a_, _LIMITS["spine_bend"])
            cf = Dp.transposed() @ (Dc @ fwd)
            a_ = abs(math.degrees(math.atan2(cf.x, -cf.y)))
            if a_ > _LIMITS["spine_twist"]:
                flag("spine twist", f, a_, _LIMITS["spine_twist"])
            a_ = ang(Dc @ fwd, Dh @ fwd)
            if a_ > _LIMITS["neck"]:
                flag("neck", f, a_, _LIMITS["neck"])
            caps = {"torso": ((J(rig.legs["L"]["upper"]) + J(rig.legs["R"]["upper"])) * 0.5 + (Dp @ up) * 0.04 * hh,
                              J(rig.neck[0]) - (Dc @ up) * 0.07 * hh, 0.066 * hh),
                    "head": (J(rig.neck[-1]) + (Dh @ up) * 0.045 * hh, J(rig.neck[-1]) + (Dh @ up) * 0.075 * hh, 0.052 * hh)}
            now = {}
            for S in "LR":
                A, Lg, H, Ft = rig.arms[S], rig.legs[S], rig.hand[S], rig.foot[S]
                sx = 1.0 if S == "L" else -1.0
                a, b, c = J(A["upper"]), J(A["lower"]), J(A["hand"])
                k3 = P(A["hand"], H["K"]["middle"])
                e_ = ang(b - a, c - b)
                if e_ > _LIMITS["elbow"]:
                    flag("elbow " + S, f, e_, _LIMITS["elbow"])
                w_ = ang(c - b, k3 - c)
                if w_ > _LIMITS["wrist"]:
                    flag("wrist " + S, f, w_, _LIMITS["wrist"])
                u = Dc.transposed() @ (b - a).normalized()
                if u.y > 0.45 and u.z > 0.25:                     # upper arm behind the back and above the shoulder
                    flag("shoulder " + S, f, math.degrees(math.atan2(u.y, -u.z)), 135.0)
                if u.x * sx < -0.8:
                    flag("shoulder across " + S, f, math.degrees(math.asin(min(1.0, -u.x * sx))), 53.0)
                caps["upper arm " + S] = (a, b, rig.radius.get(A["upper"], 0.045) * 0.9)
                caps["forearm " + S] = (b + (c - b) * 0.25, c, rig.radius.get(A["lower"], 0.035) * 0.9)
                caps["hand " + S] = (c, k3, 0.027 * hh / 1.7)
                ha, kb_, an = J(Lg["upper"]), J(Lg["lower"]), J(Lg["foot"])
                k_ = ang(kb_ - ha, an - kb_)
                if k_ > _LIMITS["knee"]:
                    flag("knee " + S, f, k_, _LIMITS["knee"])
                if k_ > 12 and (kb_ - (ha + an) * 0.5).dot(Dp @ fwd) < -0.02 * hh:
                    flag("knee backwards " + S, f, k_, 0.0)
                t_ = Dp.transposed() @ (kb_ - ha).normalized()
                flex = math.degrees(math.atan2(-t_.y, -t_.z))
                if flex > _LIMITS["hip_flex"]:
                    flag("hip " + S, f, flex, _LIMITS["hip_flex"])
                if flex < -_LIMITS["hip_ext"]:
                    flag("hip back " + S, f, flex, -_LIMITS["hip_ext"])
                abd = math.degrees(math.asin(min(1.0, max(-1.0, t_.x * sx))))
                if abd > _LIMITS["hip_abd"] or abd < -40.0:
                    flag("hip side " + S, f, abd, _LIMITS["hip_abd"])
                heel, ball = P(Lg["foot"], Ft["heel"]), P(Lg["foot"], Ft["ball"])
                rest_a = ang(Lg["c0"] - Lg["b0"], Ft["ball"] - Ft["heel"])
                da = ang(an - kb_, ball - heel) - rest_a
                if da > _LIMITS["ankle_down"] or da < -_LIMITS["ankle_up"]:
                    flag("ankle " + S, f, da, _LIMITS["ankle_down"] if da > 0 else -_LIMITS["ankle_up"])
                caps["thigh " + S] = (ha + (kb_ - ha) * 0.3, kb_, rig.radius.get(Lg["upper"], 0.07) * 0.85)
                caps["shin " + S] = (kb_, an, rig.radius.get(Lg["lower"], 0.05) * 0.85)
                for nm in _FINGERS:
                    for bn in rig.fingers[S][nm]:
                        fa = math.degrees(pb[bn].matrix_basis.to_quaternion().angle)
                        if fa > _LIMITS["finger"]:
                            flag("finger %s %s" % (nm, S), f, fa, _LIMITS["finger"])
                now[S] = (heel, ball)
                lowest = min(lowest, heel.z - floor, ball.z - floor)
                if prev is not None and prev[0] == f - 1:
                    for p_now, p_old in zip(now[S], prev[1][S]):
                        if p_now.z - floor < 0.008 and p_old.z - floor < 0.008:
                            dxy = math.hypot(p_now.x - p_old.x, p_now.y - p_old.y)
                            st = slide[S]
                            st["frames"] += 1
                            st["sum"] += dxy
                            st["max"] = max(st["max"], dxy)
                tgt = G["baked"].get(f, {}).get("hand_" + S)
                if tgt is not None:
                    herr[S].append((P(A["hand"], H[tgt[0]]) - Vector(tgt[1])).length)
                # grips on real things
                v0, v1, t, fa_, fb_ = _chan(G, "fingers_" + S, f)
                if isinstance(v0, (tuple, list)) and v0 and v0[0] == "wrap" and (v1 is v0 or (
                        isinstance(v1, (tuple, list)) and v1 and v1[0] == "wrap" and v1[1] == v0[1])):
                    sdf = _mesh_sdf(v0[1], Matrix.Identity(4))
                    size = H["size"]
                    for nm in _FINGERS:
                        best = 1e9
                        for bn in rig.fingers[S][nm]:
                            r_ = rig.radius.get(bn, 0.085 * size)
                            h_, t_2 = J(bn), P(bn, rig.tail[bn])
                            best = min(best, min(sdf(h_ + (t_2 - h_) * u_) - r_ for u_ in (0.3, 0.55, 0.8, 1.0)))
                        g = grips.setdefault((S, v0[1].name), dict(frames=0, min=1e9, fingers={}))
                        g["fingers"][nm] = min(g["fingers"].get(nm, 1e9), best)
                        g["min"] = min(g["min"], best)
                    grips[(S, v0[1].name)]["frames"] += 1
            pairs = [(x + " " + S, y) for S in "LR" for x in ("forearm", "hand") for y in
                     ("torso", "head", "thigh L", "thigh R", "shin L", "shin R")]
            pairs += [("forearm L", "forearm R"), ("hand L", "forearm R"), ("hand R", "forearm L"), ("hand L", "upper arm R"),
                      ("hand R", "upper arm L"), ("shin L", "shin R"), ("shin L", "thigh R"), ("shin R", "thigh L")]
            for x, y in pairs:
                p1, q1, r1 = caps[x]
                p2, q2, r2 = caps[y]
                depth = r1 + r2 - _seg_dist(p1, q1, p2, q2)
                if depth > 0.012:
                    hd = hints.setdefault("%s / %s" % (x, y), dict(frames=0, depth=0.0, at=f))
                    hd["frames"] += 1
                    if depth > hd["depth"]:
                        hd["depth"], hd["at"] = depth, f
            prev = (f, now)
    scene.frame_set(cur)
    res = dict(person=arm.name, frames=len(frames), joint_limits=viol, self_intersection=hints,
               foot_slide_mm={S: dict(planted_frames=slide[S]["frames"], max=round(slide[S]["max"] * 1000, 2),
                                      mean=round(slide[S]["sum"] / max(1, slide[S]["frames"]) * 1000, 3)) for S in "LR"},
               lowest_foot_mm=round(lowest * 1000, 1),
               hand_error_mm={S: dict(frames=len(herr[S]), max=round(max(herr[S]) * 1000, 2), mean=round(sum(herr[S]) / len(herr[S]) * 1000, 2))
                              for S in "LR" if herr[S]},
               grips={"%s on %s" % k: dict(frames=v["frames"], min_gap_mm=round(v["min"] * 1000, 2),
                                           finger_gap_mm={n: round(x * 1000, 2) for n, x in v["fingers"].items()})
                      for k, v in grips.items()},
               hip_drop_mm=round(max([i.get("hip_drop", 0.0) for i in G["baked"].values()] or [0.0]) * 1000, 1))
    if verbose:
        print("humankit.check %s: frames %d..%d (%d)" % (arm.name, frames[0], frames[-1], len(frames)))
        if viol:
            for n_, v in sorted(viol.items()):
                print("  joint limit   %-18s %3d frames, worst %.0f deg at frame %d (limit %.0f)" % (n_, v["frames"], v["worst"], v["at"], v["limit"]))
        else:
            print("  joint limits  none beyond the human range")
        for S in "LR":
            st = res["foot_slide_mm"][S]
            print("  foot %s        planted %3d frame pairs, slide max %.2f mm, mean %.3f mm" % (S, st["planted_frames"], st["max"], st["mean"]))
        print("  lowest sole   %.1f mm above the floor (negative: through it); hips lowered by up to %.1f mm to keep feet down"
              % (res["lowest_foot_mm"], res["hip_drop_mm"]))
        for S, e in res["hand_error_mm"].items():
            print("  hand %s        to its target: max %.2f mm, mean %.2f mm over %d frames" % (S, e["max"], e["mean"], e["frames"]))
        for k, g in res["grips"].items():
            print("  grip %-22s min gap %.2f mm (negative: finger inside), per finger %s" % (k, g["min_gap_mm"], g["finger_gap_mm"]))
        if hints:
            for n_, v in sorted(hints.items()):
                print("  intersection? %-22s %3d frames, up to %.0f mm deep at frame %d" % (n_, v["frames"], v["depth"] * 1000, v["at"]))
        else:
            print("  intersections none hinted (arms and legs against body, head and each other)")
    return res


# ------------------------------------------------------------------------------------------------- scene helpers
def render_defaults(scene=None, samples=256):
    """Settings the people need: strands as thick curves, enough transparent and subsurface bounces, denoising."""
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.samples = samples
    c.use_denoising = True
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.01
    c.transparent_max_bounces = 24
    c.max_bounces = 10
    scene.cycles_curves.shape = "THICK"
    scene.cycles_curves.subdivisions = 2
    return scene


def contact_sheet(paths, out, cols=4, width=1280, pad=4, bg=0.08):
    """One JPEG of `width` pixels made of the pictures in `paths` (rows of `cols`); needs no PIL or ffmpeg."""
    tiles = []
    for p in paths:
        img = bpy.data.images.load(p, check_existing=False)
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        tiles.append(a.reshape(h, w, 4)[:, :, :3])
        bpy.data.images.remove(img)
    if not tiles:
        return None
    cols = max(1, min(cols, len(tiles)))
    tw = (width - pad * (cols + 1)) // cols
    th = int(round(tw * tiles[0].shape[0] / tiles[0].shape[1]))
    rows = (len(tiles) + cols - 1) // cols
    H = rows * th + pad * (rows + 1)
    sheet = np.full((H, width, 4), bg, np.float32)
    sheet[:, :, 3] = 1.0
    for i, t in enumerate(tiles):
        ys = np.clip((np.arange(th) + 0.5) * t.shape[0] / th, 0, t.shape[0] - 1).astype(int)
        xs = np.clip((np.arange(tw) + 0.5) * t.shape[1] / tw, 0, t.shape[1] - 1).astype(int)
        # box filter: average the source pixels of each target pixel
        fy, fx = max(1, t.shape[0] // th), max(1, t.shape[1] // tw)
        tt = t[:t.shape[0] // fy * fy, :t.shape[1] // fx * fx].reshape(t.shape[0] // fy, fy, t.shape[1] // fx, fx, 3).mean((1, 3))
        ys = np.clip((np.arange(th) + 0.5) * tt.shape[0] / th, 0, tt.shape[0] - 1).astype(int)
        xs = np.clip((np.arange(tw) + 0.5) * tt.shape[1] / tw, 0, tt.shape[1] - 1).astype(int)
        r, c = divmod(i, cols)
        y0 = H - pad - (r + 1) * th - r * pad
        x0 = pad + c * (tw + pad)
        sheet[y0:y0 + th, x0:x0 + tw, :3] = tt[ys][:, xs]
    img = bpy.data.images.new("hk_sheet", width, H, alpha=False)
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw = out
    img.file_format = "JPEG"
    try:
        img.save(quality=90)
    except TypeError:
        img.save()
    bpy.data.images.remove(img)
    return out
