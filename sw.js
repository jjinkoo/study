// 껍데기 파일만 저장해 두고, 포털 화면(구글)은 항상 새로 불러옵니다.
const CACHE = "famstudy-v3";
const FILES = ["./", "index.html", "manifest.json", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "hero.webp"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, { cache: "reload" }))))); self.skipWaiting(); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(async ks => {
    const old = ks.filter(k => k !== CACHE);
    await Promise.all(old.map(k => caches.delete(k)));
    await self.clients.claim();
    // 예전 버전이 열려 있던 화면은 새 버전으로 한 번 새로고침합니다.
    if (old.length) (await self.clients.matchAll({ type: "window" })).forEach(c => c.navigate(c.url).catch(() => {}));
  }));
});
self.addEventListener("fetch", e => {
  if (new URL(e.request.url).origin !== location.origin) return;
  // GitHub Pages는 10분간 저장본을 쓰게 하므로, 매번 서버에 새 버전이 있는지 확인합니다.
  e.respondWith(fetch(e.request, { cache: "no-cache" }).catch(() => caches.match(e.request)));
});

// ▼ 엄마 앱 알림. 서버는 내용 없는 신호만 보내고, 몇 개인지는 여기서 셉니다.
const COUNT = "push-count";
const getCount = async () => { const r = await (await caches.open(CACHE)).match(COUNT); return r ? r.text() : "0" };
const setCount = async v => (await caches.open(CACHE)).put(COUNT, new Response(String(v)));
self.addEventListener("push", e => e.waitUntil((async () => {
  const was = await getCount().catch(() => "0"), test = was === "test", n = test ? 0 : Number(was) + 1;
  await setCount(n).catch(() => {});
  if (n && navigator.setAppBadge) await navigator.setAppBadge(n).catch(() => {}); // 안드로이드는 알림이 있으면 점을 알아서 붙입니다.
  await self.registration.showNotification(test ? "앱 알림이 켜졌어요" : "진효가 할 일을 끝냈어요", {
    body: test ? "이제 진효가 할 일을 끝내면 이렇게 알려 드려요." : n > 1 ? "확인할 일이 " + n + "개 있어요. 눌러서 봐 주세요." : "눌러서 확인하고 별을 붙여 주세요.",
    tag: "done", renotify: true, icon: "icon-192.png"
  });
})()));
self.addEventListener("message", e => {
  if (e.data === "test") e.waitUntil(setCount("test"));
  // 엄마 화면을 열면 알림과 아이콘 표시를 지웁니다.
  if (e.data === "seen") e.waitUntil((async () => {
    if (await getCount() !== "test") await setCount(0);
    if (navigator.clearAppBadge) await navigator.clearAppBadge().catch(() => {});
    (await self.registration.getNotifications({ tag: "done" })).forEach(x => x.close());
  })());
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil((async () => {
    const url = new URL("./#mom", self.registration.scope).href, c = (await self.clients.matchAll({ type: "window" }))[0];
    if (!c) return self.clients.openWindow(url);
    await c.focus();
    if (!c.url.endsWith("#mom")) await c.navigate(url);
  })());
});
