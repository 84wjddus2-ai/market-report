#!/usr/bin/env python3
"""app/index.html + app/signals.json → docs/ (GitHub Pages 웹앱, 홈 화면 설치용)

app/index.html 은 아티팩트용(본문만)이라, 여기서 <head>(아이콘·매니페스트)를 붙여
docs/index.html 로 만든다. 매일 signals.py 다음에 실행한다.
"""
import json, re, shutil, time
from pathlib import Path

ROOT = Path(__file__).parent
APP, DOCS = ROOT / "app", ROOT / "docs"
DOCS.mkdir(exist_ok=True)

body = (APP / "index.html").read_text(encoding="utf-8")
body = re.sub(r'\n\s*<a id="pwalink"[^\n]*</a>', "", body)
body = body.replace("<title>강세 일지</title>\n", "").replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")
version = time.strftime("%Y%m%d%H%M")
PUBLIC_KEY = (ROOT / "push_public_key.txt").read_text().strip()

head = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>강세 일지</title>
<meta name="description" content="코스피보다 강했던 종목을 날짜·종목·업종별로 보는 매매일지">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/png" href="icons/favicon-64.png">
<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="강세 일지">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#111214" media="(prefers-color-scheme: dark)">
<style>.app{{padding-top:max(16px,env(safe-area-inset-top,0px))!important}}</style>
</head>
<body>
"""
tail = f"""
<style>
.bell{{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:999px;padding:6px 12px;min-height:38px;font-size:14px;font-weight:500}}
.bell.on{{border-color:var(--A);color:var(--A)}}
.pushbox{{max-width:860px;margin:12px auto 0;border:1px solid var(--line);border-radius:12px;padding:14px;font-size:14px}}
.pushbox textarea{{width:100%;height:96px;font:12px/1.4 ui-monospace,monospace;border:1px solid var(--line);border-radius:8px;padding:8px;background:var(--soft);color:var(--ink);margin:8px 0}}
</style>
<script>
{{
const KEY = '{PUBLIC_KEY}';
const b64 = (s) => {{ const p = '='.repeat((4 - s.length % 4) % 4); const r = atob((s + p).replace(/-/g, '+').replace(/_/g, '/')); return Uint8Array.from([...r].map((c) => c.charCodeAt(0))); }};
const top = document.querySelector('.top');
const bell = document.createElement('button'); bell.className = 'bell'; bell.id = 'bell'; bell.textContent = '🔔 알림 켜기';
top.insertBefore(bell, top.querySelector('.tabs'));
const box = document.createElement('div'); box.className = 'pushbox'; box.hidden = true;
box.innerHTML = '<b>알림이 켜졌습니다.</b><p style="margin:6px 0 0">아래 구독 코드를 GitHub 저장소의 비밀값 <code>PUSH_SUBSCRIPTIONS</code>에 넣으면 매일 장마감 브리핑이 끝날 때 이 기기 앱 아이콘에 표시가 뜹니다. 여러 기기는 <code>[코드1, 코드2]</code>처럼 대괄호로 묶어 넣으세요.</p><textarea id="subcode" readonly></textarea><button class="bell" id="copysub">구독 코드 복사</button> <span id="copied" class="note"></span>';
document.querySelector('.app').insertBefore(box, document.querySelector('#v-calendar'));
const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
const supported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
async function refresh() {{
  if (!supported) {{ bell.textContent = standalone ? '이 기기는 알림 미지원' : '알림: 홈 화면 앱에서'; bell.disabled = true; return; }}
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  bell.classList.toggle('on', !!sub);
  bell.textContent = sub ? '🔔 알림 켜짐' : '🔔 알림 켜기';
  if (sub) document.getElementById('subcode').value = JSON.stringify(sub);
}}
bell.addEventListener('click', async () => {{
  if (!supported) {{ box.hidden = false; box.innerHTML = '<b>알림 안내</b><p style="margin:6px 0 0">아이폰은 Safari에서 <b>홈 화면에 추가</b>한 뒤, 홈 화면의 강세 일지 앱을 열어 이 단추를 눌러야 알림을 켤 수 있습니다(iOS 16.4 이상).</p>'; return; }}
  const reg = await navigator.serviceWorker.ready;
  let sub = await reg.pushManager.getSubscription();
  if (!sub) {{
    const perm = await Notification.requestPermission();
    if (perm !== 'granted') {{ bell.textContent = '알림 권한이 꺼져 있음'; return; }}
    sub = await reg.pushManager.subscribe({{userVisibleOnly: true, applicationServerKey: b64(KEY)}});
  }}
  await refresh();
  box.hidden = !box.hidden;
}});
box.addEventListener('click', async (e) => {{
  if (e.target.id !== 'copysub') return;
  try {{ await navigator.clipboard.writeText(document.getElementById('subcode').value); document.getElementById('copied').textContent = '복사했습니다'; }}
  catch (err) {{ document.getElementById('subcode').select(); document.getElementById('copied').textContent = '선택된 코드를 직접 복사하세요'; }}
}});
// 앱을 열면 아이콘 알림 표시를 지운다
const clearBadge = () => {{ try {{ navigator.clearAppBadge && navigator.clearAppBadge(); }} catch (e) {{}} }};
clearBadge(); addEventListener('visibilitychange', () => {{ if (!document.hidden) clearBadge(); }});
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js?v={version}').then(refresh).catch(() => {{}});
else refresh();
}}
</script>
</body>
</html>
"""
(DOCS / "index.html").write_text(head + body + tail, encoding="utf-8")
shutil.copy(APP / "signals.json", DOCS / "signals.json")
shutil.copy(APP / "stocks.json", DOCS / "stocks.json")
if (APP / "themes.json").exists():
    shutil.copy(APP / "themes.json", DOCS / "themes.json")

manifest = {
    "name": "강세 일지",
    "short_name": "강세 일지",
    "description": "코스피보다 강했던 종목 기록",
    "lang": "ko",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "background_color": "#ffffff",
    "theme_color": "#ffffff",
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}
(DOCS / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

# 서비스워커: 데이터·페이지는 항상 새로 받고(network-first), 오프라인이면 마지막 저장본
(DOCS / "sw.js").write_text(f"""const C = 'kr-{version}';
self.addEventListener('install', (e) => {{ self.skipWaiting(); e.waitUntil(caches.open(C).then((c) => c.addAll(['./', 'index.html', 'signals.json', 'icons/icon-192.png']))); }});
self.addEventListener('activate', (e) => {{ e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== C).map((k) => caches.delete(k)))).then(() => self.clients.claim())); }});
self.addEventListener('push', (e) => {{
  let d = {{}}; try {{ d = e.data.json(); }} catch (err) {{ d = {{title: '강세 일지', body: e.data ? e.data.text() : '장마감 브리핑이 도착했습니다'}}; }}
  e.waitUntil(Promise.all([
    self.registration.showNotification(d.title || '강세 일지', {{body: d.body || '', icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', tag: d.tag || 'brief', data: {{url: d.url || './'}}}}),
    self.navigator && self.navigator.setAppBadge ? self.navigator.setAppBadge(d.badge || 1).catch(() => {{}}) : Promise.resolve(),
  ]));
}});
self.addEventListener('notificationclick', (e) => {{
  e.notification.close();
  const url = new URL(e.notification.data && e.notification.data.url || './', self.registration.scope).href;
  e.waitUntil(clients.matchAll({{type: 'window', includeUncontrolled: true}}).then((cs) => {{
    for (const c of cs) {{ if ('focus' in c) {{ c.navigate(url); return c.focus(); }} }}
    return clients.openWindow(url);
  }}));
}});
self.addEventListener('fetch', (e) => {{
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then((r) => {{ const copy = r.clone(); caches.open(C).then((c) => c.put(e.request, copy)); return r; }}).catch(() => caches.match(e.request)));
}});
""", encoding="utf-8")
(DOCS / ".nojekyll").write_text("")
print("docs/ 생성:", sorted(p.name for p in DOCS.iterdir()))
