# Derived from nano code2video. Adapted for standalone Blender scene builds.
"""Run scene generation with repeatable Python string hashes."""
import os
import sys

MARK = 'C2V_SAMEHASH'      # set for the second process alone: it never starts a third


def start():
    """Returns in a process whose hash of a text is fixed; else this process becomes that one."""
    again = os.environ.pop(MARK, None)
    if not sys.flags.hash_randomization:
        return
    try:
        with open('/proc/self/cmdline', 'rb') as f:     # the command as it was given (sys.argv may have lost options by now)
            argv = [os.fsdecode(x) for x in f.read().split(b'\0')[:-1]]
    except OSError:
        argv = []
    if again or not argv:
        print('BUILD note: this Python keeps its own salt for hash(): a build that depends on hash() or on the order of a set differs from run to run', flush=True)
        return
    import bpy
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') or k == 'PYTHONDONTWRITEBYTECODE'}
    env.update({'PYTHONHASHSEED': '0', 'PYTHONNOUSERSITE': '1', MARK: '1'})
    try:
        os.rmdir(bpy.app.tempdir)                       # the first process does not come to its own end
    except OSError:
        pass
    sys.stdout.flush()
    sys.stderr.flush()
    os.execve(bpy.app.binary_path, argv[:1] + ['--python-use-system-env'] + argv[1:], env)
