"""Quests on the map, server side: python -I qmaptest.py <port> <mod name>"""
import json, sys, time, urllib.request, urllib.parse
P, NAME = int(sys.argv[1]), sys.argv[2]
B = 'http://127.0.0.1:%d' % P
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
RES = []


def call(path, body=None):
    h = {'Content-Type': 'application/json', 'X-Workshop-Window': 'w'}
    req = urllib.request.Request(B + path, data=None if body is None else json.dumps(body).encode(), headers=h, method='GET' if body is None else 'POST')
    try:
        with OP.open(req, timeout=600) as r:
            return r.status, json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


def ok(name, cond, extra=''):
    RES.append(bool(cond)); print('%-55s %s %s' % (name, 'PASS' if cond else 'FAIL', str(extra)[:200]))


call('/api/project/new', {'name': NAME, 'ext': '.omwaddon'})
for _ in range(120):
    c, st = call('/api/status')
    if st.get('project') and st.get('state') == 'ready':
        break
    time.sleep(1)
c, r = call('/api/quest/step', {'new': {'id': 'mq_ring_test', 'title': 'A Ring for Fargoth'}, 'text': 'Fargoth asked me to find his ring.',
                                'move': {'verb': 'talk', 'who': 'fargoth', 'topic': 'lost ring', 'say': 'Have you seen my ring?'}})
ok('a quest begins by talking to Fargoth', c == 200 and r['index'] == 10, r)
key = r.get('key')
c, r = call('/api/quest/step', {'key': key, 'text': 'I reached the lighthouse.',
                                'move': {'verb': 'reach', 'cell': '#-2,-9', 'center': [-10900, -70400, 300], 'radius': 350}})
ok('next: reach a spot', c == 200 and r['index'] == 20 and r['from'] == 10, r)
c, r = call('/api/quest/step', {'key': key, 'text': 'I gave Fargoth his ring.', 'finished': True,
                                'move': {'verb': 'bring', 'who': 'fargoth', 'topic': 'lost ring', 'items': [{'id': 'common_ring_01', 'n': 1}], 'gives': [{'id': 'gold_001', 'n': 50}]}})
ok('next: bring the ring back', c == 200 and r['index'] == 30, r)
c, m = call('/api/quest/map?key=' + urllib.parse.quote(key))
ok('the map view reads it', c == 200 and len(m['stages']) == 3, [s['index'] for s in m.get('stages', [])])
talk = [s for s in m['steps'] if s['verb'] == 'talk']
ok('talking: a pin where Fargoth stands', talk and talk[0]['pins'] and talk[0]['pins'][0]['cell'] == '#-2,-9', talk and talk[0]['pins'])
reach = [s for s in m['steps'] if s['verb'] == 'reach']
ok('the spot reads back with its ring', reach and reach[0]['ring']['radius'] == 350 and reach[0]['ring']['cell'] == '#-2,-9', reach and reach[0].get('ring'))
ok('every stage can be reached', all(s['reachable'] for s in m['stages']), [(s['index'], s['reachable'], s['deadend']) for s in m['stages']])
c, w = call('/api/scripts/get?id=' + urllib.parse.quote('mq_ring_test_watch'))
print((w or {}).get('text', w) if isinstance(w, dict) else w)
c, l = call('/api/quest/mine')
ok('my quests list it', c == 200 and any(x['key'] == key for x in l['quests']), [x['id'] for x in l.get('quests', [])])
c, r = call('/api/quest/step', {'new': {'id': 'mq_ring_test', 'title': 'Again'}, 'text': 'x'})
ok('the same name again is refused', c == 400, r)
print('%d of %d passed' % (sum(RES), len(RES)))
