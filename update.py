#!/usr/bin/env python3
# Aktien-Dashboard – Version 2 – 04.12.2026 03:45
APP_VERSION = "2 (04.12.2026 03:45)"
import os, sys, json, time, math, re, datetime as dt
import numpy as np
import pandas as pd
import requests

# (Name, ISIN, WKN, Yahoo-Kürzel, Art, Teilfreistellung)  Art: A = Aktie, E = ETF, G = Gold-ETC
UNIVERSE = [
 ("SAP", "DE0007164600", "716460", "SAP.DE", "A", 1), ("Siemens", "DE0007236101", "723610", "SIE.DE", "A", 1),
 ("Allianz", "DE0008404005", "840400", "ALV.DE", "A", 1), ("Deutsche Telekom", "DE0005557508", "555750", "DTE.DE", "A", 1),
 ("Mercedes-Benz Group", "DE0007100000", "710000", "MBG.DE", "A", 1), ("BMW", "DE0005190003", "519000", "BMW.DE", "A", 1),
 ("Volkswagen Vz.", "DE0007664039", "766403", "VOW3.DE", "A", 1), ("BASF", "DE000BASF111", "BASF11", "BAS.DE", "A", 1),
 ("Bayer", "DE000BAY0017", "BAY001", "BAYN.DE", "A", 1), ("Münchener Rück", "DE0008430026", "843002", "MUV2.DE", "A", 1),
 ("Deutsche Bank", "DE0005140008", "514000", "DBK.DE", "A", 1), ("Deutsche Börse", "DE0005810055", "581005", "DB1.DE", "A", 1),
 ("Infineon", "DE0006231004", "623100", "IFX.DE", "A", 1), ("RWE", "DE0007037129", "703712", "RWE.DE", "A", 1),
 ("E.ON", "DE000ENAG999", "ENAG99", "EOAN.DE", "A", 1), ("DHL Group", "DE0005552004", "555200", "DHL.DE", "A", 1),
 ("adidas", "DE000A1EWWW0", "A1EWWW", "ADS.DE", "A", 1), ("Siemens Healthineers", "DE000SHL1006", "SHL100", "SHL.DE", "A", 1),
 ("Siemens Energy", "DE000ENER6Y0", "ENER6Y", "ENR.DE", "A", 1), ("Heidelberg Materials", "DE0006047004", "604700", "HEI.DE", "A", 1),
 ("Henkel Vz.", "DE0006048432", "604843", "HEN3.DE", "A", 1), ("Continental", "DE0005439004", "543900", "CON.DE", "A", 1),
 ("Porsche SE", "DE000PAH0038", "PAH003", "PAH3.DE", "A", 1), ("Hannover Rück", "DE0008402215", "840221", "HNR1.DE", "A", 1),
 ("MTU Aero Engines", "DE000A0D9PT0", "A0D9PT", "MTX.DE", "A", 1), ("Rheinmetall", "DE0007030033", "703000", "RHM.DE", "A", 1),
 ("Vonovia", "DE000A1ML7J1", "A1ML7J", "VNA.DE", "A", 1), ("Zalando", "DE000ZAL1111", "ZAL111", "ZAL.DE", "A", 1),
 ("Symrise", "DE000SYM9999", "SYM999", "SY1.DE", "A", 1), ("Beiersdorf", "DE0005200000", "520000", "BEI.DE", "A", 1),
 ("Commerzbank", "DE000CBK1001", "CBK100", "CBK.DE", "A", 1), ("Daimler Truck", "DE000DTR0CK8", "DTR0CK", "DTG.DE", "A", 1),
 ("Brenntag", "DE000A1DAHH0", "A1DAHH", "BNR.DE", "A", 1), ("Merck KGaA", "DE0006599905", "659990", "MRK.DE", "A", 1),
 ("Fresenius", "DE0005785604", "578560", "FRE.DE", "A", 1), ("Airbus", "NL0000235190", "938914", "AIR.DE", "A", 1),
 ("Apple", "US0378331005", "865985", "AAPL", "A", 1), ("Microsoft", "US5949181045", "870747", "MSFT", "A", 1),
 ("Amazon", "US0231351067", "906866", "AMZN", "A", 1), ("Alphabet A", "US02079K3059", "A14Y6F", "GOOGL", "A", 1),
 ("Meta Platforms", "US30303M1027", "A1JWVX", "META", "A", 1), ("NVIDIA", "US67066G1040", "918422", "NVDA", "A", 1),
 ("Tesla", "US88160R1014", "A1CX3T", "TSLA", "A", 1), ("Berkshire Hathaway B", "US0846707026", "A0YJQ2", "BRK-B", "A", 1),
 ("JPMorgan Chase", "US46625H1005", "850628", "JPM", "A", 1), ("Visa", "US92826C8394", "A0NC7B", "V", "A", 1),
 ("Mastercard", "US57636Q1040", "A0F602", "MA", "A", 1), ("Johnson & Johnson", "US4781601046", "853260", "JNJ", "A", 1),
 ("Procter & Gamble", "US7427181091", "852062", "PG", "A", 1), ("Coca-Cola", "US1912161007", "850663", "KO", "A", 1),
 ("PepsiCo", "US7134481081", "851995", "PEP", "A", 1), ("Exxon Mobil", "US30231G1022", "852549", "XOM", "A", 1),
 ("Chevron", "US1667641005", "852552", "CVX", "A", 1), ("Walmart", "US9311421039", "860853", "WMT", "A", 1),
 ("Home Depot", "US4370761029", "866953", "HD", "A", 1), ("Walt Disney", "US2546871060", "855686", "DIS", "A", 1),
 ("Netflix", "US64110L1061", "552484", "NFLX", "A", 1), ("Adobe", "US00724F1012", "871981", "ADBE", "A", 1),
 ("Salesforce", "US79466L3024", "A0B87V", "CRM", "A", 1), ("Intel", "US4581401001", "855681", "INTC", "A", 1),
 ("AMD", "US0079031078", "863186", "AMD", "A", 1), ("Broadcom", "US11135F1012", "A2JG9Z", "AVGO", "A", 1),
 ("Costco", "US22160K1051", "888351", "COST", "A", 1), ("McDonald's", "US5801351017", "856958", "MCD", "A", 1),
 ("Nike", "US6541061031", "866993", "NKE", "A", 1), ("UnitedHealth", "US91324P1021", "869561", "UNH", "A", 1),
 ("Eli Lilly", "US5324571083", "858560", "LLY", "A", 1), ("AbbVie", "US00287Y1091", "A1J84E", "ABBV", "A", 1),
 ("Pfizer", "US7170811035", "852009", "PFE", "A", 1), ("Merck & Co.", "US58933Y1055", "A0YD8Q", "MRK", "A", 1),
 ("Oracle", "US68389X1054", "871460", "ORCL", "A", 1), ("IBM", "US4592001014", "851399", "IBM", "A", 1),
 ("Cisco", "US17275R1023", "878841", "CSCO", "A", 1), ("Qualcomm", "US7475251036", "883121", "QCOM", "A", 1),
 ("Boeing", "US0970231058", "850471", "BA", "A", 1), ("Palantir", "US69608A1088", "A2QA4J", "PLTR", "A", 1),
 ("Bank of America", "US0605051046", "858388", "BAC", "A", 1),
 ("ASML", "NL0010273215", "A1J4U4", "ASML.AS", "A", 1), ("Novo Nordisk B", "DK0062498333", "A3EU6F", "NOVO-B.CO", "A", 1),
 ("LVMH", "FR0000121014", "853292", "MC.PA", "A", 1), ("Nestlé", "CH0038863350", "A0Q4DC", "NESN.SW", "A", 1),
 ("Roche GS", "CH0012032048", "855167", "ROG.SW", "A", 1), ("TotalEnergies", "FR0000120271", "850727", "TTE.PA", "A", 1),
 ("iShares Core MSCI World", "IE00B4L5Y983", "A0RPWH", "EUNL.DE", "E", 0.7), ("Vanguard FTSE All-World (thes.)", "IE00BK5BQT80", "A2PKXG", "VWCE.DE", "E", 0.7),
 ("iShares Core S&P 500", "IE00B5BMR087", "A0YEDG", "SXR8.DE", "E", 0.7), ("iShares Core DAX", "DE0005933931", "593393", "EXS1.DE", "E", 0.7),
 ("iShares Core MSCI EM IMI", "IE00BKM4GZ66", "A111X9", "IS3N.DE", "E", 0.7), ("Xtrackers MSCI World", "IE00BJ0KDQ92", "A1XB5U", "XDWD.DE", "E", 0.7),
 ("iShares Nasdaq 100", "IE00B53SZB19", "A0YEDL", "SXRV.DE", "E", 0.7), ("iShares MSCI ACWI", "IE00B6R52259", "A1JMDF", "IUSQ.DE", "E", 0.7),
 ("Xetra-Gold", "DE000A0S9GB0", "A0S9GB", "4GLD.DE", "G", 1),
]

OFFLINE = os.environ.get("OFFLINE") == "1"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "application/json,text/plain,*/*"}
S = requests.Session(); S.headers.update(UA)
RATE, FREE, FEE = 0.26375, 1000.0, 0.001          # Abgeltungsteuer + Soli, Sparerpauschbetrag, Gebühr je Trade
LOG = []


def log(m):
    print(m, flush=True); LOG.append(str(m)[:300])


def get(url, params=None, tries=3, text=False, timeout=25, method="get", body=None):
    last = None
    for i in range(tries):
        try:
            r = S.post(url, json=body, timeout=timeout) if method == "post" else S.get(url, params=params, timeout=timeout)
            if r.status_code == 429:
                time.sleep(5 * (i + 1)); continue
            if r.status_code in (400, 401, 403, 404):
                raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.text if text else r.json()
        except Exception as e:
            last = e
            if "HTTP 4" in str(e):
                break
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


# ------------------------------------------------------------------ Kurse
YMETA = {}


def yahoo(sym):
    """Tagesschlusskurse (bereinigt um Splits und Dividenden) und Währung von Yahoo Finance."""
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"range": "max", "interval": "1d", "events": "div,splits", "includeAdjustedClose": "true"})
    r = j["chart"]["result"][0]
    ts = r.get("timestamp") or []
    ind = r["indicators"]
    a = (ind.get("adjclose") or [{}])[0].get("adjclose") or ind["quote"][0]["close"]
    s = pd.Series(a, index=pd.to_datetime(ts, unit="s").normalize(), dtype="float64").dropna()
    s = s[~s.index.duplicated(keep="last")]
    s = s[s > 0]
    m = r.get("meta", {})
    YMETA[sym] = m.get("instrumentType") or ""
    return s, m.get("currency") or "USD", m.get("longName") or m.get("shortName")


def stooq(sym):
    """Ersatzquelle (nur US- und deutsche Werte, nicht dividendenbereinigt)."""
    if sym.endswith(".DE"):
        q, cur = sym[:-3].lower() + ".de", "EUR"
    elif "." not in sym and "=" not in sym:
        q, cur = sym.lower().replace("-", ".") + ".us", "USD"
    else:
        raise RuntimeError("keine Ersatzquelle")
    t = get("https://stooq.com/q/d/l/", {"s": q, "i": "d"}, text=True)
    from io import StringIO
    d = pd.read_csv(StringIO(t))
    if "Close" not in d:
        raise RuntimeError("Stooq: keine Daten")
    s = pd.Series(d["Close"].values, index=pd.to_datetime(d["Date"]), dtype="float64").dropna()
    return s[s > 0], cur, None


def synth(sym, start="2004-01-01", seed=None):
    rng = np.random.default_rng(abs(hash(sym)) % 2**32 if seed is None else seed)
    idx = pd.bdate_range(start, pd.Timestamp.utcnow().tz_localize(None).normalize())
    r = rng.normal(0.0004, 0.018, len(idx)) + 0.01 * np.sin(np.arange(len(idx)) / 300)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=idx), ("EUR" if sym.endswith(".DE") or "EUR" in sym else "USD"), None


def prices(sym):
    if OFFLINE:
        return synth(sym)
    try:
        return yahoo(sym)
    except Exception as e:
        log(f"  {sym}: Yahoo fehlgeschlagen ({str(e)[:80]}) – versuche Stooq")
        return stooq(sym)


FX = {}


def fx(cur):
    """EUR→Fremdwährung (z. B. USD je EUR) als Tagesreihe."""
    cur = {"GBp": "GBP", "GBX": "GBP"}.get(cur, cur)
    if cur == "EUR":
        return None
    if cur not in FX:
        s, _, _ = prices(f"EUR{cur}=X")
        FX[cur] = s
    return FX[cur]


def to_eur(s, cur):
    if cur in ("GBp", "GBX"):
        s = s / 100.0
    f = fx(cur)
    if f is None:
        return s
    f = f.reindex(s.index.union(f.index)).sort_index().ffill().reindex(s.index)
    return (s / f).dropna()


def ecb_rate():
    """Einlagezins der EZB (Zins auf Bargeld in der Simulation). Ersatz: grobe Jahreswerte."""
    fb = {2004: 1.0, 2005: 1.1, 2006: 2.0, 2007: 3.0, 2008: 3.0, 2009: 0.5, 2010: 0.25, 2011: 0.5, 2012: 0.1, 2013: 0, 2014: 0, 2015: 0, 2016: 0, 2017: 0, 2018: 0, 2019: 0,
          2020: 0, 2021: 0, 2022: 0.5, 2023: 3.5, 2024: 3.5, 2025: 2.25, 2026: 2.0}
    if not OFFLINE:
        try:
            t = get("https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.DFR.LEV", {"format": "csvdata"}, text=True)
            from io import StringIO
            d = pd.read_csv(StringIO(t))
            s = pd.Series(d["OBS_VALUE"].values, index=pd.to_datetime(d["TIME_PERIOD"])).sort_index()
            return [[int(i.timestamp() // 86400), float(v)] for i, v in s.items()], "EZB-Einlagezins"
        except Exception as e:
            log(f"EZB-Zins: {e} – nehme Jahreswerte")
    return [[int(pd.Timestamp(f"{y}-01-01").timestamp() // 86400), max(0.0, v)] for y, v in sorted(fb.items())], "Jahreswerte (Ersatz)"


# ------------------------------------------------------------------ Strategien (identisch im Browser)
STRATS = {"hold": "Halten", "sma200": "200-Tage-Regel", "sma200t": "200-Tage + Nachlauf-Stop 25 %", "tilt": "Neigung 60–100 %",
          "trend3": "Trendfolge in Dritteln", "mom12": "Momentum 12 Monate",
          "dca": "Sparplan über 2 Jahre", "dip": "Rücksetzer nachkaufen", "season": "Saison (Nov.–Apr.)", "sma10m": "10-Monats-Linie (monatlich)",
          "dualmom": "Dual Momentum", "relstr": "Relative Stärke zum MSCI World", "hi52": "Ausbruch auf 52-Wochen-Hoch", "gcross": "Golden Cross mit Puffer",
          "pullback": "Kurze Rücksetzer im Aufwärtstrend", "voltgt": "Schwankungs-Steuerung 15 %"}
START_DEP = {"dca", "dip"}          # hängen vom Startdatum ab


def sma(c, n):
    out = np.full(len(c), np.nan)
    if len(c) >= n:
        cs = np.cumsum(np.insert(c, 0, 0.0))
        out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def month_of(d):
    x = dt.date.fromordinal(dt.date(1970, 1, 1).toordinal() + int(d)); return x.year * 12 + x.month - 1


def weights(k, c, t, i0=0, bm=None):
    """t = Tage seit 1970; bm = MSCI World auf dieselben Tage gelegt (None, wo es fehlt)."""
    n = len(c)
    if k in ("dca", "dip", "season", "sma10m", "dualmom", "relstr", "hi52", "gcross", "pullback", "voltgt"):
        return weights2(k, c, t, i0, bm)
    if k == "hold":
        return np.ones(n)
    m200 = sma(c, 200)
    if k == "sma200":
        return np.where(np.isnan(m200), 1.0, (c > m200).astype(float))
    if k == "tilt":
        return np.where(np.isnan(m200), 1.0, np.where(c > m200, 1.0, 0.6))
    if k == "sma200t":
        e = np.ones(n); st = 1; lock = False; pk = c[0]
        for j in range(n):
            if not np.isnan(m200[j]):
                if c[j] > m200[j] and st == 0:
                    st, lock, pk = 1, False, c[j]
                elif c[j] < m200[j] and st == 1:
                    st = 0
            if st:
                pk = max(pk, c[j])
                if c[j] < 0.75 * pk:
                    lock = True
            e[j] = 1.0 if st and not lock else 0.0
        return e
    if k == "trend3":
        m100, m150 = sma(c, 100), sma(c, 150)
        lr = np.diff(np.log(c), prepend=np.log(c[0]))
        e = np.ones(n)
        for j in range(n):
            if np.isnan(m150[j]) or j < 20 or np.isnan(m100[j - 20]):
                continue
            x = (int(c[j] > m100[j]) + int(m100[j] > m100[j - 20]) + int(c[j] > m150[j])) / 3
            if j > 31:
                v = np.std(lr[j - 29:j + 1]) * math.sqrt(252) * 100
                x *= min(1.0, 25.0 / max(1.0, v))
            e[j] = x
        return e
    if k == "mom12":
        e = np.ones(n); cur = 1.0
        for j in range(n):
            if j >= 252 and month_of(t[j]) != month_of(t[j - 1]):     # Monatswechsel
                cur = 1.0 if c[j] > c[j - 252] else 0.0
            e[j] = cur
        return e
    raise KeyError(k)


def weights2(k, c, t, i0, bm):
    n = len(c); e = np.ones(n)
    mon = np.array([month_of(d) for d in t]); newm = np.r_[True, mon[1:] != mon[:-1]]
    if k == "dca":                              # Anteil steigt jeden Monat um 1/24 (Rest Bargeld mit Zins)
        for j in range(n):
            e[j] = 1.0 if j < i0 else min(1.0, (mon[j] - mon[i0] + 1) / 24)
        return e
    if k == "dip":                              # Grundanteil 50 %, ab −10 % vom 1-Jahres-Hoch 75 %, ab −20 % 100 % – zurück auf 50 % erst am neuen Hoch
        lvl = 0.5
        for j in range(n):
            hi = c[max(0, j - 251):j + 1].max(); dd = c[j] / hi - 1
            if j < i0:
                e[j] = 0.5; continue
            if dd <= -0.20: lvl = max(lvl, 1.0)
            elif dd <= -0.10: lvl = max(lvl, 0.75)
            elif dd >= -0.005: lvl = 0.5
            e[j] = lvl
        return e
    if k == "season":                           # November bis April investiert
        m = mon % 12
        return np.where((m >= 10) | (m <= 3), 1.0, 0.0)
    if k == "sma10m":                           # 10-Monats-Linie (≈ 210 Handelstage), nur zum Monatswechsel geprüft
        ma = sma(c, 210); cur = 1.0
        for j in range(n):
            if newm[j] and not np.isnan(ma[j]):
                cur = 1.0 if c[j] > ma[j] else 0.0
            e[j] = cur
        return e
    if k == "dualmom":                          # monatlich: 12-Monats-Plus und besser als der MSCI World
        cur = 1.0
        for j in range(n):
            if newm[j] and j >= 252:
                r = c[j] / c[j - 252] - 1
                rb = bm[j] / bm[j - 252] - 1 if bm is not None and bm[j] and bm[j - 252] else None
                cur = 1.0 if r > 0 and (rb is None or r > rb) else 0.0
            e[j] = cur
        return e
    if k == "relstr":                           # Verhältnis Aktie/MSCI über seinem 200-Tage-Ø
        if bm is None:
            return e
        rat = np.array([c[j] / bm[j] if bm[j] else np.nan for j in range(n)])
        ma = pd.Series(rat).rolling(200, min_periods=200).mean().values
        return np.where(np.isnan(ma) | np.isnan(rat), 1.0, (rat > ma).astype(float))
    if k == "hi52":                             # Kauf beim Schluss auf neuem 52-Wochen-Hoch, Verkauf unter dem 200-Tage-Ø
        m200 = sma(c, 200); st = 0
        for j in range(n):
            if j >= 252 and c[j] >= c[j - 252:j].max():
                st = 1
            elif st and not np.isnan(m200[j]) and c[j] < m200[j]:
                st = 0
            e[j] = st
        return e
    if k == "gcross":                           # 50er über 200er (Puffer 2 %)
        a, b = sma(c, 50), sma(c, 200); st = 1
        for j in range(n):
            if not np.isnan(b[j]):
                if a[j] > b[j] * 1.02: st = 1
                elif a[j] < b[j] * 0.98: st = 0
            e[j] = st
        return e
    if k == "pullback":                         # im Aufwärtstrend nach 3 roten Tagen kaufen, nach 5 Tagen oder über dem 5-Tage-Ø verkaufen
        m200, m5 = sma(c, 200), sma(c, 5); st, held = 0, 0
        for j in range(n):
            if st:
                held += 1
                if held >= 5 or c[j] > m5[j]:
                    st = 0
            elif j >= 3 and not np.isnan(m200[j]) and c[j] > m200[j] and c[j] < c[j - 1] < c[j - 2] < c[j - 3]:
                st, held = 1, 0
            e[j] = st
        return e
    if k == "voltgt":                           # Ziel-Schwankung 15 % p. a. (20 Tage gemessen)
        lr = np.diff(np.log(c), prepend=np.log(c[0]))
        for j in range(21, n):
            v = np.std(lr[j - 19:j + 1]) * math.sqrt(252) * 100
            e[j] = min(1.0, 15.0 / max(1.0, v))
        return e
    raise KeyError(k)


def rf_at(rf, day):
    v = 0.0
    for d, r in rf:
        if d > day:
            break
        v = r
    return max(0.0, v)


def run(c, t, e, i0, tf, rf_day, budget=10000.0, i1=None):
    """Ausführung mit Steuer (Abgeltungsteuer, Sparerpauschbetrag, Verlustvortrag, FIFO), Gebühr und Zins aufs Bargeld.
    t = Tage seit 1970. Ergebnis: Wert nach Steuern (als ob heute verkauft), max. Rückgang, Trades, Anteil zuletzt."""
    n = len(c) if i1 is None else i1 + 1
    cash, lots, yG, carry, trades, pk, mdd = budget, [], 0.0, 0.0, 0, budget, 0.0
    yr = None
    for j in range(i0, n):
        px = c[j]; y = dt.date(1970, 1, 1).toordinal() + int(t[j]); y = dt.date.fromordinal(y).year
        if yr is None:
            yr = y
        if y != yr:
            g = yG + carry
            if g < 0:
                carry = g
            else:
                carry = 0.0; cash -= max(0.0, g - FREE) * RATE
            yG, yr = 0.0, y
        if j > i0 and cash > 0:
            cash *= 1 + rf_day[j] / 100 / 252
        u = sum(l[0] for l in lots); val = cash + u * px; cur = u * px / val if val > 0 else 0.0; w = e[j]
        if abs(w - cur) > 0.1 or (w == 0 and cur > 0) or (w >= 0.99 and cur < 0.9):
            if w > cur:
                sp = min(cash, (w - cur) * val)
                if sp > 1:
                    lots.append([sp * (1 - FEE) / px, sp]); cash -= sp; trades += 1
            else:
                need = (cur - w) * val / px
                for l in lots:
                    if need <= 0:
                        break
                    q = min(l[0], need); part = q / l[0]; pr = q * px * (1 - FEE); cs = l[1] * part
                    yG += (pr - cs) * tf; cash += pr; l[0] -= q; l[1] -= cs; need -= q
                lots = [l for l in lots if l[0] > 1e-12]; trades += 1
        v2 = cash + sum(l[0] for l in lots) * px; pk = max(pk, v2); mdd = min(mdd, v2 / pk - 1)
    px = c[n - 1]; u = sum(l[0] for l in lots); val = cash + u * px
    g = yG + carry + sum(l[0] * px - l[1] for l in lots) * tf
    net = val - max(0.0, g - FREE) * RATE
    return net, mdd * 100, trades, (u * px / val if val > 0 else 0.0)


# ------------------------------------------------------------------ Wunschliste (ISIN, WKN oder Kürzel – eine Zeile je Wert)
ISIN_RE, WKN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}\d$"), re.compile(r"^[A-Z0-9]{6}$")


def resolve(x, known):
    x = x.strip().upper()
    if not x or x.startswith("#"):
        return None
    for u in known:
        if x in (u[1], u[2], u[3].upper()):
            return None                                   # schon in der Liste
    isin, wkn, sym, name, art = None, None, None, None, "A"
    if ISIN_RE.match(x):
        isin = x
        if x.startswith("DE"):
            wkn = x[5:11]
        d = get("https://query2.finance.yahoo.com/v1/finance/search", {"q": x, "quotesCount": 10, "newsCount": 0})
        q = [z for z in d.get("quotes", []) if z.get("symbol")]
        pick = next((z for z in q if z["symbol"].endswith(".DE")), None) or (q[0] if q else None)
        if not pick:
            raise RuntimeError("bei Yahoo nicht gefunden")
        sym, name, art = pick["symbol"], pick.get("longname") or pick.get("shortname"), "E" if pick.get("quoteType") == "ETF" else "A"
    elif WKN_RE.match(x) and not x.isalpha():
        wkn = x
        d = get("https://api.openfigi.com/v3/mapping", method="post", body=[{"idType": "ID_WERTPAPIER", "idValue": x}])
        rows = (d[0] or {}).get("data") or []
        if not rows:
            raise RuntimeError("WKN bei OpenFIGI nicht gefunden")
        g = next((r for r in rows if r.get("exchCode") in ("GY", "GR")), None)
        us = next((r for r in rows if r.get("exchCode") == "US"), None)
        if g:
            sym = g["ticker"].split(" ")[0] + ".DE"
        elif us:
            sym = us["ticker"].split(" ")[0]
        else:
            sym = rows[0]["ticker"].split(" ")[0]
        name = (g or us or rows[0]).get("name")
        art = "E" if "ETF" in ((g or us or rows[0]).get("securityType2") or "").upper() else "A"
    else:
        sym = x
    return (name or sym, isin or "", wkn or "", sym, art, 0.7 if art == "E" else 1)


def wishlist(known):
    out, info = [], []
    try:
        lines = open("wunsch.txt", encoding="utf-8").read().splitlines()
    except Exception:
        return out, info
    for ln in lines:
        x = ln.split("#")[0].strip()
        if not x:
            continue
        try:
            r = resolve(x, known + out)
            if r:
                out.append(r); info.append(f"{x}: {r[3]}")
        except Exception as e:
            info.append(f"{x}: {str(e)[:80]}")
    return out, info


# ------------------------------------------------------------------ Hauptlauf
PERIODS = [("1", 1), ("3", 3), ("5", 5), ("10", 10), ("max", None)]


def sid(sym):
    return re.sub(r"[^A-Za-z0-9]+", "_", sym)


def sig(v):
    return float(f"{v:.5g}")


def main():
    t0 = time.time()
    os.makedirs("site/data", exist_ok=True)
    rf, rf_src = ecb_rate()
    wish, winfo = wishlist(list(UNIVERSE))
    allv = list(UNIVERSE) + wish
    bm = {}
    for k, sym in (("msci", "EUNL.DE"), ("sp500", "SXR8.DE")):
        try:
            s, cur, _ = prices(sym); s = to_eur(s, cur)
            bm[k] = (np.array([int(i.timestamp() // 86400) for i in s.index]), s.values.astype(float))
        except Exception as e:
            log(f"Messlatte {k}: {e}")
    BRF = {k: np.array([rf_at(rf, d) for d in v[0]]) for k, v in bm.items()}
    rows, ok = [], 0
    for vi, (nm, isin, wkn, sym, art, tf) in enumerate(allv):
        try:
            s, cur, yn = prices(sym)
            s = to_eur(s, cur)
            if len(s) < 260:
                raise RuntimeError("zu wenige Kurse")
            if art == "A" and YMETA.get(sym) == "ETF":
                art, tf = "E", 0.7
            t = np.array([int(i.timestamp() // 86400) for i in s.index]); c = s.values.astype(float); n = len(c)
            rfd = np.array([rf_at(rf, d) for d in t])
            bma = None
            if "msci" in bm:
                bt, bc = bm["msci"]; bs = pd.Series(bc, index=bt); bma = bs.reindex(np.union1d(bt, t)).ffill().reindex(t).values
                bma = np.where(np.isnan(bma), 0.0, bma)
            W = {k: weights(k, c, t, 0, bma) for k in STRATS if k not in START_DEP}
            per = {}
            for pk, yrs in PERIODS:
                i0 = 200 if yrs is None else int(np.searchsorted(t, t[-1] - yrs * 365.25))
                if yrs is not None and (t[-1] - t[0]) < yrs * 365.25 - 10:
                    continue
                i0 = max(0, min(i0, n - 2))
                years = (t[-1] - t[i0]) / 365.25
                st = {}
                for k in STRATS:
                    v = run(c, t, W[k] if k in W else weights(k, c, t, i0, bma), i0, tf, rfd)
                    st[k] = [round(v[0] / 10000, 4), round(v[1], 1), v[2], round(v[3], 2)]
                bmn = {}
                for bk, (bt, bc) in bm.items():
                    b0 = int(np.searchsorted(bt, t[i0]))
                    if b0 < len(bt) - 1 and bt[b0] - t[i0] <= 10:
                        bmn[bk] = round(run(bc, bt, np.ones(len(bc)), b0, 0.7, BRF[bk])[0] / 10000, 4)
                    else:
                        bmn[bk] = None
                mlt = 1.08 ** years; bmn["p8"] = round((10000 * mlt - max(0.0, 10000 * (mlt - 1) - FREE) * RATE) / 10000, 4)
                per[pk] = {"s": int(t[i0]), "y": round(years, 2), "st": st, "bm": bmn}
            fid = sid(sym)
            with open(f"site/data/{fid}.json", "w") as f:
                json.dump({"t": [int(x) for x in t], "c": [sig(x) for x in c]}, f, separators=(",", ":"))
            rows.append({"id": fid, "n": nm if nm != sym or not yn else yn, "isin": isin, "wkn": wkn, "sym": sym, "art": art, "tf": tf, "cur": cur,
                         "p": sig(c[-1]), "ch": round((c[-1] / c[-2] - 1) * 100, 2), "d": int(t[-1]), "first": int(t[0]),
                         "e": {k: round(float(W[k][-1]), 2) for k in W}, "per": per, "w": 1 if vi >= len(UNIVERSE) else 0})
            ok += 1
            log(f"{sym}: ok ({n} Tage)")
        except Exception as e:
            log(f"{sym}: {str(e)[:120]}")
        if not OFFLINE:
            time.sleep(0.4)
    with open("site/data/bm.json", "w") as f:
        json.dump({k: {"t": [int(x) for x in v[0]], "c": [sig(x) for x in v[1]]} for k, v in bm.items()}, f, separators=(",", ":"))
    now = dt.datetime.now(dt.timezone.utc)
    payload = {"v": APP_VERSION, "updated": now.isoformat(timespec="seconds"), "rows": rows, "strats": STRATS, "rf": rf, "rfsrc": rf_src,
               "repo": os.environ.get("GITHUB_REPOSITORY", ""), "wish": winfo, "log": LOG[-60:], "tax": {"rate": RATE, "free": FREE, "fee": FEE}}
    html = HTML.replace("__DATA__", json.dumps(payload, separators=(",", ":"), ensure_ascii=False)).replace("__VER__", APP_VERSION)
    with open("site/index.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"fertig: {ok}/{len(allv)} Werte in {time.time() - t0:.0f} s")


HTML = r'''<!DOCTYPE html>
<html lang="de" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Aktien Score</title><meta name="theme-color" content="#0b0b0f">
<style>
:root,html[data-theme=dark]{--bg:#0b0b0f;--card:#16161d;--card2:#1e1e27;--line:rgba(255,255,255,.07);--line2:rgba(255,255,255,.12);--txt:#f4f5f8;--mut:#8d90a0;
  --up:#1fd18b;--dn:#ff5c7a;--acc:#6e6bff;--grad:linear-gradient(135deg,#6e6bff,#8f7bff);--glow:0 10px 30px rgba(110,107,255,.25);--shadow:0 8px 24px rgba(0,0,0,.35);--chart:#121218;--bub:rgba(14,14,20,.92)}
html[data-theme=light]{--bg:#f5f6fa;--card:#fff;--card2:#f2f3f8;--line:rgba(16,18,40,.07);--line2:rgba(16,18,40,.12);--txt:#12131a;--mut:#6b6f80;
  --up:#0fa968;--dn:#e8445f;--acc:#5b57f5;--grad:linear-gradient(135deg,#5b57f5,#7b6cff);--glow:0 10px 28px rgba(91,87,245,.2);--shadow:0 8px 24px rgba(16,18,40,.06);--chart:#fff;--bub:rgba(255,255,255,.95)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--txt);font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:15px;letter-spacing:-.005em}
button,input,select{font:inherit;color:inherit}
.wrap{max-width:820px;margin:0 auto;padding:0 12px 40px}
header{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);padding:12px 12px 8px}
.hrow{display:flex;align-items:center;justify-content:space-between;max-width:820px;margin:0 auto}
h1{margin:0;font-size:24px;font-weight:800;letter-spacing:-.02em}
h1 span{background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.ver{font-size:11px;color:var(--mut)}
.ibtn{border:0;background:var(--card2);border-radius:14px;width:40px;height:40px;font-size:18px;cursor:pointer}
.card{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:16px;box-shadow:var(--shadow);margin:12px 0}
.hero{background:var(--grad);color:#fff;border:0;box-shadow:var(--glow)}
.hero .mut{color:rgba(255,255,255,.8)}
.mut{color:var(--mut)}
.chips{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:2px 0}
.chips::-webkit-scrollbar{display:none}
.chip{flex:none;border:1px solid transparent;background:var(--card2);border-radius:999px;padding:7px 13px;font-weight:650;font-size:13.5px;cursor:pointer;white-space:nowrap}
.chip.on{background:var(--acc);color:#fff;box-shadow:var(--glow)}
.chip.sl:not(.on){opacity:.5}
.chip.sl.on{background:color-mix(in srgb,var(--c) 22%,var(--card2));color:var(--txt);border-color:var(--c);box-shadow:none}
.chip i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c);margin-right:6px;vertical-align:1px}
.lbl{font-size:12.5px;color:var(--mut);flex:none;align-self:center;margin-right:2px}
.ctl{display:grid;gap:8px;margin-top:8px}
.search{width:100%;border:1px solid var(--line2);background:var(--card);border-radius:16px;padding:12px 14px;font-size:15px;outline:none}
.search:focus{border-color:var(--acc)}
h2{font-size:17px;font-weight:800;margin:18px 2px 8px;letter-spacing:-.01em}
.rk{display:grid;grid-template-columns:18px 1fr 54px 40px 56px;gap:8px;align-items:center;padding:8px 0;border-top:1px solid rgba(255,255,255,.18);font-size:13.5px;line-height:1.25}
.rk:first-of-type{border-top:0}
.rk .bar{height:6px;border-radius:9px;background:rgba(255,255,255,.22);overflow:hidden}
.rk .bar em{display:block;height:100%;background:#fff;border-radius:9px}
.rk b{text-align:right;font-variant-numeric:tabular-nums}
.rk .w{text-align:right;font-size:12px;opacity:.85}
.row{display:grid;grid-template-columns:28px 1fr auto;gap:10px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:11px 12px;margin:8px 0;cursor:pointer;transition:transform .12s}
.row:active{transform:scale(.985)}
.star{border:0;background:none;font-size:18px;color:var(--mut);cursor:pointer;padding:0}
.star.on{color:#fbbf24}
.nm b{display:block;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nm small{color:var(--mut);font-size:11.5px}
.rt{text-align:right}
.rt b{display:block;font-variant-numeric:tabular-nums}
.rt small{font-size:11.5px;color:var(--mut)}
.up{color:var(--up)}.dn{color:var(--dn)}
.pill{display:inline-block;border-radius:99px;padding:3px 9px;font-size:12px;font-weight:700;background:var(--card2)}
.pill.up{background:color-mix(in srgb,var(--up) 16%,transparent)}.pill.dn{background:color-mix(in srgb,var(--dn) 16%,transparent)}
.note{font-size:12.5px;color:var(--mut);line-height:1.45}
a{color:var(--acc)}
footer{font-size:11.5px;color:var(--mut);text-align:center;padding:20px 10px 40px;line-height:1.6}
/* Detail */
#det{position:fixed;inset:0;z-index:20;background:var(--bg);overflow-y:auto;display:none}
#det.open{display:block}
.dtop{position:sticky;top:0;z-index:6;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);padding:10px 12px;display:flex;gap:10px;align-items:center}
.dtop .t{flex:1;min-width:0}
.dtop .t b{display:block;font-size:17px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dtop .t small{color:var(--mut);font-size:11.5px}
.big{font-size:30px;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.chartbox{background:var(--chart);border:1px solid var(--line);border-radius:22px;padding:8px 4px 4px;margin:10px 0;position:relative}
#pc{height:300px;position:relative}
#vc{height:150px;position:relative}
.vlab{font-size:12px;color:var(--mut);padding:6px 10px 0}
.layer{position:absolute;inset:0;pointer-events:none;overflow:hidden;z-index:3}
.arl{position:absolute;font-size:10.5px;line-height:13px;text-align:center;border-radius:7px;padding:1px 3px;background:var(--bub);border:1px solid var(--line2);white-space:nowrap}
.arl b{display:block;font-weight:800}.arl span{display:block;color:var(--mut);font-size:9.5px}
.arl.b b{color:var(--up)}.arl.s b{color:var(--dn)}.arl.s.p b{color:var(--up)}
#tinfo{font-size:12.5px;padding:4px 6px;min-height:18px;line-height:1.4}
.slots{display:grid;gap:10px}
@media (min-width:700px){.slots{grid-template-columns:1fr 1fr}}
.slot{border-radius:18px;padding:12px;background:var(--card2);border-left:4px solid var(--c)}
.slot.off{opacity:.55}
.slot .sh{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.slot .sh b{flex:1;font-size:13px;color:var(--mut);font-weight:600}
.slot select{width:100%;background:var(--card);border:1px solid var(--line2);border-radius:12px;padding:9px 10px;font-weight:700}
.sv{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:10px}
.sv small{display:block;color:var(--mut);font-size:11px}.sv b{font-size:16px;font-variant-numeric:tabular-nums}
.sw{position:relative;width:40px;height:24px;flex:none;display:inline-block}
.sw input{opacity:0;width:0;height:0}
.sw span{position:absolute;inset:0;border-radius:99px;background:var(--line2);transition:.2s}
.sw span::after{content:'';position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;background:#fff;transition:.2s}
.sw input:checked+span{background:var(--c,var(--acc))}.sw input:checked+span::after{transform:translateX(16px)}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{padding:7px 6px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{color:var(--mut);font-weight:600;font-size:12px}
.v{text-align:right;font-variant-numeric:tabular-nums}
.tw{overflow-x:auto}
.pdate{flex:none;background:var(--card2);border:0;border-radius:999px;padding:7px 10px;font-size:13px}
details summary{cursor:pointer;font-weight:700}
.rmore summary{font-size:13px;opacity:.9;margin:6px 0}
.hint{font-size:12.5px;line-height:1.45;opacity:.9;margin-top:8px}
</style></head><body>
<header><div class="hrow"><div><h1><span>Aktien Score</span></h1><div class="ver">Version __VER__ · <span id="upd"></span></div></div><button class="ibtn" id="theme" aria-label="Hell/Dunkel">☾</button></div></header>
<div class="wrap" id="home">
  <div class="ctl" id="ctl"></div>
  <div class="card hero" id="rank"></div>
  <input class="search" id="q" type="search" placeholder="Suchen: Name, ISIN, WKN oder Kürzel" autocomplete="off">
  <div id="list"></div>
  <div class="card" id="wishc"></div>
  <footer id="foot"></footer>
</div>
<div id="det"></div>
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<script>
const D = __DATA__;
const $ = id => document.getElementById(id), esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const store = (k, v) => { try { if (v === undefined) return localStorage.getItem('ak_' + k); localStorage.setItem('ak_' + k, v); } catch (e) { return null; } };
const fmtE = v => v == null ? '–' : (Math.abs(v) >= 100 ? Math.round(v).toLocaleString('de-DE') : v.toLocaleString('de-DE', {maximumFractionDigits: 2, minimumFractionDigits: 2})) + ' €';
const pc = v => v == null || !isFinite(v) ? '–' : (v >= 0 ? '+' : '−') + Math.abs(Math.round(v)).toLocaleString('de-DE') + ' %';
const pc1 = v => v == null || !isFinite(v) ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {maximumFractionDigits: 1, minimumFractionDigits: 1}) + ' %';
const dstr = d => new Date(d * 864e5).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'});
const SN = D.strats, ORDER = Object.keys(D.strats), DEF5 = ['sma200t', 'trend3', 'tilt', 'hold', 'sma200'], START_DEP = new Set(['dca', 'dip']);
const SCOL = ['#e879f9', '#22d3ee', '#4ade80', '#94a3b8', '#f59e0b'];
const STXT = {hold: 'Kaufen und liegen lassen.', sma200: 'Über dem 200-Tage-Durchschnitt investiert, darunter Bargeld mit Zins.', sma200t: 'Wie die 200-Tage-Regel, zusätzlich Verkauf, wenn der Kurs 25 % unter das Hoch seit dem Einstieg fällt.',
  tilt: 'Nie ganz raus: über dem 200-Tage-Durchschnitt 100 %, darunter 60 %.', trend3: 'Je erfüllter Bedingung ein Drittel investiert: Kurs über dem 100-Tage-Ø, Ø steigt, Kurs über dem 150-Tage-Ø. Bei hektischem Markt weniger.',
  mom12: 'Einmal im Monat: Lag der Kurs höher als vor 12 Monaten, investiert, sonst Bargeld.',
  dca: 'Statt alles auf einmal: jeden Monat 1/24 dazu (gekauft wird, sobald sich gut 10 % angesammelt haben, also etwa alle 3 Monate), nach 2 Jahren voll investiert. Der Rest liegt verzinst als Bargeld.',
  dip: 'Grundanteil 50 %. Fällt der Kurs 10 % unter das 1-Jahres-Hoch, auf 75 %, ab −20 % auf 100 %. Zurück auf 50 % erst am neuen Hoch.',
  season: '„Sell in May“: nur von November bis April investiert, im Sommer Bargeld.',
  sma10m: 'Über der 10-Monats-Linie investiert – aber nur einmal im Monat geprüft, das spart Fehlsignale.',
  dualmom: 'Einmal im Monat: investiert, wenn die Aktie in 12 Monaten gestiegen ist und dabei besser lief als der MSCI World. Sonst Bargeld.',
  relstr: 'Investiert, solange die Aktie besser läuft als der MSCI World (Verhältnis über seinem 200-Tage-Ø).',
  hi52: 'Kauf, sobald der Kurs auf einem neuen 52-Wochen-Hoch schließt. Verkauf erst unter dem 200-Tage-Ø.',
  gcross: '50-Tage-Ø über dem 200-Tage-Ø investiert, mit 2 % Puffer gegen Fehlsignale.',
  pullback: 'Im Aufwärtstrend nach drei roten Tagen kaufen, nach 5 Tagen oder sobald der Kurs über dem 5-Tage-Ø schließt wieder verkaufen.',
  voltgt: 'Investiert so viel, dass die Schwankung etwa 15 % im Jahr beträgt: ruhiger Markt = voll dabei, hektischer Markt = weniger.'};
const BM = {self: 'Aktie selbst halten', msci: 'MSCI World', sp500: 'S&P 500', p8: '8 % pro Jahr'};
const PER = [['1', '1 J'], ['3', '3 J'], ['5', '5 J'], ['10', '10 J'], ['max', 'Alles']];
let per = store('per') || '5', bmk = store('bm') || 'self', query = '', showArr = store('arr') !== '0';
let favs = new Set(JSON.parse(store('favs') || '[]')), SLOTS = (() => { try { const a = JSON.parse(store('slots') || 'null'); if (Array.isArray(a) && a.length === 5) return a; } catch (e) {} return DEF5.map(k => ({k, on: true})); })();
document.documentElement.dataset.theme = store('theme') || 'dark';
$('theme').onclick = () => { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; store('theme', t); if (CUR) openVal(CUR.row.id, true); };
$('upd').textContent = 'Stand ' + new Date(D.updated).toLocaleString('de-DE', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'}) + ' Uhr';
// ---------------- Vergleich gegen die Messlatte (vorberechnet im Server)
const P = r => r.per[per] || null;
function bmNet(r, b){ const p = P(r); if (!p) return null; return b === 'self' ? p.st.hold[0] : p.bm[b]; }
function vsOf(r, k, b){ const p = P(r), m = bmNet(r, b); if (!p || !m || !p.st[k]) return null; return (p.st[k][0] / m - 1) * 100; }
function ctlHtml(withDate){ return `<div class="chips"><span class="lbl">Zeitraum</span>${PER.map(([k, l]) => `<button class="chip${per === k ? ' on' : ''}" data-per="${k}">${l}</button>`).join('')}${withDate ? `<input type="date" class="pdate" id="cdate" value="${CUSTOM ? new Date(CUSTOM * 864e5).toISOString().slice(0, 10) : ''}">` : ''}</div>
  <div class="chips"><span class="lbl">Messlatte</span>${Object.entries(BM).map(([k, l]) => `<button class="chip${bmk === k ? ' on' : ''}" data-bm="${k}">${l}</button>`).join('')}</div>`; }
const rkRow = (r, i) => `<div class="rk"><span>${i + 1}</span><b style="text-align:left">${esc(SN[r.k])}</b><span class="bar"><em style="width:${Math.round(r.w / r.n * 100)}%"></em></span><span class="w">${r.w}/${r.n}</span><b>${pc(r.med)}</b></div>`;
function renderHome(){ $('ctl').innerHTML = ctlHtml(false);
  const rows = D.rows, perL = PER.find(x => x[0] === per)[1];
  const R = ORDER.map(k => { if (k === 'hold' && bmk === 'self') return null; const v = rows.map(r => vsOf(r, k, bmk)).filter(x => x != null); if (!v.length) return null; const s = v.slice().sort((a, b) => a - b);
    return {k, w: v.filter(x => x > 0).length, n: v.length, med: s[s.length >> 1]}; }).filter(Boolean).sort((a, b) => b.w / b.n - a.w / a.n || b.med - a.med);
  $('rank').innerHTML = `<div style="display:flex;justify-content:space-between;gap:8px;align-items:baseline"><b style="font-size:17px">Welche Strategie läuft am besten?</b><small class="mut">${R[0] ? R[0].n : 0} Werte · ${perL}</small></div>
    <small class="mut">gegen ${BM[bmk]} · nach Steuern</small><div style="margin-top:8px">${R.slice(0, 8).map(rkRow).join('')}</div>${R.length > 8 ? `<details class="rmore"><summary>alle ${R.length} Strategien</summary>${R.slice(8).map((r, i) => rkRow(r, i + 8)).join('')}</details>` : ''}
    <small class="mut">Balken = bei wie vielen Werten die Strategie die Messlatte geschlagen hat · Zahl = typischer Vorsprung (Median). Nur heutige Werte – frühere Pleiten fehlen, das schönt etwas.</small>
    <div class="hint">Tipp: Mit Messlatte „Aktie selbst halten“ siehst du, ob eine Regel das bloße Halten schlägt. Mit „MSCI World“, ob sich die Auswahl der Aktie samt Regel gegenüber einem breiten ETF lohnt.</div>`;
  const q = query.toLowerCase(), match = r => !q || [r.n, r.isin, r.wkn, r.sym].some(x => String(x || '').toLowerCase().includes(q));
  const grp = r => r.w ? 'Wunschliste' : r.art === 'E' || r.art === 'G' ? 'ETFs und Gold' : r.isin.startsWith('DE') ? 'Deutschland' : r.isin.startsWith('US') ? 'USA' : 'Europa';
  const rowH = r => { const best = ORDER.filter(k => !(k === 'hold' && bmk === 'self')).map(k => [k, vsOf(r, k, bmk)]).filter(x => x[1] != null).sort((a, b) => b[1] - a[1])[0];
    return `<div class="row" data-id="${r.id}"><button class="star${favs.has(r.id) ? ' on' : ''}" data-fav="${r.id}" aria-label="Favorit">★</button><div class="nm"><b>${esc(r.n)}</b><small>${esc(r.sym)}${r.isin ? ' · ' + esc(r.isin) : ''}${r.wkn ? ' · WKN ' + esc(r.wkn) : ''}</small>
      ${best ? `<div><small>Beste: ${esc(SN[best[0]])} <b class="${best[1] >= 0 ? 'up' : 'dn'}">${pc(best[1])}</b></small></div>` : '<div><small class="mut">zu kurze Historie für diesen Zeitraum</small></div>'}</div>
      <div class="rt"><b>${fmtE(r.p)}</b><small class="${r.ch >= 0 ? 'up' : 'dn'}">${pc1(r.ch)}</small></div></div>`; };
  const L = rows.filter(match), fav = L.filter(r => favs.has(r.id)), groups = {};
  L.filter(r => !favs.has(r.id)).forEach(r => (groups[grp(r)] = groups[grp(r)] || []).push(r));
  $('list').innerHTML = (fav.length ? `<h2>★ Favoriten</h2>${fav.map(rowH).join('')}` : '') + ['Wunschliste', 'Deutschland', 'USA', 'Europa', 'ETFs und Gold'].filter(g => groups[g]).map(g => `<h2>${g}</h2>${groups[g].map(rowH).join('')}`).join('') +
    (L.length ? '' : `<div class="card note">Nichts gefunden. Fehlt ein Wert? Unten auf die Wunschliste setzen.</div>`);
  const edit = D.repo ? `https://github.com/${D.repo}/edit/main/wunsch.txt` : '';
  $('wishc').innerHTML = `<b>Wert fehlt?</b><p class="note">Trag die ISIN, WKN oder das Kürzel in die Datei <b>wunsch.txt</b> im Repo ein (eine Zeile je Wert). Ab dem nächsten Lauf ist er dabei.${edit ? ` <a href="${edit}" target="_blank" rel="noopener">wunsch.txt bearbeiten ↗</a>` : ''}</p>${D.wish && D.wish.length ? `<p class="note">Letzter Lauf: ${D.wish.map(esc).join(' · ')}</p>` : ''}`;
  $('foot').innerHTML = `Kurse: Yahoo Finance (Ersatz Stooq), in Euro umgerechnet, dividendenbereinigt. Zins aufs Bargeld: ${esc(D.rfsrc)}. Steuer: Abgeltungsteuer ${String(D.tax.rate * 100).replace('.', ',')} %, Sparerpauschbetrag ${D.tax.free} €, Verlustvortrag, ETFs mit 30 % Teilfreistellung. Gebühr ${D.tax.fee * 100} % je Trade.<br>Keine Anlageberatung. Version __VER__`; }
document.addEventListener('click', e => { const f = e.target.closest('[data-fav]'); if (f) { e.stopPropagation(); const k = f.dataset.fav; favs.has(k) ? favs.delete(k) : favs.add(k); store('favs', JSON.stringify([...favs])); renderHome(); if (CUR) detHead(); return; }
  const p = e.target.closest('[data-per]'); if (p) { per = p.dataset.per; CUSTOM = null; store('per', per); renderHome(); if (CUR) detRender(); return; }
  const b = e.target.closest('[data-bm]'); if (b) { bmk = b.dataset.bm; store('bm', bmk); renderHome(); if (CUR) detRender(); return; }
  const r = e.target.closest('.row'); if (r) { location.hash = r.dataset.id; } });
$('q').addEventListener('input', e => { query = e.target.value.trim(); renderHome(); });
// ---------------- Strategien und Ausführung (gleich wie im Server)
function sma(c, n){ const o = new Array(c.length).fill(null); let s = 0; for (let j = 0; j < c.length; j++) { s += c[j]; if (j >= n) s -= c[j - n]; if (j >= n - 1) o[j] = s / n; } return o; }
const monOf = d => { const x = new Date(d * 864e5); return x.getUTCFullYear() * 12 + x.getUTCMonth(); };
function weights2(k, c, t, i0, bm){ const n = c.length, e = new Array(n).fill(1), mon = t.map(monOf), newm = j => j === 0 || mon[j] !== mon[j - 1];
  if (k === 'dca') { for (let j = 0; j < n; j++) e[j] = j < i0 ? 1 : Math.min(1, (mon[j] - mon[i0] + 1) / 24); return e; }
  if (k === 'dip') { let lvl = 0.5; for (let j = 0; j < n; j++) { let hi = 0; for (let q = Math.max(0, j - 251); q <= j; q++) if (c[q] > hi) hi = c[q]; const dd = c[j] / hi - 1;
      if (j < i0) { e[j] = 0.5; continue; } if (dd <= -0.2) lvl = Math.max(lvl, 1); else if (dd <= -0.1) lvl = Math.max(lvl, 0.75); else if (dd >= -0.005) lvl = 0.5; e[j] = lvl; } return e; }
  if (k === 'season') return mon.map(m => { const x = ((m % 12) + 12) % 12; return x >= 10 || x <= 3 ? 1 : 0; });
  if (k === 'sma10m') { const ma = sma(c, 210); let cur = 1; for (let j = 0; j < n; j++) { if (newm(j) && ma[j] != null) cur = c[j] > ma[j] ? 1 : 0; e[j] = cur; } return e; }
  if (k === 'dualmom') { let cur = 1; for (let j = 0; j < n; j++) { if (newm(j) && j >= 252) { const r = c[j] / c[j - 252] - 1, rb = bm && bm[j] && bm[j - 252] ? bm[j] / bm[j - 252] - 1 : null; cur = r > 0 && (rb == null || r > rb) ? 1 : 0; } e[j] = cur; } return e; }
  if (k === 'relstr') { if (!bm) return e; const rat = c.map((x, j) => bm[j] ? x / bm[j] : null); let s = 0, cnt = 0; const q = [];
    for (let j = 0; j < n; j++) { q.push(rat[j]); if (rat[j] != null) { s += rat[j]; cnt++; } if (q.length > 200) { const o = q.shift(); if (o != null) { s -= o; cnt--; } }
      const ma = q.length === 200 && cnt === 200 ? s / 200 : null; e[j] = ma == null || rat[j] == null ? 1 : rat[j] > ma ? 1 : 0; } return e; }
  if (k === 'hi52') { const m = sma(c, 200); let st = 0; for (let j = 0; j < n; j++) { let hi = -Infinity; if (j >= 252) for (let q = j - 252; q < j; q++) if (c[q] > hi) hi = c[q];
      if (j >= 252 && c[j] >= hi) st = 1; else if (st && m[j] != null && c[j] < m[j]) st = 0; e[j] = st; } return e; }
  if (k === 'gcross') { const a = sma(c, 50), b = sma(c, 200); let st = 1; for (let j = 0; j < n; j++) { if (b[j] != null) { if (a[j] > b[j] * 1.02) st = 1; else if (a[j] < b[j] * 0.98) st = 0; } e[j] = st; } return e; }
  if (k === 'pullback') { const m = sma(c, 200), m5 = sma(c, 5); let st = 0, held = 0; for (let j = 0; j < n; j++) { if (st) { held++; if (held >= 5 || c[j] > m5[j]) st = 0; }
      else if (j >= 3 && m[j] != null && c[j] > m[j] && c[j] < c[j - 1] && c[j - 1] < c[j - 2] && c[j - 2] < c[j - 3]) { st = 1; held = 0; } e[j] = st; } return e; }
  if (k === 'voltgt') { const lr = c.map((x, j) => j ? Math.log(x / c[j - 1]) : 0); for (let j = 21; j < n; j++) { let s = 0, q = 0; for (let i = j - 19; i <= j; i++) { s += lr[i]; q += lr[i] * lr[i]; }
      const v = Math.sqrt(Math.max(0, q / 20 - (s / 20) ** 2)) * Math.sqrt(252) * 100; e[j] = Math.min(1, 15 / Math.max(1, v)); } return e; }
  return e; }
function weights(k, c, t, i0, bm){ if (D.strats[k] && !['hold', 'sma200', 'tilt', 'sma200t', 'trend3', 'mom12'].includes(k)) return weights2(k, c, t, i0 || 0, bm);
  const n = c.length, e = new Array(n).fill(1); if (k === 'hold') return e; const m = sma(c, 200);
  if (k === 'sma200') return e.map((_, j) => m[j] == null ? 1 : c[j] > m[j] ? 1 : 0);
  if (k === 'tilt') return e.map((_, j) => m[j] == null ? 1 : c[j] > m[j] ? 1 : 0.6);
  if (k === 'sma200t') { let st = 1, lock = false, pk = c[0]; for (let j = 0; j < n; j++) { if (m[j] != null) { if (c[j] > m[j] && st === 0) { st = 1; lock = false; pk = c[j]; } else if (c[j] < m[j] && st === 1) st = 0; }
      if (st) { pk = Math.max(pk, c[j]); if (c[j] < 0.75 * pk) lock = true; } e[j] = st && !lock ? 1 : 0; } return e; }
  if (k === 'trend3') { const a = sma(c, 100), b = sma(c, 150), lr = c.map((x, j) => j ? Math.log(x / c[j - 1]) : 0);
    for (let j = 0; j < n; j++) { if (b[j] == null || j < 20 || a[j - 20] == null) continue; let x = ((c[j] > a[j]) + (a[j] > a[j - 20]) + (c[j] > b[j])) / 3;
      if (j > 31) { let s = 0, q = 0; for (let i = j - 29; i <= j; i++) { s += lr[i]; q += lr[i] * lr[i]; } const v = Math.sqrt(Math.max(0, q / 30 - (s / 30) ** 2)) * Math.sqrt(252) * 100; x *= Math.min(1, 25 / Math.max(1, v)); }
      e[j] = x; } return e; }
  if (k === 'mom12') { let cur = 1; for (let j = 0; j < n; j++) { if (j >= 252 && monOf(t[j]) !== monOf(t[j - 1])) cur = c[j] > c[j - 252] ? 1 : 0; e[j] = cur; } return e; }
  return e; }
const rfAt = d => { let v = 0; for (const [x, r] of D.rf) { if (x > d) break; v = r; } return Math.max(0, v); };
function run(c, t, e, i0, tf, budget, log){ const n = c.length, RATE = D.tax.rate, FREE = D.tax.free, FEE = D.tax.fee; let cash = budget, lots = [], yG = 0, carry = 0, trades = 0, pk = budget, mdd = 0, yr = null;
  const eq = new Array(n).fill(null), tl = [], snap = new Map(), U = () => lots.reduce((a, l) => a + l[0], 0);
  for (let j = i0; j < n; j++) { const px = c[j], y = new Date(t[j] * 864e5).getUTCFullYear(); if (yr == null) yr = y;
    if (y !== yr) { const g = yG + carry; if (g < 0) carry = g; else { carry = 0; cash -= Math.max(0, g - FREE) * RATE; } yG = 0; yr = y; }
    if (j > i0 && cash > 0) cash *= 1 + rfAt(t[j]) / 100 / 252;
    const u = U(), val = cash + u * px, cur = val > 0 ? u * px / val : 0, w = e[j];
    if (Math.abs(w - cur) > 0.1 || (w === 0 && cur > 0) || (w >= 0.99 && cur < 0.9)) {
      if (w > cur) { const sp = Math.min(cash, (w - cur) * val); if (sp > 1) { lots.push([sp * (1 - FEE) / px, sp]); cash -= sp; trades++; if (log) { tl.push([j, 1, sp, px, null]); snap.set(j, [U() * px, cash]); } } }
      else { let need = (cur - w) * val / px, sp = 0, sc = 0; for (const l of lots) { if (need <= 0) break; const q = Math.min(l[0], need), part = q / l[0], pr = q * px * (1 - FEE), cs = l[1] * part; yG += (pr - cs) * tf; cash += pr; l[0] -= q; l[1] -= cs; need -= q; sp += pr; sc += cs; }
        lots = lots.filter(l => l[0] > 1e-12); trades++; if (log && sp > 1) { tl.push([j, 0, sp, px, sc > 0 ? (sp / sc - 1) * 100 : null]); snap.set(j, [U() * px, cash]); } } }
    const v2 = cash + U() * px; eq[j] = v2; pk = Math.max(pk, v2); mdd = Math.min(mdd, v2 / pk - 1); }
  const px = c[n - 1], u = U(), val = cash + u * px, g = yG + carry + lots.reduce((a, l) => a + l[0] * px - l[1], 0) * tf;
  return {eq, tl, snap, net: val - Math.max(0, g - FREE) * RATE, mdd: mdd * 100, trades, share: val > 0 ? u * px / val : 0}; }
// ---------------- Detailansicht
let CUR = null, CUSTOM = null, BMD = null, charts = [];
async function bmLoad(){ if (BMD) return BMD; try { BMD = await (await fetch('data/bm.json?v=' + encodeURIComponent(D.updated))).json(); } catch (e) { BMD = {}; } return BMD; }
async function openVal(id, keep){ const row = D.rows.find(r => r.id === id); if (!row) return; $('det').classList.add('open'); document.body.style.overflow = 'hidden';
  if (!keep || !CUR || CUR.row.id !== id) { $('det').innerHTML = '<div class="dtop"><button class="ibtn" data-back="1">‹</button><div class="t"><b>' + esc(row.n) + '</b><small>lädt …</small></div></div>';
    const d = await (await fetch('data/' + id + '.json?v=' + encodeURIComponent(D.updated))).json(); await bmLoad(); CUR = {row, t: d.t, c: d.c, W: {}}; }
  detRender(); }
function closeVal(){ $('det').classList.remove('open'); document.body.style.overflow = ''; charts.forEach(ch => { try { ch.remove(); } catch (e) {} }); charts = []; CUR = null; }
document.addEventListener('click', e => { if (e.target.closest('[data-back]')) history.back(); });
window.addEventListener('hashchange', () => { const h = decodeURIComponent(location.hash.slice(1)); if (h) openVal(h); else closeVal(); });
function startIdx(){ const t = CUR.t, n = t.length; if (CUSTOM) { const i = t.findIndex(x => x >= CUSTOM); return Math.max(0, i < 0 ? n - 2 : i); }
  if (per === 'max') return Math.min(200, n - 2); const yrs = +per, i = t.findIndex(x => x >= t[n - 1] - yrs * 365.25); return Math.max(0, i < 0 ? 0 : i); }
function bmSeries(b, i0){ const t = CUR.t, c = CUR.c, n = t.length;
  if (b === 'self') return c.slice(); if (b === 'p8') return t.map(x => 1.08 ** ((x - t[i0]) / 365.25));
  const S = BMD && BMD[b]; if (!S) return null; const m = new Map(S.t.map((x, i) => [x, S.c[i]])); let last = null; const out = t.map(x => { if (m.has(x)) last = m.get(x); return last; });
  return out[i0] == null ? null : out; }
function bmNetLive(b, i0, budget){ const t = CUR.t, n = t.length;
  if (b === 'self') return run(CUR.c, t, CUR.W.hold || (CUR.W.hold = weights('hold', CUR.c, t, 0, null)), i0, CUR.row.tf, budget).net;
  if (b === 'p8') { const m = 1.08 ** ((t[n - 1] - t[i0]) / 365.25); return budget * m - Math.max(0, budget * (m - 1) - D.tax.free) * D.tax.rate; }
  const S = BMD && BMD[b]; if (!S) return null; const a = S.t.findIndex(x => x >= t[i0]); if (a < 0 || S.t[a] - t[i0] > 10) return null;
  return run(S.c, S.t, new Array(S.c.length).fill(1), a, 0.7, budget).net; }
function detHead(){ const r = CUR.row; const top = $('dtop'); if (!top) return;
  top.innerHTML = `<button class="ibtn" data-back="1">‹</button><div class="t"><b>${esc(r.n)}</b><small>${esc(r.sym)}${r.isin ? ' · ' + esc(r.isin) : ''}${r.wkn ? ' · WKN ' + esc(r.wkn) : ''}</small></div><button class="star${favs.has(r.id) ? ' on' : ''}" data-fav="${r.id}" style="font-size:24px">★</button>`; }
function detRender(){ const r = CUR.row, t = CUR.t, c = CUR.c, n = t.length, i0 = startIdx(), budget = 10000;
  if (!CUR.bma) { const S = BMD && BMD.msci; if (S) { const m = new Map(S.t.map((x, i) => [x, S.c[i]])); let last = 0; CUR.bma = t.map(x => { if (m.has(x)) last = m.get(x); return last; }); } else CUR.bma = null; }
  ORDER.forEach(k => { if (START_DEP.has(k) || !CUR.W[k]) CUR.W[k] = weights(k, c, t, i0, CUR.bma); });
  const res = SLOTS.map(s => s.on ? run(c, t, CUR.W[s.k], i0, r.tf, budget, true) : null), bmN = bmNetLive(bmk, i0, budget), bmS = bmSeries(bmk, i0);
  const main = SLOTS.findIndex((s, q) => s.on && res[q] && s.k !== 'hold');
  $('det').innerHTML = `<div class="dtop" id="dtop"></div><div class="wrap">
    <div class="card"><div class="big">${fmtE(c[n - 1])}</div><span class="${r.ch >= 0 ? 'up' : 'dn'}">${pc1(r.ch)} heute</span> <span class="mut">· seit ${dstr(t[i0])}: <b class="${c[n - 1] >= c[i0] ? 'up' : 'dn'}">${pc((c[n - 1] / c[i0] - 1) * 100)}</b></span>
      <div class="ctl">${ctlHtml(true)}</div></div>
    <div class="chips" id="sbar"><button class="chip${showArr ? ' on' : ''}" data-arr="1">⇅ Pfeile</button>${SLOTS.map((s, q) => `<button class="chip sl${s.on ? ' on' : ''}" data-sl="${q}" style="--c:${SCOL[q]}"><i></i>${esc(SN[s.k])}</button>`).join('')}</div>
    <div class="chartbox"><div id="pc"><div class="layer" id="arl"></div></div><div class="vlab">Vorsprung gegen ${esc(BM[bmk])} (vor Steuer auf offene Gewinne)</div><div id="vc"></div><div id="tinfo" class="mut">Tipp auf einen Pfeil zeigt den Trade.</div></div>
    <h2>Deine Simulationen</h2><p class="note">Start ${dstr(t[i0])} mit 10.000 € · nach Steuern · gegen ${esc(BM[bmk])}${bmN == null ? ' (für diesen Zeitraum keine Daten – Vergleich mit dem Halten der Aktie)' : ''}</p>
    <div class="slots">${SLOTS.map((s, q) => { const x = res[q], ref = bmN == null ? res[SLOTS.findIndex(z => z.k === 'hold')]?.net ?? run(c, t, CUR.W.hold, i0, r.tf, budget).net : bmN, vs = x ? (x.net / ref - 1) * 100 : null;
      return `<div class="slot${s.on ? '' : ' off'}" style="--c:${SCOL[q]}"><div class="sh"><i style="width:10px;height:10px;border-radius:50%;background:${SCOL[q]}"></i><b>Platz ${q + 1}${q === main ? ' · mit Pfeilen' : ''}</b><label class="sw"><input type="checkbox" data-son="${q}"${s.on ? ' checked' : ''}><span></span></label></div>
        <select data-ssel="${q}">${ORDER.map(k => `<option value="${k}"${k === s.k ? ' selected' : ''}>${esc(SN[k])}</option>`).join('')}</select>
        ${x ? `<div class="sv"><div><small>Wert heute</small><b>${fmtE(x.net)}</b></div><div><small>gegen Messlatte</small><b class="${vs >= 0 ? 'up' : 'dn'}">${pc(vs)}</b></div><div><small>max. Rückgang</small><b>${pc(x.mdd)}</b></div><div><small>jetzt investiert</small><b>${Math.round(x.share * 100)} %</b></div></div>` : ''}
        <p class="note">${esc(STXT[s.k] || '')}${x ? ` · ${x.trades} Trades` : ''}</p></div>`; }).join('')}</div>
    <p style="text-align:right"><button class="chip" data-sdef="1">↺ Standard</button></p>
    ${main >= 0 ? `<h2>Trades von ${esc(SN[SLOTS[main].k])}</h2><div class="card tw"><table><tr><th>Datum</th><th></th><th class="v">Betrag</th><th class="v">Kurs</th><th class="v">Ergebnis</th><th class="v">danach investiert</th></tr>${res[main].tl.slice(-30).reverse().map(([j, b, a, px, ret]) => { const sn = res[main].snap.get(j), tot = sn ? sn[0] + sn[1] : 0;
      return `<tr><td>${dstr(t[j])}</td><td class="${b ? 'up' : 'dn'}">${b ? 'Kauf' : 'Verkauf'}</td><td class="v">${fmtE(a)}</td><td class="v">${fmtE(px)}</td><td class="v ${ret == null ? '' : ret >= 0 ? 'up' : 'dn'}">${ret == null ? '–' : pc(ret)}</td><td class="v">${tot > 0 ? Math.round(sn[0] / tot * 100) + ' %' : '–'}</td></tr>`; }).join('') || '<tr><td colspan="6">keine Trades</td></tr>'}</table></div>` : ''}
    <p class="note">Kurse in Euro, dividendenbereinigt (Dividenden reinvestiert, ihre Steuer nicht abgezogen). Signale zum Tagesschluss. Bargeld verzinst mit ${esc(D.rfsrc)}. ${r.art === 'E' ? 'ETF: 30 % Teilfreistellung.' : ''} Keine Anlageberatung.</p></div>`;
  detHead(); drawCharts(res, i0, bmS, main); }
function drawCharts(res, i0, bmS, main){ charts.forEach(ch => { try { ch.remove(); } catch (e) {} }); charts = []; const L = window.LightweightCharts; if (!L) return;
  const t = CUR.t, c = CUR.c, n = t.length, cs = getComputedStyle(document.documentElement), txt = cs.getPropertyValue('--mut').trim(), grid = cs.getPropertyValue('--line').trim(), budget = 10000;
  const opt = h => ({height: h, autoSize: true, layout: {background: {type: 'solid', color: 'transparent'}, textColor: txt, fontFamily: 'Inter, sans-serif', fontSize: 11}, grid: {vertLines: {visible: false}, horzLines: {color: grid}},
    rightPriceScale: {borderVisible: false, minimumWidth: 70}, timeScale: {borderVisible: false}, crosshair: {mode: 0}, localization: {locale: 'de-DE'}});
  const pc_ = L.createChart($('pc'), opt(300)), vc = L.createChart($('vc'), opt(150)); charts = [pc_, vc]; const T = j => t[j] * 86400;
  const ps = pc_.addAreaSeries({lineColor: txt, lineWidth: 1.5, topColor: 'rgba(110,107,255,.12)', bottomColor: 'rgba(110,107,255,0)', priceLineVisible: false, title: ''});
  ps.setData(t.map((x, j) => ({time: T(j), value: c[j]})));
  if (bmS && bmk !== 'self') { const s = pc_.addLineSeries({color: '#94a3b8', lineWidth: 1, lineStyle: 2, priceLineVisible: false, title: BM[bmk]}); s.setData(t.map((x, j) => j < i0 || bmS[j] == null ? {time: T(j)} : {time: T(j), value: bmS[j] / bmS[i0] * c[i0]})); }
  SLOTS.forEach((sl, q) => { const r = res[q]; if (!r || sl.k === 'hold') return; const s = pc_.addLineSeries({color: SCOL[q], lineWidth: q === main ? 2 : 1.5, priceLineVisible: false, title: SN[sl.k].split(' ')[0]});
    s.setData(t.map((x, j) => r.eq[j] == null ? {time: T(j)} : {time: T(j), value: r.eq[j] / budget * c[i0]}));
    if (bmS) { const v = vc.addLineSeries({color: SCOL[q], lineWidth: q === main ? 2 : 1.5, priceLineVisible: false, priceFormat: {type: 'custom', formatter: x => pc(x), minMove: 0.01}});
      v.setData(t.map((x, j) => r.eq[j] == null || bmS[j] == null ? {time: T(j)} : {time: T(j), value: ((r.eq[j] / budget) / (bmS[j] / bmS[i0]) - 1) * 100})); if (q === main) v.createPriceLine({price: 0, color: grid, lineWidth: 1, lineStyle: 2, axisLabelVisible: false}); } });
  const mk = [], arr = []; let lastSell = null;
  if (main >= 0) res[main].tl.forEach(([j, b, a, px, ret]) => { const sn = res[main].snap.get(j), tot = sn ? sn[0] + sn[1] : 0, sh = tot > 0 ? Math.round(sn[0] / tot * 100) : null;
    const l1 = b ? 'K' + (lastSell ? ' ' + pc((px / lastSell - 1) * 100) : '') : 'V' + (ret != null ? ' ' + pc(ret) : ''); if (!b) lastSell = px;
    mk.push({time: T(j), position: b ? 'belowBar' : 'aboveBar', color: b ? '#1fd18b' : '#ff5c7a', shape: b ? 'arrowUp' : 'arrowDown', size: 0.8}); arr.push({j, b, l1, l2: sh == null ? '' : sh + ' % investiert', p: ret != null && ret >= 0, a, px, ret, sn}); });
  ps.setMarkers(showArr ? mk : []); CUR.arr = arr;
  const sync = (a, b) => a.timeScale().subscribeVisibleLogicalRangeChange(r => { if (r && !sync.busy) { sync.busy = true; b.timeScale().setVisibleLogicalRange(r); sync.busy = false; } labels(); });
  sync(pc_, vc); sync(vc, pc_);
  pc_.timeScale().setVisibleLogicalRange({from: Math.max(0, i0 - 5), to: n + 2});
  pc_.subscribeClick(p => { if (!p || p.time == null) return; const d = Math.round(p.time / 86400); let best = null; arr.forEach(x => { const dd = Math.abs(t[x.j] - d); if (dd <= 4 && (!best || dd < best.dd)) best = Object.assign({dd}, x); });
    $('tinfo').innerHTML = best ? `${dstr(t[best.j])}: <b class="${best.b ? 'up' : 'dn'}">${best.b ? 'Kauf' : 'Verkauf'} ${fmtE(best.a)} zu ${fmtE(best.px)}</b>${best.ret != null ? ` · Ergebnis <b class="${best.ret >= 0 ? 'up' : 'dn'}">${pc(best.ret)}</b>` : ''}${best.sn ? ` · danach ${fmtE(best.sn[0])} investiert + ${fmtE(best.sn[1])} Bargeld` : ''}` : `${dstr(d)}: Kurs ${fmtE(c[Math.max(0, t.findIndex(x => x >= d))])}`; });
  function labels(){ const Lr = $('arl'); if (!Lr) return; Lr.innerHTML = ''; if (!showArr) return; const ts = pc_.timeScale(), W = Lr.clientWidth, H = Lr.clientHeight, placed = [], out = [];
    arr.map(a => { const x = ts.timeToCoordinate(T(a.j)), y = ps.priceToCoordinate(c[a.j]); if (x == null || y == null || !isFinite(x) || !isFinite(y) || x < 0 || x > W - 70) return null; const w = Math.max(a.l1.length * 6.4, a.l2.length * 5.6) + 10; return Object.assign({x, y, w, h: 28}, a); })
      .filter(Boolean).sort((p, q) => p.x - q.x).forEach(a => { let ok = null; for (let lv = 0; lv < 4 && !ok; lv++) { const off = 18 + lv * 32, y1 = a.b ? a.y + off : a.y - off - a.h, x1 = Math.max(0, Math.min(W - 70 - a.w, a.x - a.w / 2)), bx = {x1, x2: x1 + a.w, y1, y2: y1 + a.h};
          if (bx.y1 < 0 || bx.y2 > H - 24) continue; if (!placed.some(p => bx.x1 < p.x2 && bx.x2 > p.x1 && bx.y1 < p.y2 && bx.y2 > p.y1)) ok = bx; }
        if (!ok) return; placed.push(ok); out.push(`<div class="arl ${a.b ? 'b' : a.p ? 's p' : 's'}" style="left:${ok.x1 | 0}px;top:${ok.y1 | 0}px;width:${a.w | 0}px"><b>${esc(a.l1)}</b><span>${esc(a.l2)}</span></div>`); });
    Lr.innerHTML = out.join(''); }
  setTimeout(labels, 60); }
document.addEventListener('click', e => { const a = e.target.closest('[data-arr]'); if (a && CUR) { showArr = !showArr; store('arr', showArr ? '1' : '0'); detRender(); return; }
  const s = e.target.closest('[data-sl]'); if (s && CUR) { const q = +s.dataset.sl; SLOTS[q].on = !SLOTS[q].on; store('slots', JSON.stringify(SLOTS)); detRender(); return; }
  if (e.target.closest('[data-sdef]') && CUR) { SLOTS = DEF5.map(k => ({k, on: true})); store('slots', JSON.stringify(SLOTS)); detRender(); } });
document.addEventListener('change', e => { const s = e.target.closest('[data-ssel]'); if (s && CUR) { SLOTS[+s.dataset.ssel] = {k: s.value, on: true}; store('slots', JSON.stringify(SLOTS)); detRender(); return; }
  const o = e.target.closest('[data-son]'); if (o && CUR) { SLOTS[+o.dataset.son].on = o.checked; store('slots', JSON.stringify(SLOTS)); detRender(); return; }
  if (e.target.id === 'cdate' && CUR) { const d = Date.parse(e.target.value); if (d) { CUSTOM = Math.floor(d / 864e5); detRender(); } } });
renderHome(); if (location.hash.length > 1) openVal(decodeURIComponent(location.hash.slice(1)));
</script></body></html>
'''

if __name__ == "__main__":
    main()
