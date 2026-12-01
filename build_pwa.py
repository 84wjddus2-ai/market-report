#!/usr/bin/env python3
"""app/index.html + app/signals.json → docs/ (GitHub Pages 웹앱, 홈 화면 설치용)

app/index.html 은 아티팩트용(본문만)이라, 여기서 <head>(아이콘·매니페스트)를 붙여
docs/index.html 로 만든다. 매일 signals.py 다음에 실행한다.
"""
import json, shutil, time
from pathlib import Path

ROOT = Path(__file__).parent
APP, DOCS = ROOT / "app", ROOT / "docs"
DOCS.mkdir(exist_ok=True)

body = (APP / "index.html").read_text(encoding="utf-8")
body = body.replace("<title>강세 일지</title>\n", "").replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")
version = time.strftime("%Y%m%d%H%M")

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
<script>
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js?v={version}').catch(() => {{}});
</script>
</body>
</html>
"""
(DOCS / "index.html").write_text(head + body + tail, encoding="utf-8")
shutil.copy(APP / "signals.json", DOCS / "signals.json")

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
self.addEventListener('fetch', (e) => {{
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then((r) => {{ const copy = r.clone(); caches.open(C).then((c) => c.put(e.request, copy)); return r; }}).catch(() => caches.match(e.request)));
}});
""", encoding="utf-8")
(DOCS / ".nojekyll").write_text("")
print("docs/ 생성:", sorted(p.name for p in DOCS.iterdir()))
