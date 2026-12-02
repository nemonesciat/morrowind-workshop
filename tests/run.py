"""Runs the Workshop's checks and says what passed.

    python tests/run.py              everything (about ten minutes once the game is learnt)
    python tests/run.py --quick      one window width, no long API checks
    python tests/run.py --only ui    just the page tests (or: api)
    python tests/run.py --widths 1366x768,1280x720,3840x2160@1.5   (@: the Workshop's Size of everything)

Each check starts from a fresh page. The order matters for a few of them: the ones that need no mod open run
first, then a test mod is made ("Tests <time>", in tests/.home) and the rest run with it open.
Exit code 0 when everything passed."""
import argparse
import os
import subprocess
import sys
import time

from harness import HERE, Browser, Server

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(errors='backslashreplace')      # (a report naming ↶ must not stop the run on a cp1252 console)

INSIDE = "#cell=balmora, caius cosades' house&3d=1"      # (an interior every Morrowind has)
OUTSIDE = '#cell=%23-2,-9&3d=1'                          # (Seyda Neen's cell, outdoors)


# (a place in 3D: wait until its things, models and textures stop arriving, at most a minute. A big load order streams
# in for a while, and a check pressing buttons meanwhile saw a busy page answer late)
SETTLE = '''(async () => {
  const w = ms => new Promise(r => setTimeout(r, ms)), t0 = performance.now();
  let last = -1, still = 0;
  while (performance.now() - t0 < 60000 && still < 4){
    await w(500);
    const n = (typeof V3 !== 'undefined' && V3.objs ? V3.objs.size : 0) + (typeof TEX_Q !== 'undefined' ? TEX_Q.waiting.length + TEX_Q.active : 0);
    still = n === last ? still + 1 : 0; last = n;
  }
  return true;
})()'''


def js(name):
    with open(os.path.join(HERE, 'ui', name), encoding='utf-8') as f:
        return f.read()


# ---- what each page test returns, turned into a list of what went wrong (empty: passed)
def judge_clicks(r):
    return r.get('bad', []) if isinstance(r, dict) else ['no result: %r' % (r,)]


def judge_reach(r):
    # (Sky is greyed indoors on purpose: there is none)
    return [p for p in r.get('problems', []) if 'sky toggles' not in p] if isinstance(r, dict) else ['no result: %r' % (r,)]


def judge_tips(r):
    bad = ['no tip: ' + k for k in r.get('missing', [])]
    if not r.get('docked'): bad.append('the bar did not dock again')
    if not r.get('floating'): bad.append('the bar did not float')
    return bad


def judge_align(r):
    bad = []
    for mode in ('names', 'icons'):
        m = r.get(mode, {})
        if m.get('iconTopsDiffer', 0) > 1: bad.append('%s: icons out of line by %s px' % (mode, m['iconTopsDiffer']))
        if m.get('nameTopsDiffer', 0) > 1: bad.append('%s: names out of line by %s px' % (mode, m['nameTopsDiffer']))
    return bad


def judge_lock(r):
    want = {'lockedOne': True, 'refLocked': True, 'selAllHasLocked': False, 'unlocked': True, 'backDock': True, 'fits': True}
    return ['%s is %r' % (k, r.get(k)) for k, v in want.items() if r.get(k) != v]


def judge_scriptable(r):
    if not r.get('found'): return ['no statics and other things in the place to try: %r' % r]
    bad = []
    if not r.get('menuOne'): bad.append("no Make scriptable on a static's right-click menu")
    if not r.get('menuGroup'): bad.append("no Make the statics scriptable on a group's menu")
    if not r.get('oneBox') or r.get('oneChoices') != 3 or not r.get('oneScript'): bad.append('the window for one: %r' % {k: r.get(k) for k in ('oneBox', 'oneChoices', 'oneScript')})
    if not r.get('closed'): bad.append('Cancel did not close it')
    if not r.get('groupCounts'): bad.append('the group window says %r' % (r.get('groupText') or '')[:200])
    if not r.get('made'): bad.append('the group did not become activators')
    if not r.get('writeShown') or not r.get('wrote'): bad.append('the written script: %r' % r.get('said'))
    if not r.get('undone'): bad.append('one Undo did not bring them back')
    return bad


def judge_load_order(r):
    if not isinstance(r, dict): return ['no result: %r' % (r,)]
    bad = [k for k in ('plugins', 'folders', 'lockedFirst', 'clashHead', 'saveOff', 'missingTab', 'missingLists', 'back', 'modal', 'mastersFirst', 'patchUnder', 'fits', 'closed') if not r.get(k)]
    if r.get('problems', 0) < 2: bad.append('problems named: %r' % r.get('problems'))
    return bad + ['page error: ' + e for e in r.get('errors', [])]


def judge_landing(r):
    if not isinstance(r, dict): return ['no result: %r' % (r,)]
    bad = [k for k in ('found', 'eachLanded', 'notTogether', 'leanOK', 'groupItems', 'groupDropped', 'arrows', 'stepped', 'oneUndo', 'undone', 'apart', 'noHelpCursor') if r.get(k) is not True]
    return bad + ['page error: ' + e for e in r.get('errors', [])] + (['gaps %r tilts %r apart %r/%r' % (r.get('gaps'), r.get('tilts'), r.get('apartOn'), r.get('apartOff'))] if bad else [])


def judge_shelf(r):
    if not isinstance(r, dict): return ['no result: %r' % (r,)]
    bad = [k for k in ('button', 'opened', 'placeTiles', 'lights', 'searched', 'brush', 'fits', 'pieces', 'prefabs', 'library', 'placeSearch', 'recent', 'noFindGaps', 'twoSides', 'closed') if r.get(k) is not True]
    return bad + ['page error: ' + e for e in r.get('errors', [])]


def judge_navigation(r):
    if not isinstance(r, dict): return ['no result: %r' % (r,)]
    bad = [k for k in ('arrived', 'compass', 'eastTurn', 'facesNorth', 'compassInView', 'lockButton', 'locked', 'lockedStays', 'unlocked', 'unlockedGoes', 'carryMode', 'carryMoved', 'carryFacing', 'carryHeight', 'carryFollows', 'carryGap') if not r.get(k)]
    if r.get('offCount'): bad.append('3D frames drawn away from the cell picked: %r' % r.get('offCell'))
    return bad + ['page error: ' + e for e in r.get('errors', [])]


def judge_when_then(r):
    if not r.get('found'): return ['no house in Seyda Neen to set alight: %r' % r]
    bad = []
    sk, hp, lk = r.get('skills') or [], r.get('happens') or [], r.get('looks') or []
    if 'fishing' not in sk or 'burning' in sk: bad.append("Skills' examples: %r" % sk)
    if 'burning' not in hp or 'fishing' in hp: bad.append("When... then...'s examples: %r" % hp)
    if len(lk) < 2 or 'burning' in lk: bad.append("Look at's examples: %r" % lk)
    if r.get('when') != 'stage' or not r.get('quest') or not r.get('noOnlyIf'): bad.append("the burning example's form: %r" % {k: r.get(k) for k in ('when', 'quest', 'noOnlyIf')})
    if not r.get('pickBtn') or not r.get('taken'): bad.append('the house not taken from the map: %r' % r.get('row'))
    if not r.get('inWindow'): bad.append('the form not in a window over the map')
    return bad


def judge_cells(r):
    bad = []
    if not r.get('open'): bad.append('the panel did not open')
    if (r.get('interiors') or 0) < 100 or not r.get('allInteriors'): bad.append('interiors: %r' % r.get('interiors'))
    if not any('caius' in x.lower() for x in r.get('filtered') or []): bad.append('the filter found %r' % r.get('filtered'))
    if not r.get('more'): bad.append('no more rows on scrolling')
    if (r.get('exteriors') or 0) < 100 or not r.get('allOutdoor'): bad.append('outdoor cells: %r' % r.get('exteriors'))
    if not r.get('regionShown'): bad.append('no regions shown')
    if r.get('cols') != 2: bad.append('the column did not widen')
    if not r.get('fits'): bad.append('rows wider than the panel')
    if 'caius' not in (r.get('opened') or ''): bad.append('double-click opened %r' % r.get('opened'))
    return bad


def judge_close(r):
    want = {'offered': True, 'closed': True, 'greyedAfter': True, 'reopened': True, 'errors': []}
    bad = ['%s is %r' % (k, r.get(k)) for k, v in want.items() if r.get(k) != v]
    if r.get('asked') != r.get('unsaved'): bad.append('unsaved %r but asked %r' % (r.get('unsaved'), r.get('asked')))
    return bad


def judge_help(r):
    bad = []
    for k in ('btn', 'on', 'moveKeys', 'inCard', 'mapOn', 'maptipHidden', 'off'):
        if not r.get(k): bad.append('%s is %r' % (k, r.get(k)))
    for k, want in (('undo', 'Undo'), ('world', 'World map'), ('lock', 'Lock walls'), ('move', 'Move')):
        if r.get(k) != want: bad.append('%s card is %r' % (k, r.get(k)))
    if not r.get('tab') or not r['tab'][1]: bad.append('no card on a panel tab: %r' % r.get('tab'))
    if r.get('shortTip'): bad.append('the short tip showed too')
    if not r.get('ref3'): bad.append('no card for a thing in 3D')
    if not r.get('refMap'): bad.append('no card for a thing on the map')
    if r.get('missing'): bad.append('no entry yet: ' + ', '.join(r['missing']))
    return bad


def judge_health(r):
    bad = []
    if not r.get('open'): bad.append('a finding did not open')
    if (r.get('rows') or 0) < 2: bad.append('the Identical copies list is empty')
    if r.get('select') != 'text': bad.append('report text cannot be selected')
    if not r.get('topBtns'): bad.append('Copy report or Save as text missing')
    if r.get('saveErr'): bad.append('Save as text: ' + r['saveErr'])
    return bad


def judge_classic(no_mod):
    def j(r):
        if not r.get('found'): return ['found nothing to click in the view']
        bad = []
        if no_mod:
            if r.get('objTurned') or r.get('objMoved'): bad.append('something moved with no mod open')
            if r.get('modalsAfterRight') or r.get('modalsAfterLeft'): bad.append('a window opened (start a mod?)')
            if not r.get('yawChanged'): bad.append('right-drag did not look around')
        elif not r.get('objTurned'):
            bad.append('right-drag on the selected thing did not turn it')
        return bad
    return j


def page_tests(widths, mod):
    """(name, script, place, widths, judge) for each page test; `mod`: run with a mod open or without."""
    if not mod:
        return [('Health check lists and copying', 'health_check.js', '', widths[:1], judge_health),
                ('Classic mouse, no mod open', 'classic_mouse.js', INSIDE, widths[:1], judge_classic(True))]
    out = []
    for w in widths:
        out += [('Every tool clicked, outdoors', 'toolbar_clicks.js', OUTSIDE, [w], judge_clicks),
                ('Every tool reachable, outdoors', 'toolbar_reach.js', OUTSIDE, [w], judge_reach)]
    out += [('Every tool clicked, indoors', 'toolbar_clicks.js', INSIDE, widths[:1], judge_clicks),
            ('Every tool reachable, indoors', 'toolbar_reach.js', INSIDE, widths[:1], judge_reach),
            ('A tip on every button', 'tips.js', INSIDE, widths[:1], judge_tips),
            ('Top menus over the 3D view', 'top_menus.js', OUTSIDE, widths, judge_clicks),
            ('Bar buttons in line', 'align.js', INSIDE, widths[:1], judge_align),
            ('Lock and hide in the Objects list', 'lock_and_hide.js', INSIDE, widths[:1], judge_lock),
            ('The Cells list', 'cell_list.js', OUTSIDE, widths[:1], judge_cells),
            ('Make scriptable', 'make_scriptable.js', OUTSIDE, widths[:1], judge_scriptable),
            ('When... then...', 'when_then.js', OUTSIDE, widths[:1], judge_when_then),
            ('Load order tools', 'load_order.js', INSIDE, widths[:1], judge_load_order),
            ('Getting about in 3D', 'navigation.js', OUTSIDE, widths[:1], judge_navigation),
            ('The shelf', 'shelf.js', INSIDE, widths[:1], judge_shelf),
            ('Landing and the arrows', 'landing.js', OUTSIDE, widths[:1], judge_landing),
            ("What's this?", 'help_mode.js', OUTSIDE, widths[:1], judge_help),
            ('Classic mouse, a mod open', 'classic_mouse.js', INSIDE, widths[:1], judge_classic(False)),
            ('File › Close', 'file_close.js', INSIDE, widths[:1], judge_close)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--only', choices=('ui', 'api'))
    ap.add_argument('--quick', action='store_true')
    # (an ultrawide screen, and a 4K one at 100% in Windows with the Workshop's own size at 150%)
    ap.add_argument('--widths', default='1280x900,1600x900,1366x768,2560x1080,3840x2160@1.5')
    a = ap.parse_args()
    widths = []
    for w in a.widths.split(','):
        wh, _, z = w.partition('@')
        widths.append(tuple(int(x) for x in wh.split('x')) + (float(z or 1),))
    if a.quick: widths = widths[:1]
    results = []

    def report(name, bad, extra=''):
        results.append((name, bad))
        print('%-50s %s%s' % (name, 'PASS' if not bad else 'FAIL', (' ' + extra) if extra else ''), flush=True)
        for b in bad[:12]:
            print('      - ' + str(b))

    started = time.time()
    with Server() as srv:
        br = Browser() if a.only != 'api' else None
        try:
            def run_pages(mod):
                for name, script, place, ws, judge in page_tests(widths, mod):
                    for w, h, z in ws:
                        br.page(srv.port, place, w, h, size=z)
                        if place:
                            br.run(SETTLE)
                        r = br.run(js(script))
                        bad = [r['error']] if isinstance(r, dict) and 'error' in r and len(r) == 1 else judge(r or {})
                        report('%s (%dx%d%s)' % (name, w, h, '' if z == 1 else ' at %d%%' % round(z * 100)), bad)

            if br: run_pages(False)
            mod = 'Tests %s' % time.strftime('%m%d%H%M%S')      # (letters, digits and a space only: the checks work out script names from it)
            if a.only != 'api' or not a.quick:
                srv.new_mod(mod)
            if a.only != 'ui' and not a.quick:
                for script in ('game_text.py', 'play_here.py', 'quests_on_the_map.py', 'person_card.py', 'make_scriptable.py', 'shared_effects.py', 'when_then.py', 'unsaved_left.py', 'load_order_tools.py', 'missing_files.py', 'old_editor_gaps.py', 'event_sheet.py', 'close_mod.py'):
                    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'api', script), str(srv.port), mod],
                                       capture_output=True, text=True, encoding='utf-8', errors='replace')
                    fails = [l.strip() for l in p.stdout.splitlines() if ' FAIL' in l]
                    last = (p.stdout.strip().splitlines() or ['(no output)'])[-1]
                    report(script[:-3].replace('_', ' '), fails or ([] if 'passed' in last else [last + p.stderr[-300:]]), last)
            if br: run_pages(True)
        finally:
            if br: br.close()
    failed = [n for n, b in results if b]
    print('\n%d of %d passed in %d min%s' % (len(results) - len(failed), len(results), (time.time() - started) / 60,
                                            '' if not failed else '; failed: ' + ', '.join(failed)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
