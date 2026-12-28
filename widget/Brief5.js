// Widget Brief5 per Scriptable.
// Indirizzo dell'app, senza la barra finale.
const BASE = "https://albiorspahija.github.io/brief5";

const files = FileManager.local();
const saved = files.joinPath(files.documentsDirectory(), "brief5-latest.json");
const ground = Color.dynamic(new Color("#f3f6f8"), new Color("#0f1a24"));
const ink = Color.dynamic(new Color("#14232f"), new Color("#eaf0f4"));
const soft = Color.dynamic(new Color("#516473"), new Color("#9db0be"));
const accent = Color.dynamic(new Color("#b3421f"), new Color("#ff9a6b"));

async function loadEdition() {
  try {
    const request = new Request(`${BASE}/latest.json?t=${Date.now()}`);
    request.timeoutInterval = 10;
    const data = await request.loadJSON();
    if (request.response.statusCode !== 200 || !Array.isArray(data.stories)) throw new Error("risposta non valida");
    files.writeString(saved, JSON.stringify(data));
    return data;
  } catch (error) {
    console.warn(`Uso la copia salvata: ${error}`);
    try { return JSON.parse(files.readString(saved)); } catch { return null; }
  }
}

function dayLabel(date) {
  const format = new DateFormatter();
  format.locale = "it_IT";
  format.dateFormat = "EEE d MMM";
  return format.string(new Date(`${date}T12:00:00`));
}

function nextRefresh(data) {
  const now = new Date();
  const today = [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
  // Finché manca l'edizione di oggi riprova ogni mezz'ora, poi aspetta il mattino dopo.
  if (!data || data.date !== today) return new Date(now.getTime() + 30 * 60 * 1000);
  return new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 5, 45);
}

function build(data, family) {
  const widget = new ListWidget();
  widget.backgroundColor = ground;
  widget.url = BASE;
  widget.refreshAfterDate = nextRefresh(data);
  widget.setPadding(14, 16, 14, 16);
  if (!data) {
    const text = widget.addText("Brief5 non è raggiungibile. Controlla la rete.");
    text.font = Font.systemFont(13);
    text.textColor = ink;
    return widget;
  }

  const head = widget.addStack();
  head.centerAlignContent();
  const name = head.addText("Brief5");
  name.font = Font.boldSystemFont(13);
  name.textColor = accent;
  head.addSpacer();
  if (family !== "small") {
    const minutes = head.addText(`Podcast ${Math.max(1, Math.round(data.podcast.seconds / 60))} min`);
    minutes.font = Font.systemFont(12);
    minutes.textColor = soft;
    head.addSpacer(10);
  }
  const date = head.addText(dayLabel(data.date));
  date.font = Font.systemFont(12);
  date.textColor = soft;

  const layout = {
    small: { count: 1, size: 15, lines: 5, gap: 8 },
    medium: { count: 3, size: 13, lines: 2, gap: 6 },
    large: { count: 5, size: 15, lines: 2, gap: 9, source: true },
  }[family] || { count: 5, size: 15, lines: 2, gap: 9, source: true };

  data.stories.slice(0, layout.count).forEach((story, i) => {
    widget.addSpacer(layout.gap);
    const row = widget.addStack();
    row.spacing = 8;
    // Nel widget grande e medio ogni titolo apre la sua fonte.
    if (family !== "small" && story.url.startsWith("https://")) row.url = story.url;
    if (family !== "small") {
      const number = row.addText(String(i + 1));
      number.font = Font.boldSystemFont(layout.size);
      number.textColor = accent;
    }
    const column = row.addStack();
    column.layoutVertically();
    const title = column.addText(story.title);
    title.font = Font.semiboldSystemFont(layout.size);
    title.textColor = ink;
    title.lineLimit = layout.lines;
    title.minimumScaleFactor = 0.85;
    if (layout.source) {
      const source = column.addText(story.source);
      source.font = Font.systemFont(11);
      source.textColor = soft;
    }
    row.addSpacer();
  });
  widget.addSpacer();
  return widget;
}

const edition = await loadEdition();
if (config.runsInWidget) {
  Script.setWidget(build(edition, config.widgetFamily));
} else {
  await build(edition, "large").presentLarge();
}
Script.complete();
