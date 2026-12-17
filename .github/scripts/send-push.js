// docs/signals.json 의 최신일 요약을 웹 푸시로 보낸다 (홈 화면 앱 아이콘 알림 표시).
// 비밀값: VAPID_PRIVATE_KEY, PUSH_SUBSCRIPTIONS(구독 JSON 하나 또는 배열)
const fs = require('fs');
const webpush = require('web-push');

const PUBLIC_KEY = fs.readFileSync('push_public_key.txt', 'utf8').trim();
const { VAPID_PRIVATE_KEY, PUSH_SUBSCRIPTIONS } = process.env;
if (!VAPID_PRIVATE_KEY || !PUSH_SUBSCRIPTIONS) {
  console.log('VAPID_PRIVATE_KEY 또는 PUSH_SUBSCRIPTIONS 비밀값이 없어 알림을 건너뜁니다.');
  process.exit(0);
}
webpush.setVapidDetails('https://84wjddus2-ai.github.io/market-report/', PUBLIC_KEY, VAPID_PRIVATE_KEY);

const S = JSON.parse(fs.readFileSync('docs/signals.json', 'utf8'));
const day = S.days[S.days.length - 1];
const d = day.d;
const ev = S.events.filter((e) => e[0] === d && e[4] >= 2000);
const special = ev.filter((e) => /[ABC]/.test(e[2])).map((e) => S.stocks[e[1]][0]);
const strongSecs = (S.sector_days[d] || [])
  .filter((x) => x[4] > Math.max(day.r, 0) && x[2] / x[1] >= 0.4)
  .sort((a, b) => b[4] - a[4]).slice(0, 3).map((x) => S.sectors[x[0]]);
const pct = (v) => (v > 0 ? '+' : '') + v.toFixed(2) + '%';
const md = `${+d.slice(4, 6)}/${+d.slice(6)}`;
const parts = [`코스피 ${pct(day.r)}`, `2,000억+ 강세 ${new Set(ev.map((e) => e[1])).size}종목`];
if (special.length) parts.push(`특이 강세: ${special.slice(0, 4).join(', ')}`);
if (strongSecs.length) parts.push(`업종 강세: ${strongSecs.join(', ')}`);
try {
  const T = JSON.parse(fs.readFileSync('docs/themes.json', 'utf8')).days.find((x) => x.date === d);
  if (T && T.top.length) parts.push(`수급 테마: ${T.top.slice(0, 2).map((t) => `${t.name}(대장 ${t.leaders[0].name})`).join(', ')}`);
} catch (e) {}
const payload = JSON.stringify({ title: `강세 일지 · ${md} 장마감 브리핑`, body: parts.join(' · '), url: `./#d${d}`, badge: 1, tag: `brief-${d}` });

let subs = JSON.parse(PUSH_SUBSCRIPTIONS);
if (!Array.isArray(subs)) subs = [subs];
(async () => {
  let ok = 0;
  for (const [i, sub] of subs.entries()) {
    try {
      const r = await webpush.sendNotification(sub, payload, { TTL: 60 * 60 * 12 });
      ok++; console.log(`#${i + 1} 전송 ${r.statusCode}`);
    } catch (e) {
      console.log(`#${i + 1} 실패 ${e.statusCode || ''} ${e.body || e.message}`);
    }
  }
  console.log(`보냄 ${ok}/${subs.length}: ${payload}`);
})();
