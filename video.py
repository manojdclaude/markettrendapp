"""Turns collected data into illustrated slides and encodes them as an MP4."""
import math, subprocess, textwrap
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 24
BG, PANEL, INK, DIM = (12, 18, 32), (24, 34, 56), (238, 242, 250), (146, 160, 188)
GREEN, RED, AMBER, BLUE = (46, 204, 133), (255, 92, 104), (255, 189, 66), (88, 166, 255)
TITLES = {"start": "Start of Day", "mid": "Mid-Day", "end": "End of Day"}


@lru_cache(None)
def font(size, bold=False):
    names = (["arialbd.ttf", "Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if bold
             else ["arial.ttf", "Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def col(v):
    return DIM if v is None else GREEN if v > 0 else RED if v < 0 else AMBER


def pct(v):
    return "n/a" if v is None else f"{v:+.2f}%"


def val(v):
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.2f}" if abs(v) >= 2 else f"{v:.4f}"


def text(d, xy, s, size=24, fill=INK, bold=False, anchor="la", width=None):
    f = font(size, bold)
    if width:
        if d.textlength(s, font=f) > width:
            while s and d.textlength(s + "…", font=f) > width:
                s = s[:-1]
            s += "…"
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


# ---------- illustrations (drawn 3x larger, then shrunk, for smooth edges) ----------
@lru_cache(None)
def icon(kind, size=110):
    s = 3 * 100
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * 3, y * 3) for x, y in pts]
    poly = lambda pts, c: d.polygon(P(pts), fill=c)
    line = lambda pts, c, w: d.line(P(pts), fill=c, width=w * 3, joint="curve")
    oval = lambda b, c=None, o=None, w=0: d.ellipse([v * 3 for v in b], fill=c, outline=o, width=w * 3)
    rect = lambda b, c, r=4: d.rounded_rectangle([v * 3 for v in b], radius=r * 3, fill=c)
    if kind in ("bull", "bear"):
        c = GREEN if kind == "bull" else RED
        oval((8, 8, 92, 92), PANEL, c, 3)
        if kind == "bull":
            for side in (1, -1):
                line([(50 + side * 14, 42), (50 + side * 30, 36), (50 + side * 32, 18)], INK, 7)
        else:
            for side in (1, -1):
                oval((50 + side * 23 - 12, 22, 50 + side * 23 + 12, 46), c)
        oval((27, 30, 73, 76), c)
        oval((36, 56, 64, 80), (255, 225, 200))
        for x in (40, 60):
            oval((x - 4, 43, x + 4, 51), BG)
            oval((x - 2, 66, x + 2, 71), BG)
    elif kind == "chart":
        for i, h in enumerate((28, 44, 36, 62)):
            rect((14 + i * 19, 86 - h, 28 + i * 19, 86), BLUE)
        line([(14, 52), (38, 34), (56, 42), (84, 14)], AMBER, 5)
        poly([(90, 8), (74, 12), (86, 26)], AMBER)
    elif kind == "globe":
        oval((10, 10, 90, 90), (30, 90, 170), BLUE, 3)
        for b in ((30, 10, 70, 90), (10, 34, 90, 66)):
            oval(b, None, INK, 2)
        line([(50, 10), (50, 90)], INK, 2)
        line([(10, 50), (90, 50)], INK, 2)
    elif kind == "oil":
        poly([(50, 6), (24, 54), (76, 54)], AMBER)
        oval((22, 36, 78, 92), AMBER)
        oval((32, 56, 46, 74), (255, 235, 180))
    elif kind == "gold":
        for x, y in ((8, 58), (52, 58), (30, 28)):
            poly([(x + 8, y), (x + 32, y), (x + 40, y + 28), (x, y + 28)], (255, 200, 50))
            line([(x + 10, y + 6), (x + 28, y + 6)], (255, 240, 170), 3)
    elif kind == "money":
        for i in range(4):
            oval((12, 66 - i * 12, 62, 86 - i * 12), (255, 200, 50), (150, 110, 20), 2)
        oval((46, 18, 92, 64), GREEN, INK, 3)
        d.text((207, 123), "₹" if font(120, True).getbbox("₹") != font(120, True).getbbox("\uffff") else "Rs", font=font(90, True), fill=INK, anchor="mm")
    elif kind == "news":
        rect((12, 16, 88, 84), INK, 6)
        rect((20, 24, 80, 36), RED, 2)
        rect((20, 44, 46, 68), BLUE, 2)
        for y in (44, 52, 60):
            rect((52, y, 80, y + 4), DIM, 1)
        rect((20, 74, 80, 78), DIM, 1)
    elif kind == "bank":
        poly([(50, 8), (8, 34), (92, 34)], BLUE)
        for x in (18, 36, 56, 74):
            rect((x, 40, x + 9, 76), INK, 2)
        rect((8, 80, 92, 90), BLUE)
    elif kind == "coin":
        oval((10, 10, 90, 90), AMBER, (255, 225, 150), 5)
        d.text((150, 150), "B", font=font(150, True), fill=INK, anchor="mm")
    elif kind == "lens":
        oval((14, 14, 68, 68), PANEL, BLUE, 8)
        line([(62, 62), (88, 88)], BLUE, 12)
        line([(26, 50), (38, 36), (46, 44), (58, 30)], GREEN, 4)
    return im.resize((size, size), Image.LANCZOS)


# ---------- slide building blocks ----------
class Slide:
    """static: drawn once. anim(draw, progress 0..1): redrawn while things move."""
    def __init__(self, title, art, note=""):
        self.base = Image.new("RGB", (W, H), BG)
        self.d = ImageDraw.Draw(self.base)
        self.d.rectangle((0, 0, W, 104), fill=PANEL)
        self.d.rectangle((0, 104, W, 108), fill=BLUE)
        text(self.d, (40, 52), title, 40, bold=True, anchor="lm", width=1050)
        ic = icon(art, 92)
        self.base.paste(ic, (W - 128, 6), ic)
        self.note, self.anims, self.seconds = note, [], 8
        self.title, self.art, self.items, self.say = title, art, [], title + "."

    def label(self, x, y, s, size=24, fill=INK, bold=False, width=None):
        text(self.d, (x, y), s, size, fill, bold, width=width)
        self.items.append(("label", x, y, s, size, fill, bold))

    def picture(self, kind, x, y, size):
        ic = icon(kind, size)
        self.base.paste(ic, (x, y), ic)
        self.items.append(("icon", kind, x, y, size))


def table(sl, x, y, w, head, rows, colx, size=23, step=42):
    """rows: list of [(text, colour)]. Rows appear one after another."""
    sl.items.append(("table", x, y, w, head, rows, colx, size, step))
    for t, cx in zip(head, colx):
        text(sl.d, (x + cx, y), t, 18, DIM, True)
    def anim(d, p):
        for i, row in enumerate(rows):
            if p * (len(rows) + 1) < i:
                break
            yy = y + 30 + i * step
            d.rounded_rectangle((x - 10, yy - 4, x + w, yy + step - 8), 8, fill=PANEL)
            for j, ((s, c), cx) in enumerate(zip(row, colx)):
                end = colx[j + 1] if j + 1 < len(colx) else w
                text(d, (x + cx, yy + 2), s, size, c, j == 0, width=end - cx - 10)
    sl.anims.append(anim)


def line_chart(sl, box, values, title, labels=("", "")):
    x0, y0, x1, y1 = box
    sl.items.append(("line", box, values, title, labels))
    sl.d.rounded_rectangle(box, 14, fill=PANEL)
    text(sl.d, (x0 + 20, y0 + 14), title, 24, bold=True, width=x1 - x0 - 40)
    lo, hi = min(values), max(values)
    px0, py0, px1, py1 = x0 + 100, y0 + 62, x1 - 24, y1 - 40
    for k in range(4):
        gy = py1 - (py1 - py0) * k / 3
        sl.d.line((px0, gy, px1, gy), fill=(46, 58, 86))
        text(sl.d, (px0 - 10, gy), val(lo + (hi - lo) * k / 3), 16, DIM, anchor="rm")
    text(sl.d, (px0, py1 + 10), labels[0], 16, DIM)
    text(sl.d, (px1, py1 + 10), labels[1], 16, DIM, anchor="ra")
    pts = [(px0 + (px1 - px0) * i / (len(values) - 1), py1 - (py1 - py0) * (v - lo) / ((hi - lo) or 1)) for i, v in enumerate(values)]
    c = col(values[-1] - values[0])
    def anim(d, p):
        n = max(2, int(len(pts) * p))
        d.line(pts[:n], fill=c, width=4, joint="curve")
        ex, ey = pts[n - 1]
        d.ellipse((ex - 6, ey - 6, ex + 6, ey + 6), fill=INK)
    sl.anims.append(anim)


def bars(sl, items, x=60, y=140, w=1160, h=520):
    """items: (label, percent). Horizontal bars around a zero line."""
    if not items:
        return
    sl.items.append(("bars", items, x, y, w, h))
    step = min(52, h // len(items))
    top = max(abs(v) for _, v in items) or 1
    mid, half = x + 240 + (w - 240) / 2, (w - 240) / 2 - 110
    sl.d.line((mid, y - 6, mid, y + step * len(items)), fill=DIM, width=2)
    for i, (name, _) in enumerate(items):
        text(sl.d, (x, y + i * step + step // 2 - 4), name, 23, anchor="lm", width=230)
    def anim(d, p):
        e = 1 - (1 - p) ** 3
        for i, (_, v) in enumerate(items):
            yy, end = y + i * step, mid + half * v / top * e
            d.rounded_rectangle((min(mid, end), yy + 4, max(mid, end) + 1, yy + step - 12), 5, fill=col(v))
            text(d, (end + (10 if v >= 0 else -10), yy + step // 2 - 4), pct(v), 20, col(v), True, "lm" if v >= 0 else "rm")
    sl.anims.append(anim)


def cards(sl, items, y=140, cols=4, ch=170):
    """items: (label, big value, small line, colour)"""
    sl.items.append(("cards", items, y, cols, ch))
    cw = (1200 - 16 * (cols - 1)) // cols
    def anim(d, p):
        for i, (a, b, c, colr) in enumerate(items):
            if p * len(items) < i * .8:
                break
            x, yy = 40 + (i % cols) * (cw + 16), y + (i // cols) * (ch + 16)
            d.rounded_rectangle((x, yy, x + cw, yy + ch), 14, fill=PANEL)
            d.rectangle((x, yy + 16, x + 6, yy + ch - 16), fill=colr)
            text(d, (x + 24, yy + 18), a, 22, DIM, True, width=cw - 40)
            text(d, (x + 24, yy + ch // 2), b, 38 if cw > 250 else 32, INK, True, "lm", width=cw - 36)
            text(d, (x + 24, yy + ch - 40), c, 20 if cw > 300 else 17, colr, True, width=cw - 32)
    sl.anims.append(anim)


def bullets(sl, lines, y=140, x=60, width=80, size=26):
    sl.items.append(("bullets", lines, y, x))
    blocks, yy = [], y
    for s, sub, c in lines:
        wrapped = textwrap.wrap(s, width)[:2]
        hgt = len(wrapped) * (size + 8) + (24 if sub else 0) + 18
        if yy + hgt > 668:
            break
        blocks.append((yy, wrapped, sub, c, hgt))
        yy += hgt
    def anim(d, p):
        for i, (yy, wrapped, sub, c, hgt) in enumerate(blocks):
            if p * len(blocks) < i * .9:
                break
            d.ellipse((x - 24, yy + 9, x - 12, yy + 21), fill=c)
            for k, s in enumerate(wrapped):
                text(d, (x, yy + k * (size + 8)), s, size, width=1190 - x)
            if sub:
                text(d, (x, yy + len(wrapped) * (size + 8)), sub, 18, DIM, width=1190 - x)
    sl.anims.append(anim)
    sl.seconds = 5 + 1.5 * len(blocks)


def quote_cards(sl, group, cols=4, ch=170):
    cards(sl, [(n, val(q["last"]), f"{pct(q['d1'])} day  |  {pct(q['m3'])} 3M", col(q["d1"])) for n, q in group.items()], cols=cols, ch=ch)


# ---------- spoken script ----------
def moved(v):
    return "had no comparison available" if v is None else "was flat" if abs(v) < .005 else f"{'rose' if v > 0 else 'fell'} {abs(v):.2f} percent"


def listing(group, limit=8):
    return " ".join(f"{n.replace('$', '').replace('%', '').strip()} {moved(q['d1'])}." for n, q in list(group.items())[:limit])


# ---------- story ----------
def insights(d):
    out = []
    n = d["india"].get("Nifty 50")
    moves = [q["d1"] for q in d["stocks"].values() if q["d1"] is not None]
    if n:
        where = "above" if n["sma50"] and n["last"] > n["sma50"] else "below"
        out.append((f"Nifty moved {pct(n['d1'])} in the latest session and {pct(n['m3'])} in 3 months. It is {where} its 50-day average.", "", col(n["d1"])))
    if moves:
        up = sum(m > 0 for m in moves)
        mood = "broad buying" if up > len(moves) * .65 else "broad selling" if up < len(moves) * .35 else "a mixed market"
        out.append((f"{up} of {len(moves)} Nifty 50 stocks rose and {len(moves) - up} did not: {mood}.", "", col(up - len(moves) / 2)))
    sec = sorted(((q["d1"], k) for k, q in d["sectors"].items() if q["d1"] is not None), reverse=True)
    if sec:
        out.append((f"Strongest sector: {sec[0][1]} ({pct(sec[0][0])}). Weakest: {sec[-1][1]} ({pct(sec[-1][0])}).", "", BLUE))
    vix = d["india"].get("India VIX")
    if vix:
        out.append((f"India VIX is {vix['last']:.2f} ({pct(vix['d1'])}). " + ("Traders expect bigger swings." if vix["last"] > 18 else "Expected swings are moderate." if vix["last"] > 13 else "Expected swings are low."), "", AMBER))
    f = d.get("fiidii")
    if f:
        out.append((f"Foreign investors were net {'buyers' if f['FII']['net'] > 0 else 'sellers'} and domestic institutions net {'buyers' if f['DII']['net'] > 0 else 'sellers'}.", f"NSE figures for {f['date']}", col(f["FII"]["net"])))
    return out


def build(d, mode, manual=None, history=None):
    manual, history = manual or {}, history or {}
    S = []
    def slide(title, art, note="", seconds=None):
        s = Slide(title, art, note)
        if seconds:
            s.seconds = seconds
        S.append(s)
        return s
    last = d["india"]["Nifty 50"]
    session = f"Latest NSE session in the data: {last['date']}"

    s = slide(f"{TITLES[mode]} Market Report", "chart", seconds=6)
    mood = "bull" if (last["d1"] or 0) >= 0 else "bear"
    s.picture(mood, 90, 210, 300)
    s.label(460, 230, {"start": "Before the bell: what happened overnight", "mid": "Halfway check: how the day is going", "end": "Closing wrap: what moved and why it matters"}[mode], 30, bold=True, width=790)
    s.say = f"Hello. This is your {TITLES[mode]} market report, made on {d['made'].split(',')[0]}. It is for information only, and is not investment advice."
    s.label(460, 295, "Made " + d["made"], 24, DIM)
    s.label(460, 335, session, 24, AMBER)
    s.label(460, 430, "For information only. Not investment advice.", 24, DIM)

    def india():
        s = slide(("Previous session: " if mode == "start" else "") + "NSE and BSE indices", mood, session)
        for i, name in enumerate(("Nifty 50", "Sensex")):
            q, it = d["india"].get(name), d["intraday"].get(name)
            x = 40 + i * 608
            if q:
                s.label(x + 10, 124, f"{name}  {val(q['last'])}", 34, bold=True)
                s.label(x + 10, 170, pct(q["d1"]) + " on the day", 24, col(q["d1"]), True)
            if it:
                line_chart(s, (x, 215, x + 592, 660), it["values"], f"Intraday, {it['date']}", (it["times"][0], it["times"][-1]))
            elif q:
                line_chart(s, (x, 215, x + 592, 660), q["series"][-10:], "Last 10 sessions (intraday not available)")
        s.say = ("In the previous session, " if mode == "start" else "") + " ".join(f"{n} {moved(q['d1'])}, to {q['last']:.0f}." for n, q in d["india"].items() if n != "India VIX")
        s = slide("Today against the last 3 to 6 months", "chart", session)
        for i, name in enumerate(("Nifty 50", "Sensex")):
            q = d["india"].get(name)
            if q:
                line_chart(s, (40 + i * 608, 130, 632 + i * 608, 540), q["series"], f"{name}, 6 months", ("6 months ago", q["date"]))
                s.label(60 + i * 608, 570, f"1M {pct(q['m1'])}    3M {pct(q['m3'])}    6M {pct(q['m6'])}", 26, col(q["m3"]), True)

        s.say = "Over the longer term. " + " ".join(f"{n} {moved(q['m3'])} in three months, and {moved(q['m6'])} in six months." for n, q in d["india"].items() if n != "India VIX")

    def stocks():
        rank = sorted(((q["d1"], k) for k, q in d["stocks"].items() if q["d1"] is not None), reverse=True)
        if len(rank) >= 10:
            s = slide("Stocks in action: Nifty 50 gainers and losers", "chart", session)
            for i, (head, part) in enumerate((("Top gainers", rank[:8]), ("Top losers", rank[::-1][:8]))):
                table(s, 60 + i * 610, 130, 560, [head, "Price", "Day"], [[(k, INK), (val(d["stocks"][k]["last"]), INK), (pct(v), col(v))] for v, k in part], [0, 270, 430], step=58)
            s.say = "Stocks in action. The top gainers were " + ", ".join(f"{k}, up {v:.1f} percent" for v, k in rank[:3] if v > 0) + ". The top losers were " + ", ".join(f"{k}, down {-v:.1f} percent" for v, k in rank[::-1][:3] if v < 0) + "."
        sec = sorted(((k, q["d1"]) for k, q in d["sectors"].items() if q["d1"] is not None), key=lambda t: -t[1])
        if sec:
            s = slide("Sectors in action", "chart", session)
            bars(s, sec)
            s.say = f"Among sectors, {sec[0][0]} was strongest, and {moved(sec[0][1])}. {sec[-1][0]} was weakest, and {moved(sec[-1][1])}."

    def trends():
        s = slide("Trends from the market movement", "lens", session)
        lines = insights(d)
        bullets(s, lines)
        s.say = "What the movement tells us. " + " ".join(x[0] for x in lines)

    def news(key, title, art):
        if d[key]:
            s = slide(title, art)
            bullets(s, [(n["title"], f"{n['source']}  ·  {n['time']}", BLUE) for n in d[key]])
            s.say = title + ". " + " ".join(n["title"].rstrip(".?!") + "." for n in d[key][:4])

    def world():
        if d["global"]:
            s = slide("Global markets", "globe", "Each market shows its own latest session")
            quote_cards(s, d["global"])
            s.say = "Around the world, in each market's latest session. " + listing(d["global"])

    def commodities():
        if d["commodities"]:
            s = slide("Crude oil, gold, silver and metals", "gold" if mode == "end" else "oil", "International futures prices in US dollars")
            quote_cards(s, d["commodities"])
            s.say = "In commodities. " + listing(d["commodities"])
        if d["currency"]:
            s = slide("Rupee against other currencies", "money", "A rise means the rupee weakened. JPY/INR is per 1 yen.")
            quote_cards(s, d["currency"], cols=3, ch=200)
            q = d["currency"].get("USD/INR")
            s.say = (f"One US dollar is now {q['last']:.2f} rupees. " + ("The rupee weakened against the dollar." if (q["d1"] or 0) > 0 else "The rupee held steady or strengthened against the dollar.")) if q else "Rupee exchange rates against other currencies."

    def bonds():
        items = [(n, f"{q['last']:.2f}%", f"{(q['series'][-1] - q['series'][-2]) * 100:+.0f} bps on the day", col(q["series"][-1] - q["series"][-2])) for n, q in d["bonds"].items()]
        if manual.get("in10y"):
            items.insert(0, ("India 10Y G-Sec yield", f"{float(manual['in10y']):.2f}%", "entered by you" + (f", {manual['in10y_date']}" if manual.get("in10y_date") else ""), AMBER))
        else:
            items.insert(0, ("India 10Y G-Sec yield", "n/a", "not included in this report", DIM))
        s = slide("India and US bond rates", "bank", "When yields rise, prices of existing bonds fall")
        cards(s, items, cols=2, ch=210)
        us = d["bonds"].get("US 10Y yield %")
        s.say = "Bond rates. " + (f"The US ten year yield is {us['last']:.2f} percent. " if us else "") + (f"India's ten year government bond yield, as entered, is {float(manual['in10y']):.2f} percent." if manual.get("in10y") else "")

    def derivatives():
        o = d.get("options")
        items = []
        if o:
            items = [("Put/Call ratio (OI)", f"{o['pcr']:.2f}", "more puts than calls" if o["pcr"] > 1 else "more calls than puts", col(o["pcr"] - 1)),
                     ("Largest call OI", f"{o['call_wall']:,}", "often watched as resistance", RED),
                     ("Largest put OI", f"{o['put_wall']:,}", "often watched as support", GREEN),
                     ("Max pain", f"{o['max_pain']:,}", f"expiry {o['expiry']}", AMBER)]
        s = slide("Futures and options: Nifty", "lens", "Source: NSE option chain" if o else "")
        if items:
            cards(s, items, cols=2, ch=180)
        else:
            s.label(60, 160, "Option chain data was not available from NSE for this report.", 28, DIM)
        s.say = "Futures and options. " + (f"The Nifty put call ratio is {o['pcr']:.2f}. The largest call open interest is at {o['call_wall']}, and the largest put open interest is at {o['put_wall']}. Max pain is {o['max_pain']}." if o else "Option chain data was not available for this report.")
        if manual.get("futures"):
            s.say += " Futures note: " + manual["futures"]
        if manual.get("futures"):
            s.label(60, 560, "Futures note: " + manual["futures"], 26, AMBER, width=1160)

    def other():
        g = dict(d["other"])
        g.update(d["global_stocks"])
        if g:
            s = slide("Bitcoin, ETFs and global stocks", "coin")
            quote_cards(s, g, ch=160)
            s.say = "Other investments. " + listing(d["other"]) + " Among global stocks, " + listing(d["global_stocks"], 4)

    def flows():
        f = d.get("fiidii")
        s = slide("FII and DII money flow", "money", "Rupees crore, cash market, NSE provisional")
        if f:
            cards(s, [(f"{k} net ({f['date']})", f"{f[k]['net']:+,.0f} cr", f"Bought {f[k]['buy']:,.0f}  |  Sold {f[k]['sell']:,.0f}", col(f[k]["net"])) for k in ("FII", "DII")], cols=2, ch=200)
        else:
            s.label(60, 160, "FII/DII figures were not available from NSE for this report.", 28, DIM)
        s.say = "Institutional money flow. " + (" ".join(f"{'Foreign' if k == 'FII' else 'Domestic'} institutions were net {'buyers' if f[k]['net'] > 0 else 'sellers'} of {abs(f[k]['net']):.0f} crore rupees." for k in ("FII", "DII")) + f" These figures are for {f['date']}." if f else "Figures were not available for this report.")
        days = list(history.items())[-10:]
        if len(days) > 1:
            s.label(60, 370, f"Trend over the last {len(days)} saved sessions (net, crore)", 24, bold=True)
            table(s, 60, 410, 1160, ["", *[k[:6] for k, _ in days]],
                  [[(who, INK)] + [(f"{v[who]:+,.0f}", col(v[who])) for _, v in days] for who in ("FII", "DII")],
                  [0] + [90 + i * 107 for i in range(len(days))], size=19, step=48)
        else:
            s.label(60, 400, "The multi-day trend builds up as you run the app on more trading days.", 24, DIM)
        if d["deals"]:
            s = slide("Large bulk and block deals", "money", "Value in rupees crore, NSE")
            table(s, 60, 130, 1160, ["Stock", "Client", "Side", "Type", "Value (cr)", "Date"],
                  [[(x["symbol"], INK), (x["client"], INK), (x["side"], GREEN if x["side"] == "BUY" else RED), (x["kind"], DIM), (f"{x['value']:,.1f}", INK), (x["date"], DIM)] for x in d["deals"]],
                  [0, 200, 650, 750, 850, 1000], size=20, step=56)
            x = d["deals"][0]
            s.say = f"Large deals. The biggest listed was a {x['kind'].lower()} deal in {x['symbol']}, where {x['client']} was on the {x['side'].lower()} side, worth about {x['value']:.0f} crore rupees."

    def research():
        if d["analysts"]:
            s = slide("Analyst view on today's movers", "lens", "Consensus from Yahoo Finance; targets are usually for 12 months")
            table(s, 60, 130, 1160, ["Stock", "Price", "Mean target", "Gap to target", "Consensus", "Analysts"],
                  [[(a["symbol"], INK), (val(a["price"]), INK), (val(a["target"]), INK), (pct(a["upside"]), col(a["upside"])), (a["view"], INK), (str(a["count"]), DIM)] for a in d["analysts"]],
                  [0, 250, 430, 640, 840, 1040], step=58)
            s.say = "Analyst consensus on some of the big movers. " + " ".join(f"{a['symbol']}: consensus {a['view']}, with the mean target {abs(a['upside']):.0f} percent {'above' if a['upside'] >= 0 else 'below'} the price." for a in d["analysts"][:4])

    def signals():
        pick = [("Index: Nifty 50", d["india"].get("Nifty 50")), ("Index: Sensex", d["india"].get("Sensex")),
                ("Global index: Nasdaq", d["global"].get("Nasdaq")), ("Global index: Hang Seng", d["global"].get("Hang Seng")),
                ("Gold", d["commodities"].get("Gold $")), ("Silver", d["commodities"].get("Silver $")),
                ("US dollar vs rupee", d["currency"].get("USD/INR")), ("Bitcoin", d["other"].get("Bitcoin $")),
                ("Govt securities (gilt ETF)", d["other"].get("Gilt ETF (India)"))]
        for title, items in (("Trend signals: asset classes", pick),
                             ("Trend signals: stocks", [(k, d["stocks"][k]) for k in sorted((k for k in d["stocks"] if d["stocks"][k]["m1"] is not None), key=lambda k: -abs(d["stocks"][k]["m1"]))[:5]] + list(d["global_stocks"].items())[:4])):
            rows = [[(n, INK), (q["signal"], {"BUY": GREEN, "SELL": RED, "HOLD": AMBER}.get(q["signal"], DIM)), (pct(q["m1"]), col(q["m1"])), (pct(q["m3"]), col(q["m3"]))] for n, q in items if q]
            s = slide(title, "chart", "BUY: price > 20-day avg > 50-day avg. SELL: the reverse. HOLD: mixed. A mechanical rule, not advice.", seconds=11)
            table(s, 60, 130, 1160, ["Investment", "Signal", "1 month", "3 months"], rows, [0, 520, 760, 960], step=54)
            groups = {k: [r[0][0] for r in rows if r[1][0] == k] for k in ("BUY", "SELL", "HOLD")}
            s.say = title.replace(":", ",") + ". These follow a mechanical moving average rule, and are not advice. " + " ".join(f"The rule shows {k.lower()} for: {', '.join(v)}." for k, v in groups.items() if v)

    if mode == "start":
        order = [world, lambda: news("news_global", "Global news affecting markets", "globe"), commodities, bonds, india, flows,
                 lambda: news("news_india", "India market news", "news"), derivatives, research, trends, other, signals]
    elif mode == "mid":
        order = [india, stocks, trends, lambda: news("news_india", "News in action today", "news"), world, commodities, derivatives, other,
                 bonds, lambda: news("news_global", "Global news affecting markets", "globe"), flows, research, signals]
    else:
        order = [india, stocks, trends, flows, derivatives, lambda: news("news_india", "News in action today", "news"), world,
                 lambda: news("news_global", "Global news affecting markets", "globe"), commodities, bonds, other, research, signals]
    for part in order:
        part()

    s = slide("Before you act", "news", seconds=7)
    for i, t in enumerate(("This report is automated and for information only.", "Signals follow past prices and can be wrong.",
                           "Check figures with NSE/BSE and speak to a SEBI-registered adviser.", "Investments can lose value.")):
        s.label(90, 180 + i * 70, t, 32, INK if i else AMBER)
    s.say = "Before you act. This report is automated, and for information only. Signals follow past prices and can be wrong. Check the figures, and speak to a registered adviser. Investments can lose value."
    return S


def still(s, k, n, sample=False, progress=1):
    """One finished (or part-animated) slide as a picture."""
    im = s.base.copy()
    d = ImageDraw.Draw(im)
    for a in s.anims:
        a(d, progress)
    if s.note:
        text(d, (40, 682), s.note, 17, DIM, width=1100)
    text(d, (W - 30, 682), f"{k + 1}/{n}", 17, DIM, anchor="ra")
    if sample:
        text(d, (W // 2, 709), "SAMPLE DATA - NOT REAL MARKET FIGURES", 22, RED, True, "mm")
    return im


def save_pdf(slides, out, sample=False):
    pages = [still(s, k, len(slides), sample) for k, s in enumerate(slides)]
    pages[0].save(str(out), "PDF", save_all=True, append_images=pages[1:], resolution=96, quality=92)


def render(slides, out, sample=False, progress=lambda f: None, audio=None):
    import imageio_ffmpeg  # only needed for video, not for the PDF
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          *(["-i", str(audio), "-c:a", "aac", "-b:a", "128k"] if audio else ["-an"]), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for k, s in enumerate(slides):
        total, moving = round(s.seconds * FPS), int(2.2 * FPS)
        held = None
        for f in range(total):
            if held is None:
                pr = min(1, f / moving)
                raw = still(s, k, len(slides), sample, pr).tobytes()
                if pr >= 1:
                    held = raw  # nothing moves any more, so reuse this frame
            else:
                raw = held
            p.stdin.write(raw)
        progress((k + 1) / len(slides))
    p.stdin.close()
    if p.wait():
        raise RuntimeError("Video encoding failed")
