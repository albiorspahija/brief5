"use strict";

// Cambia questo numero quando modifichi i file dell'app.
const SHELL = "brief5-shell-1";
const DATA = "brief5-data";
const AUDIO = "brief5-audio";
const FILES = ["./", "index.html", "style.css", "app.js", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((cache) => cache.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) if (![SHELL, DATA, AUDIO].includes(name)) await caches.delete(name);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.endsWith("/latest.json")) event.respondWith(latest(event.request));
  else if (url.pathname.endsWith(".mp3")) event.respondWith(audio(event.request));
  else event.respondWith(caches.match(event.request, { ignoreSearch: true }).then((hit) => hit || fetch(event.request)));
});

async function latest(request) {
  const cache = await caches.open(DATA);
  try {
    const response = await fetch(request, { signal: AbortSignal.timeout(8000) });
    if (!response.ok) throw new Error(response.status);
    await cache.put("latest.json", response.clone());
    return response;
  } catch {
    const saved = await cache.match("latest.json");
    if (!saved) return Response.error();
    const headers = new Headers(saved.headers);
    headers.set("x-brief5-offline", "1");
    return new Response(saved.body, { headers });
  }
}

// Safari chiede l'audio a pezzi: dalla copia salvata bisogna rispondere con il pezzo richiesto.
async function audio(request) {
  const saved = await (await caches.open(AUDIO)).match(request.url);
  if (!saved) return fetch(request);
  const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("range") || "");
  if (!range || (!range[1] && !range[2])) return saved;
  const blob = await saved.blob();
  const start = range[1] ? Number(range[1]) : Math.max(blob.size - Number(range[2]), 0);
  const end = range[1] && range[2] ? Math.min(Number(range[2]), blob.size - 1) : blob.size - 1;
  if (start > end) return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${blob.size}` } });
  return new Response(blob.slice(start, end + 1, "audio/mpeg"), {
    status: 206,
    headers: {
      "Content-Type": "audio/mpeg", "Accept-Ranges": "bytes",
      "Content-Length": String(end - start + 1), "Content-Range": `bytes ${start}-${end}/${blob.size}`,
    },
  });
}
