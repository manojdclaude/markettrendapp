"""Fetches market data from free public sources. Anything that fails is left empty, never invented."""
import csv, io, json, math, random, datetime as dt, http.cookiejar, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}

GROUPS = {
    "india": {"Nifty 50": "^NSEI", "Sensex": "^BSESN", "India VIX": "^INDIAVIX"},
    "sectors": {"Bank": "^NSEBANK", "IT": "^CNXIT", "Auto": "^CNXAUTO", "Pharma": "^CNXPHARMA", "FMCG": "^CNXFMCG",
                "Metal": "^CNXMETAL", "Realty": "^CNXREALTY", "Energy": "^CNXENERGY", "PSU Bank": "^CNXPSUBANK", "Media": "^CNXMEDIA"},
    "global": {"Nasdaq": "^IXIC", "S&P 500": "^GSPC", "Dow Jones": "^DJI", "Hang Seng": "^HSI", "Nikkei 225": "^N225",
               "Shanghai": "000001.SS", "FTSE 100": "^FTSE", "DAX": "^GDAXI"},
    "commodities": {"Brent crude $": "BZ=F", "WTI crude $": "CL=F", "Gold $": "GC=F", "Silver $": "SI=F",
                    "Copper $": "HG=F", "Aluminium $": "ALI=F", "Platinum $": "PL=F"},
    "currency": {"USD/INR": "INR=X", "EUR/INR": "EURINR=X", "GBP/INR": "GBPINR=X", "JPY/INR": "JPYINR=X", "CNY/INR": "CNYINR=X"},
    "bonds": {"US 10Y yield %": "^TNX", "US 5Y yield %": "^FVX", "US 13W yield %": "^IRX"},
    "other": {"Bitcoin $": "BTC-USD", "Ethereum $": "ETH-USD", "Gold ETF (India)": "GOLDBEES.NS", "Gilt ETF (India)": "GILT5YBEES.NS"},
    "global_stocks": {"Apple": "AAPL", "Microsoft": "MSFT", "Nvidia": "NVDA", "Amazon": "AMZN", "Alphabet": "GOOGL", "TSMC": "TSM"},
}
NIFTY50 = ("ADANIENT ADANIPORTS APOLLOHOSP ASIANPAINT AXISBANK BAJAJ-AUTO BAJFINANCE BAJAJFINSV BEL BHARTIARTL CIPLA COALINDIA DRREDDY "
           "EICHERMOT ETERNAL GRASIM HCLTECH HDFCBANK HDFCLIFE HEROMOTOCO HINDALCO HINDUNILVR ICICIBANK ITC INDUSINDBK INFY JSWSTEEL JIOFIN "
           "KOTAKBANK LT M&M MARUTI NTPC NESTLEIND ONGC POWERGRID RELIANCE SBILIFE SHRIRAMFIN SBIN SUNPHARMA TCS TATACONSUM TATASTEEL "
           "TECHM TITAN TRENT ULTRACEMCO WIPRO").split()


def _get(url, opener=None, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with (opener.open(req, timeout=timeout) if opener else urllib.request.urlopen(req, timeout=timeout)) as r:
        return r.read().decode("utf-8", "replace")


def _nse():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        _get("https://www.nseindia.com/option-chain", op)
    except Exception:
        pass
    return op


def nifty_symbols():
    try:
        rows = csv.DictReader(io.StringIO(_get("https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv")))
        syms = [r["Symbol"].strip() for r in rows if r.get("Symbol")]
        if len(syms) >= 45:
            return syms
    except Exception:
        pass
    return NIFTY50


def summarise(dates, closes):
    """closes: daily values, oldest first."""
    if len(closes) < 2:
        return None
    c = closes[-1]
    def chg(n):
        return (c / closes[-1 - n] - 1) * 100 if len(closes) > n else None
    def sma(n):
        return sum(closes[-n:]) / n if len(closes) >= n else None
    s20, s50 = sma(20), sma(50)
    if s20 is None or s50 is None:
        signal = "n/a"
    elif c > s20 > s50:
        signal = "BUY"
    elif c < s20 < s50:
        signal = "SELL"
    else:
        signal = "HOLD"
    return {"last": c, "d1": chg(1), "m1": chg(21), "m3": chg(63), "m6": chg(min(125, len(closes) - 1)),
            "sma20": s20, "sma50": s50, "signal": signal, "series": closes[-126:], "date": dates[-1]}


def yahoo(symbols):
    import yfinance as yf
    df = yf.download(symbols, period="7mo", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
    out = {}
    for s in symbols:
        try:
            col = df[s]["Close"].dropna()
            q = summarise([d.strftime("%d %b %Y") for d in col.index], [float(v) for v in col])
            if q:
                out[s] = q
        except Exception:
            pass
    return out


def intraday(symbol):
    import yfinance as yf
    try:
        h = yf.Ticker(symbol).history(period="1d", interval="5m")
        return {"times": [d.strftime("%H:%M") for d in h.index], "values": [float(v) for v in h["Close"]],
                "date": h.index[-1].strftime("%d %b")} if len(h) > 2 else None
    except Exception:
        return None


def news(query, n=6):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": query + " when:1d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    try:
        items = []
        for it in ET.fromstring(_get(url)).iter("item"):
            title = (it.findtext("title") or "").strip()
            source = (it.findtext("source") or "").strip()
            if source and title.endswith(" - " + source):
                title = title[: -len(source) - 3]
            try:
                when = parsedate_to_datetime(it.findtext("pubDate")).astimezone(IST)
            except Exception:
                when = None
            items.append({"title": title, "source": source, "when": when})
        items.sort(key=lambda x: x["when"] or dt.datetime.min.replace(tzinfo=IST), reverse=True)
        return [{"title": i["title"], "source": i["source"], "time": i["when"].strftime("%d %b %H:%M") if i["when"] else ""} for i in items[:n]]
    except Exception:
        return []


def num(x):
    return float(str(x).replace(",", ""))


def fii_dii():
    try:
        rows = json.loads(_get("https://www.nseindia.com/api/fiidiiTradeReact", _nse()))
        out = {}
        for r in rows:
            key = "FII" if "FII" in r["category"].upper() else "DII"
            out[key] = {"buy": num(r["buyValue"]), "sell": num(r["sellValue"]), "net": num(r["netValue"])}
            out["date"] = r["date"]
        return out if "FII" in out and "DII" in out else None
    except Exception:
        return None


def large_deals():
    try:
        j = json.loads(_get("https://www.nseindia.com/api/snapshot-capital-market-largedeal", _nse()))
        deals = []
        for kind, key in (("Bulk", "BULK_DEALS_DATA"), ("Block", "BLOCK_DEALS_DATA")):
            for r in j.get(key) or []:
                try:
                    deals.append({"kind": kind, "symbol": r["symbol"], "client": r["clientName"], "side": r["buySell"],
                                  "value": num(r["qty"]) * num(r["watp"]) / 1e7, "date": r.get("date", "")})
                except Exception:
                    pass
        return sorted(deals, key=lambda d: -d["value"])[:8]
    except Exception:
        return []


def option_stats(rows):
    """rows: (strike, call_oi, put_oi)"""
    calls = sum(r[1] for r in rows)
    puts = sum(r[2] for r in rows)
    if not calls or not puts:
        return None
    pain = min((r[0] for r in rows), key=lambda k: sum(c * max(0, k - s) + p * max(0, s - k) for s, c, p in rows))
    return {"pcr": puts / calls, "call_wall": max(rows, key=lambda r: r[1])[0], "put_wall": max(rows, key=lambda r: r[2])[0], "max_pain": pain}


def options():
    try:
        op = _nse()
        info = json.loads(_get("https://www.nseindia.com/api/option-chain-contract-info?symbol=NIFTY", op))
        expiry = info["expiryDates"][0]
        j = json.loads(_get("https://www.nseindia.com/api/option-chain-v3?" + urllib.parse.urlencode(
            {"type": "Indices", "symbol": "NIFTY", "expiry": expiry}), op))
        rows = [(r["strikePrice"], (r.get("CE") or {}).get("openInterest", 0), (r.get("PE") or {}).get("openInterest", 0))
                for r in j["records"]["data"]]
        s = option_stats(rows)
        if s:
            s["expiry"] = expiry
        return s
    except Exception:
        return None


def analysts(symbols):
    import yfinance as yf
    out = []
    for s in symbols:
        try:
            i = yf.Ticker(s + ".NS").info
            price, target = i.get("currentPrice"), i.get("targetMeanPrice")
            if price and target:
                out.append({"symbol": s, "price": price, "target": target, "upside": (target / price - 1) * 100,
                            "view": (i.get("recommendationKey") or "n/a").replace("_", " ").title(), "count": i.get("numberOfAnalystOpinions") or 0})
        except Exception:
            pass
    return out


def collect(log=print):
    d = {"made": dt.datetime.now(IST).strftime("%d %b %Y, %H:%M IST"), "sample": False}
    log("Downloading prices…")
    syms = nifty_symbols()
    q = yahoo(sorted({v for g in GROUPS.values() for v in g.values()} | {s + ".NS" for s in syms}))
    if "^NSEI" not in q:
        raise RuntimeError("Could not download market prices. Check the internet connection, then run: pip install -U yfinance")
    for g, names in GROUPS.items():
        d[g] = {name: q[s] for name, s in names.items() if s in q}
    d["stocks"] = {s: q[s + ".NS"] for s in syms if s + ".NS" in q}
    log("Intraday movement…")
    d["intraday"] = {"Nifty 50": intraday("^NSEI"), "Sensex": intraday("^BSESN")}
    log("News headlines…")
    d["news_india"] = news("Indian stock market Sensex Nifty")
    d["news_global"] = news("global markets stocks Fed oil")
    log("FII/DII, bulk deals and options from NSE…")
    d["fiidii"], d["deals"], d["options"] = fii_dii(), large_deals(), options()
    log("Analyst targets…")
    movers = sorted(d["stocks"], key=lambda s: -abs(d["stocks"][s]["d1"] or 0))[:8]
    d["analysts"] = analysts(movers)
    return d


def sample():
    """Made-up numbers to preview the layout. The video is watermarked."""
    rng = random.Random(7)
    day = dt.datetime.now(IST).strftime("%d %b %Y")
    def walk(base, drift):
        v, out = base, []
        for _ in range(126):
            v *= 1 + rng.gauss(drift, .009)
            out.append(v)
        return summarise([day] * 126, out)
    d = {"made": dt.datetime.now(IST).strftime("%d %b %Y, %H:%M IST"), "sample": True}
    for g, names in GROUPS.items():
        d[g] = {n: walk({"Nifty 50": 25000, "Sensex": 82000, "India VIX": 13}.get(n) or (rng.uniform(3.8, 4.6) if g == "bonds" else rng.uniform(80, 3000)),
                        rng.uniform(-.001, .001)) for n in names}
    d["stocks"] = {s: walk(rng.uniform(100, 4000), rng.uniform(-.002, .002)) for s in NIFTY50}
    def path(v):
        out = []
        for _ in range(75):
            v *= 1 + rng.gauss(0, .0008)
            out.append(v)
        return {"times": [f"{9 + (15 + 5 * i) // 60:02d}:{(15 + 5 * i) % 60:02d}" for i in range(75)], "values": out, "date": day[:6]}
    d["intraday"] = {n: path(d["india"][n]["last"] / (1 + d["india"][n]["d1"] / 100)) for n in ("Nifty 50", "Sensex")}
    head = [{"title": f"Sample headline number {i} about markets, long enough to wrap onto a second line of the slide", "source": "Sample source", "time": day[:6]} for i in range(1, 7)]
    d["news_india"], d["news_global"] = head, head
    d["fiidii"] = {"FII": {"buy": 11000, "sell": 12500, "net": -1500}, "DII": {"buy": 13000, "sell": 10900, "net": 2100}, "date": day}
    d["deals"] = [{"kind": "Bulk", "symbol": f"SAMPLE{i}", "client": "Sample Investment Fund Ltd", "side": "BUY" if i % 2 else "SELL", "value": 400 / i, "date": day} for i in range(1, 7)]
    d["options"] = {"pcr": 0.92, "call_wall": 25500, "put_wall": 24800, "max_pain": 25100, "expiry": day}
    d["analysts"] = [{"symbol": s, "price": 1000, "target": 1000 + i * 30, "upside": i * 3.0, "view": "Buy", "count": 30} for i, s in enumerate(NIFTY50[:6], 1)]
    return d
