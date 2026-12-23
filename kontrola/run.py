import sys, os, json, re, subprocess, time, urllib.request, datetime as dt
import icalendar, vobject
HERE = os.path.dirname(os.path.abspath(__file__))
G = {1: 'missing', 2: '0', 3: '1', 4: '5', 5: 'NULL'}
V = ['-1', '0', '1', '3', 'null', "''"]
res = {}
def req(url, data=None, h={}):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h)) as r: return r.read().decode()
    except urllib.error.HTTPError as e: return 'HTTP %s %s' % (e.code, e.read().decode()[:300])
def ical(text):
    try:
        out = {}
        for e in icalendar.Calendar.from_ical(text).walk('VEVENT'):
            al = e.walk('VALARM')[0]; t = al.get('TRIGGER')
            out[str(e['UID'])] = (e['DTSTART'].dt, getattr(t, 'dt', None))
        return out
    except Exception as x: return 'ERR %s: %s' % (type(x).__name__, x)
def one(p, text):
    try: return p(text)
    except Exception as x: return 'ERR ' + type(x).__name__ + ' ' + str(x)[:60]
def vob(text): return str(vobject.readOne(text).vevent.valarm.trigger.value)
def js(text):
    r = subprocess.run(['node', HERE + '/parse.mjs'], input=text, capture_output=True, text=True)
    if r.returncode: return 'ERR ' + [l for l in r.stderr.splitlines() if 'rror' in l][0][:90]
    return list(json.loads(r.stdout).values())[0]
for n, d in enumerate(sys.argv[1:]):
    root = os.path.abspath(d); port = 8100 + n
    subprocess.run(['php', HERE + '/seed.php', root], check=True)
    subprocess.run('rm -rf "$(php -r "echo sys_get_temp_dir();")/wallos-tests"', shell=True)
    log = open(d + '.log', 'w')
    srv = subprocess.Popen(['php', '-d', 'display_errors=1', '-S', '127.0.0.1:%d' % port, '-t', root], stdout=log, stderr=log)
    time.sleep(2); b = 'http://127.0.0.1:%d' % port
    print('\n#', d)
    rows = {}
    for u in G:
        feed = req(b + '/api/subscriptions/get_ical_feed.php?token=tok%d' % u)
        if n == 1 and u == 1: print(feed[:900])
        trig = {m[0]: m[1] for m in re.findall(r'UID:(\S+)@wallos.*?TRIGGER:(\S+)', feed, re.S)}
        whole = ical(feed)
        print('global', G[u], 'feed events', len(trig), 'icalendar:', 'ok' if isinstance(whole, dict) else whole, 'warnings', feed.count('Warning') + feed.count('Deprecated'))
        for notify in (1, 0):
            for vi, v in enumerate(V):
                i = u * 10000 + notify * 1000 + vi * 100 + 3
                ex = req(b + '/endpoints/subscription/exportcalendar.php', json.dumps({'id': i}).encode(),
                         {'Cookie': 'PHPSESSID=sess%dx' % u, 'X-CSRF-Token': 'csrf', 'Content-Type': 'application/json'})
                try: ics = json.loads(ex)['ics']
                except Exception: ics = ''; print('EXPORT FAIL', ex[:400])
                m = re.search(r'TRIGGER:(\S*)', ics); 
                rows[(u, notify, vi)] = (m and m[1], trig.get('wallos-subscription-%d' % i))
                if notify: print('  notify_days=%-5s export=%-6s feed=%-6s | icalendar=%s vobject=%s ical.js=%s' % (v, *rows[(u, notify, vi)], one(lambda t: str(list(icalendar.Calendar.from_ical(t).walk('VALARM'))[0]['TRIGGER'].dt), ics), one(vob, ics), one(js, ics)))
        print('  notify=0 same as notify=1:', all(rows[(u, 0, k)] == rows[(u, 1, k)] for k in range(6)))
    srv.kill()
    cron = subprocess.run(['php', 'sendnotifications.php'], cwd=root + '/endpoints/cronjobs', capture_output=True, text=True, timeout=300)
    open(d + '.cron', 'w').write(cron.stdout + cron.stderr)
    sent = sorted(set(map(int, re.findall(r'Subscription: s(\d+)', cron.stdout))))
    print('cron sent count', len(sent), 'rc', cron.returncode, 'now', dt.datetime.now())
    for u in G:
        for vi, v in enumerate(V):
            offs = [s % 100 for s in sent if s // 100 == u * 100 + 10 + vi]
            off0 = [s % 100 for s in sent if s // 100 == u * 100 + vi]
            print('  global %-7s notify_days=%-5s cron mails days before: %s (notify off: %s) | alarm export %s feed %s' % (G[u], v, offs, off0, *rows[(u, 1, vi)]))
    print(''.join(l for l in open(d + '.log') if 'Warning' in l or 'Fatal' in l or 'Deprecated' in l)[:1500])
