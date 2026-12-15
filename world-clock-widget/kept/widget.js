// Edit this list to add any country or city: ["label", "IANA time zone"]. Labels: 8 letters or fewer.
const CITIES = [["India", "Asia/Kolkata"], ["Toronto", "America/Toronto"], ["London", "Europe/London"], ["NYC", "America/New_York"], ["Dubai", "Asia/Dubai"], ["S'pore", "Asia/Singapore"], ["Tokyo", "Asia/Tokyo"], ["Sydney", "Australia/Sydney"], ["Paris", "Europe/Paris"], ["Berlin", "Europe/Berlin"], ["LA", "America/Los_Angeles"], ["Chicago", "America/Chicago"], ["Calgary", "America/Edmonton"], ["HK", "Asia/Hong_Kong"], ["China", "Asia/Shanghai"], ["Korea", "Asia/Seoul"], ["Moscow", "Europe/Moscow"], ["Cairo", "Africa/Cairo"], ["Lagos", "Africa/Lagos"], ["Nairobi", "Africa/Nairobi"], ["Brazil", "America/Sao_Paulo"], ["Mexico", "America/Mexico_City"], ["NZ", "Pacific/Auckland"], ["Pakistan", "Asia/Karachi"], ["Dhaka", "Asia/Dhaka"], ["Thailand", "Asia/Bangkok"], ["Turkey", "Europe/Istanbul"], ["Saudi", "Asia/Riyadh"], ["Nepal", "Asia/Kathmandu"], ["Colombo", "Asia/Colombo"], ["Ireland", "Europe/Dublin"], ["Spain", "Europe/Madrid"], ["Italy", "Europe/Rome"], ["Joburg", "Africa/Johannesburg"], ["B. Aires", "America/Argentina/Buenos_Aires"], ["KL", "Asia/Kuala_Lumpur"], ["Jakarta", "Asia/Jakarta"], ["Qatar", "Asia/Qatar"], ["Israel", "Asia/Jerusalem"], ["Hawaii", "Pacific/Honolulu"]];
const P = (light, dark) => ({ light, dark });
const GROUND = P("#FFFFFF", "#101114"), INK = P("#111111", "#F2F2F2"), GRAY = P("#6B7280", "#A1A7B3"), ACCENT = P("#2F6FED", "#7AA2FF"), LINE = P("#1111111F", "#F2F2F22E");
const FULL = { maxWidth: "infinity", maxHeight: "infinity" }, LEFT = { maxWidth: "infinity", frameAlign: "leading" };
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const wall = (ms, zone) => { const p = {}; for (const { type, value } of formatOf("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" }).formatToParts(new Date(ms))) p[type] = +value; return { h: p.hour % 24, m: p.minute, min: Date.UTC(p.year, p.month - 1, p.day, p.hour % 24, p.minute) / 60000 }; };
const pad = n => (n < 10 ? "0" : "") + n;
const clock = (ctx, zone) => { const w = wall(ctx.now, zone), mine = wall(ctx.now, ctx.timeZone), d = w.min - mine.min, a = Math.abs(d), h24 = ctx.units.hours === 24;
  return { time: h24 ? pad(w.h) + ":" + pad(w.m) : (w.h % 12 || 12) + ":" + pad(w.m), ap: h24 ? "" : w.h < 12 ? "AM" : "PM", day: w.h >= 6 && w.h < 18,
    day_: formatOf(ctx.locale, { timeZone: zone, weekday: "short" }).format(new Date(ctx.now)), diff: d === 0 ? "your time" : (d > 0 ? "+" : "-") + Math.floor(a / 60) + "h" + (a % 60 ? " " + (a % 60) + "m" : "") }; };
const txt = (s, font, weight, color, o = {}) => Text(String(s), { font, weight, color, lineLimit: 1, ...o });
const hours = (h, rows, w) => { const cs = w / (24 / rows); return Dots({ data: Array.from({ length: 24 }, (_, i) => (i === h ? 1 : i < h ? 0.4 : 0)), columns: 24 / rows, gap: 0.3, color: ACCENT, today: h, width: w, height: rows * cs }); };
const tap = (action, slot, name, ...kids) => Button({ action, args: { slot }, id: name, transition: "push:top", animation: { curve: "bouncy", value: name } }, ...kids);

widget = {
  layout: 2,
  initialState: { slots: [0, 1] },
  refreshMinutes: 15,
  actions: { async next(ctx, { slot }) { const s = ctx.state.slots; do { s[slot] = (s[slot] + 1) % CITIES.length; } while (s.some((v, i) => i !== slot && v === s[slot])); } },
  timeline(ctx) { const first = Math.ceil((ctx.now + 1000) / 60000) * 60000; return Array.from({ length: 60 }, (_, i) => ({ at: first + i * 60000, state: {} })); },
  render(ctx) {
    const f = ctx.family, slots = ctx.state.slots.map(i => CITIES[i] ?? CITIES[0]);
    const root = { containerBackground: { linear: [GROUND, GROUND] }, tint: ACCENT, color: INK, lineGap: 3, padding: 4, ...FULL };
    const big = f !== "small", L = f === "large", XL = f === "extraLarge", rows = XL ? 3 : L ? 2 : 1, tsize = XL ? 48 : L ? 34 : big ? 34 : 28;
    const face = s => { const [name, zone] = slots[s], c = clock(ctx, zone), w = wall(ctx.now, zone);
      return [txt(name + (c.ap ? " " + c.ap : ""), big ? 15 : 13, "semibold", GRAY),
        txt(c.time, tsize, "bold", INK, { contentTransition: "numericText", accentable: true }),
        big ? txt(c.day_ + " · " + c.diff, 13, "regular", GRAY) : null, big ? hours(w.h, rows, f === "medium" ? (ctx.width - 56) / 2 : L ? (ctx.width - 40) * 0.8 : ctx.width - 40) : null]; };
    const cell = (s, o = {}) => tap("next", s, slots[s][0], VStack({ align: "leading", spacing: L || XL ? 8 : 4, ...LEFT, ...o }, face(s)));
    if (f === "small") return VStack({ spacing: 0, ...root }, VStack({ align: "leading", spacing: 2, height: 56, ...LEFT }, face(0)), Rectangle({ fill: LINE, height: 1, margin: { vertical: 2 } }), VStack({ height: 56, ...LEFT }, tap("next", 1, slots[1][0], VStack({ align: "leading", spacing: 2, ...LEFT }, face(1)))));
    if (f === "medium") return HStack({ spacing: 16, ...root }, cell(0, { ...FULL }), cell(1, { ...FULL }));
    return VStack({ spacing: XL ? 28 : 8, ...root }, cell(0, { ...FULL }), cell(1, { ...FULL }));
  },
};
