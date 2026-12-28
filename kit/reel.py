# Derived from nano code2video. Adapted for standalone Blender scene builds.
"""Choose camera sample frames for short and long shots."""
import math
MIN_FROM = 12
MORE = 4

def start(con):
    t = (con or {}).get('take') if isinstance(con, dict) else None
    v = t.get('from') if isinstance(t, dict) else None
    return v if type(v) is int and v >= MIN_FROM else None


def grid(n):
    n = int(n)
    parts = min(8, max(4, 2 * int(math.ceil((n - 1) / 240.0))))
    return sorted({1 + (j * (n - 1)) // parts for j in range(parts + 1)})


def more(n, shot):
    have, left = [1, (1 + n) // 2, n], []
    for i, t in enumerate((shot.get('targets') or []) if isinstance(shot, dict) else []):
        w = t.get('window') if isinstance(t, dict) else None
        w = [w, w] if type(w) is int else w
        if not (isinstance(w, list) and len(w) == 2 and all(type(x) is int for x in w) and 1 <= w[0] <= w[1] <= n):
            continue                                    # no window, or none that lies in the shot: the whole shot is meant
        if any(w[0] <= f <= w[1] for f in have):
            continue
        if len(have) - 3 < MORE:
            have.append((w[0] + w[1]) // 2)
        else:
            left.append(i)
    return sorted(have[3:]), left


def plan(n, con, sid=None):
    first = start(con)
    n = int(n)
    if first is None or n < first:
        return None
    g, mid = grid(n), (1 + n) // 2
    shot = [s for s in con.get('shots') or [] if isinstance(s, dict) and str(s.get('id')).upper() == str(sid).upper()] if sid else []
    extra, left = more(n, shot[0]) if shot else ([], [])
    return dict(n=n, start=first, grid=g, mid=mid, timed=[1, mid, n], small=[f for f in g if f not in (1, mid, n)], more=extra, left=left)


def camera_frames(n, con, sid=None):
    p, n = plan(n, con, sid), int(n)
    return list(p['grid']) if p else [1, (1 + n) // 2, n]
