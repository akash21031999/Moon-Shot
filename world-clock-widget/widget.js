// Toronto (YYZ) is fixed on the bottom. Tap the top city to step to the next one, west to east by standard time. Edit this list to add any country: [label, IANA zone, abbreviation or null].
const CITIES = [["Hawaii", "Pacific/Honolulu", "HST"], ["LA", "America/Los_Angeles"], ["Chicago", "America/Chicago"], ["Mexico", "America/Mexico_City"], ["NYC", "America/New_York"], ["Brazil", "America/Sao_Paulo", "BRT"], ["B. Aires", "America/Argentina/Buenos_Aires", "ART"], ["London", "Europe/London", "BST"], ["Ireland", "Europe/Dublin", "IST"], ["Lagos", "Africa/Lagos", "WAT"], ["Paris", "Europe/Paris"], ["Berlin", "Europe/Berlin"], ["Spain", "Europe/Madrid"], ["Italy", "Europe/Rome"], ["Cairo", "Africa/Cairo"], ["Joburg", "Africa/Johannesburg", "SAST"], ["Israel", "Asia/Jerusalem"], ["Turkey", "Europe/Istanbul", "TRT"], ["Saudi", "Asia/Riyadh", "AST"], ["Qatar", "Asia/Qatar", "AST"], ["Moscow", "Europe/Moscow", "MSK"], ["Nairobi", "Africa/Nairobi", "EAT"], ["Dubai", "Asia/Dubai", "GST"], ["Pakistan", "Asia/Karachi", "PKT"], ["India", "Asia/Kolkata", "IST"], ["Colombo", "Asia/Colombo", "IST"], ["Nepal", "Asia/Kathmandu", "NPT"], ["Dhaka", "Asia/Dhaka", "BST"], ["Thailand", "Asia/Bangkok", "ICT"], ["Jakarta", "Asia/Jakarta", "WIB"], ["S'pore", "Asia/Singapore", "SGT"], ["KL", "Asia/Kuala_Lumpur", "MYT"], ["HK", "Asia/Hong_Kong", "HKT"], ["China", "Asia/Shanghai", "CST"], ["Korea", "Asia/Seoul", "KST"], ["Tokyo", "Asia/Tokyo", "JST"], ["Sydney", "Australia/Sydney"], ["NZ", "Pacific/Auckland"]];
const YYZ = ["YYZ", "America/Toronto"];
const IDX = n => CITIES.findIndex(c => c[0] === n);
const P = (light, dark) => ({ light, dark });
const GROUND = P("#FFFFFF", "#0B0B0D"), INK = P("#111111", "#F2F2F2"), GRAY = P("#6B7280", "#A1A7B3"), SAND = P("#C77700", "#FFB020"), LINE = P("#1111111F", "#F2F2F22E");
const FULL = { maxWidth: "infinity", maxHeight: "infinity" }, LEFT = { maxWidth: "infinity", frameAlign: "leading" };
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const wallAt = (ms, zone) => { const p = {}; for (const { type, value } of formatOf("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" }).formatToParts(new Date(ms))) p[type] = +value; return { h: p.hour % 24, m: p.minute }; };
const pad = n => (n < 10 ? "0" : "") + n;
const abbr = (c, ms) => { const s = formatOf("en-US", { timeZone: c[1], timeZoneName: "short" }).formatToParts(new Date(ms)).find(p => p.type === "timeZoneName")?.value ?? ""; return /^[A-Z]{2,5}$/.test(s) ? s : c[2] ?? s.replace("GMT", "UTC"); };
const clock = (ctx, c) => { const w = wallAt(ctx.now, c[1]), h24 = ctx.units.hours === 24;
  return { time: h24 ? pad(w.h) + ":" + pad(w.m) : (w.h % 12 || 12) + ":" + pad(w.m), ap: h24 ? "" : w.h < 12 ? "AM" : "PM", m: w.m, z: abbr(c, ctx.now) }; };
// The hourglass, 7 x 9 dots. The top bulb empties and the bottom fills as the hour runs. 1 grain falls each minute.
const WIDTHS = [7, 5, 3, 1, 1, 1, 3, 5, 7];
const glass = m => { const g = WIDTHS.map(wd => Array.from({ length: 7 }, (_, x) => (x >= (7 - wd) / 2 && x < (7 + wd) / 2 ? 0 : null)));
  let top = Math.round((60 - m) / 60 * 16), bottom = Math.round(m / 60 * 15);
  for (const r of [3, 2, 1, 0]) for (let x = 0; x < 7; x++) if (g[r][x] === 0 && top-- > 0) g[r][x] = 1;
  for (const r of [8, 7, 6]) for (let x = 0; x < 7; x++) if (g[r][x] === 0 && bottom-- > 0) g[r][x] = 1;
  if (m > 0) g[m % 2 ? 4 : 5][3] = 0.6;
  return g.flat(); };
const txt = (s, font, weight, color, o = {}) => Text(String(s), { font, weight, color, lineLimit: 1, ...o });
const tap = (slot, name, ...kids) => Button({ action: "next", args: { slot }, id: name, transition: "push:top", animation: { curve: "bouncy", value: name } }, ...kids);

widget = {
  layout: 2,
  initialState: { zones: [IDX("India"), 0] },
  refreshMinutes: 15,
  actions: { async next(ctx) { const z = ctx.state.zones; z[0] = (z[0] + 1) % CITIES.length; } },
  timeline(ctx) { const first = Math.ceil((ctx.now + 1000) / 60000) * 60000; return Array.from({ length: 60 }, (_, i) => ({ at: first + i * 60000, state: {} })); },
  render(ctx) {
    const f = ctx.family, W = ctx.width, zones = [CITIES[ctx.state.zones[0]] ?? CITIES[0], YYZ];
    const root = { containerBackground: { linear: [GROUND, GROUND] }, tint: SAND, color: INK, lineGap: 3, padding: 4, ...FULL };
    const S = { small: [13, 28, 4], medium: [15, 34, 5.5], large: [17, 34, 15], extraLarge: [15, 34, 20] }[f], [cf, tf, cs] = S, wide = f === "large" || f === "extraLarge";
    const cell = (s, o = {}) => { const name = zones[s][0], c = clock(ctx, zones[s]), med = f === "medium";
      const label = txt(wide ? name + " " + c.z + (c.ap ? " " + c.ap : "") : name + (c.ap ? " " + c.ap : ""), cf, "semibold", GRAY), time = txt(c.time, tf, "bold", INK, { contentTransition: "numericText", accentable: true });
      const sand = Dots({ data: glass(c.m), columns: 7, gap: 0.25, shape: "circle", color: SAND, width: cs * 7, height: cs * 9 });
      return med ? VStack({ align: "leading", spacing: 4, ...FULL, ...o }, label, time, sand) : HStack({ spacing: 8, ...FULL, ...o }, VStack({ align: "leading", spacing: 2, ...LEFT }, label, time), sand); };
    const btn = (s, o) => (s === 0 ? tap(s, zones[s][0], cell(s, o)) : cell(s, o));
    if (f === "small") return VStack({ spacing: 4, ...root }, btn(0, { height: 56 }), btn(1, { height: 56 }));
    if (f === "medium") return HStack({ spacing: 16, ...root }, btn(0), btn(1));
    return VStack({ spacing: f === "large" ? 12 : 24, ...root }, btn(0), btn(1));
  },
};
