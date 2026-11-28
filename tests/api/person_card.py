"""The person card, server side: python -I ptest.py <port> <mod name>"""
import json, sys, time, urllib.request, urllib.parse
P, NAME = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RES = []


def call(path, body=None, raw=False):
    h = {'Content-Type': 'application/json', 'X-Workshop-Window': 'w'}
    req = urllib.request.Request(B + path, data=None if body is None else json.dumps(body).encode(), headers=h, method='GET' if body is None else 'POST')
    try:
        with OP.open(req, timeout=600) as r:
            data = r.read()
            return r.status, (data if raw else json.loads(data or b'null'))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


def ok(name, cond, extra=''):
    RES.append(bool(cond)); print('%-58s %s %s' % (name, 'PASS' if cond else 'FAIL', str(extra)[:230]))


call('/api/project/new', {'name': NAME, 'ext': '.omwaddon'})
for _ in range(120):
    c, st = call('/api/status')
    if st.get('project') and st.get('state') == 'ready':
        break
    time.sleep(1)
t0 = time.time()
c, d = call('/api/person?id=arrille')
ok('the card of Arrille', c == 200 and d['name'] == 'Arrille', '%.1f s' % (time.time() - t0))
ok('...says now', bool(d.get('says')), d.get('says'))
ok('...his wares, with names and icons', d['items'] and all('icon' in it for it in d['items']), [(it['name'], it['slot'], it['icon']) for it in d['items'][:4]])
ok('...his services and copies', 'services' in d and d['copies'] >= 1, (d['services'], d['copies'], d['auto']))
c, png = call('/api/person/icon?id=' + urllib.parse.quote(d['items'][0]['id']), raw=True)
ok('an item icon as a PNG', c == 200 and png[:4] == b'\x89PNG', len(png) if isinstance(png, bytes) else png)
c, png = call('/api/person/icon?id=iron%20dagger', raw=True)
ok('a weapon icon too', c == 200 and png[:4] == b'\x89PNG')
# wares, services, travel on Fargoth (a unique person)
items = [{'id': 'iron dagger', 'count': 1}, {'id': 'common_ring_01', 'count': 2, 'restock': True}]
c, d = call('/api/person/save', {'id': 'fargoth', 'change': {'items': items, 'services': 1 | 2, 'gold': 300, 'auto': False}})
ok('Fargoth gets wares and trades', c == 200 and len(d['items']) == 2 and d['services'] & 1 and d['gold'] == 300, (c, d.get('error'), d.get('services'), d.get('gold')))
slots = {it['id']: it['slot'] for it in d['items']}
ok('...the dagger is worn as a weapon, the ring as a ring', slots.get('iron dagger') == 'weapon' and slots.get('common_ring_01') == 'ring', slots)
c, d = call('/api/person/save', {'id': 'fargoth', 'change': {'travel': [{'p': [-11000, -71000, 200, 0, 0, 0], 'cell': ''}]}})
ok('...and a travel destination', c == 200 and len(d['travel']) == 1, d.get('travel'))
# lines in plain terms
c, r = call('/api/person/say', {'who': 'fargoth', 'kind': 'topic', 'topic': 'mudcrabs', 'text': 'Mudcrabs! Nasty, pinching things.'})
ok('a topic line', c == 200, r)
c, r = call('/api/person/say', {'who': 'fargoth', 'kind': 'greeting', 'text': 'Oh! You again.', 'when': {'once': True}})
ok('a greeting said once', c == 200, r)
c, r = call('/api/person/say', {'who': 'fargoth', 'kind': 'rumour', 'text': 'They say the lighthouse keeper talks to fish.', 'when': {'from_hour': 20, 'to_hour': 24}})
ok('a rumour, in the evening', c == 200, r)
c, r = call('/api/person/say', {'who': 'fargoth', 'kind': 'topic', 'topic': 'the old well', 'text': 'Want to know about the well?',
                                'answers': [{'label': 'Tell me', 'text': 'It is cursed, I swear it.'}, {'label': 'No thanks', 'text': 'Suit yourself.', 'bye': True}]})
ok('a line with two answers', c == 200, r)
c, r = call('/api/person/say', {'who': 'fargoth', 'kind': 'topic', 'topic': 'x', 'text': 'x', 'answers': [{'label': 'only one'}]})
ok('one answer alone is refused', c == 400, r)
c, d = call('/api/person?id=fargoth')
mine = [l for l in d['lines'] if l['mine']]
ok('the card lists the new lines with when they apply', len(mine) >= 6, [(l['kind'], l['topic'], l['when']) for l in mine])
c, tp = call('/api/dlg/topic?key=the%20old%20well')
lines = [(l['text'], l['result'].replace('\n', ' | '), [(cc.get('kind'), cc.get('value')) for cc in l['conds']]) for l in tp['lines']]
ok('...the answers follow the choice', len(tp['lines']) == 3 and any('Choice' in l['result'] for l in tp['lines']), lines)
c, w = call('/api/script?id=' + urllib.parse.quote('ws_%s_topics' % NAME.lower().replace(' ', '_')))
ok('the player knows the new topics', c == 200 and 'AddTopic "mudcrabs"' in w.get('text', ''), (w.get('text') or '')[:300])
c2, chk = call('/api/script/check', {'text': w.get('text', ''), 'id': ''})
ok('...that script checks clean', chk.get('errors') == 0, chk.get('messages'))
rm = next(l for l in d['lines'] if l['mine'] and l['topic'].lower() == 'mudcrabs')
c, r = call('/api/person/unsay', {'topic': rm['tkey'], 'inam': rm['inam']})
ok('a line taken out', c == 200, r)
# jobs
jobs = [
    {'kind': 'fetch', 'giver': 'arrille', 'title': 'Salt for Arrille', 'item': 'ingred_saltrice_01', 'count': 5, 'reward': 'gold_001', 'reward_count': 30},
    {'kind': 'deliver', 'giver': 'arrille', 'title': 'A Letter for Elone', 'item': 'sc_paper plain', 'to': 'elone', 'reward': 'gold_001', 'reward_count': 10},
    {'kind': 'find', 'giver': 'fargoth', 'title': 'The Lost Spoon', 'item': 'misc_com_wood_spoon_01', 'spot': {'cell': '#-2,-9', 'pos': [-10800, -70800, 220]}},
    {'kind': 'hunt', 'giver': 'elone', 'title': 'The Crab Problem', 'target': 'mudcrab', 'reward': 'gold_001', 'reward_count': 15},
    {'kind': 'meet', 'giver': 'fargoth', 'title': 'See Sellus', 'to': 'chargen captain'},
]
for j in jobs:
    c, r = call('/api/person/job', j)
    m = call('/api/quest/map?key=' + urllib.parse.quote(r.get('key', '')))[1] if c == 200 else {}
    ok('a %s job' % j['kind'], c == 200 and m.get('stages') and all(s['reachable'] for s in m['stages']) and m['stages'][-1]['finished'],
       r if c != 200 else [(s['index'], s['finished']) for s in m['stages']] + [st['verb'] for st in m['steps']])
c, r = call('/api/person/job', {'kind': 'deliver', 'giver': 'arrille', 'title': 'Nobody', 'item': 'sc_paper plain', 'to': ''})
ok('a job missing who to is refused', c == 400, r)
c, r = call('/api/save', {})
ok('the mod saves', c == 200 and r.get('ok'), r)
print('%d of %d passed' % (sum(RES), len(RES)))
