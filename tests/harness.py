"""What the tests stand on: a Workshop of their own (Server) and a headless browser to drive its page (Browser).

The Workshop runs from this checkout's app folder in a home of its own, tests/.home, with a copy of your openmw.cfg:
your projects, settings and OpenMW setup are never read for writing or changed. The first run learns from your
installed game like a first start does (a few minutes); later runs reuse what it learnt."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), 'app')
HOME = os.path.join(HERE, '.home')
_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))    # (never through a proxy: it's this PC)


def _real_openmw_dir():
    sys.path.insert(0, APP)
    import osplat
    saved = os.environ.pop('WORKSHOP_OPENMW_USERDIR', None)
    try:
        return osplat.openmw_dirs()[0]
    finally:
        if saved is not None:
            os.environ['WORKSHOP_OPENMW_USERDIR'] = saved


class Server:
    """A Workshop on a port of its own. `with Server() as s:` starts it and waits until it has read the game;
    s.call('/api/...') talks to it; leaving the block quits it."""

    def __init__(self, log=print):
        self.log, self.port, self.proc = log, None, None
        self.home = os.path.join(HOME, 'home')
        self.omw = os.path.join(HOME, 'openmw')

    def _prepare(self):
        os.makedirs(os.path.join(self.home, 'data'), exist_ok=True)
        os.makedirs(self.omw, exist_ok=True)
        cfg = os.path.join(self.omw, 'openmw.cfg')
        if not os.path.exists(cfg):
            real = os.path.join(_real_openmw_dir(), 'openmw.cfg')
            if not os.path.exists(real):
                raise SystemExit('No openmw.cfg found at %s: set up OpenMW first (its launcher writes it).' % real)
            shutil.copy2(real, cfg)
            self.log('copied your openmw.cfg into %s (the tests use the copy)' % self.omw)
        # (a fresh start each time: no mod open, the first-run windows already seen)
        with open(os.path.join(self.home, 'workshop_settings.json'), 'w', encoding='utf-8') as f:
            json.dump({'guide_seen': True, 'ai_ack': True}, f)
        for stale in ('workshop_running.json', 'blocked.log'):
            try:
                os.remove(os.path.join(self.home, stale))
            except OSError:
                pass
        # (the test mods' unsaved work from earlier runs: kept until answered since 3.1.5, its offer came up over the page
        # in the middle of a check)
        projects = os.path.join(self.home, 'projects')
        for f in (os.listdir(projects) if os.path.isdir(projects) else ()):
            if '.unsaved' in f:
                try:
                    os.remove(os.path.join(projects, f))
                except OSError:
                    pass
        for d in (os.listdir(projects) if os.path.isdir(projects) else ()):
            shutil.rmtree(os.path.join(projects, d, 'never saved'), ignore_errors=True)

    def __enter__(self):
        self._prepare()
        env = dict(os.environ, PYTHONHASHSEED='0', WORKSHOP_PORT='0', WORKSHOP_HOME=self.home,
                   WORKSHOP_PLUGIN_DIR=os.path.join(self.home, 'data'), WORKSHOP_GAME_LOG=os.path.join(self.home, 'game.log'),
                   WORKSHOP_OPENMW_USERDIR=self.omw, WORKSHOP_NO_BROWSER='1')
        out = open(os.path.join(self.home, 'server.log'), 'w', encoding='utf-8')
        # (-X utf8 as the packaged Workshop runs: text from other programs is read the same way as for players)
        self.proc = subprocess.Popen([sys.executable, '-X', 'utf8', '-u', os.path.join(HERE, 'guard.py'), APP, '--no-browser'],
                                     env=env, stdout=out, stderr=subprocess.STDOUT)
        running = os.path.join(self.home, 'workshop_running.json')
        for _ in range(120):
            try:
                with open(running, encoding='utf-8') as f:
                    self.port = json.load(f)['port']
                break
            except (OSError, ValueError, KeyError):
                if self.proc.poll() is not None:
                    raise SystemExit('The Workshop stopped while starting: see %s' % out.name)
                time.sleep(1)
        if not self.port:
            raise SystemExit('The Workshop gave no port in two minutes: see %s' % out.name)
        self.log('Workshop on port %d; reading the game (the first time: learning, a few minutes)…' % self.port)
        self.wait_ready(project=False, limit=1800)
        return self

    def wait_ready(self, project=False, limit=300):
        for _ in range(limit):
            try:
                st = self.call('/api/status')
                if st.get('state') == 'ready' and (st.get('project') or not project):
                    return st
            except (OSError, ValueError):
                pass
            time.sleep(1)
        raise SystemExit('The Workshop was not ready in %d s' % limit)

    def call(self, path, body=None, timeout=600):
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path),
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'X-Workshop-Window': 'tests'},
                                     method='GET' if body is None else 'POST')
        try:
            with _DIRECT.open(req, timeout=timeout) as r:
                return json.loads(r.read() or b'null')
        except urllib.error.HTTPError as e:
            return json.loads(e.read() or b'null') or {'error': e.code}

    def new_mod(self, name):
        self.call('/api/project/new', {'name': name, 'ext': '.omwaddon'})
        return self.wait_ready(project=True)

    def __exit__(self, *exc):
        try:
            req = urllib.request.Request('http://127.0.0.1:%d/api/quit' % self.port, data=b'{}', method='POST',
                                         headers={'X-Workshop-Quit': '1', 'Content-Type': 'application/json'})
            _DIRECT.open(req, timeout=10).read()
        except Exception:
            pass
        try:
            self.proc.wait(20)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def _browser_exe():
    cands = [os.environ.get('WORKSHOP_TEST_BROWSER', '')]
    if os.name == 'nt':
        for base in (os.environ.get('PROGRAMFILES(X86)', ''), os.environ.get('PROGRAMFILES', ''), os.environ.get('LOCALAPPDATA', '')):
            cands += [os.path.join(base, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
                      os.path.join(base, 'Google', 'Chrome', 'Application', 'chrome.exe')]
    cands += [shutil.which(n) or '' for n in ('chromium', 'chromium-browser', 'google-chrome', 'microsoft-edge')]
    for c in cands:
        if c and os.path.exists(c):
            return c
    raise SystemExit('No Edge, Chrome or Chromium found for the page tests: set WORKSHOP_TEST_BROWSER to one.')


class Browser:
    """A headless Edge or Chrome, driven over its debugging port. page(port, hash, width) loads the Workshop's
    page; run(js) evaluates a test script there and returns what it returns."""

    def __init__(self):
        try:
            import websocket          # (pip install websocket-client)
        except ImportError:
            raise SystemExit('The page tests need the websocket-client package: pip install websocket-client')
        self._ws_mod = websocket
        profile = os.path.join(HOME, 'browser')
        shutil.rmtree(profile, ignore_errors=True)            # (nothing a last run left in the page's storage)
        # (a free port of its own: on a fixed one, another program's headless browser could answer instead)
        with socket.socket() as so:
            so.bind(('127.0.0.1', 0))
            self.dport = so.getsockname()[1]
        self.proc = subprocess.Popen([_browser_exe(), '--headless=new', '--disable-gpu', '--remote-debugging-port=%d' % self.dport,
                                      '--user-data-dir=' + profile, 'about:blank'],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tabs = None
        for _ in range(60):
            try:
                tabs = json.load(_DIRECT.open('http://127.0.0.1:%d/json' % self.dport, timeout=5))
                break
            except Exception:
                time.sleep(0.3)
        if not tabs:
            raise SystemExit('The headless browser did not start.')
        url = [t for t in tabs if t['type'] == 'page'][0]['webSocketDebuggerUrl']
        self.ws = websocket.create_connection(url, timeout=600)
        self.n = 0
        self.size = 1

    def _call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({'id': self.n, 'method': method, 'params': params}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.n:
                return r

    def page(self, port, hash_='', width=1600, height=900, wait=25, size=1):
        """A fresh page at this window size; `size`: the Workshop's Size of everything (1 the usual)."""
        self._call('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=False)
        if size != self.size:
            # (kept in the page's storage: set on the Workshop's address first, then the page below starts with it)
            self._call('Page.navigate', url='http://127.0.0.1:%d/web/vendor/fonts.css' % port)
            time.sleep(1)
            self.run("localStorage.%s" % ("removeItem('ws-uisize')" if size == 1 else "setItem('ws-uisize', '%s')" % size))
            self.size = size
        self._call('Page.navigate', url='http://127.0.0.1:%d/%s' % (port, hash_))
        time.sleep(wait)

    def run(self, js):
        r = self._call('Runtime.evaluate', expression=js, awaitPromise=True, returnByValue=True)
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return {'error': res['exceptionDetails'].get('exception', {}).get('description', 'script error')[:400]}
        v = res.get('result', {}).get('value')
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return v
        return v

    def close(self):
        try:
            self.ws.close()
        finally:
            self.proc.kill()
