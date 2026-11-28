"""Files in the game's code page ('mwtext', esm.py) write and read back in each of the game's languages.
Play here writes its start commands so; in 3.1.0 that failed ("'NoneType' object is not callable").
python game_text.py <port> <mod>   (the port and mod are not used: this checks the app's code directly)"""
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app'))
import esm  # noqa: E402

passed = failed = 0


def check(what, ok, extra=''):
    global passed, failed
    print('%-60s %s%s' % (what, 'ok' if ok else 'FAIL', (' ' + extra) if extra and not ok else ''))
    if ok:
        passed += 1
    else:
        failed += 1


TEXT = 'player->PositionCell 0 0 0 0 "Балмора Café Łódź"\n'
path = os.path.join(tempfile.mkdtemp(), 'play_commands.txt')
for cfg in ('win1252', 'win1251', 'win1250'):
    esm.set_encoding(cfg)
    try:
        with open(path, 'w', encoding='mwtext', errors='replace', newline='\n') as f:
            f.write(TEXT)
        raw = open(path, 'rb').read()
        check('a file written in %s' % cfg, raw == TEXT.encode(esm.encoding(), 'replace'))
        back = io.open(path, encoding='mwtext', newline='\n').read()
        check('...and read back', back == raw.decode(esm.encoding()), repr(back))
    except Exception as e:
        check('a file written in %s' % cfg, False, repr(e))
esm.set_encoding('win1252')
check('a string in and out', 'Café'.encode('mwtext').decode('mwtext') == 'Café')
print('%d of %d passed' % (passed, passed + failed))
