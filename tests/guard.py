"""Runs the Workshop for the tests with everything that reaches outside this PC's test folder refused and logged:
file and folder pickers, the game and other programs, opening files or folders, the web browser. The Workshop's
own Python workers still run, and so do tasklist and robocopy (they only read).

    python guard.py <the app folder> [workshop.py's own arguments]

The refused calls are written to $WORKSHOP_HOME/blocked.log, so a test can tell what the Workshop tried to do."""
import os
import runpy
import subprocess
import sys
import webbrowser

APP = os.path.abspath(sys.argv[1])
os.chdir(APP)
sys.path.insert(0, APP)
LOG = os.path.join(os.environ.get('WORKSHOP_HOME', '.'), 'blocked.log')


def note(what):
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(what + '\n')
    except OSError:
        pass
    print('BLOCKED', what, flush=True)


import osplat  # noqa: E402  (after the app folder is on the path)

osplat.pick_file = lambda *a, **k: note('pick_file %r' % (a,)) or None
osplat.pick_folder = lambda *a, **k: note('pick_folder %r' % (a,)) or None
osplat.detached = lambda argv, *a, **k: note('detached %r' % (argv,)) or None
osplat.open_path = lambda *a, **k: note('open_path %r' % (a,)) or None
osplat.show_in_folder = lambda *a, **k: note('show_in_folder %r' % (a,)) or None
webbrowser.open = lambda *a, **k: note('webbrowser %r' % (a,)) or False
if hasattr(os, 'startfile'):
    os.startfile = lambda *a, **k: note('startfile %r' % (a,))

_Popen = subprocess.Popen


class Guard(_Popen):
    def __init__(self, args, *a, **k):
        first = (args[0] if isinstance(args, (list, tuple)) else str(args).split()[0]).lower()
        ok = 'python' in first or first.endswith(('tasklist', 'tasklist.exe', 'robocopy', 'robocopy.exe'))
        if not ok:
            note('Popen %r' % (args,))
            args = [sys.executable, '-c', 'pass']
        super().__init__(args, *a, **k)


subprocess.Popen = Guard
sys.argv = ['workshop.py'] + sys.argv[2:]
runpy.run_path(os.path.join(APP, 'workshop.py'), run_name='__main__')
