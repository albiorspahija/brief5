"use strict";

const $ = (id) => document.getElementById(id);
const audio = $("audio");
const RATES = [1, 1.25, 1.5];
let edition = null;

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const store = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* memoria piena o negata */ } },
};

function localDate(date = new Date()) {
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
}

function link(source, url, text) {
  const a = document.createElement("a");
  a.textContent = text;
  a.setAttribute("aria-label", `Leggi l'articolo di ${source}`);
  if (url.startsWith("https://")) a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

function render(data) {
  const day = new Date(`${data.date}T12:00:00`);
  $("date").textContent = day.toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long" });
  $("stories").replaceChildren(...data.stories.map((story, i) => {
    const article = document.createElement("article");
    const number = document.createElement("span");
    number.className = "number";
    number.textContent = i + 1;
    number.setAttribute("aria-hidden", "true");
    const body = document.createElement("div");
    const title = document.createElement("h2");
    title.textContent = story.title;
    const summary = document.createElement("p");
    summary.textContent = story.summary;
    const sources = document.createElement("div");
    sources.className = "sources";
    sources.append(link(story.source, story.url, `Leggi su ${story.source}`),
      ...story.other_sources.map((o) => link(o.source, o.url, o.source)));
    body.append(title, summary, sources);
    article.append(number, body);
    return article;
  }));
}

function notice(text) {
  $("notice").textContent = text;
  $("notice").hidden = !text;
}

function setUpPodcast(data) {
  const { url, seconds } = data.podcast;
  audio.src = url;
  $("seek").max = seconds;
  $("total").textContent = clock(seconds);
  const saved = Number(store.get(`position-${data.date}`)) || 0;
  $("seek").value = saved;
  $("elapsed").textContent = clock(saved);
  $("player").hidden = false;
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: `Brief5, ${$("date").textContent}`, artist: "Brief5",
      artwork: [{ src: "icon-512.png", sizes: "512x512", type: "image/png" }],
    });
  }
}

async function saveOffline(url) {
  if (!("caches" in window)) return;
  try {
    const cache = await caches.open("brief5-audio");
    if (await cache.match(url)) return;
    const response = await fetch(url);
    if (!response.ok) return;
    await cache.put(url, response);
    const current = new URL(url, location.href).href;
    for (const request of await cache.keys()) if (request.url !== current) await cache.delete(request);
  } catch { /* senza rete resta l'ultimo podcast salvato */ }
}

async function load() {
  let data, offline = false;
  try {
    const response = await fetch("latest.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    offline = response.headers.get("x-brief5-offline") === "1";
    data = await response.json();
  } catch {
    if (!edition) notice("Non c'è ancora un'edizione salvata su questo telefono. Collegati a internet e riapri Brief5.");
    return;
  }
  if (data.date !== localDate()) {
    notice(offline ? "Sei senza rete: questa è l'ultima edizione salvata." : "L'edizione di oggi non è ancora uscita. Intanto trovi la precedente.");
  } else {
    notice(data.mode === "basic" ? "Oggi edizione ridotta: titoli e sommari sono quelli originali delle testate." : "");
  }
  if (edition && edition.generated_at === data.generated_at) return;
  if (edition && !audio.paused) return; // non interrompere l'ascolto
  edition = data;
  render(data);
  setUpPodcast(data);
  $("podcast-link").href = new URL("feed.xml", location.href).href.replace(/^https?:/, "podcast:");
  $("footer").hidden = false;
  if (!offline) saveOffline(data.podcast.url);
}

function resumePoint() {
  const saved = Number(store.get(`position-${edition.date}`)) || 0;
  return saved < edition.podcast.seconds - 5 ? saved : 0;
}

async function play() {
  if (audio.readyState === 0) {
    audio.addEventListener("loadedmetadata", () => { audio.currentTime = resumePoint(); }, { once: true });
  }
  try {
    await audio.play();
    audio.playbackRate = Number(store.get("rate")) || 1;
  } catch (error) {
    if (error.name !== "AbortError") notice("L'audio non parte. Controlla la rete e riprova, oppure ascoltalo in Apple Podcasts dal link in fondo.");
  }
}

function seekTo(seconds) {
  const point = Math.min(Math.max(seconds, 0), edition.podcast.seconds);
  store.set(`position-${edition.date}`, String(point));
  if (audio.readyState > 0) audio.currentTime = point;
  $("seek").value = point;
  $("elapsed").textContent = clock(point);
}

function showState() {
  const playing = !audio.paused;
  $("play-icon").setAttribute("d", playing ? "M7 5h4v14H7zM14 5h4v14h-4z" : "M8 5v14l11-7z");
  $("play").setAttribute("aria-label", playing ? "Metti in pausa il podcast" : "Riproduci il podcast");
}

function showRate() {
  const rate = Number(store.get("rate")) || 1;
  $("rate").textContent = `${String(rate).replace(".", ",")}×`;
  $("rate").setAttribute("aria-label", `Velocità di lettura: ${String(rate).replace(".", ",")}x`);
  audio.playbackRate = rate;
}

$("play").addEventListener("click", () => (audio.paused ? play() : audio.pause()));
$("seek").addEventListener("input", (event) => seekTo(Number(event.target.value)));
$("rate").addEventListener("click", () => {
  const current = Number(store.get("rate")) || 1;
  store.set("rate", String(RATES[(RATES.indexOf(current) + 1) % RATES.length]));
  showRate();
});
audio.addEventListener("play", showState);
audio.addEventListener("pause", showState);
audio.addEventListener("ended", () => { seekTo(0); showState(); });
audio.addEventListener("timeupdate", () => {
  if (audio.paused) return;
  $("seek").value = audio.currentTime;
  $("elapsed").textContent = clock(audio.currentTime);
  store.set(`position-${edition.date}`, String(Math.floor(audio.currentTime)));
});
if ("mediaSession" in navigator) {
  const on = (action, handler) => { try { navigator.mediaSession.setActionHandler(action, handler); } catch { /* non previsto */ } };
  on("play", play);
  on("pause", () => audio.pause());
  on("seekbackward", (d) => seekTo(audio.currentTime - (d.seekOffset || 15)));
  on("seekforward", (d) => seekTo(audio.currentTime + (d.seekOffset || 15)));
  on("seekto", (d) => seekTo(d.seekTime));
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });

showRate();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
load();
