// Service worker : interface disponible hors ligne ; données = réseau d'abord, sinon dernière copie connue.
const SHELL = "pmu-shell-__VERSION__";
const DATA = "pmu-data-__VERSION__";
const ASSETS = ["/", "/static/style.css", "/static/app.js", "/static/manifest.webmanifest",
  "/static/icons/icon-192.png", "/static/icons/icon-512.png", "/static/icons/apple-touch-icon.png"];

self.addEventListener("install", (e) => { e.waitUntil(caches.open(SHELL).then((c) => c.addAll(ASSETS))); self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => ![SHELL, DATA].includes(k)).map((k) => caches.delete(k)))));
  self.clients.claim();
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/sauvegarde/") || url.pathname.startsWith("/api/restauration")) return;   // jamais en cache
  if (url.pathname.startsWith("/api/")) {
    e.respondWith((async () => {
      try {
        const r = await fetch(e.request);
        if (r.ok) {
          const copy = new Response(await r.clone().blob(), { headers: { "content-type": "application/json", "x-from-cache": String(Date.now()) } });
          (await caches.open(DATA)).put(e.request, copy);
        }
        return r;
      } catch (err) {
        const hit = await caches.match(e.request);
        return hit || new Response(JSON.stringify({ erreur: "Hors connexion et aucune donnée en mémoire." }),
          { status: 503, headers: { "content-type": "application/json" } });
      }
    })());
    return;
  }
  e.respondWith((async () => {
    try {
      const r = await fetch(e.request);
      if (r.ok) (await caches.open(SHELL)).put(e.request, r.clone());
      return r;
    } catch (err) {
      return (await caches.match(e.request)) || (await caches.match("/"));
    }
  })());
});
