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
