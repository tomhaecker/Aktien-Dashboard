#!/usr/bin/env python3
# Aktien-Dashboard – Version 92 – 27.12.2026 23:51
APP_VERSION = "92 (27.12.2026 23:51)"

# ------------------------------------------------------------------ Kursarchiv (Minutenkurse) – eigener kleiner Lauf, nur Python-Bordmittel (v62/v130, v63/v131: Alpaca + schlanker Abruf)
#   Aufruf: python3 update.py --archiv <ordner>   (Steuerdatei .github/workflows/kurse.yml, einmal täglich)
#   Speichert in den Zweig „kurse“ desselben Repos. Der Lauf lädt die vorhandenen Dateien NICHT herunter (nur die Liste),
#   schreibt nur Neues und schickt es in Portionen hoch – er bleibt also schnell, egal wie groß das Archiv wird.
#   Aktien: 1-Minuten-Kerzen von Yahoo (bis 7 Tage zurück), eine Datei je Handelstag (m1/…, Spalten sym,t,o,h,l,c,v).
#           Dazu einmalig die US-Historie ab 2016 von Alpaca (a1m/SYM/JJJJ/SYM-JJJJ-MM.txt.xz, nur reguläre Handelszeit, platzsparend:
#           Zeile = Minuten seit voriger Kerze, o−voriger Schluss, h−o, l−o, c−o in Cent, Volumen; Kopfzeile „#SYM,t0,p0“). Braucht die Secrets ALPACA_KEY/ALPACA_SECRET.
#   Krypto: 1-Minuten-Kerzen von Binance (data.binance.vision, kostenlos) – BTC und ETH ab 2017, die 10 größten Coins ab Start.
#   Nur öffentliche Kurse, keine Depotdaten.
import sys as _sys
if len(_sys.argv) > 2 and _sys.argv[1] == "--itest":
    # v75/v137: Intraday-Test als eigener Prozess – braucht er zu viel Speicher oder Zeit, scheitert nur er, nicht der Kursarchiv-Lauf
    import os as _os, json as _js, gzip as _gz, lzma as _xz, time as _tm, datetime as _dt, subprocess as _sp
    _OUT = _sys.argv[2]; _REPO = _os.environ.get("GITHUB_REPOSITORY", "tomhaecker/Aktien-Dashboard"); _OWN, _RN = _REPO.split("/", 1)
    _NOW = _dt.datetime.now(_dt.timezone.utc); _HAVE = {}
    try:
        for ln in open(_os.path.join(_OUT, "..", "vorhanden.txt"), encoding="utf-8"):
            meta, _, p = ln.rstrip("\n").partition("\t"); sz = meta.split()[-1] if meta else "0"; _HAVE[p] = int(sz) if sz.isdigit() else 0
    except Exception:
        pass
    _GIT = _os.path.isdir(_os.path.join(_OUT, ".git"))
    # ---- v73/v134: Intraday-Test aus dem Kursarchiv (nur Python-Bordmittel, nur Auswertung)
    #   Regeln aus den Trading-Videos (Henrik/TTT, Chris Kmer), so mechanisch wie möglich. Orderflow (Delta, Footprint) und Gamma gibt es in den Daten nicht.
    #   Tag = New Yorker Handelstag, Handel 9:30–16:00 NY (Bitcoin: dieselben Uhrzeiten; „Vortag“ = die 24 Stunden davor).
    #   Value Area = Preisbereich mit 70 % des Vortagsvolumens, POC = Preis mit dem meisten Volumen.
    #   80-%-Regel: Eröffnung außerhalb der Value Area, dann zwei 30-Min-Schlüsse in ihr → Richtung andere Seite, Stopp hinter dem Tagesextrem.
    #   Rand-Abpraller: Eröffnung in der Value Area, 5-Min-Kerze sticht über/unter den Rand und schließt zurück → Richtung POC, Stopp hinter der Kerze.
    #   Ausbruch angenommen: zwei 30-Min-Schlüsse außerhalb → mitgehen, Stopp ein Viertel zurück in die Value Area, Ziel 2R.
    #   Rücksetzer (Chris): Wert steigt (POC und VAL höher als am Tag davor), Kurs fällt in 70,5–88,6 % des Anstiegs vom Vortagstief und das liegt unter der Value Area,
    #     5-Min-Kerze dreht dort nach oben, eine der nächsten 3 Kerzen testet höher und dreht wieder → Kauf, Stopp unter der ersten Kerze; unter 88,6 % = ungültig.
    #     Nur 9:30–11:00 und nur bei mindestens normalem Volumen (Median der letzten 20 Tage zur gleichen Uhrzeit). Spiegelbildlich nach unten.
    #   Kosten je Seite: Aktien-ETF 0,02 %, Krypto 0,05 % (Futures); Variante doppelte Kosten. Topf: 0,5 % Risiko je Trade, höchstens 4× Hebel, OHNE Steuern.
    def _itest(OUT, HAVE, GIT, aktien):
        from zoneinfo import ZoneInfo
        import statistics as _stt, glob as _gl
        NY = ZoneInfo("America/New_York"); T1 = _tm.time()
        syms = ["QQQ", "SPY"] if aktien else ["BTC", "ETH"]
        base = "a1m" if aktien else "k1m"; res = {"syms": {}, "kosten": 0.02 if aktien else 0.05}

        def load(sym):
            pre = f"{base}/{sym}/"
            if GIT:
                _sp.run(["git", "-C", OUT, "checkout", "HEAD", "--", f"{base}/{sym}"], capture_output=True)
            fs = sorted(set([p for p in HAVE if p.startswith(pre) and p.endswith((".xz", ".gz"))] +
                            [_os.path.relpath(p, OUT) for p in _gl.glob(_os.path.join(OUT, base, sym, "**", "*.*z"), recursive=True)]))
            rows = []
            for p in fs:
                full = _os.path.join(OUT, p)
                if not _os.path.exists(full): continue
                try:
                    if aktien:
                        L = _xz.decompress(open(full, "rb").read()).decode().split("\n")
                        _, t, p0 = L[0][1:].split(","); t = int(t); pc = round(float(p0) * 100)
                        for ln in L[1:]:
                            if not ln: continue
                            d, do, dh, dl, dc, v = ln.split(",")
                            t += int(d) * 60
                            o = pc + int(do); c = o + int(dc); rows.append((t, o / 100, (o + int(dh)) / 100, (o + int(dl)) / 100, c / 100, int(v))); pc = c
                    else:
                        with _gz.open(full, "rt") as f:
                            next(f)
                            for ln in f:
                                q = ln.split(",")
                                rows.append((int(q[1]), float(q[2]), float(q[3]), float(q[4]), float(q[5]), float(q[6])))
                except Exception as e:
                    res.setdefault("fehler", []).append(f"{p}: {str(e)[:60]}")
            rows.sort(); out = []; last = -1
            for r in rows:
                if r[0] != last: out.append(r); last = r[0]
            return out

        def days_of(rows):
            # je NY-Handelstag: Vortagsprofil-Kerzen und Tageskerzen 9:30–16:00
            D = {}; order = []
            for r in rows:
                ny = _dt.datetime.fromtimestamp(r[0], NY); mins = ny.hour * 60 + ny.minute; dd = ny.date()
                if 570 <= mins < 960:
                    if dd not in D: D[dd] = []; order.append(dd)
                    D[dd].append((mins,) + r)
            out = []
            if aktien:
                for i in range(1, len(order)):
                    out.append((order[i], [x[1:] for x in D[order[i - 1]]], D[order[i]]))
            else:
                ts = [r[0] for r in rows]; import bisect as _bs
                for dd in order:
                    bars = D[dd]; t0 = bars[0][1] - (bars[0][0] - 570) * 60
                    a = _bs.bisect_left(ts, t0 - 86400); b = _bs.bisect_left(ts, t0)
                    if b - a > 1200: out.append((dd, rows[a:b], bars))
            return out

        def vprof(bars):
            if not bars: return None
            px = bars[-1][4]; step = max(0.01, px * 0.0005); H = {}
            for b in bars:
                k = int(((b[2] + b[3] + b[4]) / 3) / step); H[k] = H.get(k, 0) + b[5]
            tot = sum(H.values())
            if tot <= 0: return None
            poc = max(H, key=H.get); lo = hi = poc; acc = H[poc]; ks = H.keys(); kmin, kmax = min(ks), max(ks)
            while acc < 0.7 * tot and (lo > kmin or hi < kmax):
                up = H.get(hi + 1, 0) if hi < kmax else -1; dn = H.get(lo - 1, 0) if lo > kmin else -1
                if up >= dn: hi += 1; acc += max(0, up)
                else: lo -= 1; acc += max(0, dn)
            return {"poc": (poc + 0.5) * step, "vah": (hi + 1) * step, "val": lo * step, "hi": max(b[2] for b in bars), "lo": min(b[3] for b in bars)}

        def agg(day, n):
            # Tageskerzen (mins,t,o,h,l,c,v) → n-Minuten-Kerzen mit Index der letzten 1-Min-Kerze
            out = []; cur = None
            for i, b in enumerate(day):
                k = (b[0] - 570) // n
                if cur is None or cur[0] != k:
                    if cur: out.append(cur)
                    cur = [k, b[2], b[3], b[4], b[5], b[6], i, b[0]]
                else:
                    cur[2] = max(cur[2], b[3]); cur[3] = min(cur[3], b[4]); cur[4] = b[5]; cur[5] += b[6]; cur[6] = i
            if cur: out.append(cur)
            return out      # [k, o, h, l, c, v, idx1m, mins]

        def run_trade(day, i0, side, entry, stop, tgt, be=None):
            # ab der 1-Min-Kerze nach i0; Stopp vor Ziel, wenn beides in derselben Minute; Schluss 15:55
            risk = abs(entry - stop)
            if risk <= entry * 0.0003: return None
            for b in day[i0 + 1:]:
                if b[0] >= 955: return (side * (b[5] - entry) / risk, entry, risk, b[5])
                if (side > 0 and b[4] <= stop) or (side < 0 and b[3] >= stop): return (-1.0 if not ((side > 0 and b[2] < stop) or (side < 0 and b[2] > stop)) else side * (b[2] - entry) / risk, entry, risk, stop)
                if tgt is not None and ((side > 0 and b[3] >= tgt) or (side < 0 and b[4] <= tgt)): return (side * (tgt - entry) / risk, entry, risk, tgt)
            b = day[-1]; return (side * (b[5] - entry) / risk, entry, risk, b[5])

        def strat(days):
            T = {k: [] for k in ("r80", "rand", "aus", "rs15", "rshi", "rsoh", "rsnv")}
            vols = {}; prevprof = None
            for dd, prof, day in days:
                P = vprof(prof)
                if not P or len(day) < 200: prevprof = P; continue
                b5 = agg(day, 5); b30 = agg(day, 30); op = day[0][2]; vah, val, poc = P["vah"], P["val"], P["poc"]
                # Volumen-Median je 5-Min-Platz der letzten 20 Tage
                vmed = {}
                for c in b5:
                    h = vols.setdefault(c[0], []); vmed[c[0]] = _stt.median(h[-20:]) if len(h) >= 10 else None
                # 80-%-Regel
                if op > vah or op < val:
                    side = -1 if op > vah else 1; ins = 0
                    for c in b30:
                        if c[7] >= 840: break
                        ins = ins + 1 if val <= c[4] <= vah else 0
                        if ins == 2:
                            ext = max(x[3] for x in day[:c[6] + 1]) if side < 0 else min(x[4] for x in day[:c[6] + 1])
                            r = run_trade(day, c[6], side, c[4], ext + side * -1 * c[4] * 0.0002, val if side < 0 else vah)
                            if r: T["r80"].append((dd,) + r)
                            break
                else:
                    done = set()
                    for c in b5:
                        if c[7] >= 840: break
                        for side, cond in ((-1, c[2] > vah and c[4] < vah), (1, c[3] < val and c[4] > val)):
                            if cond and side not in done and (side * (poc - c[4]) > 0):
                                done.add(side); st = c[2] * 1.0002 if side < 0 else c[3] * 0.9998
                                r = run_trade(day, c[6], side, c[4], st, poc)
                                if r: T["rand"].append((dd,) + r)
                # Ausbruch angenommen
                out_ = 0; od = 0
                for c in b30:
                    if c[7] >= 840: break
                    s = 1 if c[4] > vah else (-1 if c[4] < val else 0)
                    out_ = out_ + 1 if s and s == od else (1 if s else 0); od = s
                    if out_ == 2:
                        w = vah - val; st = vah - 0.25 * w if s > 0 else val + 0.25 * w
                        if s * (c[4] - st) > 0:
                            e = c[4]; r = run_trade(day, c[6], s, e, st, e + s * 2 * abs(e - st))
                            if r: T["aus"].append((dd,) + r)
                        break
                # Rücksetzer (Chris)
                if prevprof:
                    up = P["poc"] > prevprof["poc"] and P["val"] > prevprof["val"]; dn = P["poc"] < prevprof["poc"] and P["vah"] < prevprof["vah"]
                    for side in ((1,) if up else ()) + ((-1,) if dn else ()):
                        for key, need_va, use_vol in (("rs15", True, True), ("rshi", True, True), ("rsoh", True, False), ("rsnv", False, True)):
                            if side > 0:
                                L_ = P["lo"]; H_ = max(P["hi"], op); z1 = H_ - 0.705 * (H_ - L_); z2 = H_ - 0.886 * (H_ - L_)
                                if need_va and z1 > val: continue
                            else:
                                H_ = P["hi"]; L_ = min(P["lo"], op); z1 = L_ + 0.705 * (H_ - L_); z2 = L_ + 0.886 * (H_ - L_)
                                if need_va and z1 < vah: continue
                            A = None; ext = H_ if side > 0 else L_
                            for j, c in enumerate(b5):
                                if c[7] >= 660: break
                                ext = max(ext, c[2]) if side > 0 else min(ext, c[3])
                                if side > 0:
                                    if c[3] < z2: break
                                    if A is None and c[3] <= z1 and c[4] > c[1] and c[4] >= c[3] + 0.5 * (c[2] - c[3]): A = (j, c); continue
                                    ok = A and j - A[0] <= 3 and c[3] > A[1][3] and c[3] <= A[1][4] and c[4] > c[1]
                                else:
                                    if c[2] > z2: break
                                    if A is None and c[2] >= z1 and c[4] < c[1] and c[4] <= c[2] - 0.5 * (c[2] - c[3]): A = (j, c); continue
                                    ok = A and j - A[0] <= 3 and c[2] < A[1][2] and c[2] >= A[1][4] and c[4] < c[1]
                                if A and j - A[0] > 3: A = None
                                if ok:
                                    if use_vol and (vmed.get(c[0]) is None or c[5] < vmed[c[0]]): break
                                    st = A[1][3] * 0.9998 if side > 0 else A[1][2] * 1.0002; e = c[4]; rk = abs(e - st)
                                    tgt = e + side * 1.5 * rk if key != "rshi" else (ext if side * (ext - e) > rk else e + side * 1.5 * rk)
                                    r = run_trade(day, c[6], side, e, st, tgt)
                                    if r: T[key].append((dd,) + r)
                                    break
                for c in b5: vols.setdefault(c[0], []).append(c[5])
                prevprof = P
            return T

        def _cv(C):   # v87: je Tag nur ein Punkt (Chart braucht streng steigende Zeiten), höchstens ~400 Punkte
            U = {}
            for t, v in C: U[t] = v
            K = sorted(U); st = max(1, len(K) // 400); S = K[::st]
            if S[-1] != K[-1]: S.append(K[-1])
            return [[t, U[t]] for t in S]
        def _cl(C, bis):   # v92: Tageswerte ab Mitte Dezember 2026 für die Live-Mitschrift (letzter Stand davor als Anker, bis zum letzten Handelstag fortgeschrieben)
            U = dict(C); K = sorted(U); cut = (_dt.date(2026, 12, 15) - _dt.date(1970, 1, 1)).days; i = max(0, len([t for t in K if t < cut]) - 1)
            return [[t, U[t]] for t in K[i:]] + ([[bis, U[K[-1]]]] if bis > K[-1] else [])
        def evaluate(L, cost, d0, d1, risk=0.005, lev=4.0, curve=False):
            L = [x for x in L if d0 <= x[0] <= d1]
            if not L: return None
            eq = 1.0; peak = 1.0; dd = 0.0; Rn = []; C = []
            for dd_, R, e, rk, ex in L:
                c_R = (e + ex) * cost / 100 / rk; rn = R - c_R; Rn.append(rn)
                size = min(risk * eq / rk, lev * eq / e); eq += size * rk * rn
                peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
                if curve: C.append([(dd_ - _dt.date(1970, 1, 1)).days if hasattr(dd_, "year") else int(dd_), round(eq * 10000, 2)])
            yrs = max(0.25, (d1 - d0).days / 365.25); g = sum(x for x in Rn if x > 0); l_ = -sum(x for x in Rn if x < 0)
            return {"n": len(L), "py": round(len(L) / yrs, 1), "hit": round(100 * sum(1 for x in Rn if x > 0) / len(Rn)), "avgR": round(sum(Rn) / len(Rn), 3),
                    "pf": round(g / l_, 2) if l_ > 0 else None, "cagr": round((max(eq, 1e-9) ** (1 / yrs) - 1) * 100, 2), "dd": round(dd * 100, 1),
                    **({"c": _cv(C), "cl": _cl(C, (d1 - _dt.date(1970, 1, 1)).days)} if curve and C else {})}   # v87: Kurve für den Trading-Chart

        for sym in syms:
            try:
                rows = load(sym)
                if len(rows) < 50000: res["syms"][sym] = {"err": f"zu wenig Minutenkurse ({len(rows)})"}; continue
                days = days_of(rows)
                if len(days) < 120: res["syms"][sym] = {"err": f"zu wenige Tage ({len(days)})"}; continue
                T = strat(days); d0, d1 = days[0][0], days[-1][0]; mid = days[len(days) // 2][0]
                def hold(a, b):
                    A_ = [x for x in days if x[0] >= a][0][2][0][2]; B_ = [x for x in days if x[0] <= b][-1][2][-1][5]
                    return round(((B_ / A_) ** (365.25 / max(90, (b - a).days)) - 1) * 100, 2)
                o = {"von": str(d0), "bis": str(d1), "tage": len(days), "halten": {"all": hold(d0, d1), "h1": hold(d0, mid), "h2": hold(mid, d1)}, "s": {}}
                try:   # v87: Halten-Kurve (Tagesschluss, jeder 5. Tag)
                    c0 = days[0][2][-1][5]; o["hc"] = [[(x[0] - _dt.date(1970, 1, 1)).days, round(x[2][-1][5] / c0 * 10000, 2)] for x in days[::5]]
                    o["hcl"] = _cl([((x[0] - _dt.date(1970, 1, 1)).days, round(x[2][-1][5] / c0 * 10000, 2)) for x in days], (d1 - _dt.date(1970, 1, 1)).days)   # v92
                except Exception:
                    pass
                for k, L in T.items():
                    o["s"][k] = {"all": evaluate(L, res["kosten"], d0, d1, curve=True), "h1": evaluate(L, res["kosten"], d0, mid), "h2": evaluate(L, res["kosten"], mid, d1),
                                 "x2": evaluate(L, 2 * res["kosten"], d0, d1)}
                res["syms"][sym] = o; del rows, days, T
            except Exception as e:
                res["syms"][sym] = {"err": str(e)[:120]}
        res["sek"] = round(_tm.time() - T1, 1); res["stand"] = _NOW.strftime("%Y-%m-%d %H:%M UTC")
        return res

    _b = "m1" if "Aktien" in _RN else "k1m"; _os.makedirs(_os.path.join(_OUT, _b), exist_ok=True)
    _IT = _itest(_OUT, _HAVE, _GIT, "Aktien" in _RN)
    with open(_os.path.join(_OUT, _b, "itest.json"), "w") as f: _js.dump(_IT, f, ensure_ascii=False)
    raise SystemExit(0)
if len(_sys.argv) > 2 and _sys.argv[1] == "--archiv":
    import os as _os, json as _js, gzip as _gz, lzma as _xz, io as _io, time as _tm, zipfile as _zf, datetime as _dt, subprocess as _sp, urllib.request as _ur, urllib.error as _ue, urllib.parse as _up
    _T0 = _tm.time(); _OUT = _sys.argv[2]; _REPO = _os.environ.get("GITHUB_REPOSITORY", "tomhaecker/Aktien-Dashboard"); _OWN, _RN = _REPO.split("/", 1)
    _UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
    _NOW = _dt.datetime.now(_dt.timezone.utc)
    _ST = {"run": _NOW.strftime("%Y-%m-%d %H:%M UTC"), "v": APP_VERSION, "new": 0, "bytes": 0, "err": []}
    _HAVE = {}                                   # Pfad → Größe (aus „git ls-tree“, ohne Herunterladen)
    try:
        for ln in open(_os.path.join(_OUT, "..", "vorhanden.txt"), encoding="utf-8"):
            meta, _, p = ln.rstrip("\n").partition("\t")
            sz = meta.split()[-1] if meta else "0"; _HAVE[p] = int(sz) if sz.isdigit() else 0
    except Exception:
        pass
    _NEW, _DEL = [], []
    _ALP = {}
    _GIT = _os.path.isdir(_os.path.join(_OUT, ".git"))

    def _has(p):
        return p in _HAVE or _os.path.exists(_os.path.join(_OUT, p))

    def _err(m):
        if len(_ST["err"]) < 10: _ST["err"].append(str(m)[:120])

    def _flush(final=False):
        """Neue Dateien in Portionen hochladen – so geht bei einem Abbruch nichts verloren."""
        if not (_NEW or _DEL): return
        if _GIT:
            g = lambda *a: _sp.run(["git", "-C", _OUT] + list(a), capture_output=True, text=True)
            for i in range(0, len(_NEW), 500): g("add", "--", *_NEW[i:i + 500])
            for i in range(0, len(_DEL), 500): g("rm", "-q", "--cached", "--ignore-unmatch", "--", *_DEL[i:i + 500])
        for p in _NEW: _HAVE[p] = _os.path.getsize(_os.path.join(_OUT, p))
        for p in _DEL: _HAVE.pop(p, None)
        _NEW.clear(); _DEL.clear()
        if final or not _GIT: return
        try:        # v64: Zwischenstand für die Anzeige in der App (sonst erst am Ende sichtbar)
            sb = "m1" if "Aktien" in _RN else "k1m"; _os.makedirs(_os.path.join(_OUT, sb), exist_ok=True)
            snap = dict(_ST, files=sum(1 for k in _HAVE if k.endswith((".gz", ".xz"))), mb=round(sum(v for k, v in _HAVE.items() if k.endswith((".gz", ".xz"))) / 2 ** 20, 1), laeuft=1)
            if "alpaca" in _ST or _ALP: snap["alpaca"] = dict(_ALP, more=True, mb=round(sum(v for k, v in _HAVE.items() if k.startswith("a1m/")) / 2 ** 20, 1))
            with open(_os.path.join(_OUT, sb, "status.json"), "w") as f: _js.dump(snap, f, ensure_ascii=False)
            g("add", "--", f"{sb}/status.json")
        except Exception:
            pass
        r = g("commit", "-q", "-m", f"Kursarchiv {_NOW:%Y-%m-%d} (Teil)")
        if r.returncode == 0:
            r = g("push", "-q", "origin", "kurse")
            if r.returncode: _err("push: " + (r.stderr or "")[-100:])

    def _get(url, hdr=None, tries=3):
        for k in range(tries):
            try:
                with _ur.urlopen(_ur.Request(url, headers=dict(_UA, **(hdr or {}))), timeout=60) as r:
                    return r.read()
            except _ue.HTTPError as e:
                if e.code in (400, 404): return None
                if e.code in (401, 403) or k == tries - 1: raise
                if e.code == 429: _tm.sleep(30)
            except Exception:
                if k == tries - 1: raise
            _tm.sleep(2 + 3 * k)

    def _write(path, data, gz=True):
        full = _os.path.join(_OUT, path); _os.makedirs(_os.path.dirname(full), exist_ok=True)
        if gz:
            with _gz.open(full, "wb", compresslevel=9) as f: f.write(data)
        else:
            with open(full, "wb") as f: f.write(data)
        _NEW.append(path); _ST["new"] += 1; _ST["bytes"] += _os.path.getsize(full)

    def _csv(rows):
        return ("sym,t,o,h,l,c,v\n" + "".join(",".join(map(str, r)) + "\n" for r in rows)).encode()

    def _num(x):
        return ("%.6g" % x) if x is not None else ""

    _BUDGET = float(_os.environ.get("ARCHIV_MIN", "240")) * 60          # Minuten je Lauf (Alpaca-Nachholen), danach geht es am nächsten Tag weiter
    if "Aktien" in _RN:
        base = "m1"
        try:
            syms = _js.loads(_get(f"https://{_OWN.lower()}.github.io/{_RN}/data/syms.json") or b"[]")
        except Exception as e:
            syms = []; _err(f"Liste: {e}")
        SECT = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE", "XLC"]
        syms = list(dict.fromkeys(["^GSPC", "^NDX", "^GDAXI", "ES=F", "NQ=F", "GC=F", "SPY", "QQQ", "IWM", "DIA", "URTH"] + SECT + [s for s in syms if isinstance(s, str)]))
        days = {}; today = _NOW.date()
        for sym in syms:
            try:
                raw = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{_up.quote(sym)}?range=7d&interval=1m&includePrePost=false")
                if not raw: continue
                r = _js.loads(raw)["chart"]["result"][0]; ts = r.get("timestamp") or []; q = r["indicators"]["quote"][0]; off = int(r["meta"].get("gmtoffset") or 0)
                for i, t in enumerate(ts):
                    c = q["close"][i]
                    if c is None: continue
                    d = _dt.datetime.fromtimestamp(t + off, _dt.timezone.utc).date()
                    if d >= today: continue
                    days.setdefault(d, []).append((sym, t, _num(q["open"][i]), _num(q["high"][i]), _num(q["low"][i]), _num(c), int(q["volume"][i] or 0)))
            except Exception as e:
                _err(f"{sym}: {e}")
            _tm.sleep(0.25)
        for d, rows in sorted(days.items()):
            p = f"{base}/{d.year}/{d:%m}/{d}.csv.gz"
            if not _has(p): _write(p, _csv(sorted(rows, key=lambda x: (x[0], x[1]))))
        _ST["syms"] = len(syms); _flush()
        # ---- Alpaca: US-Minutenhistorie ab 2016 (einmalig, in Portionen über mehrere Läufe)
        ak, asec = _os.environ.get("ALPACA_KEY", "").strip(), _os.environ.get("ALPACA_SECRET", "").strip()
        A = _ALP; A.update({"syms": 0, "done": 0, "months": 0})
        if not (ak and asec):
            A["info"] = "keine Secrets ALPACA_KEY / ALPACA_SECRET"
        else:
            from zoneinfo import ZoneInfo
            NY = ZoneInfo("America/New_York"); H = {"APCA-API-KEY-ID": ak, "APCA-API-SECRET-KEY": asec}
            us = [s.replace("-", ".") for s in syms if s and not any(ch in s for ch in "^=.")]       # nur US-Werte (ohne Börsenendung)
            A["syms"] = len(us); last = _dt.date(today.year, today.month, 1) - _dt.timedelta(days=1)       # bis Ende Vormonat
            mon = lambda y, m: f"{y}-{m:02d}"
            allm = []
            y, m = 2016, 1
            while (y, m) <= (last.year, last.month):
                allm.append((y, m)); m += 1
                if m > 12: y, m = y + 1, 1
            feed = "sip"; npage = 0; stop = False
            for sym in us:
                fn = sym.replace(".", "-")
                if _has(f"a1m/{fn}/fertig-{mon(last.year, last.month)}"): A["done"] += 1; continue
                miss = [ym for ym in allm if not _has(f"a1m/{fn}/{ym[0]}/{fn}-{mon(*ym)}.txt.xz")]
                if not miss: A["done"] += 1; continue
                if _tm.time() - _T0 > _BUDGET: stop = True; break
                start = f"{miss[0][0]}-{miss[0][1]:02d}-01T00:00:00Z"; end = f"{last}T23:59:59Z"
                tok = None; cur = {}; complete = False

                def emit(ym):
                    rows = cur.pop(ym, None); p = f"a1m/{fn}/{ym[0]}/{fn}-{mon(*ym)}.txt.xz"
                    if not rows or _has(p): return
                    t0, p0 = rows[0][0], rows[0][1]; prev_t, prev_c = t0, round(p0 * 100); out = [f"#{fn},{t0},{p0}"]
                    for t, o, h, l, c, v in rows:
                        oc, hc, lc, cc = (round(x * 100) for x in (o, h, l, c))
                        out.append(f"{(t - prev_t) // 60},{oc - prev_c},{hc - oc},{lc - oc},{cc - oc},{v}"); prev_t, prev_c = t, cc
                    _write(p, _xz.compress(("\n".join(out) + "\n").encode(), preset=9 | _xz.PRESET_EXTREME), gz=False); A["months"] += 1
                while True:
                    if _tm.time() - _T0 > _BUDGET: stop = True; break
                    q = {"symbols": sym, "timeframe": "1Min", "start": start, "end": end, "limit": 10000, "adjustment": "split", "feed": feed}
                    if tok: q["page_token"] = tok
                    try:
                        raw = _get("https://data.alpaca.markets/v2/stocks/bars?" + _up.urlencode(q), H)
                    except _ue.HTTPError as e:
                        if e.code == 403 and feed == "sip": feed = "iex"; _err("Alpaca: SIP nicht erlaubt, nehme IEX"); continue
                        _err(f"Alpaca {sym}: HTTP {e.code}"); break
                    except Exception as e:
                        _err(f"Alpaca {sym}: {e}"); break
                    npage += 1; _tm.sleep(0.32)                                  # unter 200 Abrufen pro Minute bleiben
                    if not raw: complete = True; break
                    j = _js.loads(raw); bars = (j.get("bars") or {}).get(sym) or []
                    for b in bars:
                        t = int(_dt.datetime.fromisoformat(b["t"].replace("Z", "+00:00")).timestamp()); ny = _dt.datetime.fromtimestamp(t, NY)
                        if not ((ny.hour, ny.minute) >= (9, 30) and ny.hour < 16): continue          # nur reguläre Handelszeit
                        ym = (ny.year, ny.month)
                        for old in [k for k in cur if k < ym]: emit(old)
                        cur.setdefault(ym, []).append((t, b["o"], b["h"], b["l"], b["c"], int(b.get("v") or 0)))
                    tok = j.get("next_page_token")
                    if not tok:
                        for k in sorted(cur): emit(k)
                        complete = True; break
                if complete:      # Merker: dieser Wert ist bis Ende Vormonat vollständig (auch wenn es ihn früher noch nicht gab)
                    _write(f"a1m/{fn}/fertig-{mon(last.year, last.month)}", b"", gz=False); A["done"] += 1
                if len(_NEW) >= 200: _flush()
                if stop: break
            A["pages"] = npage; A["feed"] = feed; A["more"] = stop
        _ST["alpaca"] = A
        # ---- v74: 5-Minuten-Kerzen für den Chart der App (a5m/SYM/JJJJ/SYM-JJJJ-MM.csv.gz, Spalten t,o,h,l,c,v) – aus den Alpaca-Monaten,
        #      gzip statt xz, damit der Browser sie ohne Zusatzbaustein entpacken kann. Nur fehlende Monate, mit Zeitlimit.
        try:
            T5 = _tm.time(); a5 = 0; lim = float(_os.environ.get("A5M_MIN", "25")) * 60
            src = sorted(p for p in list(_HAVE) + _NEW if p.startswith("a1m/") and p.endswith(".txt.xz"))
            todo = [p for p in src if not _has("a5m/" + p[4:-7] + ".csv.gz")]
            bysym = {}
            for p in todo: bysym.setdefault(p.split("/")[1], []).append(p)
            for sym_, L in bysym.items():
                if _tm.time() - T5 > lim or _tm.time() - _T0 > _BUDGET + 20 * 60: break
                if _GIT: _sp.run(["git", "-C", _OUT, "checkout", "HEAD", "--"] + [p for p in L if not _os.path.exists(_os.path.join(_OUT, p))], capture_output=True)
                for p in L:
                    full = _os.path.join(_OUT, p)
                    if not _os.path.exists(full): continue
                    try:
                        Ls = _xz.decompress(open(full, "rb").read()).decode().split("\n"); _, t, p0 = Ls[0][1:].split(","); t = int(t); pc = round(float(p0) * 100)
                        bars = {}
                        for ln in Ls[1:]:
                            if not ln: continue
                            d_, do, dh, dl, dc, v = ln.split(","); t += int(d_) * 60
                            o = pc + int(do); c = o + int(dc); h = o + int(dh); l = o + int(dl); pc = c; k = t - t % 300
                            b = bars.get(k)
                            if b is None: bars[k] = [o, h, l, c, int(v)]
                            else: b[1] = max(b[1], h); b[2] = min(b[2], l); b[3] = c; b[4] += int(v)
                        rows = "t,o,h,l,c,v\n" + "".join(f"{k},{b[0] / 100:g},{b[1] / 100:g},{b[2] / 100:g},{b[3] / 100:g},{b[4]}\n" for k, b in sorted(bars.items()))
                        _write("a5m/" + p[4:-7] + ".csv.gz", rows.encode()); a5 += 1
                    except Exception as e:
                        _err(f"a5m {p}: {str(e)[:60]}")
                if len(_NEW) >= 200: _flush()
            _ST["a5m"] = {"neu": a5, "offen": max(0, len(todo) - a5)}
        except Exception as e:
            _err(f"a5m: {str(e)[:80]}")
    else:
        base = "k1m"; BACK = ["BTCUSDT", "ETHUSDT"]
        TOP = BACK + ["SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "TRXUSDT"]
        V = "https://data.binance.vision/data/spot"; cap = 150 * 2 ** 20; now = _NOW.date()

        def conv(blob, sym):
            z = _zf.ZipFile(_io.BytesIO(blob)); rows = []
            for ln in z.read(z.namelist()[0]).decode().splitlines():
                p = ln.split(",")
                if len(p) < 6 or not p[0][:1].isdigit(): continue
                t = int(p[0]); t = t // 1000000 if t > 10 ** 14 else t // 1000      # ab 2025 Mikrosekunden
                rows.append((sym[:-4], t) + tuple((x.rstrip("0").rstrip(".") if "." in x else x) for x in p[1:6]))
            return _csv(rows)
        first = None
        try:
            first = _js.load(open(_os.path.join(_OUT, base, "status.json"))).get("first")
        except Exception:
            pass
        first = first or f"{now:%Y-%m}"; _ST["first"] = first
        months = []
        y, m = 2017, 8
        while (y, m) < (now.year, now.month):
            months.append(f"{y}-{m:02d}"); m += 1
            if m > 12: y, m = y + 1, 1
        for sym in TOP:
            s3 = sym[:-4]
            if _ST["bytes"] > cap: break
            for mo in months:
                if sym not in BACK and mo < first[:7]: continue
                p = f"{base}/{s3}/{mo[:4]}/{s3}-{mo}.csv.gz"
                if _has(p) or _ST["bytes"] > cap: continue
                try:
                    blob = _get(f"{V}/monthly/klines/{sym}/1m/{sym}-1m-{mo}.zip")
                    if not blob: continue
                    _write(p, conv(blob, sym))
                    for q in [k for k in list(_HAVE) + _NEW if k.startswith(f"{base}/{s3}/tage/{s3}-{mo}-")]:     # Tagesdateien dieses Monats sind jetzt doppelt
                        if q in _NEW: _NEW.remove(q); _os.remove(_os.path.join(_OUT, q))
                        else: _DEL.append(q)
                except Exception as e:
                    _err(f"{sym} {mo}: {e}")
            d = now.replace(day=1)
            while d < now and _ST["bytes"] <= cap:
                p = f"{base}/{s3}/tage/{s3}-{d}.csv.gz"
                if not _has(p) and not _has(f"{base}/{s3}/{d.year}/{s3}-{d:%Y-%m}.csv.gz"):
                    try:
                        blob = _get(f"{V}/daily/klines/{sym}/1m/{sym}-1m-{d}.zip")
                        if blob: _write(p, conv(blob, sym))
                    except Exception as e:
                        _err(f"{sym} {d}: {e}")
                d += _dt.timedelta(days=1)
            if len(_NEW) >= 100: _flush()
        _ST["more"] = _ST["bytes"] > cap
    try:      # v75/v137: Intraday-Test einmal am Tag, als eigener Prozess (Speicher/Zeit begrenzt)
        _b = "m1" if "Aktien" in _RN else "k1m"; _itp = _os.path.join(_OUT, _b, "itest.json"); _skip = False
        try:
            _old = _js.load(open(_itp)) if _os.path.exists(_itp) else None
            _skip = bool(_old and str(_old.get("stand", ""))[:10] == _NOW.strftime("%Y-%m-%d"))
        except Exception:
            _old = None
        if _GIT and not _os.path.exists(_itp):
            _sp.run(["git", "-C", _OUT, "checkout", "HEAD", "--", f"{_b}/itest.json"], capture_output=True)
            try:
                _old = _js.load(open(_itp)); _skip = str(_old.get("stand", ""))[:10] == _NOW.strftime("%Y-%m-%d")
            except Exception:
                pass
        _wk = _NOW.weekday() == 6 or not (_old and _old.get("syms") and any((v or {}).get("hc") for v in _old["syms"].values()))   # v89: sonntags neu – oder sofort, wenn noch keine Kurven da sind
        if not _skip and _wk and _tm.time() - _T0 < _BUDGET + 30 * 60:   # v76/v138 gestrichen, v89: einmal pro Woche wieder (für die Kurven im Trading-Chart)
            _r = _sp.run([_sys.executable, _os.path.abspath(__file__), "--itest", _OUT], capture_output=True, text=True, timeout=45 * 60)
            if _r.returncode != 0: _err("Intraday-Test: " + ((_r.stderr or "")[-160:] or f"Abbruch (Code {_r.returncode})"))
            elif _GIT: _sp.run(["git", "-C", _OUT, "add", "--", f"{_b}/itest.json"])
    except Exception as e:
        _err(f"Intraday-Test: {str(e)[:100]}")
    # Gesamtgröße und Status
    _flush(final=True)
    tot = sum(v for k, v in _HAVE.items() if k.endswith((".gz", ".xz"))); nf = sum(1 for k in _HAVE if k.endswith((".gz", ".xz")))
    _ST["files"] = nf; _ST["mb"] = round(tot / 2 ** 20, 1); _ST["min"] = round((_tm.time() - _T0) / 60, 1)
    if "alpaca" in _ST:
        _ST["alpaca"]["mb"] = round(sum(v for k, v in _HAVE.items() if k.startswith("a1m/")) / 2 ** 20, 1)
    _os.makedirs(_os.path.join(_OUT, base), exist_ok=True)
    with open(_os.path.join(_OUT, base, "status.json"), "w") as f: _js.dump(_ST, f, ensure_ascii=False, indent=1)
    if _GIT:
        _sp.run(["git", "-C", _OUT, "add", "--", f"{base}/status.json"])
        if _sp.run(["git", "-C", _OUT, "commit", "-q", "-m", f"Kursarchiv {_NOW:%Y-%m-%d}"]).returncode == 0:
            if _sp.run(["git", "-C", _OUT, "push", "-q", "origin", "kurse"]).returncode: print("push am Ende fehlgeschlagen")
    print(f"Kursarchiv: {_ST['new']} neue Datei(en), {round(_ST['bytes'] / 2 ** 20, 1)} MB neu, gesamt {_ST['files']} Dateien / {_ST['mb']} MB", _ST.get("alpaca", ""), *(["Fehler:"] + _ST["err"] if _ST["err"] else []))
    raise SystemExit(0)
import os, sys, json, time, math, re, datetime as dt
import numpy as np
import pandas as pd
import requests

# (Name, ISIN, WKN, Yahoo-Kürzel, Art, Teilfreistellung, Kachel)  Art: A = Aktie, E = ETF, G = ETC/Rohstoff
# Kacheln: usa, eu, asia, world, raw, sector
UNIVERSE = [
 # ---- Welt (Messlatte All-World)
 ("Vanguard FTSE All-World (thes.)", "IE00BK5BQT80", "A2PKXG", "VWCE.DE", "E", 0.7, "world"),
 ("iShares MSCI ACWI", "IE00B6R52259", "A1JMDF", "IUSQ.DE", "E", 0.7, "world"),
 ("iShares Core MSCI World", "IE00B4L5Y983", "A0RPWH", "EUNL.DE", "E", 0.7, "world"),
 ("Xtrackers MSCI World", "IE00BJ0KDQ92", "A1XB5U", "XDWD.DE", "E", 0.7, "world"),
 # ---- USA
 ("iShares Core S&P 500", "IE00B5BMR087", "A0YEDG", "SXR8.DE", "E", 0.7, "usa"), ("iShares Nasdaq 100", "IE00B53SZB19", "A0YEDL", "SXRV.DE", "E", 0.7, "usa"),
 ("Apple", "US0378331005", "865985", "AAPL", "A", 1, "usa"), ("Microsoft", "US5949181045", "870747", "MSFT", "A", 1, "usa"),
 ("Amazon", "US0231351067", "906866", "AMZN", "A", 1, "usa"), ("Alphabet A", "US02079K3059", "A14Y6F", "GOOGL", "A", 1, "usa"),
 ("Meta Platforms", "US30303M1027", "A1JWVX", "META", "A", 1, "usa"), ("NVIDIA", "US67066G1040", "918422", "NVDA", "A", 1, "usa"),
 ("Tesla", "US88160R1014", "A1CX3T", "TSLA", "A", 1, "usa"), ("Berkshire Hathaway B", "US0846707026", "A0YJQ2", "BRK-B", "A", 1, "usa"),
 ("JPMorgan Chase", "US46625H1005", "850628", "JPM", "A", 1, "usa"), ("Visa", "US92826C8394", "A0NC7B", "V", "A", 1, "usa"),
 ("Mastercard", "US57636Q1040", "A0F602", "MA", "A", 1, "usa"), ("Johnson & Johnson", "US4781601046", "853260", "JNJ", "A", 1, "usa"),
 ("Procter & Gamble", "US7427181091", "852062", "PG", "A", 1, "usa"), ("Coca-Cola", "US1912161007", "850663", "KO", "A", 1, "usa"),
 ("PepsiCo", "US7134481081", "851995", "PEP", "A", 1, "usa"), ("Exxon Mobil", "US30231G1022", "852549", "XOM", "A", 1, "usa"),
 ("Chevron", "US1667641005", "852552", "CVX", "A", 1, "usa"), ("Walmart", "US9311421039", "860853", "WMT", "A", 1, "usa"),
 ("Home Depot", "US4370761029", "866953", "HD", "A", 1, "usa"), ("Walt Disney", "US2546871060", "855686", "DIS", "A", 1, "usa"),
 ("Netflix", "US64110L1061", "552484", "NFLX", "A", 1, "usa"), ("Adobe", "US00724F1012", "871981", "ADBE", "A", 1, "usa"),
 ("Salesforce", "US79466L3024", "A0B87V", "CRM", "A", 1, "usa"), ("Intel", "US4581401001", "855681", "INTC", "A", 1, "usa"),
 ("AMD", "US0079031078", "863186", "AMD", "A", 1, "usa"), ("Broadcom", "US11135F1012", "A2JG9Z", "AVGO", "A", 1, "usa"),
 ("Costco", "US22160K1051", "888351", "COST", "A", 1, "usa"), ("McDonald's", "US5801351017", "856958", "MCD", "A", 1, "usa"),
 ("Nike", "US6541061031", "866993", "NKE", "A", 1, "usa"), ("UnitedHealth", "US91324P1021", "869561", "UNH", "A", 1, "usa"),
 ("Eli Lilly", "US5324571083", "858560", "LLY", "A", 1, "usa"), ("AbbVie", "US00287Y1091", "A1J84E", "ABBV", "A", 1, "usa"),
 ("Pfizer", "US7170811035", "852009", "PFE", "A", 1, "usa"), ("Merck & Co.", "US58933Y1055", "A0YD8Q", "MRK", "A", 1, "usa"),
 ("Oracle", "US68389X1054", "871460", "ORCL", "A", 1, "usa"), ("IBM", "US4592001014", "851399", "IBM", "A", 1, "usa"),
 ("Cisco", "US17275R1023", "878841", "CSCO", "A", 1, "usa"), ("Qualcomm", "US7475251036", "883121", "QCOM", "A", 1, "usa"),
 ("Boeing", "US0970231058", "850471", "BA", "A", 1, "usa"), ("Palantir", "US69608A1088", "A2QA4J", "PLTR", "A", 1, "usa"),
 ("Bank of America", "US0605051046", "858388", "BAC", "A", 1, "usa"),
 # ---- Europa
 ("iShares Core DAX", "DE0005933931", "593393", "EXS1.DE", "E", 0.7, "eu"), ("iShares Core EURO STOXX 50 (thes.)", "IE00B53L3W79", "A0YEDJ", "SXRT.DE", "E", 0.7, "eu"),
 ("iShares STOXX Europe 600", "DE0002635307", "263530", "EXSA.DE", "E", 0.7, "eu"),
 ("SAP", "DE0007164600", "716460", "SAP.DE", "A", 1, "eu"), ("Siemens", "DE0007236101", "723610", "SIE.DE", "A", 1, "eu"),
 ("Allianz", "DE0008404005", "840400", "ALV.DE", "A", 1, "eu"), ("Deutsche Telekom", "DE0005557508", "555750", "DTE.DE", "A", 1, "eu"),
 ("Mercedes-Benz Group", "DE0007100000", "710000", "MBG.DE", "A", 1, "eu"), ("BMW", "DE0005190003", "519000", "BMW.DE", "A", 1, "eu"),
 ("Volkswagen Vz.", "DE0007664039", "766403", "VOW3.DE", "A", 1, "eu"), ("BASF", "DE000BASF111", "BASF11", "BAS.DE", "A", 1, "eu"),
 ("Bayer", "DE000BAY0017", "BAY001", "BAYN.DE", "A", 1, "eu"), ("Münchener Rück", "DE0008430026", "843002", "MUV2.DE", "A", 1, "eu"),
 ("Deutsche Bank", "DE0005140008", "514000", "DBK.DE", "A", 1, "eu"), ("Deutsche Börse", "DE0005810055", "581005", "DB1.DE", "A", 1, "eu"),
 ("Infineon", "DE0006231004", "623100", "IFX.DE", "A", 1, "eu"), ("RWE", "DE0007037129", "703712", "RWE.DE", "A", 1, "eu"),
 ("E.ON", "DE000ENAG999", "ENAG99", "EOAN.DE", "A", 1, "eu"), ("DHL Group", "DE0005552004", "555200", "DHL.DE", "A", 1, "eu"),
 ("adidas", "DE000A1EWWW0", "A1EWWW", "ADS.DE", "A", 1, "eu"), ("Siemens Healthineers", "DE000SHL1006", "SHL100", "SHL.DE", "A", 1, "eu"),
 ("Siemens Energy", "DE000ENER6Y0", "ENER6Y", "ENR.DE", "A", 1, "eu"), ("Heidelberg Materials", "DE0006047004", "604700", "HEI.DE", "A", 1, "eu"),
 ("Henkel Vz.", "DE0006048432", "604843", "HEN3.DE", "A", 1, "eu"), ("Continental", "DE0005439004", "543900", "CON.DE", "A", 1, "eu"),
 ("Porsche SE", "DE000PAH0038", "PAH003", "PAH3.DE", "A", 1, "eu"), ("Hannover Rück", "DE0008402215", "840221", "HNR1.DE", "A", 1, "eu"),
 ("MTU Aero Engines", "DE000A0D9PT0", "A0D9PT", "MTX.DE", "A", 1, "eu"), ("Rheinmetall", "DE0007030033", "703000", "RHM.DE", "A", 1, "eu"),
 ("Vonovia", "DE000A1ML7J1", "A1ML7J", "VNA.DE", "A", 1, "eu"), ("Zalando", "DE000ZAL1111", "ZAL111", "ZAL.DE", "A", 1, "eu"),
 ("Symrise", "DE000SYM9999", "SYM999", "SY1.DE", "A", 1, "eu"), ("Beiersdorf", "DE0005200000", "520000", "BEI.DE", "A", 1, "eu"),
 ("Commerzbank", "DE000CBK1001", "CBK100", "CBK.DE", "A", 1, "eu"), ("Daimler Truck", "DE000DTR0CK8", "DTR0CK", "DTG.DE", "A", 1, "eu"),
 ("Brenntag", "DE000A1DAHH0", "A1DAHH", "BNR.DE", "A", 1, "eu"), ("Merck KGaA", "DE0006599905", "659990", "MRK.DE", "A", 1, "eu"),
 ("Fresenius", "DE0005785604", "578560", "FRE.DE", "A", 1, "eu"), ("Airbus", "NL0000235190", "938914", "AIR.DE", "A", 1, "eu"),
 ("ASML", "NL0010273215", "A1J4U4", "ASML.AS", "A", 1, "eu"), ("Novo Nordisk B", "DK0062498333", "A3EU6F", "NOVO-B.CO", "A", 1, "eu"),
 ("LVMH", "FR0000121014", "853292", "MC.PA", "A", 1, "eu"), ("Nestlé", "CH0038863350", "A0Q4DC", "NESN.SW", "A", 1, "eu"),
 ("Roche GS", "CH0012032048", "855167", "ROG.SW|RHHVF|ISIN:CH0012032048|RO.SW|RHHBY", "A", 1, "eu"), ("TotalEnergies", "FR0000120271", "850727", "TTE.PA", "A", 1, "eu"),
 # ---- Asien und Schwellenländer
 ("iShares Core MSCI EM IMI", "IE00BKM4GZ66", "A111X9", "IS3N.DE", "E", 0.7, "asia"), ("Xtrackers MSCI Japan", "LU0274209740", "DBX0NH", "DBXJ.DE", "E", 0.7, "asia"),
 ("Xtrackers MSCI China", "LU0514695690", "DBX0NJ", "XCS6.DE", "E", 0.7, "asia"), ("Tracker Fund of Hong Kong (Hang Seng)", "HK2800008867", "", "2800.HK", "E", 0.1, "asia"), ("iShares MSCI India", "IE00BZCQB185", "A2DPAM", "QDV5.DE", "E", 0.7, "asia"),
 ("TSMC (ADR)", "US8740391003", "909800", "TSM", "A", 1, "asia"), ("Alibaba (ADR)", "US01609W1027", "A117ME", "BABA", "A", 1, "asia"),
 ("Toyota (ADR)", "US8923313071", "884019", "TM", "A", 1, "asia"), ("Sony (ADR)", "US8356993076", "853688", "SONY", "A", 1, "asia"),
 ("Tencent", "KYG875721634", "A1138D", "0700.HK", "A", 1, "asia"), ("Xiaomi", "KYG9830T1067", "A2JNY1", "1810.HK", "A", 1, "asia"),
 # ---- Rohstoffe
 ("Xetra-Gold", "DE000A0S9GB0", "A0S9GB", "4GLD.DE", "G", 1, "raw"), ("WisdomTree Physical Silver", "JE00B1VS3333", "A0N62F", "PHAG.L", "G", 1, "raw"),
 ("VanEck Uranium & Nuclear", "IE000M7V94E1", "A3D47K", "NUKL.DE", "E", 0.7, "raw"), ("WisdomTree Brent Crude Oil (ETC)", "GB00B0CTWC01", "A0KRJX", "BRNT.L", "G", 1, "raw"),
 ("WisdomTree Copper (ETC)", "GB00B15KXQ89", "A0KRJ8", "COPA.L", "G", 1, "raw"), ("iShares Diversified Commodity Swap", "IE00BDFL4P12", "A2DT0A", "SXRS.DE", "E", 1, "raw"),
 # ---- Sektoren (MSCI World)
 ("Xtrackers MSCI World Information Technology", "IE00BM67HT60", "A113FM", "XDWT.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Health Care", "IE00BM67HK77", "A113FD", "XDWH.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Financials", "IE00BM67HL84", "A113FE", "XDWF.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Energy", "IE00BM67HM91", "A113FF", "XDW0.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Industrials", "IE00BM67HV82", "A113FN", "XDWI.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Consumer Staples", "IE00BM67HN09", "A113FG", "XDWS.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Consumer Discretionary", "IE00BM67HP23", "A113FH", "XDWC.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Utilities", "IE00BM67HQ30", "A113FJ", "XDWU.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Materials", "IE00BM67HS53", "A113FL", "XDWM.DE", "E", 0.7, "sector"),
 ("Xtrackers MSCI World Communication Services", "IE00BM67HR47", "A113FK", "XWTS.DE", "E", 0.7, "sector"),
 ("iShares Developed Markets Property Yield", "IE00B1FZS350", "A0LEW8", "IQQ6.DE", "E", 0.7, "sector"),
 # ---- Erweiterung Version 4 (für die Sektor-Rotation)
 ("ConocoPhillips", "US20825C1045", "", "COP", "A", 1, "usa"),
 ("SLB (Schlumberger)", "AN8068571086", "", "SLB", "A", 1, "usa"),
 ("EOG Resources", "US26875P1012", "", "EOG", "A", 1, "usa"),
 ("Occidental Petroleum", "US6745991058", "", "OXY", "A", 1, "usa"),
 ("Phillips 66", "US7185461040", "", "PSX", "A", 1, "usa"),
 ("Marathon Petroleum", "US56585A1025", "", "MPC", "A", 1, "usa"),
 ("Shell", "GB00BP6MXD84", "", "SHEL.L", "A", 1, "eu"),
 ("BP", "GB0007980591", "", "BP.L", "A", 1, "eu"),
 ("Eni", "IT0003132476", "", "ENI.MI", "A", 1, "eu"),
 ("Equinor", "NO0010096985", "", "EQNR.OL", "A", 1, "eu"),
 ("NextEra Energy", "US65339F1012", "", "NEE", "A", 1, "usa"),
 ("Duke Energy", "US26441C2044", "", "DUK", "A", 1, "usa"),
 ("Southern Company", "US8425871071", "", "SO", "A", 1, "usa"),
 ("American Electric Power", "US0255371017", "", "AEP", "A", 1, "usa"),
 ("Dominion Energy", "US25746U1097", "", "D", "A", 1, "usa"),
 ("Iberdrola", "ES0144580Y14", "", "IBE.MC", "A", 1, "eu"),
 ("Enel", "IT0003128367", "", "ENEL.MI", "A", 1, "eu"),
 ("Engie", "FR0010208488", "", "ENGI.PA", "A", 1, "eu"),
 ("National Grid", "GB00BDR05C01", "", "NG.L", "A", 1, "eu"),
 ("Prologis", "US74340W1036", "", "PLD", "A", 1, "usa"),
 ("American Tower", "US03027X1000", "", "AMT", "A", 1, "usa"),
 ("Equinix", "US29444U7000", "", "EQIX", "A", 1, "usa"),
 ("Realty Income", "US7561091049", "", "O", "A", 1, "usa"),
 ("Simon Property", "US8288061091", "", "SPG", "A", 1, "usa"),
 ("Public Storage", "US74460D1090", "", "PSA", "A", 1, "usa"),
 ("Welltower", "US95040Q1040", "", "WELL", "A", 1, "usa"),
 ("LEG Immobilien", "DE000LEG1110", "", "LEG.DE", "A", 1, "eu"),
 ("Linde", "IE000S9YS762", "", "LIN", "A", 1, "usa"),
 ("Sherwin-Williams", "US8243481061", "", "SHW", "A", 1, "usa"),
 ("Air Products", "US0091581068", "", "APD", "A", 1, "usa"),
 ("Freeport-McMoRan", "US35671D8570", "", "FCX", "A", 1, "usa"),
 ("Newmont", "US6516391066", "", "NEM", "A", 1, "usa"),
 ("Ecolab", "US2788651006", "", "ECL", "A", 1, "usa"),
 ("Air Liquide", "FR0000120073", "", "AI.PA", "A", 1, "eu"),
 ("Rio Tinto", "GB0007188757", "", "RIO.L", "A", 1, "eu"),
 ("Holcim", "CH0012214059", "", "HOLN.SW", "A", 1, "eu"),
 ("Altria", "US02209S1033", "", "MO", "A", 1, "usa"),
 ("Philip Morris", "US7181721090", "", "PM", "A", 1, "usa"),
 ("Mondelez", "US6092071058", "", "MDLZ", "A", 1, "usa"),
 ("Colgate-Palmolive", "US1941621039", "", "CL", "A", 1, "usa"),
 ("Kimberly-Clark", "US4943681035", "", "KMB", "A", 1, "usa"),
 ("General Mills", "US3703341046", "", "GIS", "A", 1, "usa"),
 ("Unilever", "GB00B10RZP78", "", "ULVR.L", "A", 1, "eu"),
 ("Diageo", "GB0002374006", "", "DGE.L", "A", 1, "eu"),
 ("L'Oréal", "FR0000120321", "", "OR.PA", "A", 1, "eu"),
 ("AB InBev", "BE0974293251", "", "ABI.BR", "A", 1, "eu"),
 ("Danone", "FR0000120644", "", "BN.PA", "A", 1, "eu"),
 ("Caterpillar", "US1491231015", "", "CAT", "A", 1, "usa"),
 ("Honeywell", "US4385161066", "", "HON", "A", 1, "usa"),
 ("GE Aerospace", "US3696043013", "", "GE", "A", 1, "usa"),
 ("Union Pacific", "US9078181081", "", "UNP", "A", 1, "usa"),
 ("UPS", "US9113121068", "", "UPS", "A", 1, "usa"),
 ("Lockheed Martin", "US5398301094", "", "LMT", "A", 1, "usa"),
 ("RTX", "US75513E1010", "", "RTX", "A", 1, "usa"),
 ("Deere & Co.", "US2441991054", "", "DE", "A", 1, "usa"),
 ("3M", "US88579Y1010", "", "MMM", "A", 1, "usa"),
 ("Schneider Electric", "FR0000121972", "", "SU.PA", "A", 1, "eu"),
 ("Vinci", "FR0000125486", "", "DG.PA", "A", 1, "eu"),
 ("Safran", "FR0000073272", "", "SAF.PA", "A", 1, "eu"),
 ("ABB", "CH0012221716", "", "ABBN.SW", "A", 1, "eu"),
 ("Lowe's", "US5486611073", "", "LOW", "A", 1, "usa"),
 ("Starbucks", "US8552441094", "", "SBUX", "A", 1, "usa"),
 ("Booking Holdings", "US09857L1089", "", "BKNG", "A", 1, "usa"),
 ("TJX Companies", "US8725401090", "", "TJX", "A", 1, "usa"),
 ("General Motors", "US37045V1008", "", "GM", "A", 1, "usa"),
 ("Ford", "US3453708600", "", "F", "A", 1, "usa"),
 ("Ferrari", "NL0011585146", "", "RACE.MI", "A", 1, "eu"),
 ("Hermès", "FR0000052292", "", "RMS.PA", "A", 1, "eu"),
 ("Inditex", "ES0148396007", "", "ITX.MC", "A", 1, "eu"),
 ("Puma", "DE0006969603", "", "PUM.DE", "A", 1, "eu"),
 ("Wells Fargo", "US9497461015", "", "WFC", "A", 1, "usa"),
 ("Goldman Sachs", "US38141G1040", "", "GS", "A", 1, "usa"),
 ("Morgan Stanley", "US6174464486", "", "MS", "A", 1, "usa"),
 ("Citigroup", "US1729674242", "", "C", "A", 1, "usa"),
 ("American Express", "US0258161092", "", "AXP", "A", 1, "usa"),
 ("BlackRock", "US09290D1019", "", "BLK", "A", 1, "usa"),
 ("Charles Schwab", "US8085131055", "", "SCHW", "A", 1, "usa"),
 ("HSBC", "GB0005405286", "", "HSBA.L", "A", 1, "eu"),
 ("BNP Paribas", "FR0000131104", "", "BNP.PA", "A", 1, "eu"),
 ("Banco Santander", "ES0113900J37", "", "SAN.MC", "A", 1, "eu"),
 ("AXA", "FR0000120628", "", "CS.PA", "A", 1, "eu"),
 ("UBS", "CH0244767585", "", "UBSG.SW", "A", 1, "eu"),
 ("ING", "NL0011821202", "", "INGA.AS", "A", 1, "eu"),
 ("Thermo Fisher", "US8835561023", "", "TMO", "A", 1, "usa"),
 ("Abbott", "US0028241000", "", "ABT", "A", 1, "usa"),
 ("Medtronic", "IE00BTN1Y115", "", "MDT", "A", 1, "usa"),
 ("Amgen", "US0311621009", "", "AMGN", "A", 1, "usa"),
 ("Bristol-Myers Squibb", "US1101221083", "", "BMY", "A", 1, "usa"),
 ("Gilead", "US3755581036", "", "GILD", "A", 1, "usa"),
 ("Intuitive Surgical", "US46120E6023", "", "ISRG", "A", 1, "usa"),
 ("Danaher", "US2358511028", "", "DHR", "A", 1, "usa"),
 ("CVS Health", "US1266501006", "", "CVS", "A", 1, "usa"),
 ("AstraZeneca", "GB0009895292", "", "AZN.L", "A", 1, "eu"),
 ("Novartis", "CH0012005267", "", "NOVN.SW", "A", 1, "eu"),
 ("Sanofi", "FR0000120578", "", "SAN.PA", "A", 1, "eu"),
 ("Sartorius Vz.", "DE0007165631", "", "SRT3.DE", "A", 1, "eu"),
 ("Texas Instruments", "US8825081040", "", "TXN", "A", 1, "usa"),
 ("Micron", "US5951121038", "", "MU", "A", 1, "usa"),
 ("Accenture", "IE00B4BNMY34", "", "ACN", "A", 1, "usa"),
 ("ServiceNow", "US81762P1021", "", "NOW", "A", 1, "usa"),
 ("Intuit", "US4612021034", "", "INTU", "A", 1, "usa"),
 ("Applied Materials", "US0382221051", "", "AMAT", "A", 1, "usa"),
 ("Lam Research", "US5128073062", "", "LRCX", "A", 1, "usa"),
 ("Dassault Systèmes", "FR0014003TT8", "", "DSY.PA", "A", 1, "eu"),
 ("STMicroelectronics", "NL0000226223", "", "STMPA.PA", "A", 1, "eu"),
 ("AT&T", "US00206R1023", "", "T", "A", 1, "usa"),
 ("Verizon", "US92343V1044", "", "VZ", "A", 1, "usa"),
 ("Comcast", "US20030N1019", "", "CMCSA", "A", 1, "usa"),
 ("T-Mobile US", "US8725901040", "", "TMUS", "A", 1, "usa"),
 ("Vodafone", "GB00BH4HKS39", "", "VOD.L", "A", 1, "eu"),
 ("Orange", "FR0000133308", "", "ORA.PA", "A", 1, "eu"),
 ("Infosys (ADR)", "US4567881085", "", "INFY", "A", 1, "asia"),
 ("HDFC Bank (ADR)", "US40415F1012", "", "HDB", "A", 1, "asia"),
 ("BYD", "CNE100000296", "", "1211.HK", "A", 1, "asia"),
]

# Sektor je Aktie (GICS): it Technologie, com Kommunikation, cd Zyklischer Konsum, st Basiskonsum, hc Gesundheit, fin Finanzen, en Energie, ind Industrie, ut Versorger, mat Grundstoffe, re Immobilien
SECT = {'AAPL': 'it', 'MSFT': 'it', 'NVDA': 'it', 'ADBE': 'it', 'CRM': 'it', 'INTC': 'it', 'AMD': 'it', 'AVGO': 'it', 'ORCL': 'it', 'IBM': 'it', 'CSCO': 'it', 'QCOM': 'it', 'PLTR': 'it', 'SAP.DE': 'it', 'IFX.DE': 'it', 'ASML.AS': 'it', 'TSM': 'it', '1810.HK': 'it', 'GOOGL': 'com', 'META': 'com', 'DIS': 'com', 'NFLX': 'com', 'DTE.DE': 'com', '0700.HK': 'com', 'AMZN': 'cd', 'TSLA': 'cd', 'HD': 'cd', 'NKE': 'cd', 'MCD': 'cd', 'MBG.DE': 'cd', 'BMW.DE': 'cd', 'VOW3.DE': 'cd', 'ADS.DE': 'cd', 'CON.DE': 'cd', 'ZAL.DE': 'cd', 'MC.PA': 'cd', 'BABA': 'cd', 'TM': 'cd', 'SONY': 'cd', 'BRK-B': 'fin', 'JPM': 'fin', 'V': 'fin', 'MA': 'fin', 'ALV.DE': 'fin', 'MUV2.DE': 'fin', 'DBK.DE': 'fin', 'DB1.DE': 'fin', 'HNR1.DE': 'fin', 'CBK.DE': 'fin', 'BAC': 'fin', 'PAH3.DE': 'fin', 'JNJ': 'hc', 'UNH': 'hc', 'LLY': 'hc', 'ABBV': 'hc', 'PFE': 'hc', 'MRK': 'hc', 'BAYN.DE': 'hc', 'SHL.DE': 'hc', 'MRK.DE': 'hc', 'FRE.DE': 'hc', 'NOVO-B.CO': 'hc', 'ROG.SW': 'hc', 'RHO5.DE': 'hc', 'RO.SW': 'hc', 'RHHBY': 'hc', 'PG': 'st', 'KO': 'st', 'PEP': 'st', 'WMT': 'st', 'COST': 'st', 'HEN3.DE': 'st', 'BEI.DE': 'st', 'NESN.SW': 'st', 'XOM': 'en', 'CVX': 'en', 'TTE.PA': 'en', 'BA': 'ind', 'SIE.DE': 'ind', 'DHL.DE': 'ind', 'ENR.DE': 'ind', 'MTX.DE': 'ind', 'RHM.DE': 'ind', 'DTG.DE': 'ind', 'AIR.DE': 'ind', 'BNR.DE': 'ind', 'RWE.DE': 'ut', 'EOAN.DE': 'ut', 'BAS.DE': 'mat', 'HEI.DE': 'mat', 'SY1.DE': 'mat', 'VNA.DE': 're', 'COP': 'en', 'SLB': 'en', 'EOG': 'en', 'OXY': 'en', 'PSX': 'en', 'MPC': 'en', 'SHEL.L': 'en', 'BP.L': 'en', 'ENI.MI': 'en', 'EQNR.OL': 'en', 'NEE': 'ut', 'DUK': 'ut', 'SO': 'ut', 'AEP': 'ut', 'D': 'ut', 'IBE.MC': 'ut', 'ENEL.MI': 'ut', 'ENGI.PA': 'ut', 'NG.L': 'ut', 'PLD': 're', 'AMT': 're', 'EQIX': 're', 'O': 're', 'SPG': 're', 'PSA': 're', 'WELL': 're', 'LEG.DE': 're', 'LIN': 'mat', 'SHW': 'mat', 'APD': 'mat', 'FCX': 'mat', 'NEM': 'mat', 'ECL': 'mat', 'AI.PA': 'mat', 'RIO.L': 'mat', 'HOLN.SW': 'mat', 'MO': 'st', 'PM': 'st', 'MDLZ': 'st', 'CL': 'st', 'KMB': 'st', 'GIS': 'st', 'ULVR.L': 'st', 'DGE.L': 'st', 'OR.PA': 'st', 'ABI.BR': 'st', 'BN.PA': 'st', 'CAT': 'ind', 'HON': 'ind', 'GE': 'ind', 'UNP': 'ind', 'UPS': 'ind', 'LMT': 'ind', 'RTX': 'ind', 'DE': 'ind', 'MMM': 'ind', 'SU.PA': 'ind', 'DG.PA': 'ind', 'SAF.PA': 'ind', 'ABBN.SW': 'ind', 'LOW': 'cd', 'SBUX': 'cd', 'BKNG': 'cd', 'TJX': 'cd', 'GM': 'cd', 'F': 'cd', 'RACE.MI': 'cd', 'RMS.PA': 'cd', 'ITX.MC': 'cd', 'PUM.DE': 'cd', 'WFC': 'fin', 'GS': 'fin', 'MS': 'fin', 'C': 'fin', 'AXP': 'fin', 'BLK': 'fin', 'SCHW': 'fin', 'HSBA.L': 'fin', 'BNP.PA': 'fin', 'SAN.MC': 'fin', 'CS.PA': 'fin', 'UBSG.SW': 'fin', 'INGA.AS': 'fin', 'TMO': 'hc', 'ABT': 'hc', 'MDT': 'hc', 'AMGN': 'hc', 'BMY': 'hc', 'GILD': 'hc', 'ISRG': 'hc', 'DHR': 'hc', 'CVS': 'hc', 'AZN.L': 'hc', 'NOVN.SW': 'hc', 'SAN.PA': 'hc', 'SRT3.DE': 'hc', 'TXN': 'it', 'MU': 'it', 'ACN': 'it', 'NOW': 'it', 'INTU': 'it', 'AMAT': 'it', 'LRCX': 'it', 'DSY.PA': 'it', 'STMPA.PA': 'it', 'T': 'com', 'VZ': 'com', 'CMCSA': 'com', 'TMUS': 'com', 'VOD.L': 'com', 'ORA.PA': 'com', 'INFY': 'it', 'HDB': 'fin', '1211.HK': 'cd'}
SECT_N = {"it": "Technologie", "com": "Kommunikation", "cd": "Zyklischer Konsum", "st": "Basiskonsum", "hc": "Gesundheit", "fin": "Finanzen", "en": "Energie",
          "ind": "Industrie", "ut": "Versorger", "mat": "Grundstoffe", "re": "Immobilien"}
SECT_ETF = {"XDWT.DE": "it", "XDWH.DE": "hc", "XDWF.DE": "fin", "XDW0.DE": "en", "XDWI.DE": "ind", "XDWS.DE": "st", "XDWC.DE": "cd", "XDWU.DE": "ut", "XDWM.DE": "mat", "XWTS.DE": "com", "IQQ6.DE": "re"}

ICONS = {'icon-192.png': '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', 'icon-512.png': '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', 'icon-maskable-512.png': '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'}
OFFLINE = os.environ.get("OFFLINE") == "1"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "application/json,text/plain,*/*"}
S = requests.Session(); S.headers.update(UA)
RATE, FREE, FEE = 0.26375, 1000.0, 0.001
NOTAX = [False]     # v82: True = ohne Abgeltungsteuer rechnen (Altersvorsorgedepot)          # Abgeltungsteuer + Soli, Sparerpauschbetrag, Gebühr je Trade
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
YX = {}          # Eröffnung/Hoch/Tief/Schluss (nur Splits bereinigt) und Splits je Wert


def yahoo(sym):
    """Tagesschlusskurse (bereinigt um Splits und Dividenden) und Währung von Yahoo Finance."""
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"period1": 946684800, "period2": int(time.time()) + 86400, "interval": "1d", "events": "div,splits", "includeAdjustedClose": "true"})
    r = j["chart"]["result"][0]
    ts = r.get("timestamp") or []
    ind = r["indicators"]
    qt = ind["quote"][0]
    a = (ind.get("adjclose") or [{}])[0].get("adjclose") or qt["close"]
    ix = pd.to_datetime(ts, unit="s").normalize()
    df = pd.DataFrame({"adj": a, "c": qt.get("close"), "o": qt.get("open"), "h": qt.get("high"), "l": qt.get("low"), "v": qt.get("volume")}, index=ix, dtype="float64")   # v58: Volumen für den Ausbruchs-Test
    df = df[~df.index.duplicated(keep="last")]
    df = df[(df["adj"] > 0) & (df["c"] > 0)]
    s = df["adj"]
    gran = (r.get("meta") or {}).get("dataGranularity")
    if gran and gran != "1d":
        raise RuntimeError(f"Yahoo liefert nur {gran}-Kurse")
    sp = []
    for v in ((r.get("events") or {}).get("splits") or {}).values():
        try:
            sp.append((pd.Timestamp(int(v["date"]), unit="s").normalize(), float(v["numerator"]) / float(v["denominator"])))
        except Exception:
            pass
    YX[sym] = (df, sp)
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
    c = 100 * np.exp(np.cumsum(r)); df = pd.DataFrame({"adj": c * 0.98, "c": c, "o": c * (1 + rng.normal(0, .005, len(c))), "h": c * 1.01, "l": c * 0.99}, index=idx)
    df["h"] = df[["h", "o", "c"]].max(axis=1); df["l"] = df[["l", "o", "c"]].min(axis=1)
    YX[sym] = (df, [(idx[len(idx) // 2], 2.0)] if seed is None and len(sym) < 4 else [])
    return df["adj"], ("EUR" if sym.endswith(".DE") or "EUR" in sym else "USD"), None


_ISIN_C = {}
def isin_syms(isin, tried=()):
    """v35: fragt Yahoo, unter welchen Kürzeln ein Wertpapier mit dieser ISIN gehandelt wird (Heimatbörse zuerst)."""
    if OFFLINE: return []
    if isin in _ISIN_C: return _ISIN_C[isin]
    out = []
    try:
        j = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params={"q": isin, "quotesCount": 10, "newsCount": 0}, headers=UA, timeout=20).json()
        q = [x.get("symbol") for x in j.get("quotes", []) if x.get("symbol") and x.get("quoteType") in ("EQUITY", "ETF", None)]
        pref = {"CH": (".SW",), "DE": (".DE", ".F"), "US": ("",)}.get(isin[:2], ())
        q.sort(key=lambda x: (0 if any(x.endswith(p) for p in pref if p) else 1, len(x)))
        out = [x for x in q if x not in tried]
        log(f"  ISIN {isin}: Yahoo kennt {', '.join(q[:6]) or 'nichts'}")
    except Exception as e:
        log(f"  ISIN {isin}: Suche fehlgeschlagen ({str(e)[:60]})")
    _ISIN_C[isin] = out
    return out

def prices(sym):
    if OFFLINE:
        return synth(sym)
    try:
        return yahoo(sym)
    except Exception as e:
        if not (sym.endswith(".DE") or ("." not in sym and "=" not in sym)):
            raise   # v34: keine Ersatzquelle – die nächste Schreibweise (z. B. RHO5.DE) wird still versucht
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
    return (name or sym, isin or "", wkn or "", sym, art, 0.7 if art == "E" else 1, "wish")


# v14: Werte aus Toms Scalable-Depot, die vorher fehlten (Krypto-ETPs gehen auf die Krypto-Seite)
EXTRA = [("IE00BFY0GT14", "world"), ("IE00B4L5YC18", "asia"), ("LU0908500753", "eu"), ("IE00B4NCWG09", "raw"),
         "US0090661010", "US02079K1079", "CA21872J3073", "US1273871087", "US88025U1097", "US69404D1081",
         "US9043112062", "US47215P1066", "CA1380357048", "US70450Y1038", "US88688T2096", "KYG4124C1096", "US8334451098",
         "US86800U3023", "US98422D1054", "US5500211090", "US1725731079", ("US88034P1093", "asia", "TME", "Tencent Music Entertainment"), "US4330001060", "US19260Q1076"]
US_EX = {"NMS", "NYQ", "NGM", "NCM", "ASE", "PCX", "BTS", "NAS", "NYS", "NIM"}


def resolve_extra(isin, tile, cache):
    """ISIN → Yahoo-Kürzel: US/Kanada/Cayman bevorzugt Heimatbörse (für SEC-Kennzahlen), ETFs/ETCs bevorzugt Xetra."""
    if isin in cache and cache[isin].get("sym"):
        c = cache[isin]
        return (c["n"], isin, "", c["sym"], c["art"], 0.7 if c["art"] == "E" else 1, c["tile"])
    d = get("https://query2.finance.yahoo.com/v1/finance/search", {"q": isin, "quotesCount": 10, "newsCount": 0})
    q = [z for z in d.get("quotes", []) if z.get("symbol")]
    if not q:
        raise RuntimeError("bei Yahoo nicht gefunden")
    home = isin[:2] in ("US", "CA", "KY")
    pick = None
    if home:
        pick = next((z for z in q if z.get("exchange") in US_EX and "." not in z["symbol"]), None) or next((z for z in q if z["symbol"].endswith(".TO")), None)
    pick = pick or next((z for z in q if z["symbol"].endswith(".DE")), None) or q[0]
    qt = pick.get("quoteType")
    art = "E" if qt == "ETF" else ("G" if isin.startswith("IE00B4NCWG") else "A")
    if not tile:
        tile = "usa" if (pick.get("exchange") in US_EX or pick["symbol"].endswith(".TO")) else ("asia" if pick["symbol"].endswith((".HK", ".T", ".SI", ".KS")) else "eu")
    name = pick.get("longname") or pick.get("shortname") or pick["symbol"]
    cache[isin] = {"n": name, "sym": pick["symbol"], "art": art, "tile": tile}
    return (name, isin, "", pick["symbol"], art, 0.7 if art == "E" else 1, tile)


def extras(known):
    old = (prev_site("extra.json") or {}) if not OFFLINE else {}
    cache, out, info = dict(old), [], []
    have = {u[1] for u in known}
    for e in EXTRA:
        isin, tile = (e[0], e[1]) if isinstance(e, tuple) else (e, None)
        if isin in have:
            continue
        if isinstance(e, tuple) and len(e) > 2:                 # festes Kürzel (Suche fand nur eine Nebenbörse)
            cache[isin] = {"n": e[3], "sym": e[2], "art": "A", "tile": tile}
            out.append((e[3], isin, "", e[2], "A", 1, tile)); continue
        if OFFLINE:
            continue
        try:
            out.append(resolve_extra(isin, tile, cache))
        except Exception as x:
            info.append(f"{isin}: {str(x)[:80]}")
    try:
        os.makedirs("site/data", exist_ok=True)
        with open("site/data/extra.json", "w") as f:
            json.dump(cache, f, ensure_ascii=False)
    except Exception:
        pass
    return out, info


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


# ------------------------------------------------------------------ Inflation (Euroraum, HVPI)
def hicp():
    fb = {2004: 2.2, 2005: 2.2, 2006: 2.2, 2007: 2.1, 2008: 3.3, 2009: 0.3, 2010: 1.6, 2011: 2.7, 2012: 2.5, 2013: 1.3, 2014: 0.4, 2015: 0.2, 2016: 0.2, 2017: 1.5,
          2018: 1.8, 2019: 1.2, 2020: 0.3, 2021: 2.6, 2022: 8.4, 2023: 5.4, 2024: 2.4, 2025: 2.1, 2026: 2.0}
    if not OFFLINE:
        try:
            t = get("https://data-api.ecb.europa.eu/service/data/ICP/M.U2.N.000000.4.INX", {"format": "csvdata"}, text=True)
            from io import StringIO
            d = pd.read_csv(StringIO(t))
            s = pd.Series(d["OBS_VALUE"].values, index=pd.to_datetime(d["TIME_PERIOD"])).sort_index().dropna()
            if len(s) > 100:
                return [[int(i.timestamp() // 86400), round(float(v), 3)] for i, v in s.items()], "EZB (HVPI Euroraum)"
        except Exception as e:
            log(f"Inflation: {e} – nehme Jahreswerte")
    out, v = [], 100.0
    for y in range(2004, 2027):
        for m in range(1, 13):
            out.append([int(pd.Timestamp(f"{y}-{m:02d}-01").timestamp() // 86400), round(v, 3)]); v *= (1 + fb.get(y, 2.0) / 100) ** (1 / 12)
    return out, "Jahreswerte (Ersatz)"


# ------------------------------------------------------------------ Depot-Strategien über viele Werte
PSTRATS = {"mom10": "Momentum: die 10 stärksten Aktien", "etfrot": "ETF-Rotation", "reserve": "Welt-ETF mit Reserve",
           "lowvol": "Ruhige Aktien", "core": "Kern (80 % Welt) + Momentum (20 %)", "secrot": "Sektor-Rotation",
           "rev": "Umkehr: schwächste Aktie je Sektor", "revq": "Umkehr mit Qualitätsfilter", "revetf": "Umkehr mit Sektor-ETFs", "revcty": "Umkehr mit Länder-ETFs",
           "value": "Kaufzone: günstige Qualitätsaktien", "crash": "Welt-ETF mit Crash-Schutz (streng)", "crashs": "Welt-ETF mit Crash-Schutz (sanft)",
           "crashsp": "S&P 500 mit Crash-Schutz", "crashdax": "DAX mit Crash-Schutz", "multi": "Welt-ETF Mehr-Faktoren (Trend, Bewertung, Benner)",
           "zwei": "Zwei Stufen: Nasdaq 100 nur im Aufwärtstrend", "nq2": "Nasdaq 100 2× nur im Aufwärtstrend",
           "sp2": "S&P 500 2× nur im Aufwärtstrend", "nqeig": "Nasdaq 100 nach eigener 200-Tage-Linie", "nqbeide": "Nasdaq 100 nur, wenn S&P und Nasdaq im Aufwärtstrend",
           "zweik": "Nasdaq 100: raus nur, wenn Trend UND Kredit warnen", "spk": "S&P 500: raus nur, wenn Trend UND Kredit warnen",
           "zweiu": "Nasdaq 100: raus nur, wenn Trend UND Arbeitslosigkeit warnen", "spu": "S&P 500: raus nur, wenn Trend UND Arbeitslosigkeit warnen",
           "nq2u": "Nasdaq 100 2×: raus nur, wenn Trend UND Arbeitslosigkeit warnen", "sp2u": "S&P 500 2×: raus nur, wenn Trend UND Arbeitslosigkeit warnen",
           "nqeigu": "Nasdaq 100 nach eigener Linie, raus nur mit Arbeitslosigkeit", "nqbeideu": "Nasdaq 100 nach S&P- und Nasdaq-Linie, raus nur mit Arbeitslosigkeit",
           "crashspu": "S&P 500 mit Crash-Schutz, raus nur mit Arbeitslosigkeit", "dreiu": "Drei Stufen, Geldmarkt nur mit Arbeitslosigkeit",
           "sp23": "S&P 500: raus, wenn 2 von 3 warnen (Trend, Kredit, Arbeitslosigkeit)", "nq23": "Nasdaq 100: raus, wenn 2 von 3 warnen (Trend, Kredit, Arbeitslosigkeit)",
           "mixk": "Halb Nasdaq-Kredit-Regel, halb All-World",
           "drei": "Drei Stufen: Nasdaq, Welt oder Geldmarkt (Monatsende)",
           "allw": "All-World halten (Messlatte)", "holdsp": "S&P 500 halten (Messlatte)", "holdnq": "Nasdaq 100 halten (Messlatte)", "cash": "Tagesgeld"}
PRULES = {
    "mom10": ["Einmal im Monat: alle Aktien nach ihrem Kursplus der letzten 12 Monate ordnen (der letzte Monat zählt nicht).", "Die 10 stärksten werden zu je 10 % gehalten. Wer aus den Top 10 fällt, wird verkauft."],
    "etfrot": ["Einmal im Monat: Welt, USA, Europa, Schwellenländer, Nasdaq 100 und Gold nach ihrem Plus der letzten 6 Monate ordnen.", "Die zwei stärksten mit Plus werden zu je 50 % gehalten. Liegen alle im Minus: Tagesgeld."],
    "reserve": ["Start: 80 % im All-World-ETF, 20 % als verzinste Reserve.", "Fällt der ETF 20 % unter sein Hoch, die Hälfte der Reserve nachkaufen, ab −30 % den Rest. Danach wird nichts mehr verkauft."],
    "lowvol": ["Einmal im Monat: die 10 Aktien mit der geringsten Schwankung der letzten 12 Monate.", "Je 10 % – wer nicht mehr dazugehört, wird verkauft."],
    "core": ["80 % in den All-World-ETF und liegen lassen.", "20 % laufen mit der Momentum-Regel (10 stärkste Aktien, monatlich)."],
    "secrot": ["Einmal im Monat: die 11 Sektoren des MSCI World nach ihrem Plus der letzten 6 Monate ordnen.", "Die drei stärksten mit Plus zu je einem Drittel. Liegen alle im Minus: All-World-ETF."],
    "rev": ["Einmal im Jahr (erster Handelstag): je Sektor die Aktie mit der schwächsten Entwicklung der letzten 3 Jahre kaufen, alle Sektoren zu gleichen Teilen.",
            "Wer sich erholt hat (nicht mehr in der schwächeren Hälfte seines Sektors), wird gegen den neuen Schwächsten getauscht. Sonst bleibt er liegen – das spart Steuern."],
    "revq": ["Wie die Umkehr-Regel, aber gekauft wird nur, wenn die Firma Gewinn macht, der Umsatz nicht schrumpft (mind. 97 % des Vorjahrs) und Schulden höchstens 90 % der Bilanz sind.",
             "Unter den zwei schwächsten Aktien eines Sektors wird die mit dem günstigeren KGV genommen. Findet sich keine, geht der Anteil in den All-World-ETF. Kennzahlen nur, soweit bekannt (USA ab etwa 2010)."],
    "revetf": ["Einmal im Jahr: die 3 Sektor-ETFs (MSCI World) mit der schwächsten Entwicklung der letzten 3 Jahre, je ein Drittel.",
               "Wer sich erholt hat (nicht mehr unter den 5 schwächsten), wird getauscht. ETFs gehen nicht pleite – darum die ehrlichere Variante."],
    "revcty": ["Einmal im Jahr: die 2 Länder- bzw. Regionen-ETFs (USA, Europa, Deutschland, Japan, China, Indien, Schwellenländer) mit der schwächsten Entwicklung der letzten 3 Jahre, je die Hälfte.",
               "Wer sich erholt hat (nicht mehr unter den 4 schwächsten), wird getauscht."],
    "value": ["Einmal im Monat: Aktien in ihrer Kaufzone (KGV billiger als in 80 % der eigenen Vergangenheit) mit gutem Qualitätsfilter kaufen, bis zu 10 Plätze à 10 %.",
              "Verkauft wird erst, wenn die Aktie teuer ist (KGV über ihrem 80-%-Wert) oder die Qualität kippt. Freie Plätze liegen im All-World-ETF."],
    "crash": ["Einmal im Monat: liegt der All-World-ETF über seinem Durchschnitt der letzten 10 Monate, ist alles investiert.", "Liegt er darunter: alles verkaufen und aufs Tagesgeld (10-Monats-Regel)."],
    "crashs": ["Wie die strenge Variante, aber unter der 10-Monats-Linie wird nur auf 50 % reduziert.", "Das verpasst weniger schnelle Erholungen und kostet weniger Steuern."],
    "crashsp": ["10-Monats-Regel (streng) mit dem S&P-500-ETF statt All-World."],
    "zwei": ["Täglich nach Börsenschluss: liegt der S&P-500-ETF mehr als 3 % über seiner 200-Tage-Linie, ist alles im Nasdaq-100-ETF. Fällt er mehr als 3 % darunter, alles aufs Tagesgeld.",
             "Gehandelt wird am nächsten Tag. Etwa ein Wechsel im Jahr. Ohne Hebel – auch fürs Altersvorsorgedepot geeignet (dort steuerfrei)."],
    "zweik": ["Wie „Zwei Stufen“, aber raus aufs Tagesgeld nur, wenn BEIDES warnt: der S&P-500-ETF liegt mehr als 3 % unter seiner 200-Tage-Linie UND der Kreditaufschlag (Zinsaufschlag riskanter Firmen, Moody's BAA − AAA) liegt deutlich über seinem 12-Monats-Schnitt.",
              "Der Kreditaufschlag zählt erst zwei Monate später (so spät wird er veröffentlicht). Im Test 1929–2026 mit dem S&P: 11,4 % statt 9,9 % im Jahr bei weniger Wechseln, aber etwas größeren Rückgängen."],
    "sp2": ["Wie „Zwei Stufen“, aber mit einem zweifach gehebelten S&P-500-Fonds statt dem Nasdaq-ETF (nachgebildet: doppelte Tagesrendite, Finanzierung zum Tagesgeld-Zins, 1 % Kosten im Jahr).",
            "Im Test seit 1929 gut 14 % im Jahr, aber Rückgänge bis über 80 % (1929–1932). Nicht fürs Altersvorsorgedepot (Hebel dort nicht erlaubt)."],
    "nqeig": ["Täglich nach Börsenschluss: liegt der Nasdaq-100-ETF mehr als 3 % über seiner eigenen 200-Tage-Linie, alles im Nasdaq-ETF, fällt er mehr als 3 % darunter, alles aufs Tagesgeld.",
              "Gegenprobe zu „Zwei Stufen“: im Schalter-Test war der S&P als Schalter besser als die eigene Linie des Nasdaq."],
    "nqbeide": ["Nasdaq-100-ETF nur, wenn S&P 500 UND Nasdaq 100 beide über ihrer 200-Tage-Linie liegen (±3 % Puffer), sonst Tagesgeld.",
                "Im Schalter-Test die Variante mit den kleinsten Rückgängen seit 2006, dafür etwas weniger Rendite."],
    "drei": ["Einmal im Monat nach dem Monatsschluss: liegt der S&P-500-ETF unter seiner 10-Monats-Linie, alles aufs Tagesgeld (Geldmarkt).",
             "Sonst: liegt der Nasdaq-100-ETF über seiner 10-Monats-Linie, alles in den Nasdaq-100-ETF, sonst in den All-World-ETF. Gehandelt am ersten Handelstag des neuen Monats. Die bisherige Regel des Altersvorsorgedepots."],
    "mixk": ["Zum Start die Hälfte in die Regel „Nasdaq 100: raus nur, wenn Trend UND Kredit warnen“, die andere Hälfte in den All-World-ETF und liegen lassen.",
             "Beide Hälften laufen getrennt weiter, es wird nicht nachgeglichen (spart Steuern). So hängt nicht alles am Nasdaq."],
    "spk": ["Wie „zweik“, aber mit dem S&P-500-ETF statt dem Nasdaq: raus nur, wenn Trend UND Kreditaufschlag warnen."],
    "spu": ["Täglich: S&P-500-ETF halten. Raus aufs Tagesgeld nur, wenn BEIDES warnt: der S&P 500 liegt mehr als 3 % unter seiner 200-Tage-Linie UND die US-Arbeitslosigkeit steigt (Sahm-Regel: 3-Monats-Schnitt 0,5 Punkte über seinem Tief der letzten 12 Monate).",
            "Die Arbeitslosenzahl zählt erst ab dem 8. des Folgemonats (so spät wird sie veröffentlicht). Ein Kurssturz ohne steigende Arbeitslosigkeit wird ausgesessen. Im Test seit 1948: mehr Rendite und kleinere Rückgänge als Halten, aber es gab nur rund elf Rezessionen."],
    "nq2u": ["Wie „Nasdaq 100 2× nur im Aufwärtstrend“, aber raus aufs Tagesgeld nur, wenn ZUSÄTZLICH die Arbeitslosigkeit steigt (Sahm-Regel). Ein Kurssturz ohne Rezession wird mit Hebel ausgesessen.",
             "Neue Variante (v89) – die alte Regel bleibt zum Vergleich. Hohes Risiko, nicht fürs Altersvorsorgedepot."],
    "sp2u": ["Wie „S&P 500 2× nur im Aufwärtstrend“, aber raus nur, wenn ZUSÄTZLICH die Arbeitslosigkeit steigt (Sahm-Regel).", "Neue Variante (v89). Nicht fürs Altersvorsorgedepot."],
    "nqeigu": ["Wie „Nasdaq 100 nach eigener 200-Tage-Linie“, aber raus nur, wenn zusätzlich die Arbeitslosigkeit steigt (Sahm-Regel).", "Neue Variante (v89)."],
    "nqbeideu": ["Nasdaq-100-ETF; raus aufs Tagesgeld nur, wenn S&P ODER Nasdaq unter ihrer Linie liegen UND die Arbeitslosigkeit steigt (Sahm-Regel).", "Neue Variante (v89)."],
    "crashspu": ["Wie „S&P 500 mit Crash-Schutz“ (10-Monats-Regel), aber verkauft wird nur, wenn zusätzlich die Arbeitslosigkeit steigt (Sahm-Regel).", "Neue Variante (v89)."],
    "dreiu": ["Wie „Drei Stufen“, aber aufs Tagesgeld nur, wenn der S&P unter seiner 10-Monats-Linie liegt UND die Arbeitslosigkeit steigt (Sahm-Regel). Sonst Nasdaq oder Welt wie gewohnt.", "Neue Variante (v89)."],
    "sp23": ["S&P-500-ETF halten. Raus aufs Tagesgeld, sobald mindestens 2 von 3 Warnzeichen anschlagen: S&P mehr als 3 % unter der 200-Tage-Linie, Kreditaufschlag im Stress, Arbeitslosigkeit steigt (Sahm-Regel).",
             "Wieder rein, wenn höchstens noch eins warnt. Neue Variante (v89)."],
    "nq23": ["Wie „S&P 500: raus, wenn 2 von 3 warnen“, aber investiert wird in den Nasdaq-100-ETF.", "Neue Variante (v89)."],
    "zweiu": ["Wie „S&P 500: raus nur, wenn Trend UND Arbeitslosigkeit warnen“, aber investiert wird in den Nasdaq-100-ETF.",
              "Gegenprobe zur Kredit-Regel: Im Dotcom-Crash blieb der Kreditaufschlag ruhig und die Nasdaq-Kredit-Regel fiel fast so tief wie der Nasdaq. Die Arbeitslosigkeit stieg 2001 – ob das rechtzeitig war, zeigt der Langzeit-Check."],
    "nq2": ["Wie „Zwei Stufen“, aber mit einem zweifach gehebelten Nasdaq-100-Fonds statt dem normalen ETF (hier nachgebildet: doppelte Tagesrendite, Finanzierung zum Tagesgeld-Zins, 1 % Kosten im Jahr).",
            "Hohes Risiko: Ein Absturz an einem Tag trifft doppelt (19.10.1987 wären es rund −30 % gewesen). Im Test seit 1986 gut 21 % im Jahr, aber Rückgänge bis 63 %. Nicht fürs Altersvorsorgedepot (Hebel dort nicht erlaubt)."],
    "crashdax": ["10-Monats-Regel (streng) mit dem DAX-ETF statt All-World."],
    "multi": ["Einmal im Monat drei Faktoren prüfen: Trend (über der 10-Monats-Linie), Bewertung (Shiller-KGV unter seinem 20-Jahres-Median) und Benner-Zyklus (zwischen Kauf- und Verkaufsjahr).",
              "Es zählen nur Faktoren, die im Langzeit-Test ab 1871 allein etwas gebracht haben. Alle gut: 100 % im All-World-ETF, mindestens die Hälfte: 70 %, sonst 40 %. Rest Tagesgeld."],
    "allw": ["Zum Start alles in den All-World-ETF und liegen lassen.", "Die Messlatte: so legt jemand an, der sich nicht kümmern will."],
    "holdsp": ["Zum Start alles in den S&P-500-ETF und liegen lassen.", "Messlatte für alle Regeln, die mit dem S&P handeln."],
    "holdnq": ["Zum Start alles in den Nasdaq-100-ETF und liegen lassen.", "Messlatte für alle Nasdaq-Regeln: lohnt sich das Umschalten überhaupt gegenüber einfach halten?"],
    "cash": ["Alles auf dem Tagesgeld, verzinst mit dem EZB-Einlagezins.", "Zeigt, ob sich das Risiko überhaupt gelohnt hat."]}
ETF_ROT = ["ALLW", "SXR8.DE", "EXSA.DE", "IS3N.DE", "SXRV.DE", "4GLD.DE"]
CTY = ["SXR8.DE", "EXSA.DE", "EXS1.DE", "DBXJ.DE", "XCS6.DE", "QDV5.DE", "IS3N.DE"]
FV = {}           # Bewertung je Aktie auf dem gemeinsamen Kalender: pe, lo, hi, q


def hold_band(tl, eq, P, cal, step=5):
    """v84: wo lag das Geld? Wechselpunkte [Tag, Anlage] aus der Trade-Liste – Anlage = größter Anteil (ab 50 %), Aktien zusammengefasst, sonst Geldmarkt."""
    ETFS = {"SXRV.DE", "ALLW", "SXR8.DE", "NQ2X", "SP2X", "EXS1.DE", "EXSA.DE", "IS3N.DE", "4GLD.DE", "DBXJ.DE", "XCS6.DE", "QDV5.DE"}
    u = {}; byd = {}; out = []; last = None
    for t_, sym, buy, amt, px_, _r in tl: byd.setdefault(t_, []).append((sym, buy, amt, px_))
    jx = {int(cal[j].timestamp() // 86400): j for j in range(len(cal))}
    for t_ in sorted(byd):
        for sym, buy, amt, px_ in byd[t_]:
            if buy: u[sym] = u.get(sym, 0.0) + amt * (1 - FEE) / px_
            else: u[sym] = max(0.0, u.get(sym, 0.0) - amt / (px_ * (1 - FEE)))
        j = jx.get(t_)
        if j is None or not eq[j] > 0: continue
        w = {}
        for k, q in u.items():
            if q > 1e-9 and P[k][j] > 0:
                g = k if k in ETFS else "Aktien"; w[g] = w.get(g, 0.0) + q * P[k][j] / eq[j]
        top = max(w, key=w.get) if w else None; lab = top if top and w[top] >= 0.5 else ("mix" if sum(w.values()) >= 0.5 else "cash")
        if lab != last: out.append([t_, lab]); last = lab
    return out


def port_run(P, cal, keys, tf_of, rfd, i0, target, rebal, budget=10000.0, tol=0.025, log_trades=False):
    """Depot mit mehreren Werten: Steuer (Abgeltungsteuer, Teilfreistellung je Wert, Pauschbetrag, Verlustvortrag, FIFO), Gebühr, Zins aufs Bargeld."""
    n = len(cal); cash = budget; lots = {k: [] for k in keys}; yG = carry = 0.0; yr = None; trades = 0; pk = budget; mdd = 0.0
    eq = np.full(n, np.nan); tl = []; H = set()
    U = lambda k: sum(l[0] for l in lots[k])
    for j in range(i0, n):
        y = cal[j].year
        if yr is None:
            yr = y
        if y != yr:
            g = yG + carry
            if g < 0: carry = g
            else: carry = 0.0; cash -= 0.0 if NOTAX[0] else max(0.0, g - FREE) * RATE
            yG, yr = 0.0, y
        if j > i0 and cash > 0:
            cash *= 1 + rfd[j] / 100 / 252
        if rebal(j):
            tw = target(j)
            if tw is not None:
                held = list(H)
                val = cash + sum(U(k) * P[k][j] for k in held)
                # erst verkaufen …
                for k in held:
                    px = P[k][j]
                    if not px > 0: continue
                    cur = U(k) * px / val; w = tw.get(k, 0.0)
                    if cur > w + tol or (w == 0 and cur > 0):
                        need = (cur - w) * val / px; sp = sc = 0.0
                        for l in lots[k]:
                            if need <= 0: break
                            q = min(l[0], need); part = q / l[0]; pr = q * px * (1 - FEE); cs = l[1] * part
                            yG += (pr - cs) * tf_of[k]; cash += pr; l[0] -= q; l[1] -= cs; need -= q; sp += pr; sc += cs
                        lots[k] = [l for l in lots[k] if l[0] > 1e-12]; trades += 1
                        if not lots[k]: H.discard(k)
                        if log_trades: tl.append([int(cal[j].timestamp() // 86400), k, 0, round(sp, 2), round(px, 4), round((sp / sc - 1) * 100, 1) if sc > 0 else None])
                # … dann kaufen
                for k, w in sorted(tw.items(), key=lambda x: -x[1]):
                    px = P[k][j]
                    if not px > 0: continue
                    cur = U(k) * px / val
                    if cur < w - tol:
                        spend = min(cash, (w - cur) * val)
                        if spend > 1:
                            lots[k].append([spend * (1 - FEE) / px, spend]); cash -= spend; trades += 1; H.add(k)
                            if log_trades: tl.append([int(cal[j].timestamp() // 86400), k, 1, round(spend, 2), round(px, 4), None])
        v = cash + sum(U(k) * P[k][j] for k in H); eq[j] = v; pk = max(pk, v); mdd = min(mdd, v / pk - 1)
    v = cash + sum(U(k) * P[k][n - 1] for k in H)
    g = yG + carry + sum((sum(l[0] for l in lots[k]) * P[k][n - 1] - sum(l[1] for l in lots[k])) * tf_of[k] for k in H)
    net = v - (0.0 if NOTAX[0] else max(0.0, g - FREE) * RATE)
    hold = {k: round(U(k) * P[k][n - 1] / v, 3) for k in H if v > 0}
    return {"net": net, "eq": eq, "mdd": mdd * 100, "trades": trades, "hold": hold, "tl": tl}


def portfolio(P, cal, meta, rfd, i0, key, budget=10000.0, log_trades=False):
    keys = list(P.keys()); n = len(cal); tf_of = {k: meta[k]["tf"] for k in keys}
    mon = np.array([d.year * 12 + d.month for d in cal]); first = np.r_[True, mon[1:] != mon[:-1]]
    monthly = lambda j: j == i0 or first[j]
    stocks = [k for k in keys if meta[k]["art"] == "A"]; sectors = [k for k in keys if meta[k]["tile"] == "sector"]
    def mom(j, cands, lb, skip=0):
        r = {}
        for k in cands:
            a, b = P[k][j - skip] if j - skip >= 0 else np.nan, P[k][j - lb] if j - lb >= 0 else np.nan
            if a > 0 and b > 0: r[k] = a / b - 1
        return r
    if key == "allw":
        return port_run(P, cal, keys, tf_of, rfd, i0, lambda j: {"ALLW": 1.0}, lambda j: j == i0, budget, log_trades=log_trades)
    if key in ("holdsp", "holdnq"):     # v84: weitere Messlatten
        u = "SXR8.DE" if key == "holdsp" else "SXRV.DE"
        if u not in P: return None
        return port_run(P, cal, keys, tf_of, rfd, i0, lambda j: {u: 1.0}, lambda j: j == i0, budget, log_trades=log_trades)
    if key == "cash":
        return port_run(P, cal, keys, tf_of, rfd, i0, lambda j: {}, lambda j: False, budget)
    if key == "mom10":
        def t(j):
            r = mom(j, stocks, 252, 21); top = sorted(r, key=lambda k: -r[k])[:10]
            return {k: 0.1 for k in top} if len(top) >= 5 else None
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, log_trades=log_trades)
    if key == "lowvol":
        def t(j):
            if j < 253: return None
            v = {}
            for k in stocks:
                w = P[k][j - 252:j + 1]
                if np.all(w > 0): v[k] = float(np.std(np.diff(np.log(w))))
            top = sorted(v, key=lambda k: v[k])[:10]
            return {k: 0.1 for k in top} if len(top) >= 5 else None
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, log_trades=log_trades)
    if key == "etfrot":
        def t(j):
            r = mom(j, [k for k in ETF_ROT if k in P], 126); pos = sorted([k for k in r if r[k] > 0], key=lambda k: -r[k])[:2]
            return {k: 0.5 for k in pos}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, log_trades=log_trades)
    if key == "secrot":
        def t(j):
            r = mom(j, sectors, 126); pos = sorted([k for k in r if r[k] > 0], key=lambda k: -r[k])[:3]
            return {k: 1 / 3 for k in pos} if pos else {"ALLW": 1.0}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, log_trades=log_trades)
    if key == "reserve":
        st = {"lvl": 0.8, "hi": 0.0}
        def t(j):
            px = P["ALLW"][j]; st["hi"] = max(st["hi"], px); dd = px / st["hi"] - 1
            if dd <= -0.30: st["lvl"] = 1.0
            elif dd <= -0.20: st["lvl"] = max(st["lvl"], 0.9)
            return {"ALLW": st["lvl"]}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, lambda j: True, budget, tol=0.05, log_trades=log_trades)
    yearly = lambda j: j == i0 or (j > 0 and cal[j].year != cal[j - 1].year)
    if key in ("value", "revq") and len(FV) < 20:
        return None
    if key in ("rev", "revq"):
        bysec = {}
        for k in stocks:
            if SECT.get(k): bysec.setdefault(SECT[k], []).append(k)
        held = {}
        def t(j):
            r = mom(j, stocks, 756)
            out = {}; secs = [sc for sc, L in bysec.items() if sum(1 for k in L if k in r) >= 3]
            if len(secs) < 5: return None
            for sc in secs:
                L = sorted([k for k in bysec[sc] if k in r], key=lambda k: r[k]); weak = L[:max(1, len(L) // 2)]
                cur = held.get(sc)
                if key == "rev":
                    pick = cur if cur in weak else L[0]
                else:
                    ok = lambda k: k in FV and FV[k]["q"][j] == 1 and FV[k]["pe"][j] > 0
                    if cur in weak and ok(cur): pick = cur
                    else:
                        c2 = [k for k in L[:2] if ok(k)]
                        pick = min(c2, key=lambda k: FV[k]["pe"][j]) if c2 else None
                held[sc] = pick
                if pick: out[pick] = out.get(pick, 0) + 1 / len(secs)
                else: out["ALLW"] = out.get("ALLW", 0) + 1 / len(secs)
            return out
        return port_run(P, cal, keys, tf_of, rfd, i0, t, yearly, budget, log_trades=log_trades)
    if key in ("revetf", "revcty"):
        cands, nb, keep = (([k for k in sectors], 3, 5) if key == "revetf" else ([k for k in CTY if k in P], 2, 4))
        held = []
        def t(j):
            r = mom(j, cands, 756)
            if len(r) < nb + 2: return None
            L = sorted(r, key=lambda k: r[k]); kept = [k for k in held if k in L[:keep]]
            for k in L:
                if len(kept) >= nb: break
                if k not in kept: kept.append(k)
            held[:] = kept[:nb]
            return {k: 1 / nb for k in held}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, yearly, budget, log_trades=log_trades)
    if key == "value":
        held = set()
        def t(j):
            if not FV: return None
            for k in list(held):
                f = FV[k]
                if f["q"][j] == 0 or (f["pe"][j] > 0 and f["hi"][j] > 0 and f["pe"][j] >= f["hi"][j]) or not f["pe"][j] > 0:
                    held.discard(k)
            if len(held) < 10:
                c = [k for k in FV if k not in held and k in P and P[k][j] > 0 and FV[k]["q"][j] == 1 and FV[k]["pe"][j] > 0 and FV[k]["lo"][j] > 0 and FV[k]["pe"][j] <= FV[k]["lo"][j]]
                for k in sorted(c, key=lambda k: FV[k]["pe"][j] / FV[k]["lo"][j])[:10 - len(held)]:
                    held.add(k)
            out = {k: 0.1 for k in held}
            if len(held) < 10: out["ALLW"] = 0.1 * (10 - len(held))
            return out
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, tol=0.04, log_trades=log_trades)
    if key == "multi":
        use = MF.get("use") or []
        mstart = np.flatnonzero(first)
        def t(j):
            prev = mstart[mstart <= j][-11:-1]; good = []
            if "trend" in use:
                ma = np.nanmean(P["ALLW"][prev]) if len(prev) >= 10 else np.nan
                good.append(not (ma > 0) or P["ALLW"][j] > ma)
            if "cape" in use and MF.get("cape"):
                mk = cal[j].year * 12 + cal[j].month; ks = [k for k in MF["cape"] if k < mk]
                good.append(MF["cape"][max(ks)] if ks else True)
            if "benner" in use:
                good.append(benner_in(cal[j].year))
            fr = sum(good) / len(good) if good else 1.0
            return {"ALLW": 1.0 if fr >= 0.999 else 0.7 if fr >= 0.5 else 0.4}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, tol=0.05, log_trades=log_trades)
    if key in ("zweik", "spk", "zweiu", "spu"):     # v80: raus nur, wenn S&P-Linie UND Kreditaufschlag warnen · v88: …UND Arbeitslosigkeit (Sahm-Regel)
        u = "SXRV.DE" if key in ("zweik", "zweiu") else "SXR8.DE"; s_ = "SXR8.DE"; F_ = BOT_IN.get("fredm")
        if u not in P or s_ not in P or F_ is None: return None
        if key in ("zweik", "spk"):
            if not {"BAA", "AAA"} <= set(F_.columns): return None
            m_ = F_[["BAA", "AAA"]].dropna(); cs = m_["BAA"] - m_["AAA"]; cs.index = cs.index + pd.offsets.MonthBegin(2)
            stress = (cs > cs.rolling(12, min_periods=12).mean() + 0.10).reindex(pd.DatetimeIndex(cal), method="ffill").fillna(False).values.astype(bool)
        else:
            if "UNRATE" not in F_.columns: return None
            stress = sahm_of(ur_month(F_)[0], 0.5)[0].reindex(pd.DatetimeIndex(cal), method="ffill").fillna(False).values.astype(bool)
        px = P[s_]; ma = pd.Series(px).rolling(200, min_periods=200).mean().values; st = np.zeros(n, np.int8); cur = 0
        for j in range(n):
            if ma[j] == ma[j]:
                if cur == 0 and px[j] > ma[j] * 1.03: cur = 1
                elif cur == 1 and px[j] < ma[j] * 0.97: cur = 0
            st[j] = cur
        ok = ((st == 1) | ~stress).astype(np.int8); sg = np.r_[0, ok[:-1]]
        return port_run(P, cal, keys, tf_of, rfd, i0, lambda j: ({u: 1.0} if sg[j] else {}), lambda j: j == i0 or sg[j] != sg[j - 1], budget, tol=0.05, log_trades=log_trades)
    if key in ("nq2u", "sp2u", "nqeigu", "nqbeideu", "sp23", "nq23"):     # v89: neue Varianten mit Arbeitslosigkeit (alte bleiben unverändert)
        u = {"nq2u": "NQ2X", "sp2u": "SP2X", "nqeigu": "SXRV.DE", "nqbeideu": "SXRV.DE", "sp23": "SXR8.DE", "nq23": "SXRV.DE"}[key]; s_ = "SXR8.DE"
        if u not in P or s_ not in P or "SXRV.DE" not in P: return None
        sah = warn_on(cal, "ur")
        if sah is None: return None
        def sw2(px):
            ma = pd.Series(px).rolling(200, min_periods=200).mean().values; st = np.zeros(n, np.int8); cur = 0
            for j in range(n):
                if ma[j] == ma[j]:
                    if cur == 0 and px[j] > ma[j] * 1.03: cur = 1
                    elif cur == 1 and px[j] < ma[j] * 0.97: cur = 0
                st[j] = cur
            return st
        st = sw2(P["SXRV.DE"]) if key == "nqeigu" else (sw2(P[s_]) & sw2(P["SXRV.DE"])) if key == "nqbeideu" else sw2(P[s_])
        if key in ("sp23", "nq23"):
            kr = warn_on(cal, "kred")
            if kr is None: return None
            ok = ((st == 0).astype(int) + kr.astype(int) + sah.astype(int) < 2).astype(np.int8)
        else:
            ok = ((st == 1) | ~sah).astype(np.int8)
        sg = np.r_[0, ok[:-1]]
        return port_run(P, cal, keys, tf_of, rfd, i0, lambda j: ({u: 1.0} if sg[j] else {}), lambda j: j == i0 or sg[j] != sg[j - 1], budget, tol=0.05, log_trades=log_trades)
    if key in ("zwei", "nq2", "sp2", "nqeig", "nqbeide"):     # v78/v83: Schalter = 200-Tage-Linie ±3 %, Handel am Folgetag
        u = {"zwei": "SXRV.DE", "nq2": "NQ2X", "sp2": "SP2X", "nqeig": "SXRV.DE", "nqbeide": "SXRV.DE"}[key]; s_ = "SXR8.DE"
        if u not in P or s_ not in P: return None
        def sw_(px):
            ma = pd.Series(px).rolling(200, min_periods=200).mean().values; st = np.zeros(n, np.int8); cur = 0
            for j in range(n):
                if ma[j] == ma[j]:
                    if cur == 0 and px[j] > ma[j] * 1.03: cur = 1
                    elif cur == 1 and px[j] < ma[j] * 0.97: cur = 0
                st[j] = cur
            return st
        st = sw_(P["SXRV.DE"]) if key == "nqeig" else (sw_(P[s_]) & sw_(P["SXRV.DE"])) if key == "nqbeide" else sw_(P[s_])
        sg = np.r_[0, st[:-1]]
        return port_run(P, cal, keys, tf_of, rfd, i0, lambda j: ({u: 1.0} if sg[j] else {}), lambda j: j == i0 or sg[j] != sg[j - 1], budget, tol=0.05, log_trades=log_trades)
    if key in ("crash", "crashs", "crashsp", "crashdax", "crashspu"):
        u = {"crash": "ALLW", "crashs": "ALLW", "crashsp": "SXR8.DE", "crashdax": "EXS1.DE", "crashspu": "SXR8.DE"}[key]
        if u not in P: return None
        lo_w = 0.5 if key == "crashs" else 0.0
        sah = warn_on(cal, "ur") if key == "crashspu" else None
        if key == "crashspu" and sah is None: return None
        mstart = np.flatnonzero(first)
        def t(j):
            prev = mstart[mstart <= j][-11:-1]          # Monatsanfänge der letzten 10 Monate
            if len(prev) < 10: return {u: 1.0}
            px = P[u][j]; ma = np.nanmean(P[u][prev])
            return {u: 1.0 if not (ma > 0) or px > ma or (sah is not None and not sah[j]) else lo_w}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, tol=0.05, log_trades=log_trades)
    if key in ("drei", "dreiu"):     # v82: Drei Stufen (bisherige Altersvorsorge-Regel) mit ETFs · v89 dreiu: Geldmarkt nur mit Arbeitslosigkeit
        s_, q_ = "SXR8.DE", "SXRV.DE"
        if s_ not in P or q_ not in P or "ALLW" not in P: return None
        sah = warn_on(cal, "ur") if key == "dreiu" else None
        if key == "dreiu" and sah is None: return None
        mends = [j for j in range(n - 1) if first[j + 1]]; pos = {j: i for i, j in enumerate(mends)}
        def t(j):
            if j == 0 or (j - 1) not in pos: return None
            k = pos[j - 1]
            if k < 9: return {"ALLW": 1.0}
            ix = mends[k - 9:k + 1]; ls = float(np.mean(P[s_][ix])); lq = float(np.mean(P[q_][ix]))
            if not P[s_][j - 1] > ls and (sah is None or sah[j - 1]): return {}
            return {q_: 1.0} if P[q_][j - 1] > lq else {"ALLW": 1.0}
        return port_run(P, cal, keys, tf_of, rfd, i0, t, monthly, budget, tol=0.05, log_trades=log_trades)
    if key == "mixk":     # v81: halb Nasdaq-Kredit-Regel, halb All-World, getrennt, ohne Nachgleichen
        b = portfolio(P, cal, meta, rfd, i0, "zweik", budget * 0.5, log_trades)
        if b is None: return None
        a = portfolio(P, cal, meta, rfd, i0, "allw", budget * 0.5, log_trades)
        hold = {}
        tot = (a["eq"][n - 1] + b["eq"][n - 1]) or 1
        for r, part in ((a, a["eq"][n - 1] / tot), (b, b["eq"][n - 1] / tot)):
            for k, w in r["hold"].items(): hold[k] = round(hold.get(k, 0) + w * part, 3)
        eq = a["eq"] + b["eq"]; pkv = np.fmax.accumulate(np.where(np.isnan(eq), -np.inf, eq)); dd = np.nanmin(eq / pkv - 1)
        return {"net": a["net"] + b["net"], "eq": eq, "mdd": float(dd) * 100, "trades": a["trades"] + b["trades"], "hold": hold, "tl": sorted(a["tl"] + b["tl"])}
    if key == "core":
        a = portfolio(P, cal, meta, rfd, i0, "allw", budget * 0.8, log_trades)
        b = portfolio(P, cal, meta, rfd, i0, "mom10", budget * 0.2, log_trades)
        hold = {}
        tot = (a["eq"][n - 1] + b["eq"][n - 1]) or 1
        for r, part in ((a, a["eq"][n - 1] / tot), (b, b["eq"][n - 1] / tot)):
            for k, w in r["hold"].items(): hold[k] = round(hold.get(k, 0) + w * part, 3)
        eq = a["eq"] + b["eq"]; pkv = np.fmax.accumulate(np.where(np.isnan(eq), -np.inf, eq)); dd = np.nanmin(eq / pkv - 1)
        return {"net": a["net"] + b["net"], "eq": eq, "mdd": float(dd) * 100, "trades": a["trades"] + b["trades"], "hold": hold, "tl": sorted(a["tl"] + b["tl"])}
    raise KeyError(key)


# ------------------------------------------------------------------ Fundamentaldaten (Version 4)
# USA: SEC-Geschäftszahlen (XBRL, kostenlos, etwa ab 2009) – jede Zahl zählt erst ab dem Tag, an dem sie veröffentlicht wurde.
# Übrige Länder: Yahoo-Kennzahlen der letzten Jahre (Veröffentlichung pauschal 60 bzw. 90 Tage nach Periodenende angenommen).
_own = (os.environ.get("GITHUB_REPOSITORY", "aktien-dashboard/x").split("/")[0] or "aktien-dashboard")
_mail = os.environ.get("SEC_EMAIL", "").strip() or f"{_own}@users.noreply.github.com"
SEC_UA = {"User-Agent": f"Aktien-Dashboard {_mail}", "Accept-Encoding": "gzip, deflate", "Host": "data.sec.gov"}
DIAG = {"sec": [], "yf": []}       # erste Fehlermeldungen je Quelle (für Paket 4)


def diag(k, m):
    if len(DIAG[k]) < 12:
        DIAG[k].append(str(m)[:200])
DAY0 = dt.date(1970, 1, 1)


def dnum(s):
    return (dt.date.fromisoformat(s[:10]) - DAY0).days


def prev_site(name):
    """Datei aus dem letzten veröffentlichten Lauf (GitHub Pages) lesen – so wächst die Historie ohne Datenbank."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if OFFLINE or "/" not in repo:
        return None
    own, rp = repo.split("/", 1)
    try:
        r = requests.get(f"https://{own.lower()}.github.io/{rp}/data/{name}", timeout=20, headers=UA)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def sec_get(url):
    h = dict(SEC_UA); h["Host"] = url.split("/")[2]
    for i in range(3):
        try:
            r = requests.get(url, headers=h, timeout=25)
            if r.status_code == 404:
                return None
            if r.status_code >= 400 and r.status_code != 429:
                diag("sec", f"{url.split('/')[-1]}: HTTP {r.status_code} {r.text[:100]!r}"); return None
            if r.status_code == 429:
                time.sleep(3 * (i + 1)); continue
            r.raise_for_status(); time.sleep(0.12)
            return r.json()
        except Exception as e:
            if i == 2: diag("sec", f"{url.split('/')[-1]}: {e}")
            time.sleep(1.5 * (i + 1))
    return None


FLOW = {"eps": ["EarningsPerShareDiluted", "EarningsPerShareBasic", "EarningsPerShareBasicAndDiluted"], "ni": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
        "rev": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet", "RevenuesNetOfInterestExpense"],
        # v22: weitere Kennzahlen (freiwillig – fehlen sie, bleibt die Anzeige leer)
        "gp": ["GrossProfit"], "op": ["OperatingIncomeLoss"], "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
        "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"], "intx": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
        "div": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock", "PaymentsOfOrdinaryDividends", "DividendsCommonStockCash", "DividendsCommonStock", "DividendsCash"],
        "dps": ["CommonStockDividendsPerShareDeclared", "CommonStockDividendsPerShareCashPaid"],   # v40: Dividende je Aktie als Ersatz (J&J, Pfizer)
        "shr": ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasicAndDiluted", "WeightedAverageNumberOfSharesOutstandingBasic"],
        "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"]}   # v39: Bruttomarge = Umsatz − Herstellkosten, wenn „GrossProfit“ fehlt
INST = {"liab": ["Liabilities"], "assets": ["Assets"], "eq": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]}


def ttm_from_facts(rows):
    """rows: [(start, end, val, filed)] → [(verfügbar ab, TTM-Wert, Periodenende)] – Quartale, Q4 aus dem Jahreswert abgeleitet."""
    first = {}
    for s, e, v, f in rows:
        k = (s, e)
        if k not in first or f < first[k][1]:
            first[k] = (v, f)
    q, ann = {}, []
    for (s, e), (v, f) in first.items():
        d = e - s
        if 80 <= d <= 100:
            if e not in q or f < q[e][1]:
                q[e] = (v, f)
        elif 350 <= d <= 380:
            ann.append((e, v, f))
    for e, v, f in ann:                         # Q4 = Jahr − drei Quartale
        inq = sorted(x for x in q if e - 300 < x < e - 20)
        if e not in q and len(inq) == 3:
            q[e] = (v - sum(q[x][0] for x in inq), f)
    ends = sorted(q); out = []
    for i in range(3, len(ends)):
        w = ends[i - 3:i + 1]
        if w[-1] - w[0] <= 300:
            out.append((max(q[x][1] for x in w), sum(q[x][0] for x in w), w[-1]))
    for e, v, f in ann:                         # Jahreswerte als Rückfall, falls Quartale fehlen
        if not any(abs(o[2] - e) < 20 for o in out):
            out.append((f, v, e))
    return sorted(out)


def sec_fund(cikmap, sym):
    cik = cikmap.get(sym.upper()) or cikmap.get(sym.upper().replace("-", ".")) or cikmap.get(sym.upper().replace("-", ""))
    if not cik:
        return None
    res = {"src": "SEC", "cur": "USD"}
    for key, tags in list(FLOW.items()) + list(INST.items()):
        for tag in tags:
            j = sec_get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/{tag}.json")
            if not j:
                continue
            units = j.get("units", {})
            arr = units.get("USD/shares") if key in ("eps", "dps") else (units.get("shares") if key == "shr" else units.get("USD"))
            if not arr:
                continue
            if key in FLOW:
                rows = [(dnum(x["start"]), dnum(x["end"]), float(x["val"]), dnum(x["filed"])) for x in arr if x.get("start") and str(x.get("form", "")).startswith("10-")]
                if key == "eps":   # v27: jeden gemeldeten Gewinn je Aktie auf die heutige Aktienzahl umrechnen (Splits nach dem Meldetag), sonst mischt das 12-Monats-Fenster alte und neue Aktien (z. B. Booking)
                    SP = [(int(d.timestamp() // 86400), r) for d, r in (YX.get(sym, (None, []))[1] or []) if r and abs(r - 1) > 1e-6]
                    if SP:
                        fac = lambda f_: float(np.prod([r for d, r in SP if d > f_])) if any(d > f_ for d, r in SP) else 1.0
                        rows = [(a_, e_, v_ / fac(f_), f_) for a_, e_, v_, f_ in rows]
                        res["epsadj"] = 1
                if key == "shr":   # v40: Aktienzahl ist kein Fluss – je Periodenende den letzten Wert nehmen
                    lastq = {}
                    for a_, e_, v_, f_ in rows:
                        if e_ not in lastq or f_ < lastq[e_][1]: lastq[e_] = (v_, f_)
                    v = sorted((f_, v_, e_) for e_, (v_, f_) in lastq.items())
                else:
                    v = ttm_from_facts(rows)
            else:
                first = {}
                for x in arr:
                    if str(x.get("form", "")).startswith("10-"):
                        e, f = dnum(x["end"]), dnum(x["filed"])
                        if e not in first or f < first[e][1]:
                            first[e] = (float(x["val"]), f)
                v = sorted((f, val, e) for e, (val, f) in first.items())
            if len(v) >= (4 if key in ("eps", "ni", "rev", "liab", "assets") else 1):
                # v32: nicht beim ersten passenden Begriff aufhören – Firmen wechseln den Begriff (Apple: „Revenues“ bis 2018,
                # danach „RevenueFromContract…“). Den aktuellsten nehmen und ältere Werte der anderen Begriffe ergänzen.
                if key not in res:
                    res[key] = v
                    if key not in ("rev", "gp", "op", "ni", "eps", "cogs", "div", "dps"):   # v39: auch beim Gewinn weitersuchen – Firmen benennen die Zeile um (Booking, Mastercard, Caterpillar …)
                        break
                else:
                    old = res[key]
                    new, oth = (v, old) if v[-1][2] > old[-1][2] else (old, v)
                    have = [x[2] for x in new]
                    res[key] = sorted(new + [x for x in oth if all(abs(x[2] - h) > 20 for h in have)])
    if "eps" not in res and res.get("ni") and res.get("shr"):   # v40: kein Gewinn je Aktie gemeldet (Visa: nur je Aktienklasse) → Gewinn ÷ Aktienzahl
        se = np.array([x[2] for x in res["shr"]], float); sv = np.array([x[1] for x in res["shr"]], float)
        SP = [(int(d.timestamp() // 86400), r) for d, r in (YX.get(sym, (None, []))[1] or []) if r and abs(r - 1) > 1e-6]
        fac = lambda f_: float(np.prod([r for d, r in SP if d > f_])) if any(d > f_ for d, r in SP) else 1.0
        out = []
        for a_, v_, e_ in res["ni"]:
            i = int(np.searchsorted(se, e_ + 20, side="right")) - 1
            if i >= 0 and abs(se[i] - e_) < 200 and sv[i] > 0:
                out.append((a_, v_ / (sv[i] * fac(a_)), e_))
        if len(out) >= 4:
            res["eps"] = out; res["epsadj"] = 1; res["epsnote"] = "Gewinn ÷ Aktienzahl (SEC)"
            diag("sec", f"{sym}: Gewinn je Aktie aus Gewinn ÷ Aktienzahl")
    if "eps" not in res:
        diag("sec", f"{sym}: kein Gewinn je Aktie bei der SEC – nehme Yahoo ({', '.join(sorted(k for k in res if k not in ('src', 'cur'))) or 'nichts'})")
    res.pop("shr", None)
    return res if "eps" in res else None


YF_TYPES = ["quarterlyDilutedEPS", "annualDilutedEPS", "quarterlyBasicEPS", "annualBasicEPS", "annualDilutedAverageShares", "annualBasicAverageShares", "quarterlyDilutedAverageShares",
            "annualOrdinarySharesNumber", "quarterlyOrdinarySharesNumber", "annualShareIssued", "quarterlyShareIssued", "quarterlyTotalRevenue", "annualTotalRevenue", "quarterlyNetIncome", "annualNetIncome",
            "annualTotalLiabilitiesNetMinorityInterest", "annualTotalAssets",
            "quarterlyGrossProfit", "annualGrossProfit", "quarterlyOperatingIncome", "annualOperatingIncome", "quarterlyOperatingCashFlow", "annualOperatingCashFlow",
            "quarterlyCapitalExpenditure", "annualCapitalExpenditure", "quarterlyInterestExpense", "annualInterestExpense", "quarterlyCashDividendsPaid", "annualCashDividendsPaid", "annualStockholdersEquity",
            "quarterlyOperatingRevenue", "annualOperatingRevenue", "quarterlyCostOfRevenue", "annualCostOfRevenue"]   # v40: Ersatz für Umsatz und Herstellkosten


CRUMB = {}


def yf_crumb():
    """Yahoo verlangt teils ein Cookie + 'Crumb' – einmal holen und wiederverwenden."""
    if "c" not in CRUMB:
        CRUMB["c"] = None
        try:
            S.get("https://fc.yahoo.com", timeout=15)
            c = S.get("https://query2.finance.yahoo.com/v1/test/getcrumb", timeout=15)
            if c.status_code == 200 and c.text and "<" not in c.text:
                CRUMB["c"] = c.text.strip()
            else:
                diag("yf", f"Crumb: HTTP {c.status_code} {c.text[:80]!r}")
        except Exception as e:
            diag("yf", f"Crumb: {e}")
    return CRUMB["c"]


def yf_shares_now(sym):
    c = yf_crumb()
    for host in ("query2", "query1"):
        try:
            q = {"symbols": sym}
            if c: q["crumb"] = c
            r = S.get(f"https://{host}.finance.yahoo.com/v7/finance/quote", params=q, timeout=20)
            if r.status_code == 200:
                x = ((r.json().get("quoteResponse") or {}).get("result") or [{}])[0]
                v = x.get("sharesOutstanding") or x.get("impliedSharesOutstanding")
                if v: return float(v)
            else:
                diag("yf", f"{sym} Aktienzahl: HTTP {r.status_code}")
        except Exception as e:
            diag("yf", f"{sym} Aktienzahl: {str(e)[:60]}")
    return None


YSEC = {"Technology": "it", "Communication Services": "com", "Consumer Cyclical": "cd", "Consumer Defensive": "st", "Healthcare": "hc", "Financial Services": "fin",
        "Energy": "en", "Industrials": "ind", "Utilities": "ut", "Basic Materials": "mat", "Real Estate": "re"}
SECX = {}
def yf_sector(sym):
    """v27: Sektor für Werte, die nicht in der festen Liste stehen (z. B. aus wunsch.txt) – von Yahoo (assetProfile)."""
    if OFFLINE: return None
    if sym in SECX: return SECX[sym]
    out = None
    try:
        c = yf_crumb()
        r = S.get(f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{sym}", params={"modules": "assetProfile", **({"crumb": c} if c else {})}, timeout=20)
        if r.status_code == 200:
            ap = (((r.json().get("quoteSummary") or {}).get("result") or [{}])[0] or {}).get("assetProfile") or {}
            out = YSEC.get(ap.get("sector"))
    except Exception as e:
        diag("yf", f"{sym} Sektor: {str(e)[:60]}")
    SECX[sym] = out
    return out


def yf_fund(sym):
    p = {"symbol": sym, "type": ",".join(YF_TYPES), "period1": 1262304000, "period2": int(time.time())}
    j = None
    for host, crumb in (("query2", False), ("query1", False), ("query2", True)):
        q = dict(p)
        if crumb:
            c = yf_crumb()
            if not c: break
            q["crumb"] = c
        try:
            r = S.get(f"https://{host}.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{sym}", params=q, timeout=25)
            if r.status_code != 200:
                diag("yf", f"{sym} {host}{' +crumb' if crumb else ''}: HTTP {r.status_code} {r.text[:80]!r}"); continue
            j = r.json(); res = (j.get("timeseries") or {}).get("result") or []
            if any(len(x) > 2 for x in res):
                break
            diag("yf", f"{sym} {host}{' +crumb' if crumb else ''}: leere Antwort ({len(res)} Teile)"); j = None
        except Exception as e:
            diag("yf", f"{sym} {host}: {e}")
    if not j:
        return None
    got, cur = {}, None
    for r in (j.get("timeseries") or {}).get("result") or []:
        ty = (r.get("meta") or {}).get("type", [None])[0]
        pts = [p for p in (r.get(ty) or []) if p and p.get("reportedValue")]
        if pts:
            got[ty] = [(dnum(p["asOfDate"]), float(p["reportedValue"]["raw"])) for p in pts]
            cur = cur or pts[-1].get("currencyCode")
    if not got:
        diag("yf", f"{sym}: Antwort ohne Werte"); return None
    res = {"src": "Yahoo", "cur": cur}
    for key, qn, an in (("eps", "quarterlyDilutedEPS", "annualDilutedEPS"), ("rev", "quarterlyTotalRevenue", "annualTotalRevenue"), ("ni", "quarterlyNetIncome", "annualNetIncome")):
        rows = [(e - 91, e, v, e + 60) for e, v in got.get(qn, [])] + [(e - 365, e, v, e + 90) for e, v in got.get(an, [])]
        if rows:
            res[key] = ttm_from_facts(rows)
    if not res.get("rev"):                       # v40: manche Auslandswerte melden nur „OperatingRevenue“
        rows = [(e - 91, e, v, e + 60) for e, v in got.get("quarterlyOperatingRevenue", [])] + [(e - 365, e, v, e + 90) for e, v in got.get("annualOperatingRevenue", [])]
        if rows: res["rev"] = ttm_from_facts(rows)
    if not res.get("rev"):
        diag("yf", f"{sym}: kein Umsatz – geliefert: {', '.join(sorted(got))[:160]}")
    if not res.get("eps"):                       # Ersatz 1: einfacher Gewinn je Aktie
        rows = [(e - 91, e, v, e + 60) for e, v in got.get("quarterlyBasicEPS", [])] + [(e - 365, e, v, e + 90) for e, v in got.get("annualBasicEPS", [])]
        if rows: res["eps"] = ttm_from_facts(rows)
    if not res.get("eps") and res.get("ni"):                    # Ersatz 2: Gewinn (12 Monate) ÷ Aktienzahl
        shs = []
        for k in ("quarterlyOrdinarySharesNumber", "annualOrdinarySharesNumber", "quarterlyShareIssued", "annualShareIssued", "quarterlyDilutedAverageShares", "annualDilutedAverageShares", "annualBasicAverageShares"):
            shs += [(e, v) for e, v in got.get(k, []) if v and v > 0]
        src = "Bilanz"
        if not shs:                                             # Ersatz 3: heutige Aktienzahl für alle Zeitpunkte
            n_now = yf_shares_now(sym)
            if n_now:
                shs = [(0, n_now)]; src = "heute"
        if shs:
            shs.sort(); se = np.array([x[0] for x in shs]); sv = np.array([x[1] for x in shs], float)
            def shares_at(e):
                i = int(np.searchsorted(se, e + 45, side="right")) - 1
                return sv[max(0, i)]
            res["eps"] = [(a, v / shares_at(e), e) for a, v, e in res["ni"]]
            res["epsnote"] = f"Gewinn ÷ Aktienzahl ({src})"
            diag("yf", f"{sym}: Gewinn je Aktie aus Gewinn ÷ Aktienzahl ({src})") if src == "heute" else None
    for key, an in (("liab", "annualTotalLiabilitiesNetMinorityInterest"), ("assets", "annualTotalAssets"), ("eq", "annualStockholdersEquity")):
        if got.get(an):
            res[key] = sorted((e + 90, v, e) for e, v in got[an])
    for key, qn, an in (("gp", "quarterlyGrossProfit", "annualGrossProfit"), ("op", "quarterlyOperatingIncome", "annualOperatingIncome"), ("ocf", "quarterlyOperatingCashFlow", "annualOperatingCashFlow"),
                        ("capex", "quarterlyCapitalExpenditure", "annualCapitalExpenditure"), ("intx", "quarterlyInterestExpense", "annualInterestExpense"), ("div", "quarterlyCashDividendsPaid", "annualCashDividendsPaid"), ("cogs", "quarterlyCostOfRevenue", "annualCostOfRevenue")):
        try:
            ab = key in ("capex", "div")
            rows = [(e - 91, e, abs(v) if ab else v, e + 60) for e, v in got.get(qn, [])] + [(e - 365, e, abs(v) if ab else v, e + 90) for e, v in got.get(an, [])]
            if rows: res[key] = ttm_from_facts(rows)
        except Exception:
            pass
    if not res.get("eps"):
        diag("yf", f"{sym}: kein Gewinn je Aktie – geliefert: {', '.join(sorted(got)) or 'nichts'}")
    return res if res.get("eps") else None


FUNDLOG = []
ADR = {"TSM": 5, "BABA": 8, "TM": 10, "SONY": 1, "HDB": 3, "INFY": 1}      # 1 ADR = so viele Originalaktien


def keep_old_years(f, oldf):
    """v39: Jahre, die Yahoo inzwischen weglässt, aus dem gespeicherten letzten Lauf übernehmen – so wächst die Historie mit jedem Jahr."""
    if not oldf or oldf.get("src") != "Yahoo" or oldf.get("cur") != f.get("cur"):
        return f
    for key, rows in oldf.items():
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], (list, tuple)) or len(rows[0]) != 3:
            continue
        new = f.get(key) or []; ends = {int(r[2]) for r in new}
        first = min(ends) if ends else None
        add = [tuple(r) for r in rows if int(r[2]) not in ends and (first is None or int(r[2]) < first)]
        if add:
            f[key] = sorted(add + [tuple(r) for r in new], key=lambda r: r[2])
    return f

FUND_FMT = 44   # Format der Kennzahlen; nur erhöhen, wenn sich die Abfrage ändert (dann holt der nächste Lauf alles neu)


def load_fund(stocks):
    """stocks: [(sym, tile, cur)] → {sym: Fundamentaldaten}. Einmal am Tag frisch, sonst aus dem letzten Lauf."""
    old = prev_site("fund.json") or {}
    # v44: frisch nur beim ersten Lauf des Tages – auch eine neue Version holt nicht alles neu, solange sich das Format der Kennzahlen nicht ändert
    if old.get("day") == str(dt.date.today()) and old.get("fmt", old.get("v")) in (FUND_FMT, APP_VERSION) and old.get("f"):
        log(f"Fundamentaldaten: aus dem letzten Lauf ({len(old['f'])} Werte) – Diagnose dieses Abrufs:")
        for m in old.get("log") or []:
            log("  " + m)
        FUNDLOG[:] = old.get("log") or []
        return old["f"]
    out = {}
    if OFFLINE:
        rng = np.random.default_rng(7)
        for sym, tile, cur in stocks:
            if rng.random() < 0.8:
                base = rng.uniform(1, 8); e0 = dnum("2009-06-30") if tile == "usa" else dnum("2021-03-31"); rows = []
                for i in range((dnum("2026-09-30") - e0) // 91):
                    e = e0 + i * 91; rows.append((e + 40, base * (1 + 0.02 * i + rng.normal(0, .1)), e))
                out[sym] = {"src": "Test", "cur": cur, "eps": rows, "rev": [(a, b * 1e9, c) for a, b, c in rows], "ni": [(a, b * 1e8, c) for a, b, c in rows],
                            "liab": [(a, 5e9, c) for a, b, c in rows], "assets": [(a, 1e10, c) for a, b, c in rows]}
        return out
    cikmap = {}; n0 = len(LOG)
    log(f"SEC-Absender: {'eigene Mail …@' + _mail.split('@')[-1] if os.environ.get('SEC_EMAIL', '').strip() else 'keine Mail (Secret SEC_EMAIL fehlt)'}")
    try:
        j = sec_get("https://www.sec.gov/files/company_tickers.json") or {}
        cikmap = {v["ticker"].upper(): int(v["cik_str"]) for v in j.values()}; CIKMAP.update(cikmap)
    except Exception as e:
        log(f"SEC-Liste: {e}")
    log(f"SEC-Liste: {len(cikmap)} Firmen")
    for sym, tile, cur in stocks:
        f = None
        try:
            if "." not in sym and (tile == "usa" or sym.upper() in cikmap):   # v39: alle bei der SEC gemeldeten US-Kürzel (Visa, Exxon …), nicht nur die USA-Kachel
                f = sec_fund(cikmap, sym)
            if not f:
                f = yf_fund(sym); time.sleep(0.3)
                if f and f.get("cur") and f["cur"] != cur:   # v27: auch GBP ↔ Pence
                    f["fcur"] = f["cur"]; f["pcur"] = cur                       # wird mit dem Tages-Wechselkurs umgerechnet
        except Exception as e:
            log(f"{sym}: Kennzahlen fehlgeschlagen ({str(e)[:80]})")
        if f and f.get("src") == "Yahoo":
            f = keep_old_years(f, (old.get("f") or {}).get(sym))   # v39: Yahoo zeigt nur ~4 Jahre – ältere Jahre aus früheren Läufen behalten
        if f:
            out[sym] = f
        else:
            log(f"{sym}: keine Kennzahlen")
    log(f"Kennzahlen: {len(out)} von {len(stocks)} – SEC {sum(1 for v in out.values() if v.get('src') == 'SEC')}, Yahoo {sum(1 for v in out.values() if v.get('src') == 'Yahoo')}")
    for k, L in DIAG.items():
        for m in L:
            log(f"Diagnose {k.upper()}: {m}")
    FUNDLOG[:] = [x for x in LOG[n0:] if "keine Kennzahlen" not in x][:60]
    if not out and old.get("f"):
        return old["f"]
    return out


def asof(series, days):
    """series [(verfügbar ab, Wert, Ende)] → Wert und Periodenende je Tag (letzter bis dahin veröffentlichter)."""
    if not series:
        return np.full(len(days), np.nan), np.full(len(days), np.nan)
    av = np.array([s[0] for s in series]); vals = np.array([s[1] for s in series], float); ends = np.array([s[2] for s in series], float)
    # spätere Veröffentlichung einer älteren Periode darf eine neuere nicht verdrängen
    best_end = np.maximum.accumulate(ends); keep = ends >= best_end
    av, vals, ends = av[keep], vals[keep], ends[keep]
    ix = np.searchsorted(av, days, side="right") - 1
    v = np.where(ix >= 0, vals[np.clip(ix, 0, None)], np.nan); e = np.where(ix >= 0, ends[np.clip(ix, 0, None)], np.nan)
    stale = (days - e) > 550                        # Zahlen älter als 1,5 Jahre gelten nicht mehr
    return np.where(stale, np.nan, v), np.where(stale, np.nan, e)


def fmetrics(f, px_now, pe_now, ps_now):
    """v22: Fundamental-Kennzahlen zum letzten Stand + Qualitäts-Note 0–100 (Profitabilität, Wachstum, Gesundheit, Cashflow).
    Fehlt eine Zahl, bleibt sie leer – die Note wird dann nur aus den vorhandenen Punkten gerechnet."""
    def last(k, back=0):
        L = sorted(f.get(k) or [], key=lambda x: x[2])
        if not L: return None, None
        if not back: return float(L[-1][1]), L[-1][2]
        tgt = L[-1][2] - back; c = [x for x in L if abs(x[2] - tgt) <= 75]
        return (float(c[-1][1]), c[-1][2]) if c else (None, None)
    g = lambda k, b=0: last(k, b)[0]
    rev, ni, eps, gp, op, ocf, capex, intx, div, eq, liab, asst = (g(k) for k in ("rev", "ni", "eps", "gp", "op", "ocf", "capex", "intx", "div", "eq", "liab", "assets"))
    if gp is None and rev and g("cogs") is not None:   # v39
        gp = rev - g("cogs")
    rev3, eps3, rev1, ni1, eps1 = g("rev", 1095), g("eps", 1095), g("rev", 365), g("ni", 365), g("eps", 365)
    if liab is None and asst and eq is not None:      # v26: manche Firmen (z. B. Nike) melden keine Gesamtschulden – dann Bilanzsumme minus Eigenkapital
        liab = asst - eq
    if op is None and gp is not None and rev:         # v26: ohne operativen Gewinn nichts erfinden – bleibt leer
        pass
    # v26: Profitabilität rückwirkend – Nettomarge je Geschäftsjahr, so weit die Quelle zurückreicht
    hist = []
    NI, RV = sorted(f.get("ni") or [], key=lambda x: x[2]), sorted(f.get("rev") or [], key=lambda x: x[2])
    if NI:
        e = NI[-1][2]
        while True:
            a = [x for x in NI if abs(x[2] - e) <= 135]   # v40: Jahreswerte (Dezember) und 12-Monats-Werte (z. B. September) gemeinsam zählen
            if not a: break
            a = [min(a, key=lambda x: abs(x[2] - e))]
            n_ = float(a[-1][1]); r_ = [x for x in RV if abs(x[2] - a[-1][2]) <= 75]; rv_ = float(r_[-1][1]) if r_ else None
            yr = (dt.date(1970, 1, 1) + dt.timedelta(days=int(a[-1][2]))).year
            hist.append([yr, round(n_ / rv_ * 100, 1) if rv_ and rv_ > 0 else None, 1 if n_ > 0 else 0])
            e = a[-1][2] - 365
            if len(hist) >= 30: break
    hist.reverse()
    sh = ni / eps if ni and eps and abs(eps) > 1e-9 and ni * eps > 0 else None
    sh1 = ni1 / eps1 if ni1 and eps1 and abs(eps1) > 1e-9 and ni1 * eps1 > 0 else None
    mcap = sh * px_now if sh and px_now and px_now > 0 else (pe_now * ni if pe_now and ni and ni > 0 else (ps_now * rev if ps_now and rev else None))
    dv = lambda a, b: a / b if a is not None and b not in (None, 0) else None
    cagr = lambda a, b, y: ((a / b) ** (1 / y) - 1) * 100 if a and b and a > 0 and b > 0 else None
    fcf = ocf - capex if ocf is not None and capex is not None else (ocf if ocf is not None and capex is None else None)
    m = {"gm": dv(gp, rev), "om": dv(op, rev), "nm": dv(ni, rev), "roe": dv(ni, eq) if eq and eq > 0 else None, "fcf": fcf, "fcfm": dv(fcf, rev), "fcfy": dv(fcf, mcap),
         "rg3": cagr(rev, rev3, 3), "eg3": cagr(eps, eps3, 3), "rg1": (rev / rev1 - 1) * 100 if rev and rev1 and rev1 > 0 else None,
         "la": dv(liab, asst), "de": dv(liab, eq) if eq and eq > 0 else None, "ic": dv(op, intx) if intx and intx > 0 else None, "pb": dv(mcap, eq) if eq and eq > 0 else None,
         "pcf": dv(mcap, ocf) if ocf and ocf > 0 else None, "dy": dv(div, mcap), "po": dv(div, ni) if ni and ni > 0 else None, "bb": (sh / sh1 - 1) * 100 if sh and sh1 else None, "mcap": mcap}
    # v39: Renditen ohne Börsenwert rechnen (Börsenwert mischt bei ADRs und Auslandsaktien Währungen: Toyota 50 %, Sony 101 %) –
    #      Dividendenrendite = Ausschüttungsquote ÷ KGV, alles in derselben Währung
    dps, epsl = g("dps"), eps
    if pe_now and pe_now > 0 and ni and ni > 0:
        m["dy"] = (div / ni) / pe_now if div is not None else ((dps / epsl) / pe_now if dps and epsl and epsl > 0 else None)   # v40: Ersatz Dividende je Aktie ÷ Gewinn je Aktie
        m["fcfy"] = (fcf / ni) / pe_now if fcf is not None else m["fcfy"]
        m["pb"] = pe_now * ni / eq if eq and eq > 0 else m["pb"]
        m["pcf"] = pe_now * ni / ocf if ocf and ocf > 0 else m["pcf"]
    elif f.get("fcur") or f.get("src") != "SEC":   # v40: ohne KGV würde der Börsenwert Währungen mischen (Sony 99 %) → lieber leer lassen
        m["dy"] = m["fcfy"] = m["pb"] = m["pcf"] = None
    for k in ("gm", "om", "nm", "roe", "fcfm", "fcfy", "la", "dy", "po"):
        if m[k] is not None: m[k] = m[k] * 100
    if m["dy"] is not None and not (0 <= m["dy"] <= 25): m["dy"] = None   # v40: Plausibilität
    eg = m["eg3"]; m["peg"] = pe_now / eg if pe_now and eg and eg > 0 else None
    # Note: je Säule bis 25 Punkte, nur aus vorhandenen Zahlen hochgerechnet
    P = {}
    def pillar(name, parts):
        got = [(pts, mx) for pts, mx in parts if pts is not None]
        P[name] = round(sum(p for p, _ in got) / sum(mx for _, mx in got) * 25) if got else None
    sc = lambda v, steps: None if v is None else next((p for th, p in steps if v >= th), 0)
    pillar("p", [(sc(m["nm"], [(10, 5), (0.001, 3)]), 5), (sc(m["om"], [(15, 5), (8, 3)]), 5), (sc(m["roe"], [(15, 10), (8, 5)]), 10), (sc(m["gm"], [(40, 5), (25, 3)]), 5)])
    pillar("g", [(sc(m["rg3"], [(8, 10), (3, 6), (0, 3)]), 10), (sc(m["eg3"], [(8, 10), (3, 6), (0, 3)]), 10), (sc(m["rg1"], [(-3, 5)]), 5)])
    pillar("h", [(sc(-m["la"] if m["la"] is not None else None, [(-60, 10), (-90, 5)]), 10), ((10 if m["ic"] is None and intx is None and op is not None else sc(m["ic"], [(8, 10), (3, 5)])), 10), ((5 if eq > 0 else 0) if eq is not None else None, 5)])
    pillar("c", [((10 if fcf > 0 else 0) if fcf is not None else None, 10), (sc(m["fcfm"], [(10, 10), (5, 5)]), 10), ((5 if ocf >= 0.8 * ni else 0) if ocf is not None and ni is not None and ni > 0 else None, 5)])
    have = [v for v in P.values() if v is not None]
    qs = round(sum(have) / len(have) * 4) if len(have) >= 2 else None
    rnd = lambda v: None if v is None or v != v else (round(v, 1) if abs(v) < 1000 else sig(v))
    out = {k: rnd(v) for k, v in m.items()}
    if hist: out["hist"] = hist
    return out, qs, P


MINH = 1250   # v27: Mindest-Historie für Kauf-/Verkaufszonen ≈ 5 Börsenjahre


def val_series(f, t, raw_unsplit, raw_split, minh=None):
    minh = minh or MINH   # v39: Werte außerhalb der USA (Yahoo, nur ~4 Jahre Gewinne) dürfen eine vorläufige Zone ab gut 2½ Jahren bekommen
    short = False; wild = False
    """Tägliches KGV, Kaufzone (20 %-Quantil der eigenen Historie) und Teuer-Grenze (80 %), Qualität – alles Punkt-für-Punkt ohne Blick in die Zukunft."""
    n = len(t)
    px = raw_unsplit if f.get("src") == "SEC" and not f.get("epsadj") else raw_split   # v27: SEC-Gewinne sind jetzt splitbereinigt → bereinigter Kurs
    eps, epsend = asof(f.get("eps"), t)
    pe = np.where(eps > 0, px / eps, np.nan)
    # v40: Maßstab ohne Gewinneinbrüche – fällt der Gewinn je Aktie unter 40 % seines Hochs der letzten 3 Jahre, ist das KGV dieser Tage
    #      künstlich riesig (BASF, LEG, Continental, BP). Solche Tage zählen für Kaufzone und Teuer-Grenze nicht mit.
    emax = pd.Series(np.where(eps > 0, eps, np.nan)).rolling(756, min_periods=1).max().values
    pe_h = np.where((eps > 0) & (eps >= 0.4 * emax), pe, np.nan)
    ni, _ = asof(f.get("ni"), t); rev, revend = asof(f.get("rev"), t); li, _ = asof(f.get("liab"), t); asst, _ = asof(f.get("assets"), t)
    rev_old = np.full(n, np.nan)
    if f.get("rev"):
        rs = sorted(f["rev"], key=lambda x: x[2]); re_end = np.array([x[2] for x in rs], float); re_av = np.array([x[0] for x in rs], float); re_v = np.array([x[1] for x in rs], float)
        for j in np.flatnonzero(~np.isnan(revend)):
            m = (np.abs(re_end - (revend[j] - 365)) < 25) & (re_av <= t[j])
            if m.any():
                rev_old[j] = re_v[m][-1]
    q = np.full(n, np.nan)
    known = ~np.isnan(ni)
    good = known & (ni > 0)
    good &= np.where(np.isnan(rev) | np.isnan(rev_old), True, rev >= 0.97 * rev_old)
    good &= np.where(np.isnan(li) | np.isnan(asst) | (asst <= 0), True, li / np.where(asst > 0, asst, 1) <= 0.9)
    q[known] = good[known].astype(float)
    lo = np.full(n, np.nan); hi = np.full(n, np.nan); md = np.full(n, np.nan); pct = np.full(n, np.nan)
    lo0 = np.full(n, np.nan); hi0 = np.full(n, np.nan); gnow = np.full(n, np.nan); gok = np.zeros(n, bool)
    mon = (t // 30.44).astype(int); newm = np.r_[True, mon[1:] != mon[:-1]]
    cur_lo = cur_hi = cur_md = np.nan; start = None; c_lo0 = c_hi0 = np.nan; c_g = np.nan; c_ok = False; c_lk = None
    # v49: Wachstum einrechnen – Gewinnwachstum je Aktie der letzten 3 Jahre (aus geglättetem Gewinn, ohne Blick in die Zukunft).
    #      Ein KGV wird durch (1 + Wachstum)^5 geteilt („wie viel davon ist durch 5 Jahre Wachstum gedeckt“); so darf eine Firma,
    #      die heute schneller wächst als früher, ein höheres KGV haben. Dazu zählen jüngere Jahre stärker (Halbwertszeit 3 Jahre).
    e_sm = pd.Series(np.where(eps > 0, eps, np.nan)).rolling(252, min_periods=120).median().values
    with np.errstate(divide="ignore", invalid="ignore"):
        g3 = np.full(n, np.nan); g3[756:] = (e_sm[756:] / e_sm[:-756]) ** (1 / 3) - 1
    g3 = np.where(np.isfinite(g3), g3, np.nan)
    AF = lambda g: (1 + np.clip(g, -0.10, 0.25)) ** 5
    def wpct(v, w, qs):
        o = np.argsort(v); v = v[o]; w = w[o]; cw = np.cumsum(w); cw = cw / cw[-1]; return [float(np.interp(q / 100, cw, v)) for q in qs]
    for j in range(n):
        if newm[j]:
            a0 = max(0, j - 2520); h = pe_h[a0:j + 1]; okh = ~np.isnan(h); hh = h[okh]          # Maßstab: die letzten 10 Jahre
            if len(hh) >= minh:                      # v27: erst ab 5 Jahren KGV-Historie – vorher gibt es keine ehrliche Zone
                hh = np.clip(hh, 0, 200); c_lo0, c_hi0, cur_md = np.percentile(hh, 20), np.percentile(hh, 80), np.percentile(hh, 50); short = len(hh) < MINH
                if c_hi0 > 5 * c_lo0:             # v40/v41: Spanne über Faktor 5 = Gewinn schwankt zu stark für eine ehrliche Zone (4 war für Amazon/Salesforce zu streng)
                    c_lo0 = c_hi0 = np.nan; wild = True
                else:
                    wild = False
                cur_lo, cur_hi, c_ok = c_lo0, c_hi0, False
                try:   # v49: Staffelung der Limits – KGV-Stufen 20/12/5 % (Kauf) und 80/88/95 % (Verkauf), als Faktor zur Zonengrenze
                    q5, q12, q20, q80, q88, q95 = np.percentile(hh, [5, 12, 20, 80, 88, 95]); c_lk = (q12 / q20, q5 / q20, q88 / q80, q95 / q80) if q20 > 0 and q80 > 0 else None
                except Exception:
                    c_lk = None
                gh = g3[a0:j + 1][okh]; gj = g3[j]; c_g = gj
                # neue Zone nur, wenn das Wachstum verlässlich ist: heute bekannt, nicht extrem (−10 … +60 % im Jahr) und für mind. 60 % der Tage
                if not wild and gj == gj and -0.10 <= gj <= 0.60 and np.isfinite(gh).mean() >= 0.6:
                    m = np.isfinite(gh); age = (j - (a0 + np.flatnonzero(okh)[m])) / 252.0; wt = 0.5 ** (age / 3.0)
                    nv = np.clip(h[okh][m], 0, 200) / AF(gh[m]); l2, m2, h2, w5, w12, w88, w95 = wpct(nv, wt, (20, 50, 80, 5, 12, 88, 95)); f = float(AF(gj))
                    l2, m2, h2 = l2 * f, m2 * f, h2 * f
                    # nicht weiter als Faktor 2 von der alten Zone weg – sonst lieber die alte Methode (Hinweis „Wachstum unsicher“)
                    if c_lo0 > 0 and 0.5 <= l2 / c_lo0 <= 2.0 and 0.5 <= h2 / c_hi0 <= 2.0 and h2 <= 5 * l2:
                        cur_lo, cur_hi, cur_md, c_ok = l2, h2, m2, True
                        if l2 > 0 and h2 > 0: c_lk = (w12 * f / l2, w5 * f / l2, w88 * f / h2, w95 * f / h2)
        lo[j], hi[j], md[j] = cur_lo, cur_hi, cur_md; lo0[j], hi0[j], gnow[j], gok[j] = c_lo0, c_hi0, c_g, c_ok
    # v21: Kurs-Umsatz-Verhältnis (KUV) für Firmen ohne Gewinn – Aktienzahl aus Gewinn ÷ Gewinn je Aktie
    with np.errstate(divide="ignore", invalid="ignore"):
        sh = np.where((np.abs(eps) > 1e-9) & ~np.isnan(ni) & (ni * eps > 0), ni / eps, np.nan)
        rps = np.where((rev > 0) & (sh > 0), rev / sh, np.nan)
        ps = np.where(rps > 0, px / rps, np.nan)
    last_sh = np.nan
    for j in range(n):                                   # Aktienzahl weitertragen, falls einmal kein Wert vorliegt
        if sh[j] == sh[j] and sh[j] > 0: last_sh = sh[j]
        elif last_sh == last_sh and rev[j] > 0: rps[j] = rev[j] / last_sh; ps[j] = px[j] / rps[j]
    pslo = np.full(n, np.nan); pshi = np.full(n, np.nan); a_lo = a_hi = np.nan
    for j in range(n):
        if newm[j]:
            h = ps[max(0, j - 2520):j + 1]; h = h[~np.isnan(h)]
            if len(h) >= minh:
                h = np.clip(h, 0, 200); a_lo, a_hi = np.percentile(h, 20), np.percentile(h, 80)
                if a_hi > 5 * a_lo: a_lo = a_hi = np.nan; wild = True   # v41: dieselbe Grenze auch fürs KUV (10x Genomics)
        pslo[j], pshi[j] = a_lo, a_hi
    okp = ~np.isnan(ps)
    ps_pct = None
    if okp.sum() > 250:
        w = ps[-2520:]; w = np.clip(w[~np.isnan(w)], 0, 200); ps_pct = float((w < ps[okp][-1]).mean() * 100) if len(w) else None
    ok = ~np.isnan(pe)
    if ok.sum() > 250:
        w = pe_h[-2520:]; w = w[~np.isnan(w)]; h = np.clip(w, 0, 200)
        last = pe[ok][-1]; pct_now = float((h < last).mean() * 100) if len(h) else None
    else:
        pct_now = None
    # v27: geglätteter Gewinn je Aktie für die Zonen – Mittel aus heute, vor 1 und vor 2 Jahren (nur positive Werte), damit ein Ausnahmejahr die Zone nicht verschiebt
    eps_s = np.full(n, np.nan)
    for j in range(n):
        vals = [eps[k] for k in (j, j - 252, j - 504) if k >= 0 and eps[k] == eps[k]]
        if vals and eps[j] == eps[j] and eps[j] > 0:
            pos = [x for x in vals if x > 0]; eps_s[j] = float(np.mean(pos)) if len(pos) == len(vals) else eps[j]
    return {"short": short, "wild": wild, "lk": c_lk, "lo0": lo0, "hi0": hi0, "g3": gnow, "gok": gok, "eps_s": eps_s, "pe": pe, "eps": eps, "lo": lo, "hi": hi, "md": md, "q": q, "ni": ni, "rev": rev, "rev_old": rev_old, "li": li, "assets": asst, "pct": pct_now, "px": px,
            "ps": ps, "rps": rps, "pslo": pslo, "pshi": pshi, "ps_pct": ps_pct}


# ------------------------------------------------------------------ Langzeit-Check (Version 4): Kenneth French (ab 1926) und Robert Shiller (ab 1871)
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"


def french_table(fname):
    """Erste Tabelle (wertgewichtet, monatlich, Prozent) einer French-Datei → DataFrame mit Monatsindex."""
    import zipfile, io
    r = requests.get(FRENCH + fname, timeout=40, headers=UA); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content)); txt = z.read(z.namelist()[0]).decode("latin-1")
    rows, head = [], None
    for ln in txt.splitlines():
        p = [x.strip() for x in ln.split(",")]
        if head is None:
            if len(p) > 2 and p[0] == "" and any(p[1:]):
                head = p[1:]
            continue
        if re.fullmatch(r"\d{6}", p[0] or ""):
            rows.append([p[0]] + p[1:len(head) + 1])
        elif rows:
            break
    d = pd.DataFrame([[float(x) for x in r[1:]] for r in rows], columns=head, index=pd.to_datetime([r[0] + "01" for r in rows], format="%Y%m%d"))
    return d.where(d > -99) / 100


def french_daily(fname):
    """v66: erste Tabelle (wertgewichtet) einer täglichen French-Datei → DataFrame (Anteile, nicht Prozent)."""
    import zipfile, io
    r = requests.get(FRENCH + fname, timeout=90, headers=UA); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content)); txt = z.read(z.namelist()[0]).decode("latin-1")
    rows, head = [], None
    for ln in txt.splitlines():
        p = [x.strip() for x in ln.split(",")]
        if head is None:
            if len(p) > 2 and p[0] == "" and any(p[1:]): head = p[1:]
            continue
        if re.fullmatch(r"\d{8}", p[0] or ""): rows.append(p[:len(head) + 1])
        elif rows: break
    d = pd.DataFrame([[float(x) for x in r[1:]] for r in rows], columns=head, index=pd.to_datetime([r[0] for r in rows], format="%Y%m%d"))
    return d.where(d > -99) / 100


def shiller():
    import io, subprocess
    try:
        import xlrd  # noqa
    except Exception:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"], check=False)
    r = requests.get("http://www.econ.yale.edu/~shiller/data/ie_data.xls", timeout=40, headers=UA); r.raise_for_status()
    x = pd.read_excel(io.BytesIO(r.content), sheet_name="Data", header=None)
    hr = next(i for i in range(15) if str(x.iloc[i, 0]).strip() == "Date")
    head = [str(v).strip() for v in x.iloc[hr]]
    x = x.iloc[hr + 1:]
    capei = next(i for i, h in enumerate(head) if h.upper().startswith("CAPE") or h.upper() == "P/E10")
    out = []
    for _, row in x.iterrows():
        try:
            d = float(row.iloc[0]); y = int(d); m = int(round((d - y) * 100)); p = float(row.iloc[1])
        except Exception:
            continue
        if not (1 <= m <= 12) or not p > 0:
            continue
        dv = row.iloc[2]; cp = row.iloc[capei]
        out.append((pd.Timestamp(y, m, 1), p, float(dv) if pd.notna(dv) and str(dv).strip() not in ("", "NA") else np.nan,
                    float(cp) if pd.notna(cp) and str(cp).strip() not in ("", "NA") else np.nan, float(row.iloc[6]) if pd.notna(row.iloc[6]) else np.nan))
    d = pd.DataFrame(out, columns=["date", "p", "d", "cape", "gs10"]).set_index("date")
    global SHDF
    SHDF = d
    return d


def lt_stats(g):
    g = g.dropna(); yrs = len(g) / 12
    pk = g.cummax(); dd = float((g / pk - 1).min()) * 100
    return {"cagr": round(((g.iloc[-1] / g.iloc[0]) ** (1 / yrs) - 1) * 100, 2), "mdd": round(dd, 1), "y": round(yrs, 1)}


def win10(g, b):
    w = d = 0
    for i in range(0, len(g) - 120, 3):
        d += 1; w += (g.iloc[i + 120] / g.iloc[i]) > (b.iloc[i + 120] / b.iloc[i])
    return [int(w), int(d)]


def thin(g, step=3):
    g = g.dropna()
    it = list(g.items()); sel = it[::step]
    if sel[-1][0] != it[-1][0]:
        sel.append(it[-1])
    return [[d.year, d.month, sig(v)] for d, v in sel]


# Benner-Zyklus (Samuel Benner, 1875; Jahreszahlen der bekannten Tafel ab 1924)
BENNER_BUY = [1924, 1931, 1942, 1951, 1958, 1969, 1978, 1985, 1996, 2005, 2012, 2023, 2032, 2039, 2050]
BENNER_SELL = [1926, 1935, 1945, 1953, 1962, 1972, 1980, 1989, 1999, 2007, 2016, 2026, 2034, 2043, 2053]
MF = {"use": [], "factors": {}, "cape": {}}


def benner_in(year):
    ev = sorted([(y, 1) for y in BENNER_BUY] + [(y, 0) for y in BENNER_SELL])
    st = 1
    for y, v in ev:
        if y <= year: st = v
    return bool(st)


def benner_next():
    y = dt.date.today().year
    return {"kauf": next((x for x in BENNER_BUY if x > y), None), "verkauf": next((x for x in BENNER_SELL if x >= y), None), "jetzt": "investiert" if benner_in(y) else "draußen"}


SHDF = None


def yahoo_long(sym, start=-1325635200):
    """Tageskurse von Yahoo ab 1928 (für den Rückblick des Barometers)."""
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"period1": start, "period2": int(time.time()) + 86400, "interval": "1d"}, timeout=40)
    r = j["chart"]["result"][0]; ts = r.get("timestamp") or []; c = r["indicators"]["quote"][0]["close"]
    s = pd.Series(c, index=pd.to_datetime(ts, unit="s").normalize(), dtype="float64").dropna()
    return s[~s.index.duplicated(keep="last")]


def fred_api(ids):
    """v32: offizieller FRED-Zugang mit kostenlosem Schlüssel (Secret FRED_KEY). Eine Reihe je Abruf."""
    key = os.environ.get("FRED_KEY", "").strip()
    if not key:
        raise RuntimeError("kein FRED_KEY – im Workflow fehlt die Zeile „FRED_KEY: ${{ secrets.FRED_KEY }}“ beim Schritt, der update.py startet")
    out, err = {}, []
    for sid in ids:
        for k in range(3):
            try:
                r = requests.get("https://api.stlouisfed.org/fred/series/observations", params={"series_id": sid, "api_key": key, "file_type": "json"}, timeout=45, headers=UA)
                r.raise_for_status()
                obs = r.json().get("observations", [])
                out[sid] = pd.Series([float(o["value"]) if o["value"] not in (".", "") else np.nan for o in obs], index=pd.to_datetime([o["date"] for o in obs]))
                break
            except Exception as e:
                if k == 2: err.append(f"{sid}: {str(e).replace(key, '***')[:80]}")
                time.sleep(3 * (k + 1))
    if not out:
        raise RuntimeError("FRED-API: " + "; ".join(err)[:200])
    if err:
        log("Barometer FRED-API teilweise: " + "; ".join(err)[:200])
    return pd.DataFrame(out)


def bls_unrate():
    """v32: Arbeitslosenquote direkt von der US-Arbeitsbehörde (BLS), Ersatz falls FRED ausfällt. Je Abruf höchstens 10 Jahre."""
    parts = []
    y1 = dt.date.today().year
    for a in range(1948, y1 + 1, 10):
        r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": ["LNS14000000"], "startyear": str(a), "endyear": str(min(a + 9, y1))}, timeout=45, headers=UA)
        r.raise_for_status()
        for d in (r.json().get("Results", {}).get("series") or [{}])[0].get("data", []):
            if d.get("period", "").startswith("M") and d["period"] != "M13":
                try:   # v33: fehlende Monate stehen bei der BLS als „-“
                    parts.append((pd.Timestamp(int(d["year"]), int(d["period"][1:]), 1), float(d["value"])))
                except (TypeError, ValueError):
                    pass
        time.sleep(1)
    if len(parts) < 100:
        raise RuntimeError("BLS: zu wenige Werte")
    return pd.Series(dict(parts)).sort_index()


def fred_multi(ids):
    """Mehrere FRED-Reihen in einem Abruf (monatlich/vierteljährlich). Bei Zeitüberschreitung bis zu 3 Versuche."""
    import io
    last = None
    for k in range(3):
        try:
            r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": ",".join(ids)}, timeout=90, headers=UA)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text)); df.columns = ["d"] + list(df.columns[1:])
            df["d"] = pd.to_datetime(df["d"]); df = df.set_index("d").apply(pd.to_numeric, errors="coerce")
            return df
        except Exception as e:
            last = e; time.sleep(5 * (k + 1))
    raise RuntimeError(f"FRED: {str(last)[:120]}")



# ------------------------------------------------------------------ v57: Trend-Varianten (vorher festgelegt, nicht optimiert)
#   e = einfache 200-Tage-Regel · p = mit 3 % Puffer (raus erst 3 % unter, rein erst 3 % über der Linie) · b = mit Bestätigung (10 Börsentage in Folge)
#   t = raus nur bei Trendbruch UND „teuer“ (Index: Crash-Barometer ab 60; Einzelaktie: in ihrer Verkaufszone), rein wieder über der Linie
#   d = Dual Momentum (nur Index): monatlich – 12-Monats-Rendite besser als Tagesgeld → investiert, sonst Tagesgeld
#   Handel am Tag nach dem Signal, 0,1 % Kosten je Wechsel, ohne Steuern und Dividenden. Bargeld mit Zins (3-Monats-Satz, sonst 2 %).
TV_NAMES = {"h": "Halten", "e": "200-Tage-Linie", "p": "200-Tage + 3 % Puffer", "b": "200-Tage + 2 Wochen Bestätigung", "t": "Trendbruch nur wenn teuer", "d": "Dual Momentum (12 Monate gegen Tagesgeld)"}


def tv_sim(c, days, rf_day, teuer=None, which="epbt", monthly_idx=None):
    """c: Tagesschlusskurse (np.array), days: Tageszahl je Kurs, rf_day: Zins je Tag (array), teuer: bool-array (gleiche Länge) oder None.
    Gibt je Variante die Wertkurve (array) und Anzahl Wechsel zurück."""
    n = len(c); sma = pd.Series(c).rolling(200, min_periods=200).mean().values; out = {}
    r = np.r_[0.0, c[1:] / c[:-1] - 1]
    out["h"] = (np.cumprod(1 + r), 0)
    def run(sig):
        v = np.empty(n); v[0] = 1.0; pos = 0; tr = 0
        for j in range(1, n):
            g = r[j] if pos else rf_day[j]
            v[j] = v[j - 1] * (1 + g)
            new = sig(j, pos)
            if new != pos:
                v[j] *= 0.999; tr += 1; pos = new
        return v, tr
    if "e" in which:
        out["e"] = run(lambda j, pos: (1 if c[j] > sma[j] else 0) if sma[j] == sma[j] else 1)
    if "p" in which:
        out["p"] = run(lambda j, pos: 1 if sma[j] != sma[j] else (0 if pos and c[j] < sma[j] * 0.97 else 1 if (not pos and c[j] > sma[j] * 1.03) else pos))
    if "b" in which:
        below = np.zeros(n, int); above = np.zeros(n, int)
        for j in range(1, n):
            if sma[j] == sma[j]:
                below[j] = below[j - 1] + 1 if c[j] < sma[j] else 0; above[j] = above[j - 1] + 1 if c[j] > sma[j] else 0
        out["b"] = run(lambda j, pos: 1 if sma[j] != sma[j] else (0 if pos and below[j] >= 10 else 1 if (not pos and above[j] >= 10) else pos))
    if "t" in which and teuer is not None:
        out["t"] = run(lambda j, pos: 1 if sma[j] != sma[j] else (0 if pos and c[j] < sma[j] and teuer[j] else 1 if (not pos and c[j] > sma[j]) else pos))
    if "d" in which and monthly_idx is not None:
        cash = np.cumprod(1 + rf_day); state = {"pos": 1}; mset = set(monthly_idx)
        def dm(j, pos):
            if j not in mset or j < 252: return pos
            return 1 if (c[j] / c[j - 252]) > (cash[j] / cash[j - 252]) else 0
        out["d"] = run(dm)
    return out


def tv_stats(v, days, a, b):
    """CAGR, größter Rückgang zwischen Index a und b."""
    if b - a < 252: return None
    w = v[a:b + 1] / v[a]; yrs = (days[b] - days[a]) / 365.25
    cagr = w[-1] ** (1 / yrs) - 1 if w[-1] > 0 else -1
    dd = float((1 - w / np.maximum.accumulate(w)).max())
    return [round(cagr * 100, 2), round(dd * 100, 1)]


def tv_report(c, days, rf_day, teuer=None, which="epbt", monthly_idx=None, split=None):
    """Ergebnis je Variante: gesamt, 1. Hälfte, 2. Hälfte (Tausch-Zähler je Abschnitt)."""
    R = tv_sim(c, days, rf_day, teuer, which, monthly_idx); n = len(c)
    st = next((j for j in range(n) if j >= 200), 0)          # erst ab der 200-Tage-Linie vergleichen
    mid = split if split is not None else (st + n - 1) // 2
    res = {}
    for k, (v, tr) in R.items():
        res[k] = {"all": tv_stats(v, days, st, n - 1), "h1": tv_stats(v, days, st, mid), "h2": tv_stats(v, days, mid, n - 1), "tr": tr,
                  "py": round(tr / max(1, (days[-1] - days[st]) / 365.25), 1)}
    return {"from": int(days[st]), "mid": int(days[mid]), "to": int(days[-1]), "res": res}


def crash_baro():
    """v31: Crash-Risiko-Barometer für den US-Gesamtmarkt (S&P 500), Rückblick bis 1929.
    Gruppen (je gleich gewichtet, nur Vorab-Signale): Bewertung (Shiller-KGV + Buffett-Indikator), Zinskurve, Kreditaufschläge,
    Arbeitslosigkeit (Sahm-Regel), Angst am Markt (VIX, vor 1990 die tatsächliche Schwankung des S&P 500).
    Getrennt davon der Trendbruch (S&P 500 unter seiner 10-Monats-Linie). Jeder Monat nutzt nur Daten bis zu diesem Monat."""
    lin = lambda x, a, b: ((x - a) / (b - a) * 100).clip(0, 100)
    src, notes = [], []
    def ME(s):
        s = s.dropna(); s.index = pd.to_datetime(s.index)
        try:
            return s.resample("ME").last().dropna()
        except Exception:
            return s.resample("M").last().dropna()
    # --- S&P 500 täglich (ab 1928) und monatlich
    spx = None
    if not OFFLINE:
        try:
            spx = yahoo_long("^GSPC"); src.append("Yahoo")
        except Exception as e:
            log(f"Barometer S&P 500: {e}")
    if spx is None and SHDF is not None:
        spx = SHDF["p"].dropna()
    pm = ME(spx) if spx is not None else None
    # --- FRED (ein Abruf); bei Ausfall die Rohdaten aus dem letzten Lauf
    F = None
    ids = ["GS10", "TB3MS", "BAA", "AAA", "UNRATE", "NCBEILQ027S", "GDP"]
    if not OFFLINE:
        try:
            try:
                F = fred_api(ids); src.append("FRED")
            except Exception as e0:
                log(f"Barometer {str(e0)[:150]} – versuche FRED ohne Schlüssel")
                F = fred_multi(ids); src.append("FRED")
            try:
                with open("site/data/baro_src.json", "w") as f:
                    json.dump({"d": [str(x.date()) for x in F.index], **{k: [None if not np.isfinite(v) else float(v) for v in F[k].values] for k in F.columns}}, f, separators=(",", ":"))
            except Exception:
                pass
        except Exception as e:
            log(f"Barometer FRED: {e}")
            old = prev_site("baro_src.json")
            if old and old.get("d"):
                F = pd.DataFrame({k: v for k, v in old.items() if k != "d"}, index=pd.to_datetime(old["d"])).astype(float); src.append("FRED (letzter Lauf)")
                notes.append("FRED war nicht erreichbar – Zins- und Wirtschaftsdaten aus dem letzten Lauf")
    if OFFLINE:
        idx = pd.date_range("1919-01-01", "2026-11-01", freq="MS"); rng = np.random.default_rng(5); n = len(idx)
        F = pd.DataFrame({"GS10": 4 + np.sin(np.arange(n) / 50), "TB3MS": 3.5 + 1.6 * np.sin(np.arange(n) / 37), "BAA": 6 + np.abs(np.sin(np.arange(n) / 23)), "AAA": 5.2,
                          "UNRATE": 5 + 2 * np.sin(np.arange(n) / 70), "NCBEILQ027S": np.exp(np.arange(n) / 150) * 1e5, "GDP": np.exp(np.arange(n) / 170) * 300}, index=idx)
    BOT_IN["fredm"] = F      # v79: für den Frühwarn-Test
    try:   # v88: wöchentliche Erstanträge (ICSA) getrennt – wöchentliche und monatliche Reihen nicht in einer Tabelle mischen
        if OFFLINE:
            wi = pd.date_range("1967-01-07", "2026-12-12", freq="W-SAT"); BOT_IN["icsa"] = pd.Series(300000 + 80000 * np.sin(np.arange(len(wi)) / 40), index=wi)
        else:
            try:
                BOT_IN["icsa"] = fred_api(["ICSA"])["ICSA"].dropna()
            except Exception:
                BOT_IN["icsa"] = fred_multi(["ICSA"])["ICSA"].dropna()
    except Exception as e:
        log(f"Erstanträge (ICSA): {str(e)[:120]}")
    col = lambda k: None if F is None or k not in F or not F[k].notna().any() else F[k].dropna()
    # v32: Ersatz, wenn FRED einzelne Reihen nicht liefert
    if col("UNRATE") is None and not OFFLINE:
        try:
            u = bls_unrate(); F = F.drop(columns=["UNRATE"], errors="ignore").join(u.rename("UNRATE"), how="outer") if F is not None else pd.DataFrame({"UNRATE": u}); src.append("BLS")
        except Exception as e:
            log(f"Barometer BLS: {str(e)[:120]}")
    buf_alt = None
    if (col("NCBEILQ027S") is None or col("GDP") is None) and not OFFLINE:
        try:   # Buffett-Indikator: Wilshire 5000 (Punkte ≈ Mrd. $) geteilt durch das US-BIP der Weltbank
            w5 = yahoo_long("^W5000", 0)
            j = requests.get("https://api.worldbank.org/v2/country/USA/indicator/NY.GDP.MKTP.CD", params={"format": "json", "per_page": 100}, timeout=45, headers=UA).json()
            g = pd.Series({pd.Timestamp(int(x["date"]), 7, 1): x["value"] / 1e9 for x in j[1] if x.get("value")}).sort_index()
            g = g.resample("D").interpolate().reindex(pd.date_range(g.index[0], w5.index[-1], freq="D")).ffill()
            buf_alt = (w5 / g.reindex(w5.index).ffill()).dropna(); src.append("Wilshire/Weltbank")
        except Exception as e:
            log(f"Barometer Buffett-Ersatz: {str(e)[:120]}")
    S, raw = {}, {}
    # --- Bewertung: Shiller-KGV (Yale; danach mit dem S&P 500 fortgeschrieben) + Buffett-Indikator
    cape = None
    if not OFFLINE:
        try:   # multpl.com führt das Shiller-KGV monatlich fort
            t = requests.get("https://www.multpl.com/shiller-pe/table/by-month", timeout=(10, 60), headers={"User-Agent": UA["User-Agent"], "Accept": "text/html,*/*"}).text
            rows = re.findall(r"<td>\s*([A-Z][a-z]{2} \d{1,2}, \d{4})\s*</td>\s*<td>\s*(?:&#x2002;|&#8194;|\s)*([\d.]+)", t)
            if len(rows) > 500:
                cape = pd.Series([float(v) for _, v in rows], index=pd.to_datetime([d for d, _ in rows], format="%b %d, %Y")).sort_index(); src.append("multpl.com")
        except Exception as e:
            log(f"Barometer multpl: {str(e)[:100]}")
    if cape is None and SHDF is not None and "cape" in SHDF:
        cape = SHDF["cape"].dropna(); src.append("Shiller (Yale)")
    guru = None; guru_src = ""
    if not OFFLINE:
        # v35: GuruFocus, YCharts und worldperatio sperren Abrufe von GitHub – nur noch multpl, sonst gilt die Schätzung
        HH = {"User-Agent": UA["User-Agent"], "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9,de;q=0.8"}
        for nm_, url_, rx_ in (("multpl", "https://www.multpl.com/shiller-pe", r"Current Shiller PE Ratio[^0-9]{0,200}?(\d{1,2}\.\d{1,2})"),):
            try:
                t = ""
                for _try in range(2):
                    try:
                        t = requests.get(url_, timeout=(10, 40), headers=HH).text; break
                    except Exception as e:
                        if _try: raise
                        time.sleep(3)
                mg = re.search(rx_, t)
                if mg and 5 < float(mg.group(1)) < 80:
                    guru = float(mg.group(1)); src.append(nm_); log(f"Barometer {nm_}: Shiller-KGV {guru}"); guru_src = nm_; break
                tt = re.search(r"<title>(.*?)</title>", t, re.S)
                log(f"Barometer {nm_}: Wert nicht gefunden (Seite {len(t)} Zeichen, Titel „{(tt.group(1).strip()[:50] if tt else '–')}“)")
            except Exception as e:
                log(f"Barometer {nm_}: {str(e)[:100]}")
    if cape is not None and len(cape):
        cape = ME(cape)
        if pm is not None and len(pm) and pm.index[-1] > cape.index[-1] + pd.Timedelta(days=40):
            # v32: fortschreiben mit Kurs UND Gewinnwachstum: der 10-Jahres-Gewinn (Kurs ÷ Shiller-KGV) wächst im bisherigen Tempo der letzten 5 Jahre weiter
            base = pm.reindex(cape.index, method="ffill"); e10 = (base / cape).dropna()
            g5 = (e10.iloc[-1] / e10[e10.index <= e10.index[-1] - pd.Timedelta(days=1826)].iloc[-1]) ** (1 / 5) - 1 if len(e10[e10.index <= e10.index[-1] - pd.Timedelta(days=1826)]) else 0.05
            fut = pm[pm.index > cape.index[-1]]; yrs = np.array([(d - cape.index[-1]).days / 365.25 for d in fut.index])
            ext = fut / (e10.iloc[-1] * (1 + g5) ** yrs)
            if guru:   # an den aktuellen GuruFocus-Wert anlehnen (Rest gleichmäßig verteilt)
                k = guru / float(ext.iloc[-1]); ext = ext * (1 + (k - 1) * np.linspace(0, 1, len(ext)))
                notes.append(f"Shiller-KGV ab {cape.index[-1].strftime('%m/%Y')} geschätzt (Kurs und Gewinnwachstum), heute von {guru_src}: {f'{guru:.1f}'.replace('.', ',')}")
            else:
                notes.append(f"Shiller-KGV ab {cape.index[-1].strftime('%m/%Y')} geschätzt: Kurs und Gewinnwachstum ({f'{g5 * 100:.1f}'.replace('.', ',')} % pro Jahr) fortgeschrieben")
            cape = pd.concat([cape, ext])
        raw["cape"] = cape; S["cape"] = lin(cape, 15, 45)   # v32: bis 45 (Rekord 2000), damit 37 und 50 nicht gleich aussehen
    eq, gdp = col("NCBEILQ027S"), col("GDP")
    q = None
    if eq is not None and gdp is not None:
        q = (eq / (gdp.reindex(eq.index, method="ffill") * 1000)).dropna()
    elif buf_alt is not None:
        q = buf_alt
    if q is not None:
        if len(q) > 20:
            bm = ME(q.resample("D").ffill()) if len(q) else q
            raw["buf"] = bm * 100; S["buf"] = (bm.expanding(min_periods=40).rank(pct=True) * 100)
    # --- Zinskurve (10 J. minus 3 Mon.)
    g10, t3 = col("GS10"), col("TB3MS")
    if (g10 is None or t3 is None) and not OFFLINE:
        try:
            g10, t3 = yahoo_long("^TNX", -252460800), yahoo_long("^IRX", -252460800); g10, t3 = ME(g10), ME(t3); src.append("Yahoo-Zinsen")
        except Exception as e:
            log(f"Barometer Zinsen Yahoo: {e}")
    if g10 is not None and t3 is not None:
        cs = (ME(g10) - ME(t3)).dropna()
        inv24 = (cs < 0).astype(float).rolling(24, min_periods=1).max()
        raw["curve"] = cs; S["curve"] = pd.concat([lin(-cs, -1.5, 0.5), inv24 * 60], axis=1).max(axis=1)
    # --- Kreditaufschläge: Abstand riskanter zu sicheren Firmenanleihen (BAA − AAA), Anstieg über 6 Monate
    baa, aaa = col("BAA"), col("AAA")
    if baa is not None and aaa is not None:
        cr = ME(baa - aaa); d6 = cr - cr.rolling(7, min_periods=4).min()
        raw["credit"] = cr; S["credit"] = lin(d6, 0.05, 0.8)
    # --- Arbeitslosigkeit (Sahm-Regel): 3-Monats-Schnitt über dem Tief der letzten 12 Monate
    ur = col("UNRATE")
    if ur is not None:
        u3 = ME(ur).rolling(3).mean(); sahm = u3 - u3.shift(1).rolling(12, min_periods=6).min()
        raw["sahm"] = sahm; S["sahm"] = lin(sahm, 0.1, 0.5)
    # --- Angst am Markt: VIX-Sprung (ab 1990), davor die tatsächliche Schwankung des S&P 500
    vix = None
    if not OFFLINE:
        try:
            vix = yahoo_long("^VIX", 631152000)
        except Exception as e:
            log(f"Barometer VIX: {e}")
    fear = None
    if spx is not None and len(spx) > 300 and (spx.index[1] - spx.index[0]).days < 10:
        rv = np.log(spx).diff().rolling(21, min_periods=15).std() * np.sqrt(252) * 100
        fear = rv.rolling(20, min_periods=5).mean() / rv.rolling(250, min_periods=60).median()
    if vix is not None and len(vix):
        vr = vix.rolling(20, min_periods=5).mean() / vix.rolling(250, min_periods=60).median()
        fear = vr if fear is None else pd.concat([fear[fear.index < vr.dropna().index[0]], vr.dropna()])
        src.append("CBOE VIX")
    if OFFLINE:
        idx = pd.date_range("1928-01-01", "2026-11-30", freq="ME"); fear = pd.Series(1 + 0.4 * np.abs(np.sin(np.arange(len(idx)) / 9)), index=idx)
    if fear is not None:
        fm = ME(fear); raw["fear"] = fm; S["fear"] = lin(fm, 1.0, 1.8)
    if not S:
        return None
    A = pd.concat(S, axis=1).sort_index()
    A = A[A.index >= pd.Timestamp("1929-01-01")].ffill(limit=4)
    GRP = {"bew": ["cape", "buf"], "curve": ["curve"], "credit": ["credit"], "sahm": ["sahm"], "fear": ["fear"]}
    G = pd.DataFrame({g: A[[k for k in ks if k in A]].mean(axis=1) for g, ks in GRP.items() if any(k in A for k in ks)})
    score = G.mean(axis=1, skipna=True).dropna()
    LAB = {"bew": ("Bewertung: Shiller-KGV und Buffett-Indikator", "Bewertung"), "curve": ("Zinskurve (10 Jahre minus 3 Monate)", "Zinskurve"),
           "credit": ("Kreditaufschläge steigen (BAA minus AAA)", "Kredit"), "sahm": ("Arbeitslosigkeit steigt (Sahm-Regel)", "Arbeit"), "fear": ("Angst am Markt: VIX-Sprung", "Angst")}
    f1 = lambda x, d=1: f"{x:.{d}f}".replace(".", ",")
    def txt(g):
        if g == "bew":
            o = []
            if "cape" in raw: o.append(f"Shiller-KGV {f1(raw['cape'].iloc[-1])} (Mittel seit 1950: {f1(raw['cape'][raw['cape'].index >= '1950'].median())})")
            if "buf" in raw: o.append(f"Buffett-Indikator {f1(raw['buf'].iloc[-1], 0)} % der Wirtschaftsleistung")
            return " · ".join(o)
        if g == "curve": return f"{f1(raw['curve'].iloc[-1], 2)} Prozentpunkte" + (" · invertiert" if raw["curve"].iloc[-1] < 0 else " · in den letzten 2 Jahren invertiert – danach kam oft die Rezession" if (raw["curve"].iloc[-24:] < 0).any() else " · normal")
        if g == "credit": return f"Aufschlag {f1(raw['credit'].iloc[-1], 2)} Prozentpunkte, Anstieg in 6 Monaten {f1(raw['credit'].iloc[-1] - raw['credit'].iloc[-7:].min(), 2)}"
        if g == "sahm":
            v_ = float(raw['sahm'].iloc[-1])
            return ("auf dem Tief der letzten 12 Monate" if v_ <= 0.005 else f"{f1(v_, 2)} Prozentpunkte über dem Tief der letzten 12 Monate") + " (ab 0,5 begann bisher fast immer eine Rezession)"
        if g == "fear": return (f"VIX {f1(vix.iloc[-1])} (Median 1 Jahr: {f1(vix.iloc[-250:].median())})" if vix is not None and len(vix) else f"Schwankung {f1(raw['fear'].iloc[-1], 2)} × üblich")
    parts = []
    for g in G.columns:
        v = G[g].dropna()
        if len(v):
            parts.append({"k": g, "l": LAB[g][0], "sl": LAB[g][1], "s": round(float(v.iloc[-1])), "t": txt(g), "at": v.index[-1].strftime("%m/%Y")})
    now = round(float(np.mean([p_["s"] for p_ in parts])))
    trend = {"on": None, "t": "keine Kursdaten"}
    if spx is not None and len(spx) > 300:
        sm = ME(spx); ma = sm.rolling(10).mean(); px0 = float(spx.iloc[-1]); m10 = float(ma.iloc[-1]); on = px0 < m10
        trend = {"on": bool(on), "t": f"S&P 500 {'unter' if on else 'über'} seiner 10-Monats-Linie ({px0:,.0f} gegen {m10:,.0f}".replace(",", ".") + f", Kurs vom {spx.index[-1].strftime('%d.%m.%Y')})"}
    dayn = lambda ts: int(pd.Timestamp(ts).value // 86_400_000_000_000)
    ev = []
    for lab_, d in (("Sep. 1929", "1929-09-30"), ("Dez. 1961", "1961-12-31"), ("Nov. 1968", "1968-11-30"), ("Jan. 1973", "1973-01-31"), ("Nov. 1980", "1980-11-30"),
                    ("Aug. 1987", "1987-08-31"), ("Juli 1990", "1990-07-31"), ("Juli 1998", "1998-07-31"), ("März 2000", "2000-03-31"), ("Okt. 2007", "2007-10-31"),
                    ("Apr. 2011", "2011-04-30"), ("Sep. 2018", "2018-09-30"), ("Feb. 2020", "2020-02-29"), ("Jan. 2022", "2022-01-31")):
        ts = pd.Timestamp(d); row = G[G.index <= ts]
        gv = {g: (None if not len(row) or (ts - row.index[-1]).days > 70 or not np.isfinite(row[g].iloc[-1]) else round(float(row[g].iloc[-1]))) for g in G.columns}
        sv = score[score.index <= ts]; val = round(float(sv.iloc[-1])) if len(sv) and (ts - sv.index[-1]).days < 70 else None
        dd = None
        if pm is not None:
            w = pm[(pm.index >= ts - pd.Timedelta(days=62)) & (pm.index <= ts + pd.Timedelta(days=1100))]
            if len(w) > 3:
                hi = w[w.index <= ts + pd.Timedelta(days=31)].max(); dd = float((1 - w[w.index >= ts].min() / hi) * 100)
        ev.append([lab_, dayn(ts), val, dd, gv])
    fa = ""
    if pm is not None and len(score) > 24:
        hit = miss = 0
        for ts, v in score.items():
            if v < 70 or ts > score.index[-1] - pd.Timedelta(days=365):
                continue
            w = pm[(pm.index >= ts) & (pm.index <= ts + pd.Timedelta(days=365))]
            if len(w) < 6:
                continue
            if (1 - w.min() / w.iloc[0]) >= 0.2: hit += 1
            else: miss += 1
        if hit + miss:
            fa = f"Seit {score.index[0].year}: In {hit + miss} Monaten stand das Barometer über 70. In {hit} davon ({round(hit / (hit + miss) * 100)} %) fiel der S&P 500 im folgenden Jahr um 20 % oder mehr – der Rest waren Fehlalarme."
    pmr = pm.reindex(score.index, method="ffill") if pm is not None else None
    hist = []
    for ts, v in score.items():
        o = {g: (None if not np.isfinite(G.at[ts, g]) else round(float(G.at[ts, g]))) for g in G.columns}
        hist.append([dayn(ts), round(float(v)), o, None if pmr is None or not np.isfinite(pmr.get(ts, np.nan)) else round(float(pmr[ts]), 2)])
    tt = {}
    try:   # v57: Trend-Varianten auf dem S&P 500 (täglich ab 1928), „teuer“ = Barometer des Vormonats ab 60, Zins = 3-Monats-Satz
        if spx is not None and len(spx) > 2000:
            sx = spx.dropna(); sx = sx[sx > 0]; dd_ = np.array([dayn(x) for x in sx.index]); cc = sx.values.astype(float)
            rfm = None
            try:
                rfm = t3.dropna() if t3 is not None else None
            except Exception:
                rfm = None
            if rfm is not None and len(rfm):
                rr = rfm.reindex(sx.index, method="ffill").bfill().values / 100
            else:
                rr = np.full(len(cc), 0.02)
            rfd = (1 + np.nan_to_num(rr, nan=0.02)) ** (1 / 252) - 1
            sc = score.copy(); sc.index = sc.index + pd.offsets.MonthEnd(1)       # Barometer erst im Folgemonat bekannt
            te = (sc.reindex(sx.index, method="ffill").fillna(0).values >= 60)
            mi = [j for j in range(1, len(sx)) if sx.index[j].month != sx.index[j - 1].month]
            tt = tv_report(cc, dd_, rfd, te, "epbtd", mi)
            BOT_IN.update(spx=sx, rfd=rfd)      # v65: für den Boden-Test
            tt["src"] = "S&P 500 (Kurs ohne Dividenden), Zins: 3-Monats-Satz" if rfm is not None else "S&P 500 (Kurs ohne Dividenden), Zins 2 %"
    except Exception as e:
        log(f"Trend-Varianten S&P 500: {e}")
    return {"score": now, "parts": parts, "trend": trend, "ev": ev, "fa": fa, "base": "US-Gesamtmarkt (S&P 500)", "pname": "S&P 500", "notes": notes, "tt": tt,
            "hist": hist, "at": str(dt.date.today()), "src": ", ".join(dict.fromkeys(src)) or "–"}


def longterm():
    out = {"french": None, "shiller": None, "err": []}
    if OFFLINE:
        idx = pd.date_range("1926-07-01", "2026-09-01", freq="MS"); rng = np.random.default_rng(3)
        ff = pd.DataFrame({"Mkt-RF": rng.normal(.006, .045, len(idx)), "RF": .003}, index=idx)
        be = pd.DataFrame({"Lo 10": rng.normal(.008, .05, len(idx)), "Hi 10": rng.normal(.011, .07, len(idx))}, index=idx)
        lt = pd.DataFrame({"Lo PRIOR": rng.normal(.012, .07, len(idx)), "Hi PRIOR": rng.normal(.008, .055, len(idx))}, index=idx)
        mo = pd.DataFrame({"Hi PRIOR": rng.normal(.012, .06, len(idx))}, index=idx)
        sidx = pd.date_range("1871-01-01", "2026-09-01", freq="MS"); p = 4 * np.exp(np.cumsum(rng.normal(.004, .04, len(sidx))))
        sh = pd.DataFrame({"p": p, "d": p * .04, "cape": 10 + 10 * np.abs(np.sin(np.arange(len(sidx)) / 80)), "gs10": 4.0}, index=sidx)
        global SHDF
        SHDF = sh
    else:
        ff = be = lt = mo = sh = None
        for nm, fn in (("ff", "F-F_Research_Data_Factors_CSV.zip"), ("be", "Portfolios_Formed_on_BE-ME_CSV.zip"), ("lt", "10_Portfolios_Prior_60_13_CSV.zip"), ("mo", "10_Portfolios_Prior_12_2_CSV.zip")):
            try:
                v = french_table(fn)
                if nm == "ff": ff = v
                elif nm == "be": be = v
                elif nm == "lt": lt = v
                else: mo = v
            except Exception as e:
                out["err"].append(f"French {fn}: {str(e)[:80]}")
        try:
            sh = shiller()
        except Exception as e:
            out["err"].append(f"Shiller: {str(e)[:80]}")
    rf = None
    if ff is not None:
        rf = ff["RF"]; mkt = ff["Mkt-RF"] + ff["RF"]
        L = {"mkt": ("US-Gesamtmarkt", mkt)}
        if be is not None:
            L["cheap"] = ("Billigste 10 % (Buchwert/Kurs)", be["Hi 10"]); L["dear"] = ("Teuerste 10 %", be["Lo 10"])
        if lt is not None:
            L["los"] = ("Verlierer 3–5 Jahre (10 %)", lt[lt.columns[0]]); L["win"] = ("Gewinner 3–5 Jahre (10 %)", lt[lt.columns[-1]])
        if mo is not None:
            L["mom"] = ("Gewinner 12 Monate (10 %)", mo[mo.columns[-1]])
        start = max(s.dropna().index[0] for _, s in L.values())
        G = {k: (1 + s[s.index >= start].fillna(0)).cumprod() for k, (nm, s) in L.items()}
        res = {}
        for k, (nm, s) in L.items():
            st = lt_stats(G[k]); st["n"] = nm; st["w10"] = win10(G[k], G["mkt"]) if k != "mkt" else None; st["c"] = thin(G[k]); res[k] = st
        dec = []
        for y0 in range(start.year // 10 * 10, 2030, 10):
            row = {"d": f"{y0}er"}
            for k in G:
                g = G[k][(G[k].index.year >= y0) & (G[k].index.year < y0 + 10)]
                if len(g) > 24:
                    row[k] = round(((g.iloc[-1] / g.iloc[0]) ** (12 / (len(g) - 1)) - 1) * 100, 1)
            dec.append(row)
        out["french"] = {"lines": res, "dec": dec, "from": f"{start.month:02d}/{start.year}"}
    if sh is not None:
        tr = (sh["p"] + sh["d"].fillna(0) / 12) / sh["p"].shift(1); tr = tr.fillna(1.0)
        cash = (sh["gs10"].ffill() / 100 * 0.8 / 12).clip(lower=0)
        if rf is not None:
            cash = rf.reindex(sh.index).combine_first(cash)
        ma10 = sh["p"].rolling(10).mean()
        sig_in = ((sh["p"] > ma10) | ma10.isna()).astype(float).shift(1).fillna(1).values > 0            # Signal am Monatsende, Umsetzung im Folgemonat
        med = sh["cape"].rolling(240, min_periods=120).median()
        cheap = ((sh["cape"] <= med) | med.isna() | sh["cape"].isna()).astype(float).shift(1).fillna(1).values > 0
        r_hold = (tr - 1).values; cash = cash.values
        ben = np.array([benner_in(d.year) for d in sh.index])
        def run(good):
            return np.where(good, r_hold, 0.4 * r_hold + 0.6 * cash)
        F = {"trend": sig_in, "cape": cheap, "benner": ben}
        r_strict = np.where(sig_in, r_hold, cash)
        r_soft = np.where(sig_in, r_hold, 0.5 * r_hold + 0.5 * cash)
        r_cape = np.where(cheap, r_hold, 0.6 * r_hold + 0.4 * cash)
        cum = lambda r: pd.Series(1 + r, index=sh.index).cumprod()
        Gh = cum(r_hold); FT = {}
        for k, good in F.items():                                 # jeder Faktor erst allein (100 % gut / 40 % schlecht)
            g = cum(run(good)); a, b = lt_stats(g), lt_stats(Gh); w = win10(g, Gh)
            ok = (a["cagr"] >= b["cagr"] - 0.3 and a["mdd"] >= b["mdd"] + 5) or (w[1] and w[0] / w[1] >= 0.5)
            FT[k] = {"g": g, "ok": bool(ok), "now": bool(good[-1]) if k != "trend" else bool(sh["p"].iloc[-1] > ma10.iloc[-1])}
        use = [k for k in F if FT[k]["ok"]]
        if use:
            cnt = sum(F[k].astype(float) for k in use) / len(use)
            expo = np.where(cnt >= 0.999, 1.0, np.where(cnt >= 0.5, 0.7, 0.4))
        else:
            expo = np.ones(len(r_hold))
        r_multi = expo * r_hold + (1 - expo) * cash
        G = {"hold": Gh, "strict": cum(r_strict), "soft": cum(r_soft), "cape": FT["cape"]["g"], "benner": FT["benner"]["g"], "multi": cum(r_multi)}
        N = {"hold": "US-Markt halten (S&P mit Dividenden)", "strict": "10-Monats-Regel streng (0/100 %)", "soft": "10-Monats-Regel sanft (50/100 %)",
             "cape": "Bewertung allein: teuer → 40 % (Shiller-KGV)", "benner": "Benner-Zyklus allein: Verkaufsjahr → 40 %", "multi": ("Mehr-Faktoren (" + " + ".join({"trend": "Trend", "cape": "Bewertung", "benner": "Benner"}[k] for k in use) + ")") if use else "Mehr-Faktoren (kein Faktor trägt – entspricht Halten)"}
        MF.update({"use": use, "factors": {k: {"ok": FT[k]["ok"], "now": FT[k]["now"]} for k in F}})
        sw = (sh["p"] > ma10).astype(int).diff().abs().sum()
        res = {}
        for k in G:
            st = lt_stats(G[k]); st["n"] = N[k]; st["w10"] = win10(G[k], G["hold"]) if k != "hold" else None; st["c"] = thin(G[k], 6); res[k] = st
        crashes = []
        for nm, a, b in (("1929–32", "1929-08", "1932-07"), ("1973–74", "1972-12", "1974-10"), ("2000–02", "2000-08", "2003-02"), ("2007–09", "2007-10", "2009-03"), ("2020", "2020-01", "2020-04"), ("2022", "2021-12", "2022-10")):
            row = {"n": nm}
            for k in G:
                g = G[k][(G[k].index >= a) & (G[k].index <= b)]
                if len(g) > 1:
                    row[k] = round((g.min() / g.iloc[0] - 1) * 100, 1)
            crashes.append(row)
        cape_now = sh["cape"].dropna()
        out["shiller"] = {"lines": res, "crash": crashes, "from": f"{sh.index[0].year}", "switch_py": round(float(sw) / (len(sh) / 12), 2),
                          "cape": round(float(cape_now.iloc[-1]), 1) if len(cape_now) else None, "cape_med": round(float(med.dropna().iloc[-1]), 1) if med.notna().any() else None,
                          "in": bool(sh["p"].iloc[-1] > ma10.iloc[-1]), "factors": MF["factors"], "use": use, "expo_now": float(expo[-1]),
                          "benner_next": benner_next()}
        # Bewertungs-Signal monatlich für die Welt-ETF-Strategie
        MF["cape"] = {d.year * 12 + d.month: bool(v) for d, v in zip(sh.index, (sh["cape"] <= med) | med.isna())}
    return out


# ------------------------------------------------------------------ Telegram-Meldungen (Secret TELEGRAM_TOKEN; Chat-Nummer wird selbst ermittelt)
def _tg_prev(name):
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" not in repo:
        return None
    own, rp = repo.split("/", 1)
    try:
        r = requests.get(f"https://{own.lower()}.github.io/{rp}/data/{name}", timeout=20)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


# ------------------------------------------------------------------ v42/v115: Benachrichtigungen – Einstellungen aus notify.json im Repo (schreibt die App), Telegram und App-Meldungen
NDEF = {"avd": 1, "fail": 1, "ver": 1, "lb": 1, "ls": 0, "zbd": 1, "zba": 0, "zs": 0, "n3": 0, "crash": 1, "week": 0, "sig": 1}



# ------------------------------------------------------------------ v58: Ausbruchs-Test nach Kullamägi (nur Auswertung, keine Signale)
#   Setups (Tageskurse, vorher festgelegt):
#   B = Ausbruch: Aktie in 3 Monaten ≥ +30 %, danach 10 Tage enge Spanne (≤ 15 %), Kauf beim Überschreiten des Spannen-Hochs (bzw. zur Eröffnung bei Lücke), Stopp am Tagestief
#   E = Episodic Pivot (angenähert): Eröffnung ≥ 10 % über Vortag und Volumen ≥ 3× Ø 50 Tage; Kauf 1 % über Eröffnung, Stopp am Tagestief
#   Je Trade 0,5 % des Depots riskiert, höchstens 20 % je Position, höchstens 10 Positionen. Nach 3 Tagen im Plus: ⅓ verkaufen, Stopp auf Einstand;
#   Rest bis Schluss unter der 10-Tage-Linie. Ampel = Markt (All-World) mit 10-Tage-Linie über 20-Tage-Linie und beide steigend.
#   1 € je Order + 0,1 % Spread, Abgeltungsteuer 26,375 % jährlich auf Gewinne über 1.000 € (Verluste vorgetragen). Bargeld 0 % Zins.
def kq_backtest(calD, mkt, syms):
    n = len(calD); out = {}
    if n < 800: return out
    mk = pd.Series(mkt, dtype=float).ffill().values; m10 = pd.Series(mk).rolling(10).mean().values; m20 = pd.Series(mk).rolling(20).mean().values
    amp = np.r_[False, (m10[1:] > m20[1:]) & (m10[1:] > m10[:-1]) & (m20[1:] > m20[:-1])]
    cal = pd.to_datetime(np.asarray(calD, dtype="int64") * 86400, unit="s").normalize()
    A = {}
    for sym in syms:
        if sym not in YX: continue
        df = YX[sym][0]
        try:
            f = (df["adj"] / df["c"]).values; d = pd.DataFrame({"o": df["o"].values * f, "h": df["h"].values * f, "l": df["l"].values * f, "c": df["adj"].values, "v": df["v"].values if "v" in df else np.nan}, index=df.index)
            d = d[~d.index.duplicated(keep="last")].reindex(cal)
            if d["c"].notna().sum() < 400: continue
            A[sym] = {k: d[k].values.astype(float) for k in "ohlcv"}
            c = A[sym]["c"]; A[sym]["s10"] = pd.Series(c).rolling(10, min_periods=10).mean().values
            A[sym]["r63"] = c / pd.Series(c).shift(63).values - 1
            A[sym]["hh10"] = pd.Series(A[sym]["h"]).shift(1).rolling(10, min_periods=8).max().values
            A[sym]["ll10"] = pd.Series(A[sym]["l"]).shift(1).rolling(10, min_periods=8).min().values
            A[sym]["v50"] = pd.Series(A[sym]["v"]).shift(1).rolling(50, min_periods=30).mean().values
            A[sym]["pc"] = pd.Series(c).shift(1).values
        except Exception:
            continue
    if len(A) < 20: return out
    yr = np.array([x.year for x in cal]); mid = n // 2
    def sim(use_b, use_e, use_amp, i0, i1, keys=None, pess=0.0):
        AA = A if keys is None else {k: A[k] for k in keys if k in A}
        eq_cash = 10000.0; pos = {}; curve = np.full(n, np.nan); trades = []; yg = 0.0; carry = 0.0; taxp = 0.0
        def value(j):
            v = eq_cash
            for sy, p in pos.items():
                cc = A[sy]["c"][j]; v += p["q"] * (cc if cc == cc else p["last"])
            return v
        for j in range(max(i0, 70), i1 + 1):
            # Jahreswechsel: Steuer auf realisierte Gewinne
            if j > i0 and yr[j] != yr[j - 1]:
                base = yg + carry; tax = max(0.0, base - 1000.0) * 0.26375 if base > 0 else 0.0; carry = min(0.0, base); eq_cash -= tax; taxp += tax; yg = 0.0
            # bestehende Positionen
            for sy in list(pos):
                a = A[sy]; p = pos[sy]; o, h, l, c = a["o"][j], a["h"][j], a["l"][j], a["c"][j]
                if not (c == c): continue
                p["last"] = c; p["age"] += 1
                if l <= p["stop"]:
                    px = min(o, p["stop"]) if o == o else p["stop"]
                    if pess and p["stop"] < p["e"]: px = max(0.01, px - float(pess) * (p["e"] - p["stop"]))      # Härtetest: Zusatzverlust je Stopp in R (1 = doppelt so teuer; v60: auch 0,25 / 0,5)
                    proc = p["q"] * px * 0.999 - 1; eq_cash += proc; g = proc - p["q"] * p["e"]
                    yg += g; p["pnl"] += g; trades.append((j, p["pnl"] / p["risk0"])); del pos[sy]; continue
                if p["age"] >= 3 and not p["part"] and c > p["e"]:
                    q = p["q"] / 3; proc = q * c * 0.999 - 1; eq_cash += proc; g = proc - q * p["e"]; yg += g; p["pnl"] += g; p["q"] -= q; p["part"] = True; p["stop"] = max(p["stop"], p["e"])
                s10 = a["s10"][j]
                if p["age"] >= 3 and s10 == s10 and c < s10:
                    proc = p["q"] * c * 0.999 - 1; eq_cash += proc; g = proc - p["q"] * p["e"]; yg += g; p["pnl"] += g; trades.append((j, p["pnl"] / p["risk0"])); del pos[sy]
            eqv = value(j); curve[j] = eqv
            if use_amp and not amp[j]: continue
            if len(pos) >= 10: continue
            cand = []
            for sy, a in AA.items():
                if sy in pos: continue
                o, h, l, c, pc = a["o"][j], a["h"][j], a["l"][j], a["c"][j], a["pc"][j]
                if not (c == c and o == o and h == h and l == l and pc == pc and pc > 0): continue
                if use_e and a["v50"][j] == a["v50"][j] and a["v"][j] == a["v"][j] and o >= pc * 1.10 and a["v"][j] >= 3 * a["v50"][j]:
                    e = o * 1.01
                    if h >= e and l < e: cand.append((a["v"][j] / a["v50"][j], sy, e, l, "E")); continue
                hh, ll, r63 = a["hh10"][j], a["ll10"][j], a["r63"][j]
                if use_b and hh == hh and ll == ll and r63 == r63 and r63 >= 0.30 and (hh - ll) / hh <= 0.15 and h > hh:
                    e = max(hh, o) if o == o else hh
                    if l < e and e <= h: cand.append((r63, sy, e, l, "B"))
            cand.sort(reverse=True)
            for _, sy, e, st, kind in cand:
                if len(pos) >= 10: break
                risk = e - st
                if risk <= e * 0.005: continue
                q = min(0.005 * eqv / risk, 0.20 * eqv / e); cost = q * e * 1.001 + 1
                if cost > eq_cash or q * e < 100: continue
                eq_cash -= cost; pos[sy] = {"q": q, "e": e * 1.001 + 1 / q, "stop": st, "age": 0, "part": False, "last": A[sy]["c"][j], "pnl": 0.0, "risk0": max(1e-9, q * risk), "k": kind}
        return curve, trades, taxp
    def stats(curve, trades, a0, a1):
        a0 = max(a0, 70); v = curve[a0:a1 + 1]; ok = np.isfinite(v); v = v[ok]
        if len(v) < 250: return None
        yrs = (calD[a1] - calD[a0]) / 365.25; cagr = (v[-1] / v[0]) ** (1 / yrs) - 1 if v[-1] > 0 else -1
        dd = float((1 - v / np.maximum.accumulate(v)).max()); T = [x for j, x in trades if a0 <= j <= a1]; tr = np.array(T) if T else np.array([0.0])
        return {"cagr": round(cagr * 100, 2), "dd": round(dd * 100, 1), "n": len(T), "py": round(len(T) / max(1, yrs), 1), "win": round(float((tr > 0).mean() * 100)) if T else None,
                "avgw": round(float(tr[tr > 0].mean()), 2) if (tr > 0).any() else None, "avgl": round(float(tr[tr <= 0].mean()), 2) if (tr <= 0).any() else None}
    def hold(i0, i1):
        v = mk[max(i0, 70):i1 + 1]; yrs = (calD[i1] - calD[max(i0, 70)]) / 365.25
        return {"cagr": round(((v[-1] / v[0]) ** (1 / yrs) - 1) * 100, 2), "dd": round(float((1 - v / np.maximum.accumulate(v)).max()) * 100, 1)}
    per = {"h1": (0, mid), "h2": (mid, n - 1), "all": (0, n - 1)}
    out = {"from": int(calD[70]), "mid": int(calD[mid]), "to": int(calD[-1]), "n": len(A), "hold": {k: hold(*v) for k, v in per.items()}}
    for key, b, e_, am in (("B", 1, 0, 0), ("Ba", 1, 0, 1), ("E", 0, 1, 0), ("Ea", 0, 1, 1), ("BE", 1, 1, 0), ("BEa", 1, 1, 1)):
        cv, trs, tx = sim(b, e_, am, 0, n - 1); out[key] = {k: stats(cv, trs, *v) for k, v in per.items()}; out[key]["tax"] = round(tx)
    out["volok"] = int(sum(1 for a in A.values() if np.isfinite(a["v"]).sum() > 200))
    # v59: Härtetests für „beide Setups“ (ohne Ampel)
    try:
        tot = {k: (np.nanmax(np.where(np.isfinite(a["c"]), np.arange(n), -1)), a["c"]) for k, a in A.items()}
        def perf(k):
            c = A[k]["c"]; ok = np.flatnonzero(np.isfinite(c)); return c[ok[-1]] / c[ok[0]] if len(ok) > 1 else 1
        ks = sorted(A, key=perf); keep = ks[:int(round(len(ks) * 0.9))]
        rng = np.random.default_rng(59); sh = list(A); rng.shuffle(sh); h1k, h2k = sh[:len(sh) // 2], sh[len(sh) // 2:]
        for key, kk, ps in (("x10", keep, 0.0), ("pess", None, 1.0), ("r1", h1k, 0.0), ("r2", h2k, 0.0), ("x10p", keep, 1.0), ("s25", None, 0.25), ("s50", None, 0.5), ("x10s25", keep, 0.25)):
            cv, trs, tx = sim(1, 1, 0, 0, n - 1, kk, ps); out["BE_" + key] = {k: stats(cv, trs, *v) for k, v in per.items()}; out["BE_" + key]["tax"] = round(tx)
    except Exception as e:
        log(f"Ausbruchs-Härtetest: {e}")
    return out



# ------------------------------------------------------------------ v59: Turtle-Test (Richard Dennis, öffentliche Regeln, nur Kauf)
#   Kauf: Tageshoch über dem Hoch der letzten 20 Tage (Kauf am alten Hoch bzw. zur Eröffnung bei Lücke).
#   Stopps: fest 2 ATR (20 Tage) unter Kauf, nachlaufend am Tief der letzten 10 Tage – der höhere gilt. Kein Gewinnziel.
#   Risiko 2 % vom bisher höchsten Depotstand je Trade. Varianten: L = mit Hebel (wie im Video, z. B. CFD – Finanzierungskosten nicht gerechnet),
#   N = ohne Hebel (höchstens 100 % investiert), Nx = ohne Hebel und ohne Bitcoin. 0,1 % + 1 € je Order, Steuer jährlich.
TURTLE = [("^GSPC", "S&P 500"), ("^NDX", "Nasdaq 100"), ("GC=F", "Gold"), ("SI=F", "Silber"), ("BTC-USD", "Bitcoin")]


TT_LIVE = {}     # v92: volle Tageskurven für die Live-Mitschrift


def turtle_test():
    out = {}; D_ = {}; TT_LIVE.clear()
    for sym, nm in TURTLE:
        try:
            if sym not in YX: prices(sym)
            df = YX[sym][0]; f = (df["adj"] / df["c"]).values
            d = pd.DataFrame({"o": df["o"].values * f, "h": df["h"].values * f, "l": df["l"].values * f, "c": df["adj"].values}, index=df.index)
            d = d[~d.index.duplicated(keep="last")].dropna()
            d = d[(d > 0).all(axis=1)]
            if len(d) > 300: D_[sym] = d
        except Exception as e:
            log(f"Turtle {nm}: {str(e)[:100]}")
    if len(D_) < 3: return out
    cal = sorted(set().union(*[set(d.index) for d in D_.values()])); cal = pd.DatetimeIndex(cal); cal = cal[cal >= pd.Timestamp("2001-01-01")]
    n = len(cal); days = np.array([int(x.timestamp() // 86400) for x in cal]); yr = np.array([x.year for x in cal])
    A = {}
    for sym, d in D_.items():
        x = d.reindex(cal); have = x["c"].notna().values
        tr = np.maximum(d["h"] - d["l"], np.maximum((d["h"] - d["c"].shift()).abs(), (d["l"] - d["c"].shift()).abs()))
        atr = tr.rolling(20).mean().shift(1).reindex(cal).values
        hh = d["h"].rolling(20).max().shift(1).reindex(cal).values; ll = d["l"].rolling(10).min().shift(1).reindex(cal).values
        A[sym] = {"o": x["o"].values, "h": x["h"].values, "l": x["l"].values, "c": x["c"].ffill().values, "have": have, "atr": atr, "hh": hh, "ll": ll}
    mid = n // 2
    def sim(keys, lev):
        cash = 10000.0; hwm = cash; pos = {}; curve = np.full(n, np.nan); trades = []; yg = 0.0; carry = 0.0; taxp = 0.0
        for j in range(25, n):
            if yr[j] != yr[j - 1]:
                base = yg + carry; tax = max(0.0, base - 1000.0) * 0.26375 if base > 0 else 0.0; carry = min(0.0, base); cash -= tax; taxp += tax; yg = 0.0
            for sy in list(pos):
                a = A[sy]; p = pos[sy]
                if not a["have"][j]: continue
                ll = a["ll"][j]; stop = max(p["fix"], ll if ll == ll else -1)
                if a["l"][j] <= stop:
                    px = min(a["o"][j], stop); proc = p["q"] * px * 0.999 - 1; cash += proc; g = proc - p["q"] * p["e"]; yg += g; trades.append((j, g / p["r"])); del pos[sy]
            val = cash + sum(p["q"] * A[sy]["c"][j] for sy, p in pos.items()); hwm = max(hwm, val); curve[j] = val
            for sy in keys:
                if sy in pos or sy not in A: continue
                a = A[sy]
                if not a["have"][j] or not (a["hh"][j] == a["hh"][j] and a["atr"][j] == a["atr"][j]): continue
                if a["h"][j] <= a["hh"][j]: continue
                e = max(a["hh"][j], a["o"][j]); fix = e - 2 * a["atr"][j]; ll = a["ll"][j]; st = max(fix, ll if ll == ll else -1)
                if st >= e: continue
                q = 0.02 * hwm / (e - st)
                if not lev:
                    inv = sum(p["q"] * A[s2]["c"][j] for s2, p in pos.items()); room = max(0.0, val - inv) / (e * 1.001)
                    q = min(q, room)
                if q * e < 50: continue
                cash -= q * e * 1.001 + 1; pos[sy] = {"q": q, "e": e * 1.001 + 1 / q, "fix": fix, "r": max(1e-9, q * (e - st))}
                if a["l"][j] <= st:          # gleicher Tag wieder ausgestoppt (vorsichtig gerechnet)
                    p = pos.pop(sy); proc = p["q"] * st * 0.999 - 1; cash += proc; g = proc - p["q"] * p["e"]; yg += g; trades.append((j, g / p["r"]))
        return curve, trades, taxp
    def stats(curve, trades, a0, a1):
        a0 = max(a0, 25); v = curve[a0:a1 + 1]; v = v[np.isfinite(v)]
        if len(v) < 250: return None
        yrs = (days[a1] - days[a0]) / 365.25; cagr = (v[-1] / v[0]) ** (1 / yrs) - 1 if v[-1] > 0 else -1
        dd = float((1 - v / np.maximum.accumulate(v)).max()); T = [x for j, x in trades if a0 <= j <= a1]; t = np.array(T) if T else np.array([0.0])
        pf = float(t[t > 0].sum() / -t[t < 0].sum()) if (t < 0).any() else None
        return {"cagr": round(cagr * 100, 2), "dd": round(dd * 100, 1), "n": len(T), "win": round(float((t > 0).mean() * 100)) if T else None, "pf": round(pf, 2) if pf else None}
    def hold(keys, a0, a1, nm=None):
        a0 = max(a0, 25); ks = [k for k in keys if k in A]
        # gleich gewichtet, monatlich neu aufgeteilt; ein Wert zählt erst ab seinem ersten Kurs
        v = np.full(n, np.nan); val = 1.0; w = {}
        for j in range(a0, a1 + 1):
            if j == a0 or cal[j].month != cal[j - 1].month:
                live = [k for k in ks if np.isfinite(A[k]["c"][j]) and A[k]["have"][:j + 1].any()]
                w = {k: val / len(live) / A[k]["c"][j] for k in live} if live else {}
            val = sum(q * A[k]["c"][j] for k, q in w.items()) if w else val; v[j] = val
        if nm: TT_LIVE[nm] = (days, v)
        x = v[a0:a1 + 1]; x = x[np.isfinite(x)]; yrs = (days[a1] - days[a0]) / 365.25
        return {"cagr": round(((x[-1] / x[0]) ** (1 / yrs) - 1) * 100, 2), "dd": round(float((1 - x / np.maximum.accumulate(x)).max()) * 100, 1),
                "c": [[int(days[j]), round(float(v[j] / x[0] * 10000), 2)] for j in range(a0, a1 + 1, 5) if np.isfinite(v[j])] if a0 <= 25 and a1 == n - 1 else None}   # v84: Kurve für den Trading-Chart
    per = {"h1": (0, mid), "h2": (mid, n - 1), "all": (0, n - 1)}
    all5 = [k for k, _ in TURTLE if k in A]; no_btc = [k for k in all5 if k != "BTC-USD"]
    out = {"from": int(days[25]), "mid": int(days[mid]), "to": int(days[-1]), "assets": [nm for k, nm in TURTLE if k in A]}
    for key, ks, lev in (("L", all5, True), ("N", all5, False), ("Nx", no_btc, False)):
        cv, trs, tx = sim(ks, lev); TT_LIVE["tt:" + key] = (days, cv); out[key] = {k: stats(cv, trs, *v) for k, v in per.items()}; out[key]["tax"] = round(tx)
        out[key]["c"] = [[int(days[j]), round(float(cv[j]), 2)] for j in range(25, n, 5) if np.isfinite(cv[j])]   # v84: Kurve für den Trading-Chart
    out["H"] = {k: hold(all5, *v, "tt:H" if k == "all" else None) for k, v in per.items()}; out["Hx"] = {k: hold(no_btc, *v, "tt:Hx" if k == "all" else None) for k, v in per.items()}
    return out


# ------------------------------------------------------------------ v60/v129: Price-Action-Test (Video „Price Action“, nur Auswertung, keine Signale)
#   Regeln (vorher festgelegt, nur Kauf):
#   Trend: Umkehrpunkte mit je 3 Kerzen links/rechts. Aufwärtstrend, wenn die letzten zwei bestätigten Hochs UND Tiefs steigen („Break of Structure“).
#   Fair Value Gap (FVG): im Aufwärtstrend Tief von Kerze 3 über dem Hoch von Kerze 1. Gültig 20 Kerzen, bis der Kurs sie erstmals berührt.
#   Einstieg: Rücksetzer bis zur Mitte der Lücke (Kauf zur Mitte bzw. Eröffnung, wenn tiefer). Stopp unter dem Tief der mittleren Kerze.
#   Ausstieg: Ziel 3R (Variante 4R bzw. ohne Ziel), Stopp, oder Schluss unter dem letzten bestätigten Tief („Change of Character“).
#   Kurs öffnet unter dem Stopp → Verkauf zur Eröffnung. Stopp und Ziel in derselben Kerze → Stopp (vorsichtig). Am Kauftag kein Ziel.
#   Ein Topf: 1 % Risiko je Trade, höchstens 20 % je Position, höchstens 10 Positionen; bei mehr Signalen zuerst die mit dem stärksten Anstieg (63 Kerzen).
#   1 € + 0,1 % je Order, Abgeltungsteuer 26,375 % jährlich über 1.000 € (Verluste vorgetragen), freies Geld mit Tagesgeld-Zins.
def pa_prep(o, h, l, c, N=3, life=20):
    n = len(c); se = np.full(n, np.nan); ss = np.full(n, np.nan); ls = np.full(n, np.nan); up = np.zeros(n, bool)
    SH = []; SL = []; pend = None; trend = False; lsl = np.nan
    ok = np.isfinite(o) & np.isfinite(h) & np.isfinite(l) & np.isfinite(c)
    for j in range(n):
        ls[j] = lsl; up[j] = trend
        if not ok[j]: continue
        # 1) Einstieg aus offener Lücke (Stand vor dieser Kerze)
        if pend is not None:
            mid, st, k = pend
            if j - k > life or not trend: pend = None
            elif l[j] <= mid:
                e = min(o[j], mid)
                if e > st and (e - st) / e >= 0.003: se[j] = e; ss[j] = st
                pend = None
        # 2) Umkehrpunkt bei j-N bestätigen
        i = j - N
        if i - N >= 0 and ok[i - N:j + 1].all():
            if h[i] >= h[i - N:j + 1].max(): SH.append(h[i]); SH = SH[-2:]
            if l[i] <= l[i - N:j + 1].min(): SL.append(l[i]); SL = SL[-2:]; lsl = l[i]
            trend = len(SH) == 2 and len(SL) == 2 and SH[1] > SH[0] and SL[1] > SL[0]
        # 3) neue Lücke nach Schluss dieser Kerze
        if trend and j >= 2 and ok[j - 2] and ok[j - 1] and l[j] > h[j - 2]:
            pend = ((h[j - 2] + l[j]) / 2, l[j - 1] * 0.999, j)
    sc = c / pd.Series(c).shift(63).values - 1
    return {"se": se, "ss": ss, "ls": ls, "sc": sc}


def pa_sim(A, keys, yr, rfb, i0, i1, tgt=3.0, slip=0.0, risk=0.01, maxpos=10, taxr=0.26375):
    """A: sym → dict o,h,l,c,se,ss,ls,sc (gleicher Kalender). rfb: Zins je Kerze (Anteil). tgt None = ohne Ziel. slip = Zusatzverlust je Stopp in R."""
    n = len(yr); keys = [k for k in keys if k in A]
    sig = {}
    for k in keys:
        for j in np.flatnonzero(np.isfinite(A[k]["se"][i0:i1 + 1])) + i0:
            sig.setdefault(int(j), []).append((A[k]["sc"][j] if np.isfinite(A[k]["sc"][j]) else -9, k))
    cash = 10000.0; pos = {}; curve = np.full(n, np.nan); trades = []; yg = 0.0; carry = 0.0; taxp = 0.0
    def close(sy, px, j):
        nonlocal cash, yg
        p = pos.pop(sy); proc = p["q"] * px * 0.999 - 1; cash += proc; g = proc - p["q"] * p["e"]; yg += g; trades.append((j, g / p["r"], g))
    def stopx(p, px):
        return max(0.01 * p["e"], px - slip * (p["e"] - p["st"])) if px < p["e"] else px
    for j in range(i0, i1 + 1):
        if j > i0 and yr[j] != yr[j - 1]:
            base = yg + carry; tax = max(0.0, base - 1000.0) * taxr if base > 0 else 0.0; carry = min(0.0, base); cash -= tax; taxp += tax; yg = 0.0
        if cash > 0: cash *= 1 + rfb[j]
        for sy in list(pos):
            a = A[sy]; p = pos[sy]; o, h, l, c = a["o"][j], a["h"][j], a["l"][j], a["c"][j]
            if not (c == c and o == o and l == l and h == h): continue
            p["last"] = c
            if o <= p["st"]: close(sy, stopx(p, o), j); continue
            if l <= p["st"]: close(sy, stopx(p, p["st"]), j); continue
            if p["tg"] is not None and h >= p["tg"]: close(sy, max(o, p["tg"]), j); continue
            if a["ls"][j] == a["ls"][j] and c < a["ls"][j]: close(sy, c, j)
        eqv = cash + sum(p["q"] * p["last"] for p in pos.values()); curve[j] = eqv
        if j in sig and len(pos) < maxpos:
            for _, sy in sorted(sig[j], reverse=True):
                if len(pos) >= maxpos: break
                if sy in pos: continue
                a = A[sy]; e = a["se"][j]; st = a["ss"][j]; rk = e - st
                q = min(risk * eqv / rk, 0.20 * eqv / e); cost = q * e * 1.001 + 1
                if cost > cash or q * e < 100: continue
                cash -= cost; ee = e * 1.001 + 1 / q
                pos[sy] = {"q": q, "e": ee, "st": st, "tg": (e + tgt * rk) if tgt else None, "r": max(1e-9, q * (ee - st)), "last": a["c"][j]}
                if a["l"][j] <= st: close(sy, stopx(pos[sy], st), j)
            curve[j] = cash + sum(p["q"] * p["last"] for p in pos.values())
    return curve, trades, taxp


def pa_stats(curve, trades, days, a0, a1):
    v = curve[a0:a1 + 1]; v = v[np.isfinite(v)]
    yrs = (days[a1] - days[a0]) / 365.25
    if len(v) < 50 or yrs < 0.4: return None
    cagr = (v[-1] / v[0]) ** (1 / yrs) - 1 if v[-1] > 0 else -1
    dd = float((1 - v / np.maximum.accumulate(v)).max()); T = [x for j, x, _ in trades if a0 <= j <= a1]; t = np.array(T) if T else np.array([0.0])
    G = np.array([g for j, _, g in trades if a0 <= j <= a1] or [0.0]); pf = float(G[G > 0].sum() / -G[G < 0].sum()) if (G < 0).any() else None
    return {"cagr": round(cagr * 100, 2), "dd": round(dd * 100, 1), "n": len(T), "py": round(len(T) / max(0.1, yrs), 1), "win": round(float((t > 0).mean() * 100)) if T else None,
            "avgw": round(float(t[t > 0].mean()), 2) if (t > 0).any() else None, "avgl": round(float(t[t <= 0].mean()), 2) if (t <= 0).any() else None, "pf": round(pf, 2) if pf else None}


def pa_hold(px, days, a0, a1):
    v = np.asarray(px, float)[a0:a1 + 1]; ok = np.isfinite(v) & (v > 0); v = v[ok]
    yrs = (days[a1] - days[a0]) / 365.25
    if len(v) < 20 or yrs < 0.4: return None
    return {"cagr": round(((v[-1] / v[0]) ** (1 / yrs) - 1) * 100, 2), "dd": round(float((1 - v / np.maximum.accumulate(v)).max()) * 100, 1)}


PA_VARS = [("T3", 3.0, 0.0, None), ("T4", 4.0, 0.0, None), ("TC", None, 0.0, None), ("T3s25", 3.0, 0.25, None), ("T3s50", 3.0, 0.5, None), ("T3x10", 3.0, 0.0, "x10")]


def pa_run(A, days, yr, rfb, bench, variants=PA_VARS, taxr=0.26375):
    """Alle Varianten über beide Hälften; bench = Kursreihe der Messlatte auf demselben Kalender."""
    n = len(days); i0 = 70; mid = (i0 + n - 1) // 2
    per = {"h1": (i0, mid), "h2": (mid, n - 1), "all": (i0, n - 1)}
    def perf(k):
        c = A[k]["c"]; ok = np.flatnonzero(np.isfinite(c)); return c[ok[-1]] / c[ok[0]] if len(ok) > 1 else 1
    ks = sorted(A, key=perf); x10 = ks[:int(round(len(ks) * 0.9))]
    out = {"from": float(days[i0]), "mid": float(days[mid]), "to": float(days[-1]), "n": len(A), "hold": {k: pa_hold(bench, days, *v) for k, v in per.items()}}
    for key, tg, sl, sub in variants:
        cv, tr, tx = pa_sim(A, x10 if sub == "x10" else list(A), yr, rfb, i0, n - 1, tg, sl, taxr=taxr)
        out[key] = {k: pa_stats(cv, tr, days, *v) for k, v in per.items()}; out[key]["tax"] = round(tx)
    return out

def pa_aktien(calD, mkt, rfd, syms):
    """v60: Price-Action-Test auf Tageskursen (alle Aktien, 2010–heute) und Stundenkursen (letzte ~2 Jahre)."""
    out = {}; n = len(calD)
    cal = pd.to_datetime(np.asarray(calD, dtype="int64") * 86400, unit="s").normalize()
    A = {}
    for sym in syms:
        if sym not in YX: continue
        try:
            df = YX[sym][0]; f = (df["adj"] / df["c"]).values
            d = pd.DataFrame({"o": df["o"].values * f, "h": df["h"].values * f, "l": df["l"].values * f, "c": df["adj"].values}, index=df.index)
            d = d[~d.index.duplicated(keep="last")].reindex(cal)
            if d["c"].notna().sum() < 400: continue
            o, h, l, c = (d[k].values.astype(float) for k in "ohlc"); A[sym] = {"o": o, "h": h, "l": l, "c": c, **pa_prep(o, h, l, c)}
        except Exception:
            continue
    if len(A) >= 20:
        yr = np.array([x.year for x in cal]); rfb = np.asarray(rfd, float) / 100 / 252
        out["d"] = pa_run(A, np.asarray(calD, float), yr, rfb, mkt)
    # Stundenkurse (Yahoo: höchstens ~730 Tage)
    if OFFLINE: return out
    H = {}
    for sym in syms:
        try:
            j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"range": "730d", "interval": "1h"})
            r = j["chart"]["result"][0]; ts = r.get("timestamp") or []; q = r["indicators"]["quote"][0]
            if len(ts) < 1500: continue
            H[sym] = pd.DataFrame({k: q.get(x) for k, x in (("o", "open"), ("h", "high"), ("l", "low"), ("c", "close"))}, index=pd.to_datetime(ts, unit="s"), dtype="float64")
            H[sym] = H[sym][~H[sym].index.duplicated(keep="last")]
        except Exception:
            continue
    if len(H) < 20: return out
    hc = pd.DatetimeIndex(sorted(set().union(*[set(x.index) for x in H.values()])))
    cnt = pd.Series(0, index=hc)
    for x in H.values(): cnt[x.index] += 1
    hc = hc[(cnt >= len(H) * 0.3).values]          # nur Handelsstunden, in denen die meisten Aktien Kurse haben
    B = {}
    for sym, x in H.items():
        x = x.reindex(hc); o, h, l, c = (x[k].values.astype(float) for k in "ohlc")
        if np.isfinite(c).sum() < 1500: continue
        B[sym] = {"o": o, "h": h, "l": l, "c": c, **pa_prep(o, h, l, c)}
    if len(B) < 20: return out
    days = np.array([x.timestamp() / 86400 for x in hc]); yr = np.array([x.year for x in hc])
    di = np.clip(np.searchsorted(np.asarray(calD, float), np.floor(days), side="right") - 1, 0, n - 1)
    rfb = np.asarray(rfd, float)[di] / 100 / 252 / max(1.0, len(hc) / max(1, len(set(np.floor(days)))))
    bench = np.asarray(mkt, float)[di]
    out["h"] = pa_run(B, days, yr, rfb, bench, [v for v in PA_VARS if v[0] in ("T3", "T4", "TC", "T3s25", "T3x10")])
    return out


# ------------------------------------------------------------------ v74/v136: BNF-Test (Takashi Kotegawa) – Kauf weit unter der 25-Tage-Linie, nur Auswertung
#   Signal: Schluss liegt weit unter der 25-Tage-Linie UND am selben Tag Volumen-Spitze (über 2× Median der 20 Tage davor) UND langer unterer Docht
#   (Docht ≥ 40 % der Tagesspanne). Kauf zum Schluss, Stopp knapp unter dem Tagestief, raus an der 25-Tage-Linie (Wert vom Vortag) oder nach 5 Tagen zum Schluss.
#   „Weit unter“: fest −15/−20/−25/−30 % wie BNF · nach eigener Schwankung (Abstand ≥ 2/2,5/3 × übliche Abweichung der letzten 250 Tage) ·
#   Jahr für Jahr: je Kalenderjahr die Schwelle, die in ALLEN Jahren davor im Schnitt am meisten R brachte (nur Jahre davor, mind. 30 Trades).
#   Topf: 1 % Risiko je Trade, max. 10 Positionen, max. 20 % je Position; Kosten und Steuer wie im übrigen Test der App.
BNF_CAND = [("F15", "f", 0.15), ("F20", "f", 0.20), ("F25", "f", 0.25), ("F30", "f", 0.30), ("Z2", "z", 2.0), ("Z25", "z", 2.5), ("Z3", "z", 3.0)]


def bnf_prep(o, h, l, c, v):
    ma = pd.Series(c).rolling(25, min_periods=25).mean().values
    dev = c / ma - 1
    sdv = pd.Series(dev).rolling(250, min_periods=120).std().shift(1).values
    vm = pd.Series(v).rolling(20, min_periods=10).median().shift(1).values if v is not None else None
    rng = h - l
    wick = np.where(rng > 0, (np.minimum(o, c) - l) / np.where(rng > 0, rng, 1), 0)
    conf = (wick >= 0.4) & ((vm is None) | (np.nan_to_num(v) > 2 * np.nan_to_num(vm, nan=np.inf))) if v is not None else (wick >= 0.4)
    sdr = pd.Series(np.r_[np.nan, np.diff(np.log(c))]).rolling(250, min_periods=120).std().values
    return {"ma": ma, "dev": dev, "sdv": sdv, "conf": conf, "sdr": sdr}


def bnf_mask(P, kind, thr, need_conf=True):
    with np.errstate(invalid="ignore"):
        m = (P["dev"] <= -thr) if kind == "f" else (P["dev"] <= -thr * P["sdv"])
        m = m & np.isfinite(P["dev"]) & (np.isfinite(P["sdv"]) if kind == "z" else True)
    return m & P["conf"] if need_conf else m


def bnf_trade(a, j, n, slip=0.0):
    """Einzeltrade ab Signal j (Kauf zum Schluss). Gibt (R, Haltetage) – ohne Kosten."""
    e = a["c"][j]; st = a["l"][j] * 0.999; rk = e - st
    if not (rk > e * 0.005): st = e * 0.97; rk = e - st
    for k in range(j + 1, min(n, j + 6)):
        o, h, l, c, mp = a["o"][k], a["h"][k], a["l"][k], a["c"][k], a["P"]["ma"][k - 1]
        if not (c == c and o == o): continue
        if o <= st: return ((o - e) / rk - slip, k - j)
        if l <= st: return (-1.0 - slip, k - j)
        if mp == mp and h >= mp: return ((max(o, mp) - e) / rk, k - j)
        if k == j + 5: return ((c - e) / rk, k - j)
    return None


def bnf_sim(A, sigs, yr, rfb, i0, i1, slip=0.0, risk=0.01, maxpos=10, taxr=0.26375, fee=0.001, fix=1.0):
    """sigs: sym → bool-Array der Signaltage. Topf wie im Price-Action-Test."""
    n = len(yr); S = {}
    for k, m in sigs.items():
        for j in np.flatnonzero(m[i0:i1 + 1]) + i0: S.setdefault(int(j), []).append((-float(A[k]["P"]["dev"][j]), k))
    cash = 10000.0; pos = {}; curve = np.full(n, np.nan); trades = []; yg = 0.0; carry = 0.0; taxp = 0.0
    def close(sy, px, j):
        nonlocal cash, yg
        p = pos.pop(sy); proc = p["q"] * px * (1 - fee) - fix; cash += proc; g = proc - p["q"] * p["e"]; yg += g; trades.append((j, g / p["r"], g))
    for j in range(i0, i1 + 1):
        if j > i0 and yr[j] != yr[j - 1]:
            base = yg + carry; tax = max(0.0, base - 1000.0) * taxr if base > 0 else 0.0; carry = min(0.0, base); cash -= tax; taxp += tax; yg = 0.0
        if cash > 0: cash *= 1 + rfb[j]
        for sy in list(pos):
            a = A[sy]; p = pos[sy]; o, h, l, c = a["o"][j], a["h"][j], a["l"][j], a["c"][j]
            if not (c == c and o == o and l == l and h == h): continue
            p["last"] = c; mp = a["P"]["ma"][j - 1]; rk = p["e0"] - p["st"]
            if o <= p["st"]: close(sy, o - slip * rk, j); continue
            if l <= p["st"]: close(sy, p["st"] - slip * rk, j); continue
            if mp == mp and h >= mp: close(sy, max(o, mp), j); continue
            if j - p["j"] >= 5: close(sy, c, j)
        eqv = cash + sum(p["q"] * p["last"] for p in pos.values()); curve[j] = eqv
        if j in S and len(pos) < maxpos:
            for _, sy in sorted(S[j], reverse=True):
                if len(pos) >= maxpos: break
                if sy in pos: continue
                a = A[sy]; e = a["c"][j]; st = a["l"][j] * 0.999; rk = e - st
                if not (rk > e * 0.005): st = e * 0.97; rk = e - st
                q = min(risk * eqv / rk, 0.20 * eqv / e); cost = q * e * (1 + fee) + fix
                if cost > cash or q * e < 100: continue
                cash -= cost; ee = e * (1 + fee) + fix / q
                pos[sy] = {"q": q, "e": ee, "e0": e, "st": st, "r": max(1e-9, q * (ee - st)), "last": e, "j": j}
            curve[j] = cash + sum(p["q"] * p["last"] for p in pos.values())
    return curve, trades, taxp


def bnf_run(A, days, yr, rfb, bench, taxr=0.26375, fee=0.001, fix=1.0):
    n = len(days); i0 = 260; mid = (i0 + n - 1) // 2
    per = {"h1": (i0, mid), "h2": (mid, n - 1), "all": (i0, n - 1)}
    out = {"from": float(days[i0]), "mid": float(days[mid]), "to": float(days[-1]), "n": len(A), "hold": {k: pa_hold(bench, days, *v) for k, v in per.items()}, "v": {}}
    def perf(k):
        c = A[k]["c"]; ok = np.flatnonzero(np.isfinite(c)); return c[ok[-1]] / c[ok[0]] if len(ok) > 1 else 1
    ks = sorted(A, key=perf); x10 = set(ks[:int(round(len(ks) * 0.9))])
    M = {key: {s: bnf_mask(A[s]["P"], kd, th) for s in A} for key, kd, th in BNF_CAND}
    M["F20x"] = {s: bnf_mask(A[s]["P"], "f", 0.20, False) for s in A}
    # Einzeltrades je Kandidat mit Jahr (für die Jahr-für-Jahr-Wahl und die Aufteilungen)
    bma = pd.Series(bench).rolling(200, min_periods=150).mean().values
    vols = {s: np.nanmedian(A[s]["P"]["sdr"]) for s in A}; vmed = np.nanmedian(list(vols.values()))
    TR = {}
    for key in M:
        L = []
        for s, m in M[key].items():
            last = -10
            for j in np.flatnonzero(m):
                if j < i0 or j - last < 3: continue
                r = bnf_trade(A[s], j, n)
                if r: L.append((int(yr[j]), r[0], s, bool(bench[j] == bench[j] and bma[j] == bma[j] and bench[j] > bma[j]), vols[s] <= vmed)); last = j
        TR[key] = L
    # Jahr für Jahr: Schwelle aus allen Vorjahren
    years = sorted(set(int(y) for y in yr[i0:]))
    pick = {}; WF = {s: np.zeros(n, bool) for s in A}
    for y in years:
        best = None
        for key, _, _ in BNF_CAND:
            rs = [r for (yy, r, *_rest) in TR[key] if yy < y]
            if len(rs) >= 30:
                m_ = float(np.mean(rs))
                if best is None or m_ > best[1]: best = (key, m_)
        if best:
            pick[y] = best[0]; sel = (yr == y)
            for s in A: WF[s] |= M[best[0]][s] & sel
    M["WF"] = WF; out["pick"] = {str(y): k for y, k in pick.items()}
    for key in list(M):
        cv, tr, tx = bnf_sim(A, M[key], yr, rfb, i0, n - 1, taxr=taxr, fee=fee, fix=fix)
        out["v"][key] = {k: pa_stats(cv, tr, days, *v) for k, v in per.items()}
    for key, sub, sl in (("F20x10", "x10", 0.0), ("F20s25", None, 0.25), ("WFx10", "x10", 0.0), ("WFs25", None, 0.25)):
        base = "F20" if key.startswith("F20") else "WF"; sg = {s: m for s, m in M[base].items() if sub is None or s in x10}
        cv, tr, tx = bnf_sim(A, sg, yr, rfb, i0, n - 1, slip=sl, taxr=taxr, fee=fee, fix=fix)
        out["v"][key] = {k: pa_stats(cv, tr, days, *v) for k, v in per.items()}
    # Einzeltrades: Ø R vor Kosten je Kandidat, nach Marktlage und nach Art der Werte
    def avg(L):
        return {"n": len(L), "r": round(float(np.mean(L)), 3) if L else None, "win": round(100 * float(np.mean([x > 0 for x in L]))) if L else None}
    out["tr"] = {key: {"alle": avg([t[1] for t in L]), "bulle": avg([t[1] for t in L if t[3]]), "baer": avg([t[1] for t in L if not t[3]]),
                       "ruhig": avg([t[1] for t in L if t[4]]), "wild": avg([t[1] for t in L if not t[4]])} for key, L in TR.items()}
    # v76: Diagnose der Variante ohne Docht/Volumen – woher kommt das Ergebnis? (beste Einzeltrades, Anteil der 10 besten, enge Stopps)
    try:
        D_ = []
        for s, m in M["F20x"].items():
            last = -10; a = A[s]
            for j in np.flatnonzero(m):
                if j < i0 or j - last < 3: continue
                r = bnf_trade(a, j, n)
                if r:
                    e = a["c"][j]; rk = e - a["l"][j] * 0.999
                    if not (rk > e * 0.005): rk = e * 0.03
                    D_.append((s, int(days[j]), round(float(rk / e) * 100, 2), round(float(r[0]), 2), round(float(r[0] * rk / e) * 100, 2))); last = j
        if D_:
            pc = np.array([x[4] for x in D_]); o_ = np.argsort(-pc); tot = float(pc.sum()); bysym = {}
            for x in D_: bysym[x[0]] = bysym.get(x[0], 0.0) + x[4]
            eng = [x[4] for x in D_ if x[2] < 1]
            out["diag"] = {"n": len(D_), "avg_pct": round(float(pc.mean()), 2), "med_stop": round(float(np.median([x[2] for x in D_])), 2), "win": round(float((pc > 0).mean() * 100)),
                           "top": [list(D_[i]) for i in o_[:8]], "top10_anteil": round(float(pc[o_[:10]].sum() / tot * 100)) if tot > 0 else None,
                           "ohne_top10": round(float(np.delete(pc, o_[:10]).mean()), 2) if len(pc) > 20 else None, "syms": [[k, round(v, 1)] for k, v in sorted(bysym.items(), key=lambda kv: -kv[1])[:5]],
                           "gross": int((pc > 40).sum()), "eng": {"n": len(eng), "avg": round(float(np.mean(eng)), 2) if eng else None}}
    except Exception as e:
        out["diag"] = {"err": str(e)[:80]}
    return out


BNF = {}


def bnf_aktien(calD, mkt, rfd, syms):
    cal = pd.to_datetime(np.asarray(calD, dtype="int64") * 86400, unit="s").normalize(); A = {}
    for sym in syms:
        if sym not in YX: continue
        try:
            df = YX[sym][0]; f = (df["adj"] / df["c"]).values
            d = pd.DataFrame({"o": df["o"].values * f, "h": df["h"].values * f, "l": df["l"].values * f, "c": df["adj"].values, "v": df["v"].values}, index=df.index)
            d = d[~d.index.duplicated(keep="last")].reindex(cal)
            if d["c"].notna().sum() < 400: continue
            o, h, l, c, v = (d[k].values.astype(float) for k in "ohlcv")
            A[sym] = {"o": o, "h": h, "l": l, "c": c, "P": bnf_prep(o, h, l, c, v if np.isfinite(v).sum() > 300 else None)}
        except Exception:
            continue
    if len(A) < 20: return {"err": f"zu wenige Aktien ({len(A)})"}
    yr = np.array([x.year for x in cal]); rfb = np.asarray(rfd, float) / 100 / 252
    return bnf_run(A, np.asarray(calD, float), yr, rfb, np.asarray(mkt, float))


# ------------------------------------------------------------------ v61: Momentum-Test mit Kenneth-French-Daten (Monatsrenditen ab 1926, inkl. verschwundener Firmen; nur Auswertung)
#   Regeln (vorher festgelegt): Am Monatsende die Branchen mit der besten Rendite der letzten 12 Monate OHNE den letzten Monat („12-2“) wählen,
#   im Folgemonat gleich gewichtet halten. Nur Branchen, die ausscheiden, werden verkauft (keine Umschichtung der übrigen).
#   Varianten: 12 Branchen Top 3 monatlich / vierteljährlich / mit Absolut-Filter (nur wenn besser als Tagesgeld, sonst Tagesgeld), 49 Branchen Top 5 (mit/ohne Filter).
#   Umsetzung wie mit Branchen-ETFs: 0,1 % + 1 € je Order, Steuer jährlich auf realisierte Gewinne (Teilfreistellung 30 %, 1.000 € frei, Verluste vorgetragen),
#   am Ende alles verkauft und versteuert – die Messlatte (US-Gesamtmarkt halten) ebenso. Bargeld mit T-Bill-Zins.
#   Einzelaktien: fertiges French-Portfolio „Gewinner 12 Monate (oberste 10 %)“ – nur vor Kosten und Steuern (Obergrenze), dazu die Kosten pro Monat, bei denen der Vorsprung weg wäre.
MOMT = {}


def mom_sim(R, rf, top, every=1, absf=False, tax=True, win=(12, 1), sgn=1):
    """R: DataFrame Monatsrenditen (Branchen), rf: Series. Start 10.000 €, gibt Wertreihe (nach Steuer, am Ende liquidiert) und Orders zurück."""
    X = R.values; T, N = X.shape; rfv = rf.reindex(R.index).fillna(0).values
    lg = np.log1p(np.nan_to_num(X, nan=0.0)); ok = np.isfinite(X)
    cs = np.vstack([np.zeros(N), np.cumsum(lg, axis=0)]); cnt = np.vstack([np.zeros(N), np.cumsum(ok, axis=0)])
    crf = np.r_[0.0, np.cumsum(np.log1p(rfv))]
    inn = np.ones(N, bool)
    V = np.zeros(N); B = np.zeros(N); cash = 10000.0; yg = 0.0; carry = 0.0; orders = 0; out = np.full(T, np.nan); held = set()
    yrs = R.index.year.values
    def sell(i, amt):
        nonlocal cash, yg, orders
        if V[i] <= 0 or amt <= 0: return
        f = min(1.0, amt / V[i]); proc = V[i] * f; g = proc - B[i] * f
        V[i] -= proc; B[i] -= B[i] * f; cash += proc * 0.999 - 1; yg += g - proc * 0.001 - 1; orders += 1
    for t in range(T):
        f_, e_ = win
        if t >= f_ and t % every == 0:     # v62: Fenster frei wählbar – Monate t-f … t-e-1 (12-2: f=12, e=1; Verlierer 5 Jahre: f=60, e=12)
            m = cs[t - e_] - cs[t - f_]; c_ok = (cnt[t - e_] - cnt[t - f_]) >= 0.8 * (f_ - e_)
            m = np.where(c_ok & ok[t - 1], sgn * m, -np.inf)
            order = [i for i in np.argsort(-m) if np.isfinite(m[i])][:top]
            if absf is True: order = [i for i in order if sgn * m[i] > crf[t - e_] - crf[t - f_]]
            elif absf:          # v64: raus, wenn 12 Monate schlechter als Tagesgeld – wieder rein, sobald die letzten k Monate besser als Tagesgeld sind (früherer Wiedereinstieg)
                k_ = int(absf); ex12 = m - (crf[t - e_] - crf[t - f_]); sh = (cs[t] - cs[t - k_]) - (crf[t] - crf[t - k_])
                for i in range(N):
                    if np.isfinite(ex12[i]): inn[i] = (ex12[i] > 0) if inn[i] else (sh[i] > 0)
                order = [i for i in order if inn[i]]
            new = set(order)
            for i in held - new: sell(i, V[i])
            tot = cash + V.sum(); tgt = tot / top
            for i in new - held:
                amt = min(tgt, cash - 1.0) / 1.001
                if amt > 50: V[i] += amt; B[i] += amt * 1.001 + 1; cash -= amt * 1.001 + 1; orders += 1
            held = {i for i in new if V[i] > 0}
        r = np.nan_to_num(X[t], nan=0.0); V *= 1 + r; cash *= 1 + rfv[t]
        if tax and (t == T - 1 or yrs[t + 1] != yrs[t]):
            base = yg * 0.7 + carry; tx = max(0.0, base - 1000.0) * 0.26375 if base > 0 else 0.0; carry = min(0.0, base); cash -= tx; yg = 0.0
        out[t] = cash + V.sum()
    if tax:                                  # am Ende alles verkaufen und versteuern
        g = (V.sum() - B.sum()) * 0.7 + carry; out[-1] = cash + V.sum() - max(0.0, g - 1000.0) * 0.26375
    return out, orders


def mom_stats(v, idx, orders=None):
    v = np.asarray(v, float); yrs = len(v) / 12
    cagr = (v[-1] / 10000.0) ** (1 / yrs) - 1; dd = float((1 - v / np.maximum.accumulate(np.r_[10000.0, v])[1:]).max())
    o = {"cagr": round(cagr * 100, 2), "dd": round(dd * 100, 1)}
    if orders is not None: o["opy"] = round(orders / yrs, 1)
    return o


def mom_test():
    out = {}
    if OFFLINE:
        idx = pd.date_range("1926-07-01", "2026-11-01", freq="MS"); rng = np.random.default_rng(61)
        i12 = pd.DataFrame(rng.normal(.009, .055, (len(idx), 12)), index=idx); i49 = pd.DataFrame(rng.normal(.009, .07, (len(idx), 49)), index=idx)
        i49.iloc[:60, :5] = np.nan
        ff = pd.DataFrame({"Mkt-RF": rng.normal(.006, .045, len(idx)), "RF": .003}, index=idx); mo = pd.DataFrame({"Hi PRIOR": rng.normal(.012, .06, len(idx))}, index=idx)
        lt = pd.DataFrame({"Lo PRIOR": rng.normal(.011, .07, len(idx))}, index=idx)
    else:
        ff = french_table("F-F_Research_Data_Factors_CSV.zip"); i12 = french_table("12_Industry_Portfolios_CSV.zip")
        i49 = french_table("49_Industry_Portfolios_CSV.zip"); mo = french_table("10_Portfolios_Prior_12_2_CSV.zip")
        try:
            lt = french_table("10_Portfolios_Prior_60_13_CSV.zip")
        except Exception:
            lt = None
    rf = ff["RF"]; mkt = (ff["Mkt-RF"] + ff["RF"]).to_frame("m")
    i12 = i12.reindex(ff.index).dropna(how="all"); i49 = i49.reindex(ff.index).dropna(how="all")
    per = {"h1": ("1927-01-01", "1976-12-01"), "h2": ("1977-01-01", "2099-01-01"), "p00": ("2000-01-01", "2099-01-01")}
    VAR = [("m12", i12, 3, 1, False, (12, 1), 1), ("m12q", i12, 3, 3, False, (12, 1), 1), ("m12a", i12, 3, 1, True, (12, 1), 1), ("m49", i49, 5, 1, False, (12, 1), 1), ("m49a", i49, 5, 1, True, (12, 1), 1)]      # v76: Rückblick 1/3/6/9, Wiedereinstieg und Umkehr gestrichen (brachten nichts)
    for pk, (a, b) in per.items():
        o = {}; s0 = pd.Timestamp(a) - pd.DateOffset(months=12)          # 12 Monate Vorlauf für das erste Signal
        sl = lambda D, lead=12: D[(D.index >= pd.Timestamp(a) - pd.DateOffset(months=lead)) & (D.index <= pd.Timestamp(b))]
        def cut(v, D): k = (D.index >= pd.Timestamp(a)).argmax(); w = np.asarray(v)[k:]; return w / w[0] * 10000.0, D.index[k:]
        M = sl(mkt); hv, _ = mom_sim(M, rf, 1, 1, False)
        w, ix = cut(hv, M); o["hold"] = mom_stats(w, ix); o["from"] = str(ix[0].year); o["to"] = str(ix[-1].year)
        for key, D, top, ev, absf, wn, sg in VAR:
            Dd = sl(D, max(12, wn[0]))
            if len(Dd) < 60 + wn[0]: continue
            v, n_o = mom_sim(Dd, rf, top, ev, absf, win=wn, sgn=sg); w, ix2 = cut(v, Dd); o[key] = mom_stats(w, ix2, n_o)
        try:   # v76: dieselbe Regel ohne Steuer (wie im Altersvorsorgedepot)
            Dn = sl(i12, 12)
            for key, absf in (("m12n", False), ("m12an", True)):
                v, n_o = mom_sim(Dn, rf, 3, 1, absf, tax=False); w, ix2 = cut(v, Dn); o[key] = mom_stats(w, ix2, n_o)
            hv2, _ = mom_sim(M, rf, 1, 1, False, tax=False); w, ix2 = cut(hv2, M); o["holdn"] = mom_stats(w, ix2)
        except Exception:
            pass
        # Einzelaktien-Momentum (vor Kosten und Steuern) gegen Markt (ebenso)
        hi = sl(mo[mo.columns[-1]]); mk = sl(mkt["m"]); hi = hi[hi.index >= pd.Timestamp(a)]; mk = mk[mk.index >= pd.Timestamp(a)]
        gh = (1 + hi.fillna(0)).cumprod().values * 10000; gm = (1 + mk.fillna(0)).cumprod().values * 10000
        sh, sm = mom_stats(gh, hi.index), mom_stats(gm, mk.index)
        sh["be"] = round(((1 + sh["cagr"] / 100) / (1 + sm["cagr"] / 100)) ** (1 / 12) * 100 - 100, 2)      # Kosten je Monat, bei denen der Vorsprung weg ist
        o["stk"] = sh; o["mkt0"] = sm
        if lt is not None:      # v62: Einzelaktien-Verlierer der letzten 3–5 Jahre (unterste 10 %, vor Kosten und Steuern)
            lo = sl(lt[lt.columns[0]]); lo = lo[lo.index >= pd.Timestamp(a)]
            if len(lo) > 60:
                sl_ = mom_stats((1 + lo.fillna(0)).cumprod().values * 10000, lo.index); sl_["be"] = round(((1 + sl_["cagr"] / 100) / (1 + sm["cagr"] / 100)) ** (1 / 12) * 100 - 100, 2); o["lst"] = sl_
        out[pk] = o
    try:   # Anteil der 10-Jahres-Zeiträume (monatlich verschoben), in denen 12 Branchen Top 3 vor Steuern besser war als der Markt
        v12, _ = mom_sim(i12, rf, 3, 1, False, tax=False); vm = (1 + mkt["m"].reindex(i12.index).fillna(0)).cumprod().values * 10000
        a1 = pd.Series(v12, index=i12.index); a2 = pd.Series(vm, index=i12.index); r1 = a1 / a1.shift(120); r2 = a2 / a2.shift(120); ok = r1.notna() & r2.notna()
        out["w10"] = round(float((r1[ok] > r2[ok]).mean() * 100))
    except Exception:
        pass
    try:
        out["etf"] = mom_etf(rf)
    except Exception as e:
        out["etf_err"] = str(e)[:120]
    out["n12"] = int(i12.shape[1]); out["n49"] = int(i49.shape[1])
    return out


# v62: Gegenprobe mit ECHTEN US-Branchen-ETFs (SPDR Select Sector, seit Dez. 1998; XLRE ab 2015, XLC ab 2018 kommen dazu, sobald es sie gibt).
#   Monatskurse mit Dividenden (Yahoo „adjclose“), gleiche Regeln wie oben, Messlatte SPY halten – ebenfalls mit Steuer und Verkauf am Ende.
SECTOR_ETF = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE", "XLC"]


def mom_etf(rf):
    px = {}
    for sym in SECTOR_ETF + ["SPY"]:
        if OFFLINE:
            idx = pd.date_range("1999-01-01", "2026-11-01", freq="MS"); rng = np.random.default_rng(abs(hash(sym)) % 999)
            st = 0 if sym not in ("XLRE", "XLC") else (200 if sym == "XLRE" else 236)
            px[sym] = pd.Series(np.r_[np.full(st, np.nan), 100 * np.exp(np.cumsum(rng.normal(.007, .05, len(idx) - st)))], index=idx); continue
        j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"range": "max", "interval": "1mo"})
        r = j["chart"]["result"][0]; ts = r.get("timestamp") or []; ac = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose") or r["indicators"]["quote"][0]["close"]
        s_ = pd.Series(ac, index=pd.to_datetime(ts, unit="s").to_period("M").to_timestamp(), dtype="float64"); px[sym] = s_[~s_.index.duplicated(keep="last")]
    P = pd.DataFrame(px).sort_index()
    P = P[P.index < pd.Timestamp(dt.date.today().replace(day=1))]        # laufenden Monat weglassen
    R = P.pct_change(fill_method=None); R = R[R.index >= P["XLK"].first_valid_index()].iloc[1:]
    rfe = rf.reindex(R.index).ffill().fillna(0.0)
    S = R[[c for c in SECTOR_ETF if c in R]]; spy = R[["SPY"]]
    out = {"n": int(S.shape[1]), "from": str(R.index[0].year), "to": f"{R.index[-1].month:02d}/{R.index[-1].year}"}
    mid = R.index[len(R) // 2 + 6]
    per = {"all": (R.index[12], R.index[-1]), "h1": (R.index[12], mid), "h2": (mid, R.index[-1])}
    for pk, (a, b) in per.items():
        o = {}
        sub = lambda D: D[(D.index >= a - pd.DateOffset(months=12)) & (D.index <= b)]
        def cut(v, D): k = (D.index >= a).argmax(); w = np.asarray(v)[k:]; return w / w[0] * 10000.0
        Sp = sub(spy); v, _ = mom_sim(Sp, rfe, 1, 1, False); o["hold"] = mom_stats(cut(v, Sp), None)
        for key, top, wn, absf in (("t3", 3, (12, 1), False), ("t3a", 3, (12, 1), True), ("t3r1", 3, (12, 1), 1), ("t3r3", 3, (12, 1), 3), ("t3r6", 3, (12, 1), 6), ("t2", 2, (12, 1), False), ("t3l6", 3, (6, 1), False), ("rv", 3, (60, 12), False)):
            Ss = sub(S) if key != "rv" else S[(S.index >= a - pd.DateOffset(months=60)) & (S.index <= b)]
            if key == "rv" and S.index[0] > a - pd.DateOffset(months=60): continue      # Umkehr braucht 5 Jahre Vorlauf → nur 2. Hälfte
            v, n_o = mom_sim(Ss, rfe, top, 1, absf, win=wn, sgn=(-1 if key == "rv" else 1))
            k = (Ss.index >= a).argmax(); w = np.asarray(v)[k:]; o[key] = mom_stats(w / w[0] * 10000.0, None, n_o)
        o["from"] = f"{a.month:02d}/{a.year}"; o["to"] = f"{b.month:02d}/{b.year}"; out[pk] = o
    return out


# ------------------------------------------------------------------ v65: Boden-Test – früherer Wiedereinstieg nach Bärenmärkten (S&P 500 täglich, nur Auswertung)
#   Ausstieg (für alle gleich): Monatsende-Schluss unter dem 10-Monats-Durchschnitt.  Wiedereinstieg „Basis“: Monatsende-Schluss wieder darüber.
#   Frühere Wiedereinstiege (täglich, je nachdem was zuerst kommt – Signal oder Basis):
#     E50: Schluss über der 50-Tage-Linie · EHL: dazu ein höheres Tief (Tief der letzten 20 Tage über dem Tief davor)
#     EVX: Angstbarometer VIX war seit dem Ausstieg über 30 und ist auf unter 65 % seines Hochs gefallen (ab 1990)
#     EBT: Breitenschub – Anteil der Branchen-ETFs über ihrer 50-Tage-Linie springt binnen 15 Tagen von höchstens 20 % auf mindestens 90 % (ab 1999)
#   Schutz nach einem frühen Einstieg: fällt der Kurs unter das Tief der Ausstiegsphase → sofort wieder raus; nach 3 Monaten gilt wieder die Monatsregel.
#   0,1 % je Wechsel, Tagesgeld mit 3-Monats-Zins, Dividenden aus den Shiller-Daten (wenn vorhanden). Ohne Steuern (wie die Trend-Varianten).
BOT_IN = {}
BOT = {}
BOT_POS = {}


def bot_sim(c, days, rfd, dy, me, sig=None, guard=True):
    n = len(c); s50 = pd.Series(c).rolling(50, min_periods=50).mean().values
    mc = c[me]; s10 = pd.Series(mc).rolling(10, min_periods=10).mean().values; above = {j: (mc[k] > s10[k]) if s10[k] == s10[k] else True for k, j in enumerate(me)}
    v = np.empty(n); v[0] = 1.0; pos = 1; mode = 0; trough = np.inf; t_in = 0; sw = 0; t_out = 0; P = np.ones(n, np.int8)
    for j in range(1, n):
        g = (c[j] / c[j - 1] - 1 + dy[j]) if pos else rfd[j]
        v[j] = v[j - 1] * (1 + g); new = pos
        if pos:
            if mode and guard and c[j] < trough: new = 0                       # frühes Signal war falsch → raus
            elif mode and days[j] - t_in > 91: mode = 0
            if new and not mode and j in above and not above[j]: new = 0
        else:
            trough = min(trough, c[j])
            if j in above and above[j]: new = 1; mode = 0
            elif sig is not None and sig(j, t_out): new = 1; mode = 1; t_in = days[j]
        if new != pos:
            v[j] *= 0.999; sw += 1; pos = new
            if not pos: trough = c[j]; t_out = j
        P[j] = pos
    BOT_POS[id(v)] = P
    return v, sw


def bot_stats(v, days, a, b, sw=None):
    if b - a < 252: return None
    w = v[a:b + 1] / v[a]; yrs = (days[b] - days[a]) / 365.25
    return {"cagr": round((w[-1] ** (1 / yrs) - 1) * 100, 2), "dd": round(float((1 - w / np.maximum.accumulate(w)).max()) * 100, 1)}


def bot_tax(c, rfd, dy, P, years, a, b, start, fb=1000.0, rate=0.26375, tf=0.7):
    """v67: Monatsregel/Halten MIT deutscher Steuer – Welt-ETF thesaurierend (Teilfreistellung 30 %), Zinsen voll steuerpflichtig,
    1.000 € Freibetrag je Jahr, Verluste vorgetragen und mit Zinsen verrechnet, 0,1 % je Wechsel, am Ende alles verkauft und versteuert.
    (Vorabpauschale nicht gerechnet – trifft Halten und Regel ähnlich.)"""
    V = start if P[a] else 0.0; B = V; C = 0.0 if P[a] else start; gain = 0.0; zins = 0.0; carry = 0.0; paid = 0.0
    def year_tax(extra=0.0):
        nonlocal gain, zins, carry, V, B, C, paid
        base = gain * tf + zins + extra * tf + carry
        if base < 0: carry = base; tx = 0.0
        else: carry = 0.0; tx = max(0.0, base - fb) * rate
        gain = 0.0; zins = 0.0; paid += tx
        return tx
    for j in range(a + 1, b + 1):
        if P[j - 1]:
            V *= 1 + (c[j] / c[j - 1] - 1) + dy[j]
        else:
            z = C * rfd[j]; C += z; zins += z
        if P[j] != P[j - 1]:
            if P[j] == 0:          # Verkauf
                gain += V * 0.999 - B; C = V * 0.999; V = 0.0; B = 0.0
            else:                  # Kauf
                V = C * 0.999; B = V; C = 0.0
        if years[j] != years[j - 1]:
            tx = year_tax()
            if C >= tx: C -= tx
            else: d = tx - C; C = 0.0; f = d / V if V > 0 else 0; V -= d; B *= (1 - f)
    unreal = V - B
    tx = year_tax(unreal)              # letztes Jahr inkl. Verkauf am Ende
    end = V + C - tx
    yrs = (b - a) / 252.0
    return {"cagr": round(((end / start) ** (1 / max(0.5, yrs)) - 1) * 100, 2), "steuer": round(paid / start * 100)}


def bottom_test():
    sx = BOT_IN.get("spx"); rfd = BOT_IN.get("rfd")
    if sx is None or rfd is None or len(sx) < 3000: return {"err": "keine S&P-Tageskurse"}
    idx = sx.index; c = sx.values.astype(float); days = np.array([x.toordinal() for x in idx], float); n = len(c)
    dy = np.zeros(n); dsrc = "ohne Dividenden"
    try:
        if SHDF is not None and "d" in SHDF:
            y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0)
            dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0); dsrc = "mit Dividenden (Shiller)"
    except Exception:
        pass
    me = [j for j in range(n - 1) if idx[j + 1].month != idx[j].month]
    s50 = pd.Series(c).rolling(50, min_periods=50).mean().values
    def lo_hl(j, t0):
        if j - t0 < 25 or s50[j] != s50[j] or c[j] <= s50[j]: return False
        return c[j - 19:j + 1].min() > c[t0:j - 19].min()
    VAR = {"E50": lambda j, t0: s50[j] == s50[j] and c[j] > s50[j], "EHL": lo_hl}
    # VIX
    vix = BOT_IN.get("vix")
    if vix is not None and len(vix) > 1000:
        vx = vix.reindex(idx).ffill().values; vm = pd.Series(vx).rolling(10, min_periods=5).mean().values
        def evx(j, t0):
            if not np.isfinite(vx[j]): return False
            pk = np.nanmax(vx[t0:j + 1]) if j >= t0 else np.nan
            return pk >= 30 and vx[j] < 0.65 * pk and vx[j] < vm[j]
        VAR["EVX"] = evx
    sec = BOT_IN.get("sect")
    if sec is not None and sec.shape[1] >= 8:
        S = sec.reindex(idx).ffill(); M = S.rolling(50, min_periods=50).mean(); ab = (S > M).astype(float).where(S.notna() & M.notna()).mean(axis=1).values.astype(float)
        lo15 = pd.Series(ab).rolling(15, min_periods=5).min().values
        VAR["EBT"] = lambda j, t0: np.isfinite(ab[j]) and ab[j] >= 0.9 and lo15[j] <= 0.2
    ind = BOT_IN.get("ind49")          # v66: Breitenschub mit 49 Branchen (Kenneth French, täglich ab 1926)
    if ind is not None and ind.shape[1] >= 30:
        I = (1 + ind.fillna(0)).cumprod().where(ind.notna()).reindex(idx).ffill(); MI = I.rolling(50, min_periods=50).mean()
        ab49 = (I > MI).astype(float).where(I.notna() & MI.notna()).mean(axis=1).values.astype(float); lo49 = pd.Series(ab49).rolling(15, min_periods=5).min().values
        VAR["EB49"] = lambda j, t0: np.isfinite(ab49[j]) and ab49[j] >= 0.9 and lo49[j] <= 0.2
    R = {"hold": (np.cumprod(1 + np.r_[0.0, c[1:] / c[:-1] - 1] + np.r_[0.0, dy[1:]]), 0), "base": bot_sim(c, days, rfd, dy, me)}
    for k, f in VAR.items(): R[k] = bot_sim(c, days, rfd, dy, me, f)
    first = lambda y: int(np.searchsorted(days, dt.date(y, 1, 1).toordinal()))
    a0 = first(idx[0].year + 1); per = {"all": (a0, n - 1)}; mid = (a0 + n - 1) // 2; per["h1"] = (a0, mid); per["h2"] = (mid, n - 1)
    if "EVX" in VAR: per["p90"] = (first(1991), n - 1)
    if "EBT" in VAR: per["p00"] = (int(np.argmax(np.isfinite(ab) & (np.arange(n) > 60))) + 1, n - 1)
    out = {"src": dsrc, "per": {}}
    try:   # v67: dieselben Regeln nach deutscher Steuer, für verschiedene Depotgrößen
        yrs_ = np.array([x.year for x in idx]); TX = {}
        for pk, (a, b) in per.items():
            if pk not in ("all", "h1", "h2", "p00"): continue
            o = {}
            for start in (10000, 50000, 200000):
                row = {}
                for key in ("hold", "base", "E50", "EB49"):
                    if key not in R: continue
                    Pq = np.ones(n, np.int8) if key == "hold" else BOT_POS.get(id(R[key][0]))
                    if Pq is None: continue
                    row[key] = bot_tax(c, rfd, dy, Pq, yrs_, a, b, float(start))
                o[str(start)] = row
            TX[pk] = o
        out["tax"] = TX
    except Exception as e:
        out["tax_err"] = str(e)[:120]
    # v66: jeder Bärenmarkt einzeln (Schluss mindestens 20 % unter dem letzten Hoch) – wann raus, wann wieder rein, Fehlstarts
    try:
        bears = []; pk = 0; j = 1
        while j < n:
            if c[j] > c[pk]: pk = j
            if c[j] <= 0.8 * c[pk]:
                k = j; lo = j
                while k < n and c[k] < c[pk]:
                    if c[k] < c[lo]: lo = k
                    k += 1
                bears.append((pk, lo, k if k < n else None)); pk = k if k < n else n - 1; j = k
            j += 1
        L = []
        for (p0, lo, end) in bears:
            row = {"hoch": str(idx[p0].date()), "tief": str(idx[lo].date()), "minus": round((1 - c[lo] / c[p0]) * 100), "monate": round((days[lo] - days[p0]) / 30.4), "erholt": str(idx[end].date()) if end else None}
            stop_ = end if end else n - 1
            for key in ["base", "E50", "EB49", "EBT"]:
                if key not in R or (key == "EBT" and idx[p0].year < 1999): continue
                P = BOT_POS.get(id(R[key][0]))
                if P is None: continue
                seg = P[p0:stop_ + 1]; outs = np.flatnonzero((seg[1:] == 0) & (seg[:-1] == 1)) + p0 + 1
                if not len(outs):
                    row[key] = {"raus": None}; continue
                o_ = int(outs[0]); ins = np.flatnonzero((P[o_:stop_ + 1][1:] == 1) & (P[o_:stop_ + 1][:-1] == 0)) + o_ + 1
                fake = int(sum(1 for i_ in ins if i_ < lo)); after = [int(i_) for i_ in ins if i_ >= lo]
                ri = after[0] if after else None
                row[key] = {"raus": str(idx[o_].date()), "raus_v_hoch": round((1 - c[o_] / c[p0]) * 100), "rein": str(idx[ri].date()) if ri else None,
                            "rein_ueber_tief": round((c[ri] / c[lo] - 1) * 100) if ri else None, "tage_nach_tief": int(days[ri] - days[lo]) if ri else None, "fehlstarts": fake}
            L.append(row)
        out["bears"] = L
        if "EB49" in VAR:
            th = [j for j in range(1, n) if np.isfinite(ab49[j]) and ab49[j] >= 0.9 and lo49[j] <= 0.2 and not (np.isfinite(ab49[j - 1]) and ab49[j - 1] >= 0.9 and lo49[j - 1] <= 0.2)]
            sig = []; last = -999
            for j in th:
                if j - last > 60: sig.append({"tag": str(idx[j].date()), "nach_3m": round((c[min(n - 1, j + 63)] / c[j] - 1) * 100, 1), "nach_12m": round((c[min(n - 1, j + 252)] / c[j] - 1) * 100, 1) if j + 252 < n else None})
                last = j
            out["thrusts"] = sig
    except Exception as e:
        out["bear_err"] = str(e)[:120]
    for pk, (a, b) in per.items():
        o = {"from": str(idx[a].year), "to": str(idx[b].year)}
        for k, (v, sw) in R.items():
            if k == "EVX" and pk not in ("p90", "p00") and idx[a].year < 1990: continue
            if k == "EBT" and pk != "p00": continue
            st = bot_stats(v, days, a, b)
            if st: st["swy"] = round(sw / max(1, (days[-1] - days[0]) / 365.25), 1); o[k] = st
        out["per"][pk] = o
    return out


# ------------------------------------------------------------------ v68: Drei-Stufen-Test (nur Auswertung)
#   Monatsende-Entscheidung, jeweils mit 10-Monats-Linie:  Nasdaq 100 über seiner Linie → Nasdaq · sonst S&P 500 über seiner Linie → S&P 500 · sonst Tagesgeld.
#   S&P 500 steht stellvertretend für den Welt-ETF (Welt-Tageskurse gibt es frei erst ab 2012). Nasdaq ohne Dividenden (vorsichtig), S&P mit Dividenden (Shiller).
#   Variante mit 2× Nasdaq: täglich doppelte Bewegung, abzüglich Finanzierung (Zins) und 1 % Kosten im Jahr – nur zur Einordnung.
#   0,1 % je Wechsel. Mit deutscher Steuer wie v67 (Teilfreistellung 30 %, 1.000 € frei, Verlustvortrag, am Ende alles verkauft).
STG = {}


def stage_sim(R, rfd, plan, years, a, b, start=10000.0, tax=True, fb=1000.0, rate=0.26375, tf=0.7):
    """R: Liste Tagesrenditen je Anlage (Index 1..), plan: Anlage je Tag (0 = Tagesgeld). Gibt CAGR, Rückgang, Wechsel/J. zurück."""
    k = int(plan[a]); V = start; B = start; gain = 0.0; zins = 0.0; carry = 0.0; sw = 0; peak = start; dd = 0.0
    def ytax(extra=0.0):
        nonlocal gain, zins, carry
        base = (gain + extra) * tf + zins + carry
        if base < 0: carry = base; tx = 0.0
        else: carry = 0.0; tx = max(0.0, base - fb) * rate
        gain = 0.0; zins = 0.0
        return tx if tax else 0.0
    for j in range(a + 1, b + 1):
        if k == 0:
            z = V * rfd[j]; V += z; zins += z
        else:
            V *= 1 + R[k][j]
        nk = int(plan[j])
        if nk != k:
            if k: gain += V * 0.999 - B
            V *= 0.999; B = V; sw += 1; k = nk
        if years[j] != years[j - 1]:
            tx = ytax(); f = tx / V if V > 0 else 0; V -= tx; B *= (1 - f) if k else 1
        peak = max(peak, V); dd = max(dd, 1 - V / peak)
    end = V - ytax(V - B if k else 0.0)
    yrs = (b - a) / 252.0
    return {"cagr": round(((end / start) ** (1 / max(0.5, yrs)) - 1) * 100, 2), "dd": round(dd * 100, 1), "swy": round(sw / max(0.5, yrs), 1)}


def three_stage():
    sx = BOT_IN.get("spx"); nd = BOT_IN.get("ndx"); rfd = BOT_IN.get("rfd")
    if sx is None or nd is None or len(nd) < 2500: return {"err": "keine Nasdaq-Tageskurse"}
    rf = pd.Series(rfd, index=sx.index)
    idx = sx.index[sx.index >= nd.index[0]]; s = sx.reindex(idx).ffill().values.astype(float); q = nd.reindex(idx).ffill().values.astype(float)
    r_f = rf.reindex(idx).ffill().fillna(0).values; n = len(idx)
    dy = np.zeros(n)
    try:
        if SHDF is not None and "d" in SHDF:
            y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0)
            dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0)
    except Exception:
        pass
    rs = np.r_[0.0, s[1:] / s[:-1] - 1] + dy; rq = np.r_[0.0, q[1:] / q[:-1] - 1]
    rq2 = 2 * rq - r_f - 0.01 / 252                                   # 2× Nasdaq: doppelte Bewegung, Finanzierung zum Tagesgeld-Zins + 1 % Kosten
    me = [j for j in range(n - 1) if idx[j + 1].month != idx[j].month]
    def above(px):
        mc = px[me]; m10 = pd.Series(mc).rolling(10, min_periods=10).mean().values; return {j: (mc[i] > m10[i]) if m10[i] == m10[i] else True for i, j in enumerate(me)}
    As, Aq = above(s), above(q)
    def mk(rule):
        p = np.zeros(n, np.int8); cur = rule(me[0]) if me else 1
        for j in range(n):
            if j in As: cur = rule(j)
            p[j] = cur
        return p
    R = [None, rs, rq, rq2]
    PL = {"hS": np.ones(n, np.int8), "hQ": np.full(n, 2, np.int8), "mS": mk(lambda j: 1 if As[j] else 0), "mQ": mk(lambda j: 2 if Aq[j] else 0),
          "s3": mk(lambda j: 2 if Aq[j] else (1 if As[j] else 0)), "s3x": mk(lambda j: 3 if Aq[j] else (1 if As[j] else 0))}
    yrs = np.array([x.year for x in idx]); a0 = min(n - 1, 260); mid = (a0 + n - 1) // 2
    per = {"all": (a0, n - 1), "h1": (a0, mid), "h2": (mid, n - 1)}
    j00 = int(np.searchsorted(np.array([x.toordinal() for x in idx]), dt.date(2000, 1, 1).toordinal()))
    if j00 > a0: per["p00"] = (j00, n - 1)
    out = {"per": {}}
    for pk, (a, b) in per.items():
        o = {"from": str(idx[a].year), "to": str(idx[b].year)}
        for key, p in PL.items():
            o[key] = {"vor": stage_sim(R, r_f, p, yrs, a, b, tax=False), "nach": stage_sim(R, r_f, p, yrs, a, b, tax=True)}
        out["per"][pk] = o
    out["jetzt"] = {"nasdaq_ueber": bool(Aq[me[-1]]) if me else None, "sp_ueber": bool(As[me[-1]]) if me else None}
    return out


# ------------------------------------------------------------------ v69: Nasdaq-Anteil nach Zeit bzw. nach relativer Teuerung + Wochenkerzen (nur Auswertung)
#   Grundregel wie Drei Stufen: S&P unter seiner 10-Monats-Linie → alles Tagesgeld. Sonst investiert; Nasdaq-Anteil w (Rest S&P), w = 0 wenn Nasdaq unter seiner Linie.
#   „Zeit“:  nach jedem Wiedereinstieg aus dem Tagesgeld 12 Monate 100 % Nasdaq, danach je Jahr 25 Punkte weniger (nach 5 Jahren 0 %).
#   „Teuer“: Nasdaq relativ zum S&P (Kursverhältnis) gegen seinen 5-Jahres-Schnitt – bis zum Schnitt 100 %, 1 Standardabweichung darüber 50 %, ab 2 darüber 0 %.
#            (Ersatz für ein Nasdaq-KGV, das es kostenlos nicht weit zurück gibt.)
#   Umgeschichtet wird nur am Monatsende und nur, wenn sich der Anteil um mehr als 10 Punkte ändert. 0,1 % je Umschichtung, Steuer wie v67/68.
def mix_sim(Rq, Rs, rfd, Wq, Inv, years, a, b, start=10000.0, tax=True, fb=1000.0, rate=0.26375, tf=0.7):
    q = start * Wq[a] * Inv[a]; s = start * (1 - Wq[a]) * Inv[a]; c = start - q - s; bq, bs = q, s
    gain = 0.0; zins = 0.0; carry = 0.0; peak = start; dd = 0.0; trades = 0
    def ytax(extra=0.0):
        nonlocal gain, zins, carry
        base = (gain + extra) * tf + zins + carry
        if base < 0: carry = base; tx = 0.0
        else: carry = 0.0; tx = max(0.0, base - fb) * rate
        gain = 0.0; zins = 0.0
        return tx if tax else 0.0
    def sell(pos, basis, amt):
        nonlocal gain
        if pos <= 0 or amt <= 0: return pos, basis, 0.0
        f = min(1.0, amt / pos); gain += pos * f * 0.999 - basis * f
        return pos * (1 - f), basis * (1 - f), pos * f * 0.999
    for j in range(a + 1, b + 1):
        q *= 1 + Rq[j]; s *= 1 + Rs[j]; z = c * rfd[j]; c += z; zins += z
        if Wq[j] != Wq[j - 1] or Inv[j] != Inv[j - 1]:
            tot = q + s + c; tq = tot * Wq[j] * Inv[j]; ts = tot * (1 - Wq[j]) * Inv[j]
            if abs(tq - q) > 0.1 * tot or abs(ts - s) > 0.1 * tot or (Inv[j] != Inv[j - 1]):
                if q > tq: q, bq, p = sell(q, bq, q - tq); c += p; trades += 1
                if s > ts: s, bs, p = sell(s, bs, s - ts); c += p; trades += 1
                if tq > q and c > 0: buy = min(c, tq - q); q += buy * 0.999; bq += buy * 0.999; c -= buy; trades += 1
                if ts > s and c > 0: buy = min(c, ts - s); s += buy * 0.999; bs += buy * 0.999; c -= buy; trades += 1
        if years[j] != years[j - 1]:
            tx = ytax()
            if c >= tx: c -= tx
            else:
                d = tx - c; c = 0.0; tot_ = q + s
                if tot_ > 0: fq = q / tot_; q -= d * fq; s -= d * (1 - fq)
        v = q + s + c; peak = max(peak, v); dd = max(dd, 1 - v / peak)
    end = q + s + c - ytax((q - bq) + (s - bs))
    yrs = (b - a) / 252.0
    return {"cagr": round(((end / start) ** (1 / max(0.5, yrs)) - 1) * 100, 2), "dd": round(dd * 100, 1), "swy": round(trades / max(0.5, yrs), 1)}


def mix_test():
    sx = BOT_IN.get("spx"); nd = BOT_IN.get("ndx"); rfd = BOT_IN.get("rfd")
    if sx is None or nd is None or len(nd) < 2500: return {"err": "keine Nasdaq-Tageskurse"}
    rf = pd.Series(rfd, index=sx.index)
    idx = sx.index[sx.index >= nd.index[0]]; s = sx.reindex(idx).ffill().values.astype(float); qv = nd.reindex(idx).ffill().values.astype(float)
    r_f = rf.reindex(idx).ffill().fillna(0).values; n = len(idx)
    dy = np.zeros(n)
    try:
        if SHDF is not None and "d" in SHDF:
            y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0)
            dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0)
    except Exception:
        pass
    rs = np.r_[0.0, s[1:] / s[:-1] - 1] + dy; rq = np.r_[0.0, qv[1:] / qv[:-1] - 1]
    me = [j for j in range(n - 1) if idx[j + 1].month != idx[j].month]
    def above(px, pts, L):
        mc = px[pts]; m = pd.Series(mc).rolling(L, min_periods=L).mean().values; return {j: (mc[i] > m[i]) if m[i] == m[i] else True for i, j in enumerate(pts)}
    As, Aq = above(s, me, 10), above(qv, me, 10)
    ratio = np.log(qv / s); mr = pd.Series(ratio[me]).rolling(60, min_periods=36); zr = ((pd.Series(ratio[me]) - mr.mean()) / mr.std()).values
    Z = {j: zr[i] for i, j in enumerate(me)}
    Inv = np.zeros(n, np.int8); Wt = np.zeros(n); Wv = np.zeros(n); W3 = np.zeros(n)
    inv = 1; wt = 1.0; wv = 1.0; w3 = 1.0; t_in = idx[0]
    for j in range(n):
        if j in As:
            was = inv; inv = 1 if As[j] else 0
            if inv and not was: t_in = idx[j]
            yrs_in = (idx[j] - t_in).days / 365.25
            base_w = 1.0 if Aq[j] else 0.0
            wt = base_w * (1.0 if yrs_in < 1 else max(0.0, 1 - 0.25 * int(yrs_in)))
            z = Z.get(j, np.nan); wv = base_w * (1.0 if not np.isfinite(z) or z <= 0 else 0.5 if z <= 1 else 0.0 if z >= 2 else 0.5 * (2 - z))
            w3 = base_w
        Inv[j] = inv; Wt[j] = wt; Wv[j] = wv; W3[j] = w3
    # Wochenkerzen: Drei Stufen mit 43-Wochen-Linie, Entscheidung am letzten Handelstag der Woche
    wk = [j for j in range(n - 1) if idx[j + 1].isocalendar()[1] != idx[j].isocalendar()[1]]
    Bs, Bq = above(s, wk, 43), above(qv, wk, 43)
    InvW = np.zeros(n, np.int8); WW = np.zeros(n); inv = 1; w = 1.0
    for j in range(n):
        if j in Bs: inv = 1 if Bs[j] else 0; w = 1.0 if Bq[j] else 0.0
        InvW[j] = inv; WW[j] = w
    yrs = np.array([x.year for x in idx]); a0 = min(n - 1, 1300); mid = (a0 + n - 1) // 2      # ab ~1991 (5 Jahre Vorlauf für den Schnitt)
    per = {"all": (a0, n - 1), "h1": (a0, mid), "h2": (mid, n - 1)}
    j00 = int(np.searchsorted(np.array([x.toordinal() for x in idx]), dt.date(2000, 1, 1).toordinal()))
    if j00 > a0: per["p00"] = (j00, n - 1)
    PL = {"hS": (np.zeros(n), np.ones(n, np.int8)), "s3": (W3, Inv), "zeit": (Wt, Inv), "teuer": (Wv, Inv), "woche": (WW, InvW), "halb": (np.full(n, 0.5), np.ones(n, np.int8))}
    BOT_IN["mix_state"] = (rq, rs, r_f, dict(PL, hQ=(np.ones(n), np.ones(n, np.int8)), mS=(np.zeros(n), Inv)), idx, me)      # v70: für den Sparplan-Test
    out = {"per": {}}
    for pk, (a, b) in per.items():
        o = {"from": str(idx[a].year), "to": str(idx[b].year)}
        for key, (W, I) in PL.items():
            o[key] = {"vor": mix_sim(rq, rs, r_f, W, I, yrs, a, b, tax=False), "nach": mix_sim(rq, rs, r_f, W, I, yrs, a, b, tax=True)}
        out["per"][pk] = o
    out["jetzt"] = {"inv": int(Inv[-1]), "zeit": round(float(Wt[-1]) * 100), "teuer": round(float(Wv[-1]) * 100), "z": None if not me or not np.isfinite(Z.get(me[-1], np.nan)) else round(float(Z[me[-1]]), 2)}
    return out


# ------------------------------------------------------------------ v70: Sparplan-Test fürs Altersvorsorgedepot (nur Auswertung)
#   Im Altersvorsorgedepot fällt bis zur Rente keine Steuer an – Umschichten ist steuerfrei. Deshalb: ohne Steuer, 150 € je Monat (1.800 €/Jahr),
#   Einzahlung am Monatsende in die aktuelle Aufteilung, Umschichten nach den Regeln aus v68/v69, 0,1 % je Umschichtung + 1 € je Order.
#   Gemessen über viele 20-Jahres-Zeiträume (Start alle 3 Monate): Endwert in €, Mittelwert/Median/schlechtester Fall, wie oft besser als S&P-Halten.
SAV = {}


def sav_sim(Rq, Rs, rfd, Wq, Inv, me_set, a, b, monthly=150.0):
    q = s = c = 0.0; paid = 0.0
    for j in range(a + 1, b + 1):
        q *= 1 + Rq[j]; s *= 1 + Rs[j]; c *= 1 + rfd[j]
        if Wq[j] != Wq[j - 1] or Inv[j] != Inv[j - 1]:
            tot = q + s + c; tq = tot * Wq[j] * Inv[j]; ts = tot * (1 - Wq[j]) * Inv[j]; moved = abs(tq - q) + abs(ts - s)
            if moved > 0.1 * tot or Inv[j] != Inv[j - 1]:
                tot -= moved * 0.001 + 2.0 * (moved > 0); q, s = tot * Wq[j] * Inv[j], tot * (1 - Wq[j]) * Inv[j]; c = tot - q - s
        if j in me_set:
            q += monthly * Wq[j] * Inv[j]; s += monthly * (1 - Wq[j]) * Inv[j]; c += monthly * (1 - Inv[j]); paid += monthly
    return q + s + c, paid


def sav_test():
    st = BOT_IN.get("mix_state")
    if not st: return {"err": "keine Daten aus dem Nasdaq-Test"}
    rq, rs, rf, PL, idx, me = st
    n = len(idx); ms = set(me); L = 20 * 252
    starts = [j for k, j in enumerate(me) if k % 3 == 0 and j + L < n and j > 1300]
    out = {"n": len(starts), "von": str(idx[starts[0]].year) if starts else None, "bis": str(idx[starts[-1]].year) if starts else None, "v": {}}
    res = {}
    for key, (W, I) in PL.items():
        vals = []
        for a in starts:
            v, paid = sav_sim(rq, rs, rf, W, I, ms, a, a + L); vals.append(v)
        res[key] = np.array(vals)
    ref = res.get("hS")
    for key, v in res.items():
        if not len(v): continue
        out["v"][key] = {"mittel": int(v.mean()), "median": int(np.median(v)), "schlecht": int(v.min()), "p10": int(np.percentile(v, 10)), "gut": int(v.max()),
                         "besser": round(float((v > ref).mean() * 100)) if ref is not None and key != "hS" else None}
    out["eingezahlt"] = int(150 * 12 * 20)
    return out


# ------------------------------------------------------------------ v72: Gegenprobe Drei Stufen – andere Linienlängen (1–12 Monate) und andere Stichtage (5./10./15./20./25.)
#   Wie bei Bitcoin (Krypto v133): Trägt die Regel nur am Monatsende mit genau 10 Monaten, war es Glück. Gemessen ohne Steuer (Altersvorsorgedepot):
#   Sparplan 150 €/Monat über 20 Jahre (wie v70) und Einmalanlage p.a. gesamt / 1. / 2. Hälfte. Einzahlung bleibt am Monatsende.
ROB = {}


def stage_rob():
    st = BOT_IN.get("mix_state")
    if not st: return {"err": "keine Daten aus dem Nasdaq-Test"}
    rq, rs, rf, PL0, idx, me = st
    n = len(idx); ms = set(me)
    s = np.cumprod(1 + rs); q = np.cumprod(1 + rq)
    def pts_for(anchor):
        if not anchor: return me
        return [j for j in range(1, n) if idx[j].day >= anchor and (idx[j - 1].day < anchor or idx[j - 1].month != idx[j].month)]
    def above(px, pts, L):
        mc = px[pts]
        m = np.r_[np.nan, mc[:-1]] if L == 1 else pd.Series(mc).rolling(L, min_periods=L).mean().values
        return {j: (mc[i] > m[i]) if m[i] == m[i] else True for i, j in enumerate(pts)}
    def plan(L, anchor):
        pts = pts_for(anchor); As, Aq = above(s, pts, L), above(q, pts, L)
        I = np.zeros(n, np.int8); W = np.zeros(n); inv = 1; w = 1.0
        for j in range(n):
            if j in As: inv = 1 if As[j] else 0; w = 1.0 if Aq[j] else 0.0
            I[j] = inv; W[j] = w
        return W, I
    V = {"hS": PL0["hS"]}
    for L in range(1, 13): V["L%d" % L] = plan(L, None)
    for a_ in (5, 10, 15, 20, 25): V["A%d" % a_] = plan(10, a_)
    yrs = np.array([x.year for x in idx]); a0 = min(n - 1, 1300); mid = (a0 + n - 1) // 2
    per = {"all": (a0, n - 1), "h1": (a0, mid), "h2": (mid, n - 1)}
    L20 = 20 * 252; starts = [j for k, j in enumerate(me) if k % 3 == 0 and j + L20 < n and j > 1300]
    out = {"n": len(starts), "per": {k: [str(idx[a].year), str(idx[b].year)] for k, (a, b) in per.items()}, "v": {}}
    ref = None
    for key, (W, I) in V.items():
        o = {pk: mix_sim(rq, rs, rf, W, I, yrs, a, b, tax=False) for pk, (a, b) in per.items()}
        vals = np.array([sav_sim(rq, rs, rf, W, I, ms, a, a + L20)[0] for a in starts]) if starts else np.array([])
        if key == "hS": ref = vals
        if len(vals): o["sp"] = {"median": int(np.median(vals)), "schlecht": int(vals.min()), "besser": round(float((vals > ref).mean() * 100)) if key != "hS" and ref is not None and len(ref) == len(vals) else None}
        out["v"][key] = o
    return out


# ------------------------------------------------------------------ v76: HEBEL-TEST – gehebelte Fonds nur im Aufwärtstrend (nur Auswertung)
#   Idee („Leverage for the Long Run“): Hebel lohnt nur, solange der Markt über seiner 200-Tage-Linie liegt; darunter Tagesgeld.
#   Schalter: S&P-500-Schluss über Linie × 1,03 → rein, unter Linie × 0,97 → raus (Puffer gegen Hin und Her). Gehandelt zum Schluss desselben Tages; „1 Tag später“ = erst am Folgetag.
#   Produkte: täglich gehebelter Fonds = Hebel × Tagesrendite − (Hebel − 1) × Tagesgeld-Zins − Kosten (2×: 1 % p.a., 3×: 1,5 % p.a.); Short 1× = −Rendite + 2 × Zins − 1 % p.a.
#   S&P mit Dividenden (Shiller), Nasdaq ohne. 0,1 % je Wechsel. „ohne Steuer“ = Altersvorsorgedepot bzw. vor Steuer; „nach Steuer“ = normales Depot:
#   26,375 % auf realisierte Gewinne, 1.000 € frei, Verlustverrechnung, am Ende alles verkauft; Teilfreistellung 30 % nur für ungehebelte Fonds (Hebel-Fonds vorsichtig ohne).
#   „Futures“: gleiche Regel über Terminkontrakte – nur 0,3 % Kosten p.a., dafür jedes Jahr voll versteuert.
#   Dazu: alle 10-Jahres-Zeiträume gegen Halten und der Sparplan 150 €/Monat über 20 Jahre (ohne Steuer).
LEV = {}


def lev_sim(R, rfd, plan, years, a, b, tax=True, tfs=None, mtm=False, start=10000.0, fb=1000.0, rate=0.26375, curve=False):
    """wie stage_sim, aber Teilfreistellung je Anlage (tfs[k], sonst 0,7) und optional jährliche Vollversteuerung (Futures). plan[j] = Anlage ab dem Folgetag."""
    k = int(plan[a]); V = start; B = start; gain = 0.0; zins = 0.0; carry = 0.0; sw = 0; peak = start; dd = 0.0
    tfs = tfs or {}; C = np.full(b - a + 1, np.nan) if curve else None
    if curve: C[0] = V
    def ytax(extra=0.0):
        nonlocal gain, zins, carry
        base = gain + extra + zins + carry
        if base < 0: carry = base; tx = 0.0
        else: carry = 0.0; tx = max(0.0, base - fb) * rate
        gain = 0.0; zins = 0.0
        return tx if tax else 0.0
    for j in range(a + 1, b + 1):
        if k == 0:
            z = V * rfd[j]; V += z; zins += z
        else:
            V *= 1 + R[k][j]
        nk = int(plan[j])
        if nk != k:
            if k: gain += (V * 0.999 - B) * tfs.get(k, 0.7)
            V *= 0.999; B = V; sw += 1; k = nk
        if years[j] != years[j - 1]:
            if mtm and k: gain += (V - B) * tfs.get(k, 1.0); B = V
            tx = ytax(); f = tx / V if V > 0 else 0; V -= tx; B *= (1 - f) if k else 1
        peak = max(peak, V); dd = max(dd, 1 - V / peak)
        if curve: C[j - a] = V
    end = V - ytax((V - B) * tfs.get(k, 0.7) if k else 0.0)
    yrs = (b - a) / 252.0
    o = {"cagr": round(((end / start) ** (1 / max(0.5, yrs)) - 1) * 100, 2) if end > 0 else -100.0, "dd": round(dd * 100, 1), "swy": round(sw / max(0.5, yrs), 1)}
    return (o, C) if curve else o


AVG = {}     # v83: wählbare Altersvorsorge-Strategien (Haltung, Wechsel, Monatsstand)
LONGS = {}   # v83: echte Strategien so weit zurück wie möglich (Langzeit-Check)
KRISEN = [("1929–32", "1929-09-03", "1932-06-01"), ("1937–38", "1937-03-06", "1938-03-31"), ("1973–74", "1973-01-11", "1974-10-03"), ("1987", "1987-08-25", "1987-12-04"),
          ("Dotcom 2000–02", "2000-03-24", "2002-10-09"), ("Finanzkrise 2007–09", "2007-10-09", "2009-03-09"), ("Corona 2020", "2020-02-19", "2020-03-23"), ("Zinsschock 2022", "2022-01-03", "2022-10-12")]


def long_strats():
    """v83: die Strategien der Rangliste mit langen Tagesdaten nachgerechnet (S&P mit Dividenden ab 1928, Nasdaq 100 ab 1985 – davor der S&P als Ersatz),
    vor Steuern, gehandelt am Folgetag, Bargeld zum Geldmarktzins. Monatswerte für den Chart."""
    sx = BOT_IN.get("spx"); rfd = BOT_IN.get("rfd"); nd = BOT_IN.get("ndx")
    if sx is None or rfd is None or len(sx) < 5000: return {"err": "keine langen S&P-Tageskurse"}
    idx = sx.index; n = len(idx); s = sx.values.astype(float); r_f = pd.Series(rfd, index=idx).ffill().fillna(0).values
    dy = np.zeros(n)
    try:
        if SHDF is not None and "d" in SHDF:
            y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0)
            dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0)
    except Exception:
        pass
    rs = np.r_[0.0, s[1:] / s[:-1] - 1] + dy
    rq = rs.copy(); q0 = None
    if nd is not None and len(nd) > 500:
        q = nd.reindex(idx).ffill().values.astype(float); ok = np.isfinite(q) & (q > 0)
        if ok.any():
            q0 = int(np.argmax(ok)); rq_ = np.r_[0.0, q[1:] / q[:-1] - 1] + 0.006 / 252; rq[q0 + 1:] = np.nan_to_num(rq_[q0 + 1:], nan=0.0)
    sg, _ = lev_buf(s)
    stress = np.zeros(n, bool); has_k = False
    F_ = BOT_IN.get("fredm")
    if F_ is not None and {"BAA", "AAA"} <= set(F_.columns):
        m_ = F_[["BAA", "AAA"]].dropna(); cs = m_["BAA"] - m_["AAA"]; cs.index = cs.index + pd.offsets.MonthBegin(2)
        stress = (cs > cs.rolling(12, min_periods=12).mean() + 0.10).reindex(idx, method="ffill").fillna(False).values.astype(bool); has_k = True
    me = [j for j in range(n - 1) if idx[j + 1].month != idx[j].month]
    def m10(px):
        mc = px[me]; ma = pd.Series(mc).rolling(10, min_periods=10).mean().values; st = np.ones(n, np.int8); cur = 1; A = {j: (mc[i] > ma[i]) if ma[i] == ma[i] else True for i, j in enumerate(me)}
        for j in range(n):
            if j in A: cur = 1 if A[j] else 0
            st[j] = cur
        return st
    qpx = np.cumprod(1 + rq); mS = m10(s); mQ = m10(qpx)
    late = lambda w: np.r_[w[0], w[:-1]]
    lev2 = lambda r: 2 * r - r_f - 0.01 / 252
    W = {}       # Gewicht je Tag: Rendite des Tages
    W["allw"] = rs                                                  # Messlatte: Markt halten (S&P als Ersatz für die Welt)
    zw = late(sg == 1); W["zwei"] = np.where(zw, rq, r_f)
    W["nq2"] = np.where(zw, lev2(rq), r_f)
    W["crashsp"] = np.where(late(mS == 1), rs, r_f)
    dr = late(np.where(mS == 0, 0, np.where(mQ == 1, 2, 1))); W["drei"] = np.where(dr == 2, rq, np.where(dr == 1, rs, r_f))
    if has_k:
        okk = late((sg == 1) | ~stress); W["zweik"] = np.where(okk, rq, r_f); W["spk"] = np.where(okk, rs, r_f)
    has_u = False
    try:   # v88: Arbeitslosigkeits-Regel (Sahm), ab 1948 echte Zahlen, davor grobe Jahreswerte
        if F_ is not None and "UNRATE" in F_.columns:
            shu = sahm_of(ur_month(F_)[0], 0.5)[0].reindex(idx, method="ffill").fillna(False).values.astype(bool)
            oku = late((sg == 1) | ~shu); W["zweiu"] = np.where(oku, rq, r_f); W["spu"] = np.where(oku, rs, r_f); has_u = True
            # v89: weitere Varianten mit Arbeitslosigkeit (alte Regeln bleiben unverändert)
            W["nq2u"] = np.where(oku, lev2(rq), r_f); W["sp2u"] = np.where(oku, lev2(rs), r_f)
            qg, _ = lev_buf(qpx); oke = late((qg == 1) | ~shu); W["nqeigu"] = np.where(oke, rq, r_f)
            okb = late(((sg == 1) & (qg == 1)) | ~shu); W["nqbeideu"] = np.where(okb, rq, r_f)
            okc = late((mS == 1) | ~shu); W["crashspu"] = np.where(okc, rs, r_f)
            dru = late(np.where((mS == 0) & shu, 0, np.where(mQ == 1, 2, 1))); W["dreiu"] = np.where(dru == 2, rq, np.where(dru == 1, rs, r_f))
            if has_k:
                ok23 = late(((sg == 0).astype(int) + stress.astype(int) + shu.astype(int)) < 2); W["sp23"] = np.where(ok23, rs, r_f); W["nq23"] = np.where(ok23, rq, r_f)
    except Exception as e:
        log(f"Langzeit-Strategien Arbeitslosigkeit: {str(e)[:100]}")
    W["holdnq"] = rq                                                # v84: Nasdaq halten (vor 1985 S&P als Ersatz)
    LB = {"allw": np.full(n, "SXR8.DE", object), "holdnq": np.full(n, "SXRV.DE", object), "zwei": np.where(zw, "SXRV.DE", "cash"), "nq2": np.where(zw, "NQ2X", "cash"),
          "crashsp": np.where(late(mS == 1), "SXR8.DE", "cash"), "drei": np.where(dr == 2, "SXRV.DE", np.where(dr == 1, "ALLW", "cash"))}
    if has_k: LB["zweik"] = np.where(okk, "SXRV.DE", "cash"); LB["spk"] = np.where(okk, "SXR8.DE", "cash")
    if has_u: LB["zweiu"] = np.where(oku, "SXRV.DE", "cash"); LB["spu"] = np.where(oku, "SXR8.DE", "cash")
    if "nq2u" in W:
        LB["nq2u"] = np.where(oku, "NQ2X", "cash"); LB["sp2u"] = np.where(oku, "SP2X", "cash"); LB["nqeigu"] = np.where(oke, "SXRV.DE", "cash"); LB["nqbeideu"] = np.where(okb, "SXRV.DE", "cash")
        LB["crashspu"] = np.where(okc, "SXR8.DE", "cash"); LB["dreiu"] = np.where(dru == 2, "SXRV.DE", np.where(dru == 1, "ALLW", "cash"))
        if "sp23" in W: LB["sp23"] = np.where(ok23, "SXR8.DE", "cash"); LB["nq23"] = np.where(ok23, "SXRV.DE", "cash")
    out = {"from": str(idx[260].date()), "nq_from": str(idx[q0].date()) if q0 is not None else None, "s": {}}
    a0 = 260; yrs = (n - 1 - a0) / 252
    eqs = {k: np.cumprod(1 + np.nan_to_num(r[a0:], nan=0.0)) for k, r in W.items()}
    if has_k: eqs["mixk"] = 0.5 * eqs["zweik"] + 0.5 * eqs["allw"]
    b = eqs["allw"]; mo = [j - a0 for j in me if j >= a0]
    for k, e in eqs.items():
        pk = np.maximum.accumulate(e); mdd = float((e / pk - 1).min()) * 100; cagr = (e[-1] ** (1 / yrs) - 1) * 100
        w = d = 0
        for i in range(0, len(mo) - 120, 1):
            j1, j2 = mo[i], mo[i + 120]; d += 1; w += (e[j2] / e[j1]) > (b[j2] / b[j1])
        out["s"][k] = {"cagr": round(cagr, 1), "mdd": round(mdd, 1), "w10": [w, d], "c": [[idx[j + a0].year, idx[j + a0].month, round(float(e[j]) * 100, 2)] for j in mo]}
        kr = {}   # v89: jede große Krise einzeln – Ergebnis vom Hoch bis zum Tief des Marktes und tiefster Stand in der Zeit
        for nm, d1, d2 in KRISEN:
            j1 = int(np.searchsorted(idx, pd.Timestamp(d1))) - a0; j2 = int(np.searchsorted(idx, pd.Timestamp(d2))) - a0
            if j1 < 1 or j2 >= len(e) or j2 <= j1: continue
            seg = e[j1:j2 + 1]; kr[nm] = [round(float(e[j2] / e[j1] - 1) * 100, 1), round(float((seg / np.maximum.accumulate(seg) - 1).min()) * 100, 1)]
        out["s"][k]["kr"] = kr
        if k in LB:      # v84: wo lag das Geld (Wechselpunkte je Monat)
            hb = []; lastl = None
            for j in mo:
                l_ = LB[k][j + a0]
                if l_ != lastl: hb.append([idx[j + a0].year, idx[j + a0].month, str(l_)]); lastl = l_
            out["s"][k]["hb"] = hb
    try:   # v83: Einzahl-Test fürs Altersvorsorgedepot – jedes Jahr genau 1.800 € (volle Zulage), nur der Zeitpunkt unterscheidet sich
        STG_ = {"drei": dr != 0, "zwei": zw}
        if has_k: STG_["zweik"] = okk
        mi = [a0] + [j + 1 for j in me if j + 1 > a0]; mi = sorted(set(mi)); ym = [(idx[j].year, idx[j].month) for j in mi]
        hi = np.maximum.accumulate(s)
        def mret(r):
            c = np.cumprod(1 + np.nan_to_num(r, nan=0.0)); return np.array([c[mi[i + 1] - 1] / c[mi[i] - 1] for i in range(len(mi) - 1)])
        rfm = mret(r_f); ddm = np.array([s[j - 1] / hi[j - 1] - 1 for j in mi[:-1]])
        MR = {k: mret(W[k]) for k in STG_}; ST_ = {k: STG_[k][[j - 1 for j in mi[:-1]]] for k in STG_}
        def sim(k, v, i0, i1):
            R = MR[k][i0:i1]; inv = ST_[k][i0:i1];  val = pot = 0.0; paid_y = 0.0
            for t in range(i1 - i0):
                y, m = ym[i0 + t]
                if m == 1: paid_y = 0.0
                rate = 150.0
                if v == "jan": dep = 1800.0 if m == 1 else 0.0
                elif v == "plan": dep = 150.0
                else:
                    pot += 150.0
                    if v == "gm": dep = pot if (not inv[t]) else 0.0
                    else:
                        d_ = -ddm[i0 + t]; f = 0.5 if d_ < 0.2 else 1.0 if d_ < 0.5 else 2.0 if d_ < 0.7 else 3.0
                        dep = min(pot, 150.0 * f, 1800.0 - paid_y)
                    if m == 12: dep = pot
                    pot -= dep
                val += dep; paid_y += dep; val *= R[t]; pot *= rfm[i0 + t]
            return (val + pot) / (150.0 * (i1 - i0))
        res = {}
        for L in (10, 20):
            starts = [i for i in range(len(ym) - 1) if ym[i][1] == 1 and i + 12 * L < len(ym)]
            for k in STG_:
                base = [sim(k, "plan", i, i + 12 * L) for i in starts]
                for v in ("plan", "jan", "gm", "staffel"):
                    x = base if v == "plan" else [sim(k, v, i, i + 12 * L) for i in starts]
                    res.setdefault(k, {}).setdefault(str(L), {})[v] = {"med": round(float(np.median(x)), 2), "min": round(float(np.min(x)), 2), "n": len(x),
                                                                        "besser": round(float(np.mean([a_ > b_ + 1e-9 for a_, b_ in zip(x, base)])) * 100) if v != "plan" else None}
        out["dep"] = res
    except Exception as e:
        out["dep_err"] = str(e)[:120]
    return out


def lev_buf(px, L=200, b=0.03):
    """Schalter mit Puffer: 1 = über der L-Tage-Linie (rein ab Linie × (1+b), raus ab Linie × (1−b)). Gibt Zustand je Tag und die Linie."""
    ma = pd.Series(px).rolling(L, min_periods=L).mean().values; st = 0; out = np.zeros(len(px), np.int8)
    for j in range(len(px)):
        m = ma[j]
        if m == m:
            if st == 0 and px[j] > m * (1 + b): st = 1
            elif st == 1 and px[j] < m * (1 - b): st = 0
        out[j] = st
    return out, ma


def lev_sav(R, rfd, plan, me, starts, L, monthly=150.0):
    """Sparplan ohne Steuer: 150 € je Monatsende in die Anlage des Plans, 0,1 % je Wechsel. Endwert je Startpunkt (rechnet mit Wachstumsfaktoren, deshalb schnell)."""
    n = len(plan); pos = np.r_[plan[0], plan[:-1]].astype(int); Rm = np.vstack([rfd] + [np.nan_to_num(R[k]) for k in range(1, len(R))])
    f = 1 + Rm[pos, np.arange(n)]; f[1:] *= np.where(plan[1:] != plan[:-1], 0.999, 1.0)
    C = np.cumprod(f); inv = np.zeros(n); inv[me] = 1 / C[me]; P = np.cumsum(inv)
    return np.array([monthly * C[a + L] * (P[a + L] - P[a]) for a in starts])


def lever_test():
    sx = BOT_IN.get("spx"); nd = BOT_IN.get("ndx"); rfd = BOT_IN.get("rfd")
    if sx is None or rfd is None or len(sx) < 5000: return {"err": "keine S&P-Tageskurse"}
    rf = pd.Series(rfd, index=sx.index); out = {"bl": {}}
    def block(idx, with_q):
        s = sx.reindex(idx).ffill().values.astype(float); r_f = rf.reindex(idx).ffill().fillna(0).values; n = len(idx)
        dy = np.zeros(n)
        try:
            if SHDF is not None and "d" in SHDF:
                y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0)
                dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0)
        except Exception:
            pass
        rs0 = np.r_[0.0, s[1:] / s[:-1] - 1]; rs = rs0 + dy
        lev = lambda r, L, cost: L * r - (L - 1) * r_f - cost / 252
        me = [j for j in range(n - 1) if idx[j + 1].month != idx[j].month]
        def monthly(px, hi, lo=0):
            mc = px[me]; m10 = pd.Series(mc).rolling(10, min_periods=10).mean().values; p = np.zeros(n, np.int8); cur = hi; k = 0
            A = {j: ((mc[i] > m10[i]) if m10[i] == m10[i] else True) for i, j in enumerate(me)}
            for j in range(n):
                if j in A: cur = hi if A[j] else lo
                p[j] = cur
            return p, A
        sgS, maS = lev_buf(s); vS = pd.Series(rs0).rolling(20, min_periods=15).std().values * np.sqrt(252)
        late = lambda p: np.r_[p[0], p[:-1]].astype(np.int8)
        yrs = np.array([x.year for x in idx]); a0 = min(n - 1, 260); mid = (a0 + n - 1) // 2
        per = {"all": (a0, n - 1), "h1": (a0, mid), "h2": (mid, n - 1)}
        j00 = int(np.searchsorted(np.array([x.toordinal() for x in idx]), dt.date(2000, 1, 1).toordinal()))
        if j00 > a0 + 500: per["p00"] = (j00, n - 1)
        if not with_q:
            R = [None, rs, lev(rs, 2, 0.01), lev(rs, 3, 0.015), -rs + 2 * r_f - 0.01 / 252, lev(rs, 2, 0.003)]; tfs = {2: 1.0, 3: 1.0, 4: 1.0, 5: 1.0}
            W = lambda hi, lo=0, sg=sgS: np.where(sg == 1, hi, lo).astype(np.int8)
            PL = {"hS": np.ones(n, np.int8), "h2": np.full(n, 2, np.int8), "h3": np.full(n, 3, np.int8), "t1": W(1), "t2": W(2), "t3": W(3), "t2l": late(W(2)), "t3l": late(W(3)),
                  "m2": monthly(s, 2)[0], "t2a": W(2, 1), "ls": W(1, 4), "v2": np.where(sgS == 1, np.where(np.nan_to_num(vS, nan=9) < 0.25, 2, 1), 0).astype(np.int8), "f2": W(5),
                  "r100": W(2, 0, lev_buf(s, 100)[0]), "r150": W(2, 0, lev_buf(s, 150)[0]), "r250": W(2, 0, lev_buf(s, 250)[0]), "rb1": W(2, 0, lev_buf(s, 200, 0.01)[0]), "rb5": W(2, 0, lev_buf(s, 200, 0.05)[0])}
            MTM = {"f2"}; ref = ["hS"]; cmpk = ["t2", "t2l", "t3"]; savk = ["hS", "t1", "t2", "t2l", "t3", "m2"]
            jetzt = {"sp_ueber": bool(sgS[-1]), "sp_abst": round(float(s[-1] / maS[-1] - 1) * 100, 1) if maS[-1] == maS[-1] else None, "vol_sp": round(float(vS[-1]) * 100, 1) if vS[-1] == vS[-1] else None}
            ch = np.flatnonzero(np.diff(sgS) != 0); jetzt["seit"] = str(idx[ch[-1] + 1].date()) if len(ch) else None
        else:
            q = nd.reindex(idx).ffill().values.astype(float); rq = np.r_[0.0, q[1:] / q[:-1] - 1]
            sgQ, maQ = lev_buf(q); vQ = pd.Series(rq).rolling(20, min_periods=15).std().values * np.sqrt(252)
            R = [None, rs, rq, lev(rq, 2, 0.01), lev(rs, 2, 0.01), lev(rq, 3, 0.015)]; tfs = {3: 1.0, 4: 1.0, 5: 1.0}
            both = (sgS == 1) & (sgQ == 1); mS, As = monthly(s, 1); mQ, Aq = monthly(q, 1)
            s3m = np.where(mQ == 1, 2, np.where(mS == 1, 1, 0)).astype(np.int8)
            PL = {"hS": np.ones(n, np.int8), "hQ": np.full(n, 2, np.int8), "hQ2": np.full(n, 3, np.int8), "s3m": s3m, "s3d": np.where(sgQ == 1, 2, np.where(sgS == 1, 1, 0)).astype(np.int8),
                  "z2": np.where(sgS == 1, 2, 0).astype(np.int8), "zq": np.where(sgQ == 1, 2, 0).astype(np.int8), "t2": np.where(sgS == 1, 4, 0).astype(np.int8),
                  "q2s": np.where(sgS == 1, 3, 0).astype(np.int8), "q2q": np.where(sgQ == 1, 3, 0).astype(np.int8), "q2b": np.where(both, 3, 0).astype(np.int8),
                  "q2v": np.where(both, np.where(np.nan_to_num(vQ, nan=9) < 0.30, 3, 2), 0).astype(np.int8), "q3s": np.where(sgS == 1, 5, 0).astype(np.int8)}
            PL["q2sl"] = late(PL["q2s"]); PL["z2l"] = late(PL["z2"])
            MTM = set(); ref = ["hS", "hQ"]; cmpk = ["z2", "s3d", "q2s", "q2sl"]; savk = ["hS", "hQ", "s3m", "s3d", "z2", "q2s", "q2sl", "hQ2"]
            jetzt = {"nd_ueber": bool(sgQ[-1]), "nd_abst": round(float(q[-1] / maQ[-1] - 1) * 100, 1) if maQ[-1] == maQ[-1] else None, "vol_nd": round(float(vQ[-1]) * 100, 1) if vQ[-1] == vQ[-1] else None}
        o = {"von": str(idx[a0].date()), "bis": str(idx[-1].date()), "per": {}, "jetzt": jetzt}
        for pk, (a, b) in per.items():
            x = {"from": str(idx[a].year), "to": str(idx[b].year)}
            for key, p in PL.items():
                x[key] = {"vor": lev_sim(R, r_f, p, yrs, a, b, tax=False, tfs=tfs, mtm=key in MTM), "nach": lev_sim(R, r_f, p, yrs, a, b, tax=True, tfs=tfs, mtm=key in MTM)}
            o["per"][pk] = x
        # alle 10-Jahres-Zeiträume (ohne Steuer) gegen Halten
        CV = {k: lev_sim(R, r_f, PL[k], yrs, a0, n - 1, tax=False, tfs=tfs, curve=True)[1] for k in set(cmpk + ref)}; K10 = 2520; o["z10"] = {}
        if n - a0 > K10 + 500:
            g = lambda c: (c[K10:] / c[:-K10]) ** 0.1 - 1
            for k in cmpk:
                a_ = g(CV[k]); o["z10"][k] = {r: {"besser": round(float((a_ > g(CV[r])).mean() * 100)), "med": [round(float(np.median(a_)) * 100, 1), round(float(np.median(g(CV[r]))) * 100, 1)],
                                                  "schlecht": [round(float(a_.min()) * 100, 1), round(float(g(CV[r]).min()) * 100, 1)]} for r in ref}
        # schlechteste Tage und Jahre der Hebel-Regel
        k0 = "t2l" if not with_q else "q2sl"; c = CV.get(k0) if k0 in CV else lev_sim(R, r_f, PL[k0], yrs, a0, n - 1, tax=False, tfs=tfs, curve=True)[1]
        d1 = np.r_[0.0, c[1:] / c[:-1] - 1]; w = np.argsort(d1)[:3]; o["tage"] = [[str(idx[a0 + int(i)].date()), round(float(d1[i]) * 100, 1)] for i in w]
        ys = pd.Series(c, index=idx[a0:]).groupby(yrs[a0:]).last().pct_change().dropna(); o["jahre"] = [[int(y), round(float(v) * 100)] for y, v in ys.nsmallest(3).items()]
        o["drin"] = round(float((PL[k0][a0:] != 0).mean()) * 100)
        # Sparplan 150 €/Monat, 20 Jahre, ohne Steuer
        L = 20 * 252; starts = [j for i, j in enumerate(me) if i % 3 == 0 and j + L < n and j >= a0]
        if starts:
            res = {k: lev_sav(R, r_f, PL[k], me, starts, L) for k in savk}; rh = res["hS"]
            o["sp"] = {"n": len(starts), "von": str(idx[starts[0]].year), "bis": str(idx[starts[-1]].year), "v": {k: {"median": int(np.median(v)), "schlecht": int(v.min()), "p10": int(np.percentile(v, 10)),
                       "besser": None if k == "hS" else round(float((v > rh).mean() * 100))} for k, v in res.items()}}
        return o
    out["bl"]["S"] = block(sx.index, False)
    try:   # v78: SCHALTER-TEST – welcher Schalter ist der beste? Alle Varianten gleichzeitig, jeweils Nasdaq 1× und 2×, 1 Tag später gehandelt
        def sw_block(idx, br=None):
            s = sx.reindex(idx).ffill().values.astype(float); q = nd.reindex(idx).ffill().values.astype(float); r_f = rf.reindex(idx).ffill().fillna(0).values; n = len(idx)
            rq = np.r_[0.0, q[1:] / q[:-1] - 1]; R = [None, rq, 2 * rq - r_f - 0.01 / 252]; yrs = np.array([x.year for x in idx])
            gS, _ = lev_buf(s); gQ, _ = lev_buf(q); late = lambda p: np.r_[0, p[:-1]].astype(np.int8)
            SW = {"sp": gS, "nq": gQ, "beide": ((gS == 1) & (gQ == 1)).astype(np.int8), "einer": ((gS == 1) | (gQ == 1)).astype(np.int8)}
            if br is not None:
                b = br.reindex(idx).ffill().values.astype(float); st = 0; o_ = np.zeros(n, np.int8)
                for j in range(n):
                    if b[j] == b[j]:
                        if st == 0 and b[j] > 0.55: st = 1
                        elif st == 1 and b[j] < 0.45: st = 0
                    o_[j] = st
                SW["breite"] = o_
            a0 = min(n - 1, 260); mid = (a0 + n - 1) // 2; per = {"all": (a0, n - 1), "h1": (a0, mid), "h2": (mid, n - 1)}
            o = {"von": str(idx[a0].date()), "bis": str(idx[-1].date()), "per": {}}
            for pk, (a, b_) in per.items():
                x = {"from": str(idx[a].year), "to": str(idx[b_].year), "hold": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a, b_, tax=False)}
                for k, g in SW.items():
                    p = late(g); x[k] = {"1": lev_sim(R, r_f, p, yrs, a, b_, tax=False), "2": lev_sim(R, r_f, (p * 2).astype(np.int8), yrs, a, b_, tax=False, tfs={2: 1.0}), "2n": lev_sim(R, r_f, (p * 2).astype(np.int8), yrs, a, b_, tax=True, tfs={2: 1.0})}
                o["per"][pk] = x
            o["jetzt"] = {k: bool(g[-1]) for k, g in SW.items()}
            return o
        if nd is not None and len(nd) >= 2500:
            out["sw"] = {"lang": sw_block(sx.index[sx.index >= nd.index[0]])}
            br = BOT_IN.get("breadth")
            if br is not None and len(br) > 1000:
                out["sw"]["breit"] = sw_block(sx.index[sx.index >= br.index[0]], br)
    except Exception as e:
        out["sw"] = {"err": str(e)[:120]}
    if nd is not None and len(nd) >= 2500:
        out["bl"]["Q"] = block(sx.index[sx.index >= nd.index[0]], True)
    return out


# ------------------------------------------------------------------ v78: ECKERT-REGEL (Alarm, wenn eine Aktie im normalen Markt 25 % unter ihr Jahreshoch fällt)
#   „Markt normal“ = All-World höchstens 10 % unter seinem 52-Wochen-Hoch. Test: was passiert danach (Aktie minus All-World über 3/6/12 Monate)?
#   Und als feste Regel im Depot: verkaufen → All-World, zurück, sobald die Aktie wieder über ihrer 200-Tage-Linie schließt (0,1 % je Tausch, ohne Steuer).
ECK = {}


def eckert_aktien(cal, P, syms):
    m = np.asarray(P["ALLW"], float); n = len(m)
    mk = pd.Series(m).rolling(252, min_periods=200).max().values; mnorm = (m / mk - 1) > -0.10
    out = {"n": 0, "ev": {}, "jetzt": [], "dep": {}}
    C = {s: np.asarray(P[s], float) for s in syms if s in P and np.isfinite(P[s]).sum() > 600}
    out["n"] = len(C); dts = [int(d.timestamp() // 86400) for d in cal]
    for th in (0.20, 0.25, 0.30):
        R = {"norm": {63: [], 126: [], 252: []}, "fall": {63: [], 126: [], 252: []}}
        for s, c in C.items():
            pk = pd.Series(c).rolling(252, min_periods=120).max().values
            with np.errstate(invalid="ignore", divide="ignore"): dd = c / pk - 1
            last = -999
            for t in range(260, n - 1):
                if dd[t] <= -th and dd[t - 1] > -th and t - last > 126 and c[t] > 0 and m[t] > 0:
                    last = t; g = "norm" if mnorm[t] else "fall"
                    for h in (63, 126, 252):
                        if t + h < n and c[t + h] > 0: R[g][h].append((c[t + h] / c[t] - 1) - (m[t + h] / m[t] - 1))
        out["ev"][str(int(th * 100))] = {g: {str(h): ({"n": len(v), "avg": round(float(np.mean(v)) * 100, 1), "med": round(float(np.median(v)) * 100, 1), "schlechter": round(float((np.array(v) < 0).mean()) * 100)} if v else None) for h, v in G.items()} for g, G in R.items()}
    # aktuell im Alarm (alle Werte – welche davon im Depot liegen, weiß nur das Handy)
    for s, c in C.items():
        pk = pd.Series(c).rolling(252, min_periods=120).max().values
        if not (c[-1] > 0 and pk[-1] > 0): continue
        d = c[-1] / pk[-1] - 1
        if d <= -0.25:
            t = n - 1
            while t > 0 and c[t - 1] / pk[t - 1] - 1 <= -0.25: t -= 1
            out["jetzt"].append([s, round(float(d) * 100, 1), dts[t], bool(mnorm[t])])
    out["markt_normal"] = bool(mnorm[-1])
    # als feste Regel im Depot (gleich gewichtet, ohne Steuer)
    try:
        ks = list(C); A_ = np.vstack([C[k] for k in ks]).T; i0 = 260
        ok = np.isfinite(A_[i0]) & (A_[i0] > 0); A_ = A_[:, ok]; ks = [k for k, o in zip(ks, ok) if o]
        A_ = pd.DataFrame(A_).ffill().values; ret = np.nan_to_num(A_[1:] / A_[:-1] - 1); rm = np.nan_to_num(m[1:] / m[:-1] - 1)
        ma = pd.DataFrame(A_).rolling(200, min_periods=150).mean().values
        def dep(th, need):
            val = np.ones(A_.shape[1]); inx = np.ones(A_.shape[1], bool); peak = A_[i0].copy(); tot = [val.sum()]; ntr = 0
            for t in range(i0 + 1, n):
                val *= np.where(inx, 1 + ret[t - 1], 1 + rm[t - 1]); tot.append(val.sum())
                if th is None: continue
                peak = np.where(inx, np.maximum(peak, A_[t]), peak)
                o = inx & (A_[t] / peak - 1 <= -th) & (mnorm[t] if need else True); b = (~inx) & (A_[t] > ma[t])
                if o.any(): val[o] *= 0.999; inx[o] = False; ntr += int(o.sum())
                if b.any(): val[b] *= 0.999; inx[b] = True; peak[b] = A_[t][b]; ntr += int(b.sum())
            e = np.array(tot); y = (n - 1 - i0) / 252
            return {"cagr": round(float((e[-1] / e[0]) ** (1 / y) - 1) * 100, 1), "dd": round(float((1 - e / np.maximum.accumulate(e)).max()) * 100), "tr": round(ntr / y / len(ks), 1)}
        out["dep"] = {"von": dts[i0], "n": len(ks), "hold": dep(None, False), "e25": dep(0.25, True), "e25x": dep(0.25, False), "t20": dep(0.20, False), "t20n": dep(0.20, True), "t30": dep(0.30, False)}
    except Exception as e:
        out["dep"] = {"err": str(e)[:100]}
    return out


# ------------------------------------------------------------------ v79: BREITEN- UND FRÜHWARN-TEST (nur Auswertung)
#   Breite: Anteil der 49 US-Branchen (Kenneth French, täglich ab 1926) unter ihrer 50- UND 200-Tage-Linie. Idee der BofA „Global Breadth Rule“: ab ~88 % = Ausverkauf übertrieben → Kaufsignal.
#   Frühwarnung: Kreditaufschlag (Moody's BAA − AAA, monatlich ab 1919) und Zinskurve (10 Jahre − 3 Monate, monatlich ab 1934). Monatswerte zählen erst ab dem übernächsten Monat (Veröffentlichung).
#   Alle Regeln mit dem S&P 500 (mit Dividenden), 1 Tag später gehandelt, sonst Tagesgeld, ohne Steuer; 1× und 2×.
EARLY = {}
LEB_UR = {1928: 4.2, 1929: 3.2, 1930: 8.7, 1931: 15.9, 1932: 23.6, 1933: 24.9, 1934: 21.7, 1935: 20.1, 1936: 16.9, 1937: 14.3, 1938: 19.0, 1939: 17.2, 1940: 14.6, 1941: 9.9, 1942: 4.7, 1943: 1.9, 1944: 1.2, 1945: 1.9, 1946: 3.9, 1947: 3.9}


def ur_month(F):
    """v88: Arbeitslosenquote USA mit ehrlichem Veröffentlichungstag. Monatswert erst ab dem 8. des Folgemonats (die BLS meldet am ersten Freitag);
    vor 1948 grobe Jahreswerte (Lebergott), jeweils erst ab Mitte Januar des Folgejahres bekannt. Ergebnis: Serie mit Stichtag = ab wann bekannt."""
    u = None
    if F is not None and "UNRATE" in F.columns:
        u = F["UNRATE"].dropna(); u.index = pd.DatetimeIndex(u.index) + pd.offsets.MonthBegin(1) + pd.Timedelta(days=7)
    first = u.index[0] if u is not None and len(u) else pd.Timestamp("1948-02-08")
    ld = pd.date_range("1929-01-15", first - pd.Timedelta(days=1), freq="MS") + pd.Timedelta(days=14)
    lm = pd.Series([LEB_UR.get(d.year - 1, np.nan) for d in ld], index=ld).dropna()
    um = pd.concat([lm, u if u is not None else pd.Series(dtype=float)]).sort_index()
    return um[~um.index.duplicated(keep="last")], (str(first.date()) if u is not None and len(u) else None)


def warn_on(cal, kind):
    """v89: Warnsignal je Kalendertag (bool): 'ur' = Sahm-Regel, 'kred' = Kreditaufschlag deutlich über 12-Monats-Schnitt (2 Monate verzögert)."""
    F_ = BOT_IN.get("fredm"); ix = pd.DatetimeIndex(cal)
    if F_ is None: return None
    if kind == "ur":
        if "UNRATE" not in F_.columns: return None
        return sahm_of(ur_month(F_)[0], 0.5)[0].reindex(ix, method="ffill").fillna(False).values.astype(bool)
    if not {"BAA", "AAA"} <= set(F_.columns): return None
    m_ = F_[["BAA", "AAA"]].dropna(); cs = m_["BAA"] - m_["AAA"]; cs.index = cs.index + pd.offsets.MonthBegin(2)
    return (cs > cs.rolling(12, min_periods=12).mean() + 0.10).reindex(ix, method="ffill").fillna(False).values.astype(bool)


def sahm_of(um, thr=0.5):
    """Sahm-Regel: 3-Monats-Schnitt der Arbeitslosenquote liegt thr Punkte über seinem Tief der vorherigen 12 Monate."""
    a3 = um.rolling(3, min_periods=3).mean(); rise = a3 - a3.rolling(12, min_periods=12).min().shift(1)
    return rise >= thr, a3, rise


def claims_warn(cl, thr=0.20):
    """v88: Wöchentliche Erstanträge auf Arbeitslosengeld (ab 1967): 4-Wochen-Schnitt mindestens thr über seinem Tief der letzten 52 Wochen.
    Gemeldet donnerstags für die Woche bis Samstag → erst 5 Tage nach Wochenende nutzbar."""
    c = cl.dropna().astype(float); c.index = pd.DatetimeIndex(c.index) + pd.Timedelta(days=5)
    a4 = c.rolling(4, min_periods=4).mean(); lo = a4.rolling(52, min_periods=40).min().shift(1)
    return a4 >= lo * (1 + thr), a4, lo



def early_test():
    sx = BOT_IN.get("spx"); rfd = BOT_IN.get("rfd"); I = BOT_IN.get("ind49"); F = BOT_IN.get("fredm")
    if sx is None or rfd is None or len(sx) < 5000: return {"err": "keine S&P-Tageskurse"}
    idx = sx.index; s = sx.values.astype(float); n = len(s); r_f = pd.Series(rfd, index=idx).ffill().fillna(0).values
    dy = np.zeros(n)
    try:
        if SHDF is not None and "d" in SHDF:
            y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0); dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0)
    except Exception:
        pass
    rs0 = np.r_[0.0, s[1:] / s[:-1] - 1]; rs = rs0 + dy; R = [None, rs, 2 * rs - r_f - 0.01 / 252]; yrs = np.array([x.year for x in idx])
    late = lambda p: np.r_[0, p[:-1]].astype(np.int8)
    sg, ma = lev_buf(s); out = {"von": str(idx[260].date()), "bis": str(idx[-1].date())}
    def ev(p, a=260, b=None):
        b = n - 1 if b is None else b; p = late(p)
        return {"1": lev_sim(R, r_f, p, yrs, a, b, tax=False), "2": lev_sim(R, r_f, (p * 2).astype(np.int8), yrs, a, b, tax=False, tfs={2: 1.0}),
                "s": lev_sim(R, r_f, p, yrs, a, b, tax=True)}     # v89: auch nach Steuer (Abgeltung inkl. Soli, 30 % Teilfreistellung, 1.000 € Freibetrag, Zinsen voll)
    PL = {"sp": sg.copy()}
    # ---- v84/v88: Arbeitslosigkeit (USA): ab 1948 echte Monatswerte, erst ab dem 8. des Folgemonats genutzt; davor grobe Jahreswerte (Lebergott), erst im Folgejahr bekannt
    urd = sahm = urrise = None; SH = {}
    try:
        um, ur_ab = ur_month(F)
        sh, a3, rise = sahm_of(um, 0.5)
        sahm = sh.reindex(idx, method="ffill").fillna(False).values.astype(bool)
        urrise = (a3 > a3.shift(1) + 0.05).reindex(idx, method="ffill").fillna(False).values.astype(bool)
        urd = um.reindex(idx, method="ffill").values
        PL["sp_o_ur"] = ((sg == 1) | ~sahm).astype(np.int8)                     # raus nur, wenn Linie UND Arbeitslosigkeit (Sahm) warnen
        for th_ in (0.3, 0.4, 0.6, 0.7):                                         # v88: Gegenprobe mit anderen Schwellen – hält die Regel, oder war 0,5 nur Glück?
            SH[th_] = sahm_of(um, th_)[0].reindex(idx, method="ffill").fillna(False).values.astype(bool)
            PL[f"sp_o_ur{int(th_ * 10)}"] = ((sg == 1) | ~SH[th_]).astype(np.int8)
        out["ur_jetzt"] = {"wert": round(float(um.iloc[-1]), 1), "sahm": bool(sh.iloc[-1]), "anstieg": round(float(rise.iloc[-1]), 2) if rise.iloc[-1] == rise.iloc[-1] else None, "ab": ur_ab,
                           "stand": str(um.index[-1].date())}
        # v88: jede Warnung einzeln – wann löste die Sahm-Regel aus, wann war sie wieder ruhig
        sw = sh.astype(int).diff().fillna(0); on_ = [d for d in sh.index[sw > 0]]; off_ = [d for d in sh.index[sw < 0]]
        out["sahm_fälle"] = [[str(d.date()), str(next((e for e in off_ if e > d), pd.NaT).date()) if any(e > d for e in off_) else None] for d in on_ if d.year >= 1930]
    except Exception as e:
        out["ur_err"] = str(e)[:100]
    # ---- Breite
    br = None
    try:
        if I is not None and len(I) > 3000:
            X = I.where(I > -0.99).astype(float); P_ = (1 + X.fillna(0)).cumprod().where(X.notna().cumsum() > 0)
            m50 = P_.rolling(50, min_periods=50).mean(); m200 = P_.rolling(200, min_periods=200).mean(); ok = m200.notna() & P_.notna()
            below = ((P_ < m50) & (P_ < m200) & ok).sum(axis=1) / ok.sum(axis=1).where(ok.sum(axis=1) >= 20)
            br = below.reindex(idx).ffill().values
    except Exception as e:
        out["br_err"] = str(e)[:100]
    if br is not None:
        H = {21: [], 63: [], 126: []}; base = {h: (s[h:] / s[:-h] - 1) for h in H}; B = {}
        for th in (0.80, 0.85, 0.88, 0.90):
            hit = np.flatnonzero((br >= th) & (np.r_[0, br[:-1]] < th)); keep = []; last = -999
            for j in hit:
                if j - last > 42 and j > 260: keep.append(j); last = j
            x = {"n": len(keep)}
            for h in H:
                v = np.array([s[j + h] / s[j] - 1 for j in keep if j + h < n])
                x[str(h)] = {"avg": round(float(v.mean()) * 100, 1), "med": round(float(np.median(v)) * 100, 1), "pos": round(float((v > 0).mean()) * 100), "worst": round(float(v.min()) * 100, 1)} if len(v) else None
            v6 = [(j, s[j + 126] / s[j] - 1) for j in keep if j + 126 < n]
            x["schlecht"] = [[str(idx[j].date()), round(float(v) * 100, 1)] for j, v in sorted(v6, key=lambda t: t[1])[:4]]
            x["fall"] = [[str(idx[j].date()), round(float(s[min(n - 1, j + 126)] / s[j] - 1) * 100, 1)] for j in keep][-6:]
            B[str(int(th * 100))] = x
        out["breite"] = {"sig": B, "alle": {str(h): round(float(base[h].mean()) * 100, 1) for h in H}, "jetzt": round(float(br[-1]) * 100) if br[-1] == br[-1] else None}
        # früherer Wiedereinstieg: draußen + Breite ≥ 88 % → wieder rein; dann mindestens 63 Tage halten, danach gilt wieder die Linie
        csd = None
        try:   # Kreditaufschlag täglich (2 Monate verzögert) und ob er gegenüber dem Vormonat gestiegen ist
            if F is not None and {"BAA", "AAA"} <= set(F.columns):
                m0 = F[["BAA", "AAA"]].dropna(); c0 = m0["BAA"] - m0["AAA"]; c0.index = c0.index + pd.offsets.MonthBegin(2)
                rising = (c0 > c0.shift(1) + 0.02); csd = rising.reindex(idx, method="ffill").fillna(False).values.astype(bool)
        except Exception:
            csd = None
        bmax20 = pd.Series(br).rolling(20, min_periods=1).max().values
        RE = {}
        for th, key, filt in ((0.85, "re85", None), (0.88, "re88", None), (0.90, "re90", None), (0.85, "re85k", "kred"), (0.85, "re85d", "dreh"), (0.85, "re85kd", "beide"), (0.85, "re85u", "ur"), (0.85, "ur_kombi", "kombi")):
            if filt in ("kred", "beide") and csd is None: continue
            if filt in ("ur", "kombi") and (urrise is None or sahm is None): continue
            st = 0; hold_until = -1; o_ = np.zeros(n, np.int8); evs = []
            for j in range(n):
                m_ = ma[j]
                if m_ == m_:
                    if filt is None: early = br[j] == br[j] and br[j] >= th
                    elif filt in ("ur", "kombi"): early = br[j] == br[j] and br[j] >= th and not urrise[j]      # v84: erst rein, wenn die Arbeitslosigkeit nicht mehr steigt
                    else:
                        turn = bmax20[j] >= th and br[j] == br[j] and br[j] <= bmax20[j] - 0.25        # Breite dreht deutlich: 25 Punkte weniger Branchen unten als vor kurzem
                        calm = not csd[j]                                                                # Kreditaufschlag steigt nicht mehr
                        early = (br[j] == br[j] and br[j] >= th and calm) if filt == "kred" else turn if filt == "dreh" else (turn and calm)
                    if st == 0 and (s[j] > m_ * 1.03 or early):
                        st = 1; hold_until = j + 63 if s[j] <= m_ * 1.03 else -1
                        if hold_until > 0: evs.append(j)
                    elif st == 1 and j > hold_until and s[j] < m_ * 0.97 and (filt != "kombi" or sahm[j]): st = 0     # v88 kombi: raus nur, wenn auch die Sahm-Regel warnt
                o_[j] = st
            PL[key] = o_
            RE[key] = [[str(idx[j].date()), round(float(s[min(n - 1, j + 126)] / s[j] - 1) * 100, 1), round(float(s[j:min(n, j + 126)].min() / s[j] - 1) * 100, 1)] for j in evs if j > 260]
        out["re_ev"] = RE
    # ---- Kreditaufschlag und Zinskurve (monatlich, verzögert)
    try:
        if F is not None and {"BAA", "AAA"} <= set(F.columns):
            m_ = F[["BAA", "AAA"]].dropna(); cs = (m_["BAA"] - m_["AAA"]); cs.index = cs.index + pd.offsets.MonthBegin(2)
            up = (cs > cs.rolling(12, min_periods=12).mean() + 0.10).astype(float)          # Aufschlag deutlich über seinem 12-Monats-Schnitt = Stress
            cup = up.reindex(idx, method="ffill").fillna(0).values.astype(bool)
            PL["kred"] = (~cup).astype(np.int8)                                              # nur Kreditaufschlag
            PL["sp_kred"] = ((sg == 1) & ~cup).astype(np.int8)                               # raus, wenn einer von beiden warnt
            PL["sp_o_kred"] = ((sg == 1) | ~cup).astype(np.int8)                             # raus nur, wenn beide warnen
            if sahm is not None: PL["sp_o_kur"] = ((sg == 1) | ~(cup | sahm)).astype(np.int8)   # v84: raus nur, wenn Linie UND (Kredit ODER Arbeitslosigkeit) warnen
            out["kred_jetzt"] = {"wert": round(float(cs.iloc[-1]), 2), "stress": bool(up.iloc[-1])}
        if F is not None and {"GS10", "TB3MS"} <= set(F.columns):
            m_ = F[["GS10", "TB3MS"]].dropna(); yc = (m_["GS10"] - m_["TB3MS"]); yc.index = yc.index + pd.offsets.MonthBegin(2)
            inv = (yc < 0).values; dts = yc.index; E = []
            pk = np.maximum.accumulate(s); ddv = s / pk - 1
            for k in range(3, len(inv)):
                if inv[k] and not inv[k - 3:k].any():
                    d0 = dts[k]; j0 = int(np.searchsorted(idx, d0))
                    if j0 < 260: continue
                    if j0 >= n - 30: E.append({"start": str(d0.date()), "offen": True}); continue
                    ke = k
                    while ke < len(inv) and inv[ke]: ke += 1
                    d1 = dts[ke] if ke < len(inv) else None
                    jj = j0; bear = None; runmax = s[j0]
                    while jj < min(n, j0 + 48 * 21):      # v80: Bärenmarkt = 20 % unter dem Hoch SEIT dem Signal
                        runmax = max(runmax, s[jj])
                        if s[jj] <= runmax * 0.80: bear = jj; break
                        jj += 1
                    e = {"start": str(d0.date()), "ende": str(d1.date()) if d1 is not None else None}
                    if bear is not None:
                        jp = j0 + int(np.argmax(s[j0:bear + 1]))
                        e["hoch"] = str(idx[jp].date()); e["mon_hoch"] = round((idx[jp] - d0).days / 30.4, 1)
                        jb = next((x for x in range(j0, bear + 1) if sg[x] == 0 and sg[x - 1] == 1), None)
                        e["mon_bruch"] = round((idx[jb] - d0).days / 30.4, 1) if jb is not None else None
                        if d1 is not None: e["mon_hoch_ende"] = round((idx[jp] - d1).days / 30.4, 1)
                        e["tief"] = round(float((s[jp:min(n, bear + 500)] / s[jp]).min() - 1) * 100)
                    else:
                        e["fehl"] = True
                    E.append(e)
            out["kurve"] = {"fälle": E, "jetzt": round(float(yc.iloc[-1]), 2), "invers": bool(yc.iloc[-1] < 0)}
            ycd = yc.reindex(idx, method="ffill").values; caut = np.zeros(n, bool); lastinv = -10 ** 9
            for j in range(n):
                if ycd[j] == ycd[j] and ycd[j] < 0: lastinv = j
                caut[j] = (j - lastinv) <= 252          # umgekehrt oder bis 12 Monate danach = Vorsicht
            st = 0; o_ = np.zeros(n, np.int8)
            for j in range(n):
                m_ = ma[j]
                if m_ == m_:
                    if st == 0 and s[j] > m_ * 1.03: st = 1
                    elif st == 1 and s[j] < m_ * (1.0 if caut[j] else 0.97): st = 0
                o_[j] = st
            PL["kurve_eng"] = o_                                                              # bei Vorsicht ohne Puffer raus
            if "kred" in PL:
                PL["kurve_kred"] = ((sg == 1) & ~(caut & (PL["kred"] == 0))).astype(np.int8)   # raus bei Linie oder (Vorsicht und Kreditstress)
    except Exception as e:
        out["fred_err"] = str(e)[:100]
    # ---- v88: wöchentliche Erstanträge (ab 1967) – schneller als die Monatszahl
    clw = None
    try:
        cl = BOT_IN.get("icsa")
        if cl is not None and len(cl) > 500:
            cw_, a4, lo4 = claims_warn(cl, 0.20); clw = cw_.reindex(idx, method="ffill").fillna(False).values.astype(bool)
            c0 = int(np.searchsorted(idx, cw_.index[60])); clw[:c0] = False
            PL["sp_o_cl"] = ((sg == 1) | ~clw).astype(np.int8)                                   # raus nur, wenn Linie UND Erstanträge warnen
            if sahm is not None: PL["sp_o_ucl"] = ((sg == 1) | ~(clw | sahm)).astype(np.int8)    # raus nur, wenn Linie UND (Sahm ODER Erstanträge) warnen
            out["cl_jetzt"] = {"wert": int(round(float(cl.dropna().iloc[-1]))), "schnitt4": int(round(float(a4.iloc[-1]))), "tief52": int(round(float(lo4.iloc[-1]))) if lo4.iloc[-1] == lo4.iloc[-1] else None,
                               "warn": bool(cw_.iloc[-1]), "ab": str(cw_.index[60].date()), "stand": str(cl.dropna().index[-1].date())}
    except Exception as e:
        out["cl_err"] = str(e)[:100]
    # ---- v88: jede Phase draußen einzeln (Arbeitslosigkeits-Regeln): raus, wieder rein, S&P in der Zeit, also was das Aussteigen gebracht hat
    def phases(p, a=260):
        q = late(p); L = []; j = a
        while j < n:
            if q[j] == 0 and (j == a or q[j - 1] == 1):
                k = j
                while k < n and q[k] == 0: k += 1
                e_ = min(k, n - 1); L.append([str(idx[j].date()), str(idx[e_].date()) if k < n else None, round(float(s[e_] / s[j] - 1) * 100, 1), round((e_ - j) / 21, 1)]); j = k
            j += 1
        return L
    out["phasen"] = {k: phases(PL[k]) for k in ("sp", "sp_o_ur", "ur_kombi", "sp_o_ucl") if k in PL}
    # ---- Vergleich aller Regeln
    a0 = 260; mid = (a0 + n - 1) // 2; per = {"all": (a0, n - 1), "h1": (a0, mid), "h2": (mid, n - 1)}
    out["per"] = {}
    for pk_, (a, b) in per.items():
        x = {"from": str(idx[a].year), "to": str(idx[b].year), "hold": {"1": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a, b, tax=False), "s": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a, b, tax=True)}}
        for k, p in PL.items(): x[k] = ev(p, a, b)
        out["per"][pk_] = x
    try:   # v84: dieselben Regeln nur ab 1948 (echte Arbeitslosenzahlen) – Hauptergebnis für die Arbeitslosigkeits-Regeln
        a48 = int(np.searchsorted(idx, pd.Timestamp("1948-03-01")))
        if a48 > 260:
            x = {"from": str(idx[a48].year), "to": str(idx[n - 1].year), "hold": {"1": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a48, n - 1, tax=False), "s": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a48, n - 1, tax=True)}}
            for k, p in PL.items(): x[k] = ev(p, a48, n - 1)
            out["per"]["p48"] = x
    except Exception as e:
        out["p48_err"] = str(e)[:100]
    try:   # v88: ab 1967 (Erstanträge vorhanden)
        a67 = int(np.searchsorted(idx, pd.Timestamp("1968-01-02")))
        if clw is not None and a67 > 260:
            x = {"from": str(idx[a67].year), "to": str(idx[n - 1].year), "hold": {"1": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a67, n - 1, tax=False), "s": lev_sim(R, r_f, np.ones(n, np.int8), yrs, a67, n - 1, tax=True)}}
            for k, p in PL.items(): x[k] = ev(p, a67, n - 1)
            out["per"]["p67"] = x
    except Exception as e:
        out["p67_err"] = str(e)[:100]
    out["jetzt"] = {k: bool(p[-1]) for k, p in PL.items()}
    return out


# ------------------------------------------------------------------ v88: Ideen aus Toms Screenshots – Saisonalität, Fibonacci, Qualität, Quartalszahlen
X88 = {}
MON_N = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]


def _cagr_dd(eq, yrs):
    eq = np.asarray(eq, float); pk = np.maximum.accumulate(eq)
    return round(float((eq[-1] / eq[0]) ** (1 / max(yrs, 0.1)) - 1) * 100, 1), round(float((eq / pk - 1).min()) * 100, 1)


def season_test():
    """Saisonalität am S&P 500 (mit Dividenden, ab 1928) und Nasdaq 100 (ab 1985): Monate, Wochentage, „Sell in May“, Monatswechsel."""
    sx = BOT_IN.get("spx"); rfd = BOT_IN.get("rfd"); nd = BOT_IN.get("ndx")
    if sx is None or rfd is None or len(sx) < 5000: return {"err": "keine langen S&P-Tageskurse"}
    idx = sx.index; s = sx.values.astype(float); n = len(s); r_f = pd.Series(rfd, index=idx).ffill().fillna(0).values
    dy = np.zeros(n)
    try:
        if SHDF is not None and "d" in SHDF:
            y = (SHDF["d"] / SHDF["p"]).dropna(); y.index = y.index + pd.offsets.MonthEnd(0); dy = np.nan_to_num(y.reindex(idx, method="ffill").values / 252, nan=0.0)
    except Exception:
        pass
    out = {"von": str(idx[0].date()), "bis": str(idx[-1].date())}
    def one(r, ix, rf):
        o = {}
        mo = pd.Series(1 + r, index=ix).groupby([ix.year, ix.month]).prod() - 1
        M = {}
        for m in range(1, 13):
            v = mo[mo.index.get_level_values(1) == m].values
            M[MON_N[m - 1]] = {"avg": round(float(v.mean()) * 100, 2), "med": round(float(np.median(v)) * 100, 2), "pos": round(float((v > 0).mean()) * 100), "n": int(len(v))}
        o["monate"] = M
        # erste und zweite Hälfte getrennt – ein echter Effekt sollte in beiden auftauchen
        yrs_ = mo.index.get_level_values(0); mid = int(np.median(np.unique(yrs_)))
        o["monate_h"] = {MON_N[m - 1]: [round(float(mo[(mo.index.get_level_values(1) == m) & (yrs_ < mid)].mean()) * 100, 2), round(float(mo[(mo.index.get_level_values(1) == m) & (yrs_ >= mid)].mean()) * 100, 2)] for m in range(1, 13)}
        o["mitte"] = mid
        wd = np.array([d.weekday() for d in ix]); W = {}
        for k, nm in enumerate(["Mo", "Di", "Mi", "Do", "Fr"]):
            v = r[wd == k]; W[nm] = {"avg": round(float(v.mean()) * 100, 3), "pos": round(float((v > 0).mean()) * 100), "n": int(len(v))}
        o["tage"] = W
        # Regeln (Handel am Folgetag, 0,1 % je Wechsel) gegen Halten
        mm = np.array([d.month for d in ix]); nxt = np.r_[mm[1:], mm[-1]]
        lastday = mm != nxt; pos_in_m = np.zeros(len(ix), int); c = 0
        for j in range(len(ix)):
            c = 1 if j == 0 or mm[j] != mm[j - 1] else c + 1; pos_in_m[j] = c
        sp_ = np.r_[s[0], s] if False else None
        rules = {"halten": np.ones(len(ix), bool),
                 "sell_in_may": np.isin(mm, [11, 12, 1, 2, 3, 4]),                       # Nov–Apr investiert, Mai–Okt Tagesgeld
                 "monatswechsel": lastday | (pos_in_m <= 3),                               # letzter + erste 3 Handelstage des Monats
                 "ohne_sep": mm != 9}                                                     # nur der schwächste Monat (September) draußen
        yrs = len(ix) / 252; R = {}
        for k, inv in rules.items():
            inv_ = np.r_[inv[0], inv[:-1]]; sw = np.r_[0, np.abs(np.diff(inv_.astype(int)))]
            d = np.where(inv_, r, rf) - sw * 0.001; eq = np.cumprod(1 + d)
            h = len(ix) // 2; c1, dd1 = _cagr_dd(eq[:h + 1], h / 252); c2, dd2 = _cagr_dd(eq[h:] / eq[h], (len(ix) - h) / 252)
            cg, dd = _cagr_dd(eq, yrs); R[k] = {"cagr": cg, "dd": dd, "h1": c1, "h2": c2, "inv": round(float(inv_.mean()) * 100), "swy": round(float(sw.sum()) / yrs, 1)}
        o["regeln"] = R; o["h_bis"] = str(ix[len(ix) // 2].year)
        return o
    rs = np.r_[0.0, s[1:] / s[:-1] - 1] + dy
    out["sp"] = one(rs[1:], idx[1:], r_f[1:])
    if nd is not None and len(nd) > 2000:
        q = nd.dropna().astype(float); rq = (q / q.shift(1) - 1).dropna(); rfq = pd.Series(r_f, index=idx).reindex(rq.index, method="ffill").fillna(0).values
        out["nq"] = one(rq.values, rq.index, rfq); out["nq"]["von"] = str(rq.index[0].date())
    return out


FIB_L = [0.236, 0.382, 0.5, 0.618, 0.786]          # Fibonacci-Stufen
CTL_L = [0.30, 0.45, 0.55, 0.70]                   # Gegenprobe: beliebige andere Stufen


def fibo_trades(c, lv, up=0.20, look=126, cost=0.001, maxd=60):
    """Nach einem klaren Anstieg (neues 6-Monats-Hoch, mind. +20 % vom Tief davor) auf den Rücksetzer zur Stufe lv warten.
    Einstieg am Tag nach der ersten Drehung (Schlusskurs höher als am Vortag) im Bereich der Stufe, solange das Tief hält.
    Ausstieg: altes Hoch erreicht (Ziel), Tief unterschritten (Stopp) oder nach 60 Tagen. 0,1 % Kosten je Kauf und Verkauf."""
    c = np.asarray(c, float); n = len(c); T = []; j = look
    H = L = None; touched = False
    while j < n - 2:
        x = c[j]
        if not (x > 0): j += 1; continue
        w = c[j - look:j]; w = w[w > 0]
        if len(w) > look // 2 and x >= w.max():                          # neues 6-Monats-Hoch
            lo = w.min()
            if x / lo - 1 >= up: H, L, touched = x, lo, False
            else: H = None
            j += 1; continue
        if H is None: j += 1; continue
        lvl = H - lv * (H - L)
        if x <= L: H = None; j += 1; continue                            # Tief gebrochen – Bewegung vorbei
        if not touched and x <= lvl: touched = True
        if touched and x > c[j - 1] and x <= lvl * 1.03:                  # Drehung nahe der Stufe
            e = c[j + 1]; k = j + 1
            while k < min(n - 1, j + 1 + maxd):
                k += 1
                if c[k] >= H or c[k] <= L: break
            if e > 0 and c[k] > 0: T.append((c[k] / e - 1 - 2 * cost, k - j - 1))
            H = None; j = k + 1; continue
        if touched and x > lvl * 1.03: touched = False if x > lvl * 1.08 else touched
        j += 1
    return T


def fibo_stats(series_list, levels):
    """series_list: Liste von Kursreihen. Je Stufe: Zahl der Trades, Ø Ergebnis, Trefferquote, Ø Tage, Vorsprung vor Halten in derselben Zeit."""
    drift = []
    for c in series_list:
        c = np.asarray(c, float); c = c[c > 0]
        if len(c) > 300: drift.append(np.log(c[-1] / c[0]) / len(c))
    dr = float(np.mean(drift)) if drift else 0.0
    out = {}
    for lv in levels:
        T = [t for c in series_list for t in fibo_trades(c, lv)]
        if not T: out[str(lv)] = {"n": 0}; continue
        r = np.array([t[0] for t in T]); d = np.array([t[1] for t in T], float)
        out[str(lv)] = {"n": len(T), "avg": round(float(r.mean()) * 100, 2), "hit": round(float((r > 0).mean()) * 100), "tage": round(float(d.mean()), 1),
                        "vorsprung": round(float(r.mean() - (np.exp(dr * d.mean()) - 1)) * 100, 2)}
    return out


def fibo_test(P=None, syms=()):
    out = {}
    sx = BOT_IN.get("spx"); nd = BOT_IN.get("ndx")
    try:
        if sx is not None and len(sx) > 5000:
            out["sp"] = {"fib": fibo_stats([sx.values], FIB_L), "ctl": fibo_stats([sx.values], CTL_L), "von": str(sx.index[0].year)}
        if nd is not None and len(nd) > 2000:
            out["nq"] = {"fib": fibo_stats([nd.dropna().values], FIB_L), "ctl": fibo_stats([nd.dropna().values], CTL_L), "von": str(nd.dropna().index[0].year)}
        if P is not None and syms:
            L = [P[k][np.isfinite(P[k])] for k in syms if k in P and np.isfinite(P[k]).sum() > 800]
            out["aktien"] = {"fib": fibo_stats(L, FIB_L), "ctl": fibo_stats(L, CTL_L), "n": len(L)}
    except Exception as e:
        out["err"] = str(e)[:120]
    return out


def qual_test(cal, calD, P, VS, F, syms):
    """Qualitäts- und Bewertungs-Filter (Punkt für Punkt, nur was am jeweiligen Tag veröffentlicht war). Einmal im Monat die 10 besten, gleich gewichtet, 0,1 % Kosten.
    Achtung: Die Liste besteht aus heutigen Werten – Firmen, die zwischendurch pleitegingen oder aus dem Index flogen, fehlen (Überlebens-Verzerrung)."""
    n = len(cal); ks = [k for k in syms if k in VS and k in P]
    if len(ks) < 30: return {"err": f"zu wenige Aktien mit Kennzahlen ({len(ks)})"}
    def on_cal(k, a):
        t = VS[k]["t"]; ix = np.searchsorted(t, calD, side="right") - 1
        return np.where(ix >= 0, np.asarray(a, float)[np.clip(ix, 0, None)], np.nan)
    G = {}
    for k in ks:
        v = VS[k]
        try:
            dps = np.full(len(v["t"]), np.nan)
            if F.get(k, {}).get("dps"): dps = asof(F[k]["dps"], v["t"])[0]
            with np.errstate(divide="ignore", invalid="ignore"):
                G[k] = {"ni": on_cal(k, v["ni"]), "debt": on_cal(k, np.asarray(v["li"], float) / np.where(np.asarray(v["assets"], float) > 0, v["assets"], np.nan)),
                        "gr": on_cal(k, np.asarray(v["rev"], float) / np.asarray(v["rev_old"], float) - 1), "mar": on_cal(k, np.asarray(v["ni"], float) / np.asarray(v["rev"], float)),
                        "pe": on_cal(k, v["pe"]), "pay": on_cal(k, dps / np.asarray(v["eps"], float)), "dps": on_cal(k, dps), "conv": on_cal(k, v["conv"])}
        except Exception:
            pass
    ks = list(G); sec = {k: (SECT.get(k) or SECX.get(k) or "x") for k in ks}
    me = [j for j in range(1, n) if cal[j].month != cal[j - 1].month]
    def rank(v, hi_good):
        v = np.asarray(v, float); ok = np.isfinite(v); r = np.full(len(v), np.nan)
        if ok.sum() < 5: return r
        o = np.argsort(np.argsort(np.where(ok, v if hi_good else -v, -np.inf))); r[ok] = o[ok] / max(1, ok.sum() - 1); return r
    picks = {"qual": [], "qualval": [], "val": [], "div": [], "alle": []}
    for j in me:
        el = [k for k in ks if G[k]["ni"][j] > 0 and np.isfinite(P[k][j]) and P[k][j] > 0]
        if len(el) < 20:
            for x in picks.values(): x.append([])
            continue
        A = lambda f: np.array([G[k][f][j] for k in el], float)
        pe = A("pe"); per = np.full(len(el), np.nan)
        for sc in set(sec[k] for k in el):          # KGV im Vergleich zum Median der eigenen Branche
            m_ = np.array([sec[k] == sc for k in el]) & (pe > 0)
            if m_.sum() >= 3: per[m_] = pe[m_] / np.median(pe[m_])
        q = np.nanmean(np.vstack([rank(A("debt"), False), rank(A("gr"), True), rank(A("mar"), True)]), axis=0)
        v = rank(per, False); qv = np.nanmean(np.vstack([q, v]), axis=0)
        top = lambda sc: [el[i] for i in np.argsort(-np.nan_to_num(sc, nan=-1))[:10] if np.isfinite(sc[i])]
        picks["qual"].append(top(q)); picks["qualval"].append(top(qv)); picks["val"].append(top(-np.where(np.isfinite(per), per, np.nan)))
        with np.errstate(divide="ignore", invalid="ignore"):
            yld = A("dps") / (np.array([P[k][j] for k in el]) / np.where(np.isfinite(A("conv")) & (A("conv") > 0), A("conv"), 1))
        okd = (A("pay") > 0) & (A("pay") <= 0.7) & (yld > 0) & (A("debt") <= 0.9)
        picks["div"].append(top(np.where(okd, yld, np.nan))); picks["alle"].append(el)
    out = {"n": len(ks), "von": str(cal[me[0]].date()) if me else None}
    for nm, L in picks.items():
        eq = [1.0]; prev = set()
        for i, j in enumerate(me[:-1]):
            j2 = me[i + 1]; sel = L[i]
            if not sel: eq.append(eq[-1]); prev = set(); continue
            rr = [P[k][j2] / P[k][j] - 1 for k in sel if P[k][j] > 0 and np.isfinite(P[k][j2])]
            turn = len(set(sel) ^ prev) / max(1, 2 * len(sel)) if nm != "alle" else 0
            eq.append(eq[-1] * (1 + (np.mean(rr) if rr else 0) - 2 * 0.001 * turn)); prev = set(sel)
        eq = np.array(eq); yrs = len(eq) / 12; h = len(eq) // 2
        cg, dd = _cagr_dd(eq, yrs)
        out[nm] = {"cagr": cg, "dd": dd, "h1": _cagr_dd(eq[:h + 1], h / 12)[0], "h2": _cagr_dd(eq[h:] / eq[h], (len(eq) - h) / 12)[0], "jetzt": L[-1][:10] if L else []}
    if "ALLW" in P:
        a = P["ALLW"]; eq = np.array([a[j] for j in me if a[j] > 0]); out["allw"] = {"cagr": _cagr_dd(eq, len(eq) / 12)[0], "dd": _cagr_dd(eq, len(eq) / 12)[1]}
    return out


def pead_test(cal, calD, P, F, syms):
    """Kursreaktion um den Quartalsbericht. Überraschung = Gewinn je Aktie im Vergleich zum Vorjahresquartal, geteilt durch die übliche Schwankung dieser Veränderung
    (Analystenschätzungen sind nicht kostenlos). Stichtag = Einreichung bei der SEC (oft ein paar Tage nach der Pressemitteilung).
    Gemessen: die 60 Handelstage danach, minus All-World in derselben Zeit."""
    a = P.get("ALLW"); n = len(calD); EV = []
    for k in syms:
        f = F.get(k) or {}; rows = f.get("eps")
        if f.get("src") != "SEC" or not rows or k not in P: continue
        rows = sorted(rows, key=lambda x: x[2]); px = P[k]; d = []
        for i in range(1, len(rows)):
            a0, v0, e0 = rows[i - 1]; a1, v1, e1 = rows[i]
            if 70 <= e1 - e0 <= 110: d.append((a1, v1 - v0))
        for i in range(8, len(d)):
            sd = np.std([x[1] for x in d[i - 8:i]])
            if not sd > 0: continue
            sue = d[i][1] / sd; j = int(np.searchsorted(calD, d[i][0]))
            if j < 3 or j + 62 >= n or not (px[j - 2] > 0 and px[j + 1] > 0 and px[j + 61] > 0 and a[j + 1] > 0 and a[j + 61] > 0): continue
            EV.append((sue, px[j + 1] / px[j - 2] - 1, (px[j + 61] / px[j + 1] - 1) - (a[j + 61] / a[j + 1] - 1)))
    if len(EV) < 200: return {"err": f"zu wenige Quartalsberichte mit Kursen ({len(EV)})"}
    E = np.array(EV); out = {"n": len(E)}
    def buckets(col, q=5):
        cut = np.quantile(E[:, col], np.linspace(0, 1, q + 1)); B = []
        for b in range(q):
            m = (E[:, col] >= cut[b]) & ((E[:, col] < cut[b + 1]) if b < q - 1 else True)
            B.append({"n": int(m.sum()), "nach60": round(float(E[m, 2].mean()) * 100, 2), "pos": round(float((E[m, 2] > 0).mean()) * 100), "reak": round(float(E[m, 1].mean()) * 100, 2)})
        return B
    out["sue"] = buckets(0); out["reak"] = buckets(1)
    return out


# ------------------------------------------------------------------ v89: Quartalszahlen kurzfristig – Kurssprung, je Aktie, gute gegen schlechte Zahlen
CIKMAP = {}


def earn_dates(syms):
    """Echte Meldetage der Quartalszahlen: SEC-Pflichtmeldung 8-K mit Punkt 2.02 („Results of Operations“), samt Uhrzeit.
    Nach 16 Uhr New York → Reaktion am nächsten Handelstag (Kurslücke zur Eröffnung), vor 9:30 Uhr → am selben Tag. Zwischenspeicher: data/earn.json."""
    old = prev_site("earn.json") or {}; out = {}
    if OFFLINE:
        rng = np.random.default_rng(89)
        for k in syms:
            d0 = dt.date(2010, 2, 1) + dt.timedelta(days=int(rng.integers(0, 30))); L = []
            while d0 < dt.date(2026, 12, 1): L.append([str(d0), "16:05" if rng.random() < 0.7 else "07:30"]); d0 += dt.timedelta(days=91)
            out[k] = L
        return out
    if not CIKMAP:     # v91: ab dem 2. Lauf des Tages kommen die Kennzahlen aus dem Speicher – die Firmenliste der SEC dann hier holen
        try:
            CIKMAP.update({v["ticker"].upper(): int(v["cik_str"]) for v in (sec_get("https://www.sec.gov/files/company_tickers.json") or {}).values()})
        except Exception as e:
            diag("sec", f"Firmenliste für Meldetage: {str(e)[:80]}")
        log(f"Meldetage: SEC-Firmenliste nachgeladen ({len(CIKMAP)} Firmen)")
    for k in syms:
        cik = CIKMAP.get(k.upper()) or CIKMAP.get(k.upper().replace("-", "."))
        if not cik:
            if old.get(k): out[k] = old[k]     # v91: bekannte Meldetage nie verlieren
            continue
        have = {tuple(x) for x in (old.get(k) or [])}
        try:
            j = sec_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}
            pages = [j.get("filings", {}).get("recent", {})]
            if not have:     # erster Lauf: auch ältere Seiten holen
                for fl in (j.get("filings", {}).get("files") or [])[:6]:
                    x = sec_get(f"https://data.sec.gov/submissions/{fl['name']}")
                    if x: pages.append(x)
            for R in pages:
                F_, D_, I_, A_ = R.get("form", []), R.get("filingDate", []), R.get("items", []), R.get("acceptanceDateTime", [])
                for i in range(len(F_)):
                    if str(F_[i]).startswith("8-K") and "2.02" in str(I_[i] if i < len(I_) else ""):
                        tm = str(A_[i])[11:16] if i < len(A_) else ""
                        have.add((str(D_[i]), tm))
        except Exception as e:
            diag("sec", f"{k} Meldetage: {str(e)[:80]}")
        if have: out[k] = sorted([list(x) for x in have])
    log(f"Meldetage: {len(out)} von {len(syms)} US-Aktien")
    try:
        with open("site/data/earn.json", "w") as f: json.dump(out, f, separators=(",", ":"))
    except Exception:
        pass
    return out


EARN_ED = {}     # v90: Meldetage dieses Laufs – auch für das Papierdepot


def earn_test(calD, P, F, syms):
    ED = earn_dates(syms); EARN_ED.clear(); EARN_ED.update(ED); a = np.asarray(P.get("ALLW"), float); n = len(calD); EV = []
    cal = pd.to_datetime(np.asarray(calD, dtype="int64") * 86400, unit="s").normalize()
    for k in syms:
        if k not in YX or k not in ED: continue
        df = YX[k][0]
        try:
            f_ = (df["adj"] / df["c"]).values
            d = pd.DataFrame({"o": df["o"].values * f_, "c": df["adj"].values}, index=df.index); d = d[~d.index.duplicated(keep="last")]
        except Exception:
            continue
        idx = d.index.tz_localize(None).normalize() if getattr(d.index, "tz", None) is not None else d.index.normalize()
        o, c = d["o"].values.astype(float), d["c"].values.astype(float); m = len(c)
        if m < 300: continue
        lr = np.r_[np.nan, np.abs(np.log(c[1:] / c[:-1]))]
        eps = sorted((F.get(k) or {}).get("eps") or [], key=lambda x: x[2]); rev = sorted((F.get(k) or {}).get("rev") or [], key=lambda x: x[2])
        def chg(rows, day):     # Gewinn bzw. Umsatz der zuletzt gemeldeten 12 Monate gegenüber dem Quartal davor = Quartal gegen Vorjahresquartal
            L = [r for r in rows if r[2] <= day - 5 and day - r[2] <= 75]
            if not L: return None
            e = L[-1]; p = [r for r in rows if 70 <= e[2] - r[2] <= 110]
            return None if not p else (e[1] - p[-1][1])
        for ds, tm in ED[k]:
            try:
                dd = pd.Timestamp(ds); hh = int(tm[:2]) if tm[:2].isdigit() else 16
            except Exception:
                continue
            j = int(np.searchsorted(idx, dd))
            if j >= m: continue
            if hh >= 16 and j < m and idx[j] == dd: j += 1          # nach Börsenschluss gemeldet → Reaktion am nächsten Tag
            if j < 25 or j + 21 >= m or not (c[j - 1] > 0 and o[j] > 0 and c[j] > 0): continue
            day = int(dd.timestamp() // 86400); ge, gr = chg(eps, day), chg(rev, day)
            EV.append({"k": k, "t": str(idx[j].date()), "gap": o[j] / c[j - 1] - 1, "oc": c[j] / o[j] - 1, "c0": c[j] / c[j - 1] - 1,
                       "o1": c[j + 1] / o[j] - 1, "o5": c[j + 4] / o[j] - 1, "c5": c[j + 4] / c[j - 1] - 1, "c20": c[j + 19] / c[j - 1] - 1,
                       "norm": float(np.nanmean(lr[max(1, j - 260):j - 5])), "ge": ge, "gr": gr, "pre": hh < 16 and hh >= 0 and tm != ""})
    if len(EV) < 200: return {"err": f"zu wenige Meldetage mit Kursen ({len(EV)})"}
    E = pd.DataFrame(EV); E = E[np.isfinite(E["gap"]) & (E["gap"].abs() < 0.6)]; mid = E["t"].sort_values().iloc[len(E) // 2]
    out = {"n": int(len(E)), "aktien": int(E["k"].nunique()), "von": str(E["t"].min()), "bis": str(E["t"].max()), "mitte": str(mid)}
    # 1) wie groß ist die Bewegung? (gegenüber normalen Tagen derselben Aktie)
    out["bewegung"] = {"abs_c0": round(float(E["c0"].abs().mean()) * 100, 2), "normal": round(float(E["norm"].mean()) * 100, 2), "abs_gap": round(float(E["gap"].abs().mean()) * 100, 2)}
    # 2) Kurssprung handeln: mitgehen bzw. dagegen, Einstieg zur Eröffnung, Kosten 0,15 % je Seite (Spread an solchen Tagen)
    cost = 0.003; R = {}
    for lo, hi, nm in ((0.02, 0.05, "2–5 %"), (0.05, 0.10, "5–10 %"), (0.10, 1.0, "über 10 %")):
        S = E[(E["gap"].abs() >= lo) & (E["gap"].abs() < hi)]
        if len(S) < 20: continue
        sg = np.sign(S["gap"].values); x = {"n": int(len(S)), "auf": int((sg > 0).sum())}
        for col, lab in (("oc", "bis Schluss"), ("o1", "1 Tag"), ("o5", "5 Tage")):
            r = sg * S[col].values; e1 = S["t"].values < mid
            x[lab] = {"mit": round(float(np.mean(r - cost)) * 100, 2), "gegen": round(float(np.mean(-r - cost)) * 100, 2), "treffer": round(float((r > cost).mean()) * 100),
                      "h1": round(float(np.mean(r[e1] - cost)) * 100, 2), "h2": round(float(np.mean(r[~e1] - cost)) * 100, 2)}
        R[nm] = x
    out["sprung"] = R
    # 3) gute gegen schlechte Zahlen (gegen Vorjahresquartal – Analystenschätzungen sind nicht kostenlos)
    G = {}
    for nm, msk in (("gut (Gewinn und Umsatz höher)", (E["ge"] > 0) & (E["gr"] > 0)), ("schlecht (Gewinn und Umsatz niedriger)", (E["ge"] < 0) & (E["gr"] < 0)),
                    ("gemischt", ((E["ge"] > 0) & (E["gr"] < 0)) | ((E["ge"] < 0) & (E["gr"] > 0))), ("unbekannt", E["ge"].isna() | E["gr"].isna())):
        S = E[msk.fillna(False)] if nm != "unbekannt" else E[msk]
        if len(S) < 20: continue
        G[nm] = {"n": int(len(S)), "hoch0": round(float((S["c0"] > 0).mean()) * 100), "c0": round(float(S["c0"].mean()) * 100, 2), "hoch5": round(float((S["c5"] > 0).mean()) * 100),
                 "c5": round(float(S["c5"].mean()) * 100, 2), "hoch20": round(float((S["c20"] > 0).mean()) * 100), "c20": round(float(S["c20"].mean()) * 100, 2)}
    out["gut_schlecht"] = G
    # 4) je Aktie: Muster in der 1. Hälfte → hält es in der 2. Hälfte?
    A = []; keep = same = 0
    for k, S in E.groupby("k"):
        if len(S) < 16: continue
        h1 = S[S["t"] < mid]; h2 = S[S["t"] >= mid]
        if len(h1) < 8 or len(h2) < 8: continue
        def tt(v):
            v = np.asarray(v, float); sd = v.std(ddof=1); return v.mean() / (sd / np.sqrt(len(v))) if sd > 0 else 0.0
        t1 = tt(h1["c5"]); m1 = float(h1["c5"].mean()); m2 = float(h2["c5"].mean())
        row = {"k": k, "n": int(len(S)), "c0": round(float(S["c0"].mean()) * 100, 2), "hoch": round(float((S["c0"] > 0).mean()) * 100), "abs": round(float(S["c0"].abs().mean()) * 100, 1),
               "norm": round(float(S["norm"].mean()) * 100, 2), "h1": round(m1 * 100, 2), "h2": round(m2 * 100, 2), "t1": round(t1, 1)}
        A.append(row)
        if abs(t1) >= 2: keep += 1; same += int(np.sign(m1) == np.sign(m2))
    A.sort(key=lambda r: -abs(r["t1"])); out["je_aktie"] = A[:25]; out["muster"] = {"aktien": len(A), "auffaellig_h1": keep, "gleich_h2": same}
    return out


# ------------------------------------------------------------------ v90: Papierdepot – Kurssprung nach Quartalszahlen (ohne Rückblick, nur Fälle ab dem Start-Tag)
#   Regel wie im Rückblick v89: Kurslücke zur Eröffnung nach der Ergebnis-Meldung über 10 % → zum Eröffnungskurs in Sprungrichtung, raus zum Schluss des 5. Handelstags
#   (Einstiegstag = Tag 1). 0,15 % Kosten je Seite, 1.000 € je Fall (ein Zehntel vom Start), Rest im Tagesgeld. Der Stand liegt in data/paper.json auf der Seite.
PAPER = {}
PAP_STR = {"gap10": "Kurssprung über 10 % – mitgehen (long und short)", "gap10l": "Kurssprung über 10 % – nur nach oben (nur long)"}
PAP_MIN, PAP_DAYS, PAP_COST, PAP_STAKE, PAP_BUDGET = 0.10, 5, 0.0015, 1000.0, 10000.0


def state_load(name, what):
    """Gespeicherter Stand (Papierdepot, Live-Mitschrift) aus dem letzten veröffentlichten Lauf. (Stand, neu): „neu“ nur, wenn die Datei sicher noch nicht existiert (404).
    Ist die Seite nur gestört, wird abgebrochen statt still bei null anzufangen – der alte Stand bleibt dann veröffentlicht."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if OFFLINE or "/" not in repo: return {}, True
    own, rp = repo.split("/", 1); err = ""
    for i in range(6):
        try:
            r = requests.get(f"https://{own.lower()}.github.io/{rp}/data/{name}", params={"t": int(time.time())}, timeout=20, headers=UA)
            if r.status_code == 404: return {}, True
            if r.status_code == 200:
                j = r.json()
                if j.get("start"): return j, False
            err = f"HTTP {r.status_code}"
        except Exception as e:
            err = str(e)[:80]
        time.sleep(5 * (i + 1))
    raise SystemExit(f"{what}: gespeicherter Stand nicht lesbar ({err}) – Lauf abgebrochen, damit er nicht verloren geht. Bitte später neu starten.")


def paper_bars(k, ny):
    """Tageskurse (Eröffnung, Schluss, um Splits und Dividenden bereinigt) – nur abgeschlossene Handelstage (New Yorker Zeit)."""
    df = YX[k][0]; f_ = (df["adj"] / df["c"]).values
    d = pd.DataFrame({"o": df["o"].values * f_, "c": df["adj"].values, "raw": df["o"].values}, index=df.index); d = d[~d.index.duplicated(keep="last")]
    d.index = d.index.tz_localize(None).normalize() if getattr(d.index, "tz", None) is not None else d.index.normalize()
    last = pd.Timestamp(ny.date()) - pd.Timedelta(days=0 if (ny.hour, ny.minute) >= (16, 15) else 1)
    return d[d.index <= last]


def paper_update(st, ED, syms, ny):
    """Neue Fälle aufnehmen und offene fortschreiben. Fertige Fälle werden nie mehr verändert. Neue Aktien zählen erst ab dem Tag, nachdem sie in die Liste kamen."""
    today = ny.date(); morgen = str(today + dt.timedelta(days=1)); neu = not st.get("start")
    st.setdefault("start", morgen); st.setdefault("seen", {}); st.setdefault("cases", [])
    for k in syms: st["seen"].setdefault(k, st["start"] if neu else morgen)
    have = {(c["k"], c["t"]): c for c in st["cases"]}
    for k in sorted(set(syms) | {c["k"] for c in st["cases"] if not c.get("x")}):
        if k not in YX: continue
        d = paper_bars(k, ny); idx = d.index; o, c = d["o"].values.astype(float), d["c"].values.astype(float); m = len(c)
        ab = max(st["start"], st["seen"].get(k, st["start"]))
        for ds, tm in (ED.get(k) or []):
            if ds < str(dt.date.fromisoformat(ab) - dt.timedelta(days=10)): continue
            dd = pd.Timestamp(ds); hh = int(tm[:2]) if tm[:2].isdigit() else 16
            j = int(np.searchsorted(idx, dd))
            if j < m and hh >= 16 and idx[j] == dd: j += 1          # Zuordnung genau wie im Rückblick (earn_test)
            if j < 1 or j >= m or str(idx[j].date()) < ab or not (c[j - 1] > 0 and o[j] > 0 and c[j] > 0): continue
            gap = o[j] / c[j - 1] - 1; t = str(idx[j].date())
            if not PAP_MIN < abs(gap) < 0.6 or (k, t) in have: continue          # ab 60 % wie im Rückblick: Datenfehler
            have[(k, t)] = x = {"k": k, "t": t, "gap": round(gap, 5), "s": 1 if gap > 0 else -1, "o": round(float(d["raw"].values[j]), 4), "p": []}; st["cases"].append(x)
        for x in st["cases"]:          # offene Fälle: Kursverlauf seit der Eröffnung, jedes Mal frisch gerechnet (Splits, Dividenden)
            if x["k"] != k or x.get("x"): continue
            j = int(np.searchsorted(idx, pd.Timestamp(x["t"])))
            if j < m and str(idx[j].date()) == x["t"] and o[j] > 0:
                x["p"] = [[str(idx[i].date()), round(c[i] / o[j] - 1, 6)] for i in range(j, min(m, j + PAP_DAYS))]
            if len(x["p"]) >= PAP_DAYS: x["x"] = x["p"][-1][0]
    for x in st["cases"]:              # Aktie wird nicht mehr gehandelt oder geladen: nach 3 Wochen zum letzten Kurs abrechnen
        if not x.get("x") and x["p"] and (today - dt.date.fromisoformat(x["p"][-1][0])).days > 21: x["x"] = max(str(today - dt.timedelta(days=1)), x["p"][-1][0]); x["alt"] = 1
    st["cases"].sort(key=lambda x: (x["t"], -abs(x["gap"]), x["k"]))
    return st


def paper_pnl(x, r):     # Ergebnis eines Falls als Anteil vom Einsatz, nach Kosten für Kauf und Verkauf
    return x["s"] * r - PAP_COST - PAP_COST * (1 + r)


def paper_run(cases, start, calD, rfd, allw):
    """Depot nachrechnen: 10.000 €, 1.000 € je Fall, Tagesgeld-Zins, Abgeltungsteuer wie bei den übrigen Strategien (Einzelaktien ohne Teilfreistellung)."""
    j0 = max(0, int(np.searchsorted(calD, dnum(start))) - 1); cash = PAP_BUDGET; op = []; yG = carry = 0.0; yr = None; pk = PAP_BUDGET; mdd = 0.0; skip = 0
    T, X = {}, {}
    for x in cases: T.setdefault(dnum(x["t"]), []).append(x)
    val = cash
    for j in range(j0 + 1, len(calD)):
        d = int(calD[j]); y = (DAY0 + dt.timedelta(days=d)).year
        if yr is not None and y != yr:
            g = yG + carry; carry = min(0.0, g); cash -= max(0.0, g - FREE) * RATE; yG = 0.0
        yr = y; cash *= 1 + rfd[j] / 100 / 252
        for x in T.get(d, []):
            if cash >= PAP_STAKE: cash -= PAP_STAKE; op.append(x)
            else: skip += 1
        for x in [x for x in op if x.get("x") and dnum(x["x"]) <= d]:
            g = PAP_STAKE * paper_pnl(x, x["p"][-1][1]); cash += PAP_STAKE + g; yG += g; op.remove(x)
        val = cash
        for x in op:
            r = [v for t, v in x["p"] if dnum(t) <= d]; val += PAP_STAKE * (1 + paper_pnl(x, r[-1] if r else 0.0))
        pk = max(pk, val); mdd = min(mdd, val / pk - 1)
    offen = sum(PAP_STAKE * paper_pnl(x, x["p"][-1][1]) for x in op if x["p"])
    net = val - max(0.0, yG + carry + offen - FREE) * RATE
    done = [paper_pnl(x, x["p"][-1][1]) for x in cases if x.get("x")]
    a0, a1 = float(allw[j0]), float(allw[-1]); aw = PAP_BUDGET * (1 - FEE) * a1 / a0 if j0 < len(calD) - 1 else PAP_BUDGET
    return {"n": len(cases), "zu": len(done), "offen": len(cases) - len(done), "treffer": round(sum(v > 0 for v in done) / len(done) * 100) if done else None,
            "avg": round(float(np.mean(done)) * 100, 2) if done else None, "skip": skip, "net": round(net, 2), "mdd": round(mdd * 100, 2),
            "allw": round(aw - max(0.0, (aw - PAP_BUDGET) * 0.7 - FREE) * RATE, 2)}


def paper_main(calD, P, rfd, syms):
    from zoneinfo import ZoneInfo
    st, neu = state_load("paper.json", "Papierdepot"); alt = json.dumps(st)
    try:
        ny = dt.datetime.now(ZoneInfo("America/New_York")); st = paper_update(st, EARN_ED, syms, ny); st["run"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        C = st["cases"]; allw = np.asarray(P["ALLW"], float)
        PAPER.update({"start": st["start"], "akt": len(syms), "melde": len(EARN_ED), "s": {k: {"nm": nm, **paper_run([x for x in C if k == "gap10" or x["s"] > 0], st["start"], calD, rfd, allw)} for k, nm in PAP_STR.items()},
                      "cases": [{"k": x["k"], "t": x["t"], "x": x.get("x"), "s": x["s"], "gap": round(x["gap"] * 100, 1), "o": x["o"], "r": round(paper_pnl(x, x["p"][-1][1]) * 100, 2) if x["p"] else None} for x in C[::-1][:200]]})
        log(f"Papierdepot: Start {st['start']}{' (neu angelegt)' if neu else ''}, {len(C)} Fälle")
    except Exception as e:      # Fehler beim Rechnen: alten Stand unverändert weitergeben
        st = json.loads(alt); PAPER.clear(); PAPER["err"] = str(e)[:120]; log(f"Papierdepot: {e}")
    if st.get("start"):
        with open("site/data/paper.json", "w") as f: json.dump(st, f, separators=(",", ":"), default=jdef)


# ------------------------------------------------------------------ v92: Live-Mitschrift – wie sich jede Strategie ab dem Stichtag wirklich schlägt
#   Jede Strategie startet am Stichtag neu mit 10.000 € nach ihren unveränderten Regeln (Kosten und Steuern wie in der Rangliste). Gespeichert wird der Stand je Tag.
#   Abgeschlossene Tage werden nie mehr geändert: neue Tage werden nur mit ihrer Tagesveränderung an den letzten festen Stand angehängt – ändern sich später
#   Kurse oder Kennzahlen im Rückblick, bleibt die Mitschrift davon unberührt. Verlauf: data/live.json. Trading-Tests laufen als bestehendes Depot weiter.
LIVE = {}
LIVE0 = "2026-12-28"
LIVE_ST = {}


def live_reg(st, key, today):
    """Start je Strategie: beim ersten Anlegen der Stichtag, bei später dazugekommenen Strategien ihr erster Tag."""
    if key not in st["keys"]: st["keys"][key] = LIVE0 if st.get("neu") else max(LIVE0, str(DAY0 + dt.timedelta(days=today)))
    return dnum(st["keys"][key])


def live_add(st, key, days, vals, today, i0=None):
    """Tage anhängen. i0 = Startindex eines frisch gestarteten Depots; None = laufende Kurve, die am Start auf 10.000 gesetzt wird."""
    s0 = dnum(st["keys"][key]); old = st["v"].get(key) or {}; L = [x for x in old.get("v", []) if x[0] < old.get("r", 0)]     # Stand vom Tag des letzten Laufs war noch vorläufig
    days = np.asarray(days); ok = lambda i: 0 <= i < len(vals) and vals[i] == vals[i] and vals[i] > 0
    if L:
        i = int(np.searchsorted(days, L[-1][0], side="right")) - 1
        if not ok(i): return
        f = L[-1][1] / vals[i]
    elif i0 is not None: i, f = i0 - 1, 1.0
    else:
        i = int(np.searchsorted(days, s0, side="right")) - 1
        if not ok(i) or days[-1] < s0: return
        L = [[s0, 10000.0]]; f = 10000.0 / vals[i]
    a = L[-1][0] if L else -1
    L = L + [[int(days[j]), round(float(vals[j] * f), 2)] for j in range(i + 1, len(vals)) if ok(j) and days[j] > a]
    if L: st["v"][key] = {"v": L, "r": today}


def live_ports(st, grp, keys, P, cal, calD, meta, rfd, today):
    for k in keys:
        try:
            key = f"{grp}:{k}"; i0 = int(np.searchsorted(calD, live_reg(st, key, today)))
            if i0 >= len(cal): continue
            r = portfolio(P, cal, meta, rfd, i0, k)
            if r is not None: live_add(st, key, calD, r["eq"], today, i0)
        except Exception as e:
            log(f"Live-Mitschrift {k}: {str(e)[:100]}")


def live_curves(st, C, today):
    for k, (d, v) in C.items():
        try:
            live_reg(st, "tr:" + k, today); live_add(st, "tr:" + k, d, v, today)
        except Exception as e:
            log(f"Live-Mitschrift {k}: {str(e)[:100]}")


def live_sum(st):
    """Kurzfassung für Rangliste und Bericht: Ergebnis seit Start und die Messlatten im selben Zeitraum."""
    V = st["v"]; g = {}
    def at(key, d):
        r = [v for t, v in (V.get(key) or {}).get("v", []) if t <= d]; return r[-1] if r else None
    for key, x in V.items():
        grp, k = key.split(":", 1); d0, d1 = x["v"][0][0], x["v"][-1][0]; h = {}
        for m in (["allw", "holdsp", "holdnq"] if grp != "tr" else [k.rsplit(":", 1)[0] + ":H"] if k.startswith("it:") else ["tt:Hx" if k == "tt:Nx" else "tt:H"]):
            a = 10000.0 if (V.get(f"{grp}:{m}") or {"v": [[None]]})["v"][0][0] == d0 else at(f"{grp}:{m}", d0); b = at(f"{grp}:{m}", d1)
            if m != k and a and b: h[m] = round((b / a - 1) * 100, 2)
        g.setdefault(grp, {})[k] = {"s": d0, "d": d1, "r": round((x["v"][-1][1] / 10000 - 1) * 100, 2), "h": h}
    return {"s0": dnum(LIVE0), "g": g}


def live_begin():
    st, neu = state_load("live.json", "Live-Mitschrift"); st.setdefault("start", LIVE0); st.setdefault("keys", {}); st.setdefault("v", {}); st["neu"] = neu
    LIVE_ST.clear(); LIVE_ST.update(st)


def live_end():
    st = LIVE_ST; st.pop("neu", None); st["run"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open("site/data/live.json", "w") as f: json.dump(st, f, separators=(",", ":"), default=jdef)
    LIVE.clear(); LIVE.update(live_sum(st)); log(f"Live-Mitschrift: {len(st['v'])} von {len(st['keys'])} Strategien mit Verlauf seit {LIVE0}")


def itest_load(base):
    # v73/v134: Ergebnis des Intraday-Tests aus dem Kursarchiv-Zweig „kurse“ (läuft im Kursarchiv-Lauf, weil nur der die Minutenkurse hat)
    try:
        import urllib.request as _u
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        if not repo: return {"err": "kein Repo"}
        with _u.urlopen(f"https://raw.githubusercontent.com/{repo}/kurse/{base}/itest.json?t={int(time.time())}", timeout=20) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        return {"err": "gestrichen (v76) – mit echten Minutenkursen nachgerechnet (QQQ, SPY 2016–2026): keine der 7 Regeln verdient Geld (−12 % bis +0,1 % p.a.), in beiden Hälften" if "404" in str(e) else str(e)[:100]}


def tv_out():
    # v57: Zusammenfassung der Trend-Varianten – Index (S&P 500, All-World) und über alle Einzelaktien (Median gegen Halten), dazu ohne die Top 10 %
    o = {"idx": TVI, "names": TV_NAMES}
    try:
        def agg(L):
            A = {}
            for sym, TR in L:
                H = TR["res"].get("h") or {}
                for k, v in TR["res"].items():
                    if k == "h": continue
                    a = A.setdefault(k, {"d_all": [], "d_h1": [], "d_h2": [], "dd": [], "py": [], "win": []})
                    for per in ("all", "h1", "h2"):
                        if v[per] and H.get(per): a["d_" + per].append(v[per][0] - H[per][0])
                    if v["all"] and H.get("all"): a["dd"].append(v["all"][1] - H["all"][1]); a["win"].append(1 if v["all"][0] > H["all"][0] else 0)
                    a["py"].append(v["py"])
            md = lambda x: round(float(np.median(x)), 2) if x else None
            return {k: {"all": md(a["d_all"]), "h1": md(a["d_h1"]), "h2": md(a["d_h2"]), "dd": md(a["dd"]), "py": md(a["py"]), "win": round(100 * sum(a["win"]) / len(a["win"])) if a["win"] else None, "n": len(a["win"])} for k, a in A.items()}
        o["stk"] = agg(TVS)
        R = sorted(TVS, key=lambda x: ((x[1]["res"].get("h") or {}).get("all") or [0])[0]); o["stk_x10"] = agg(R[:int(round(len(R) * 0.9))]); o["n"] = len(TVS)
    except Exception as e:
        log(f"Trend-Varianten Zusammenfassung: {e}")
    return o


def zt_surv():
    # v56: Überlebenden-Test – Zonen-Test noch einmal ohne die 10 % bzw. 25 % Aktien mit der besten Gesamtrendite.
    #      Bricht das Ergebnis dann stark ein, haben vor allem die heutigen Gewinner es geschönt.
    out = {}
    try:
        R = sorted(ZREC, key=lambda x: x[0])
        for lab, frac in (("x10", 0.10), ("x25", 0.25)):
            keep = R[:max(1, int(round(len(R) * (1 - frac))))]; A = {}
            for _, Z in keep:
                for k, L in Z.items():
                    a = A.setdefault(k, {"x1": [], "x3": []})
                    for e in L:
                        if e[1] is not None: a["x1"].append(e[2])
                        if e[3] is not None: a["x3"].append(e[4])
            out[lab] = {k: {"n1": len(v["x1"]), "n3": len(v["x3"]), "x1": round(float(np.mean(v["x1"])), 1) if v["x1"] else None, "x3": round(float(np.mean(v["x3"])), 1) if v["x3"] else None,
                            "m1": round(float(np.median(v["x1"])), 1) if v["x1"] else None, "m3": round(float(np.median(v["x3"])), 1) if v["x3"] else None,
                            "w1": round(sum(1 for x in v["x1"] if (x > 0) == (k[1] == "b")) / len(v["x1"]) * 100) if v["x1"] else None,
                            "w3": round(sum(1 for x in v["x3"] if (x > 0) == (k[1] == "b")) / len(v["x3"]) * 100) if v["x3"] else None} for k, v in A.items()}
        out["n"] = len(R)
    except Exception as e:
        log(f"Überlebenden-Test: {e}")
    return out


def notify_cfg():
    try:
        with open("notify.json", encoding="utf-8") as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except Exception:
        return {}


def notify_on(typ, cfg=None):
    cfg = notify_cfg() if cfg is None else cfg
    t = cfg.get("t") or {}
    return bool(t.get(typ, NDEF.get(typ, 1)))


def notify_hash(sym):
    """Depot-/Favoriten-Kürzel stehen in notify.json nur als Prüfsumme (Schlüssel = Secret VAPID_PRIVATE) – das öffentliche Repo verrät die Werte nicht."""
    import hmac, hashlib
    key = os.environ.get("VAPID_PRIVATE", "").strip()
    if not key:
        return None
    return hmac.new(key.encode(), sym.encode(), hashlib.sha256).hexdigest()[:16]


def push_send(msgs, title):
    cfg = notify_cfg(); key = os.environ.get("VAPID_PRIVATE", "").strip(); subs = [s for s in (cfg.get("subs") or []) if isinstance(s, dict) and s.get("endpoint")]
    if not msgs:
        return "App: nichts zu senden"
    if not cfg.get("push", 1):
        return "App: aus (Schalter)"
    if not key or not subs:
        return "App: nicht eingerichtet (" + ("kein Secret VAPID_PRIVATE" if not key else "kein Handy angemeldet") + ")"
    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pywebpush"], check=False)
        from pywebpush import webpush, WebPushException
    from py_vapid import Vapid
    vk = None
    for mk in (lambda: Vapid.from_raw(key.encode()), lambda: Vapid.from_string(key)):   # Schlüssel aus der App: 32 Byte, base64url
        try:
            vk = mk(); break
        except Exception:
            pass
    if vk is None:
        vk = key
    own = (os.environ.get("GITHUB_REPOSITORY", "tomhaecker/x").split("/")[0] or "tomhaecker").lower()
    rp = os.environ.get("GITHUB_REPOSITORY", "/").split("/", 1)[1]
    url = f"https://{own}.github.io/{rp}/"
    sent, err = 0, ""
    for m in msgs[:8]:
        for s in subs:
            try:
                webpush(s, json.dumps({"title": title, "body": m[:600], "url": url, "tag": m[:40]}), vapid_private_key=vk, vapid_claims={"sub": f"https://{own}.github.io"}, ttl=86400)
                sent += 1
            except Exception as e:
                err = str(e)[:100]
    return f"App: {sent} Meldung(en) gesendet" + (f" · Fehler: {err}" if err else "")


class TG:
    def __init__(self, outdir):
        self.tok = os.environ.get("TELEGRAM_TOKEN", "").strip(); self.outdir = outdir; self.cfg = notify_cfg()
        self.pushable = bool(os.environ.get("VAPID_PRIVATE", "").strip() and self.cfg.get("subs") and self.cfg.get("push", 1))
        self.st = (_tg_prev("tg.json") or {}) if (self.tok or self.pushable) else {}
        self.chat = os.environ.get("TELEGRAM_CHAT", "").strip() or self.st.get("chat")
        self.msgs = []; self.info = "aus (kein Secret TELEGRAM_TOKEN und keine App-Meldungen)" if not (self.tok or self.pushable) else ""

    def on(self):
        return bool(self.tok or self.pushable)

    def _api(self, m, **p):
        r = requests.post(f"https://api.telegram.org/bot{self.tok}/{m}", data=p, timeout=20)
        return r.json()

    def find_chat(self):
        if self.chat:
            return True
        try:
            j = self._api("getUpdates")
            for u in reversed(j.get("result") or []):
                c = ((u.get("message") or u.get("my_chat_member") or {}).get("chat") or {}).get("id")
                if c:
                    self.chat = str(c); self.st["chat"] = self.chat; return True
            self.info = "Chat unbekannt – im Telegram-Bot einmal „Start“ tippen oder ihm „hallo“ schreiben"
        except Exception as e:
            self.info = f"getUpdates: {str(e)[:80]}"
        return False

    def once(self, key, text, typ="misc"):
        """Meldung nur einmal je Schlüssel (z. B. Signal + Datum) senden – und nur, wenn die Meldungsart in der App eingeschaltet ist."""
        seen = self.st.setdefault("seen", [])
        if key in seen:
            return
        if not notify_on(typ, self.cfg):
            seen.append(key); del seen[:-300]; return
        seen.append(key); del seen[:-300]; self.msgs.append(text)

    def flush(self, title, samples=()):
        if not self.on():
            return self.info
        if self.tok and not self.find_chat() and not self.pushable:
            return self.info
        if self.st.get("ver") != APP_VERSION and not notify_on("ver", self.cfg):
            self.st["ver"] = APP_VERSION
        if self.st.get("ver") != APP_VERSION:          # neue Version online → Bestätigung mit Mustern (wird erst nach dem Veröffentlichen gesendet)
            self.msgs.insert(0, f"✅ Update fertig: {title} Version {APP_VERSION} ist online." + ("" if self.st.get("hello") else "\nSo sehen die Meldungen aus (Beispiele, keine echten Signale):\n\n" + "\n\n".join(samples)))
            self.st["ver"] = APP_VERSION; self.st["hello"] = 1
        # nicht sofort senden: erst der letzte Schritt der Steuerdatei schickt die Meldungen, wenn alles veröffentlicht ist
        try:
            with open("tg_out.json", "w", encoding="utf-8") as f:
                json.dump({"chat": self.chat, "msgs": self.msgs[:8]}, f, ensure_ascii=False)
        except Exception:
            pass
        try:
            os.makedirs(os.path.join(self.outdir, "data"), exist_ok=True)
            with open(os.path.join(self.outdir, "data", "tg.json"), "w") as f:
                json.dump(self.st, f)
        except Exception:
            pass
        return f"{len(self.msgs)} Meldung(en) vorbereitet – Versand nach dem Veröffentlichen"
        self.msgs = []
        sent = 0
        for m in self.msgs[:8]:
            try:
                j = self._api("sendMessage", chat_id=self.chat, text=m, disable_web_page_preview="true")
                sent += 1 if j.get("ok") else 0
                if not j.get("ok"):
                    self.info = f"Telegram: {str(j.get('description'))[:80]}"
            except Exception as e:
                self.info = f"Telegram: {str(e)[:80]}"
        try:
            os.makedirs(os.path.join(self.outdir, "data"), exist_ok=True)
            with open(os.path.join(self.outdir, "data", "tg.json"), "w") as f:
                json.dump(self.st, f)
        except Exception:
            pass
        return self.info or f"{sent} Meldung(en) gesendet"


ZNEW = []
BARO_G = {}
DEPS = set()   # v42: Kürzel aus dem Depot (Depot-Werte + Wunschliste); genauer über die Prüfsummen der App in notify.json
ZBT = {}   # v23: Rückblick alte gegen neue Kauf-Regel über alle Aktien
TT5 = {}   # v59: Turtle-Test
PA = {}    # v60: Price-Action-Test
KQ = {}    # v58: Ausbruchs-Test
TVI = {}   # v57: Trend-Varianten Index (spx, aw)
TVS = []   # v57: Trend-Varianten je Einzelaktie
ZREC = []  # v56: je Aktie (Jahresrendite gesamt, Signale je Variante) – für den Überlebenden-Test
ZT = {}    # v53: Zonen-Test – alle Eintritte je Methode (n = neu mit Wachstum, o = alt nur KGV) und Seite (b/s): Rendite, gegen All-World


ASAMPLES = ("🟢 Apple (AAPL) ist in die Kaufzone gelaufen: 150,00 € (KGV 22,5) · Qualität ok",
            "🔴 Nvidia (NVDA) ist in die Verkaufszone gelaufen (teuer bewertet), KGV 60,1.",
            "🔴 Welt-ETF unter der 10-Monats-Linie – Crash-Schutz-Regel: verkaufen bzw. absichern.",
            "📊 Wochenbericht Aktien (am Wochenende): beste Strategie, Vergleich mit All-World und Aktien in der Kaufzone.")



# ------------------------------------------------------------------ v71: Altersvorsorgedepot – „Drei Stufen“ live (Regel aus dem Sparplan-Test v70)
#   Monatsende: S&P 500 unter seiner 10-Monats-Linie → Geldmarkt. Sonst Nasdaq 100 über seiner Linie → Nasdaq-100-ETF, sonst Welt-ETF.
#   Entscheidend ist nur der Schluss am letzten Handelstag des Monats; der Stand im laufenden Monat ist vorläufig.
AVD = {}


def avd_signal():
    sx = BOT_IN.get("spx"); nd = BOT_IN.get("ndx")
    if nd is None:
        try:
            nd = yahoo_long("^NDX", 496000000) if not OFFLINE else None
            if nd is not None: BOT_IN["ndx"] = nd
        except Exception as e:
            log(f"Altersvorsorge Nasdaq: {e}")
    if sx is None or nd is None or len(nd) < 300: return {"err": "keine Kurse"}
    idx = sx.index[sx.index >= nd.index[0]]; s = sx.reindex(idx).ffill().values.astype(float); q = nd.reindex(idx).ffill().values.astype(float); n = len(idx)
    me = [j for j in range(n - 1) if idx[j + 1].month != idx[j].month]
    if len(me) < 12: return {"err": "zu wenig Monate"}
    def line(px, k):         # 10-Monats-Linie am Monatsende me[k]
        return float(np.mean(px[me][k - 9:k + 1]))
    def stage(k):
        if s[me[k]] <= line(s, k): return "cash"
        return "nq" if q[me[k]] > line(q, k) else "w"
    hist = [(str(idx[me[k]].date()), stage(k)) for k in range(max(9, len(me) - 36), len(me))]
    cur = hist[-1][1]; since = hist[-1][0]
    for d_, st_ in reversed(hist):
        if st_ != cur: break
        since = d_
    k = len(me) - 1
    live = lambda px: (float(px[-1]) / ((float(np.sum(px[me][k - 8:k + 1])) + float(px[-1])) / 10) - 1) * 100 if idx[-1] > idx[me[-1]] else None
    nxt = (pd.Timestamp(dt.date.today()) + pd.offsets.BMonthEnd(0)).date()
    out = {"stage": cur, "since": since, "asof": str(idx[me[-1]].date()), "check": str(nxt),
           "sp": {"pct": round((s[me[k]] / line(s, k) - 1) * 100, 1), "live": None if live(s) is None else round(live(s), 1)},
           "nq": {"pct": round((q[me[k]] / line(q, k) - 1) * 100, 1), "live": None if live(q) is None else round(live(q), 1)},
           "hist": hist[-24:], "last": str(idx[-1].date())}
    # v82: weitere wählbare Regeln fürs Altersvorsorgedepot – täglich geprüft (S&P-Linie ±3 %, gehandelt am nächsten Tag)
    alt = {"drei": {"stage": cur, "since": since, "hist": hist[-24:], "ev": hist[-24:], "daily": 0}}
    try:
        ma = pd.Series(s).rolling(200, min_periods=200).mean().values; st = np.zeros(n, np.int8); c_ = 0
        for j in range(n):
            if ma[j] == ma[j]:
                if c_ == 0 and s[j] > ma[j] * 1.03: c_ = 1
                elif c_ == 1 and s[j] < ma[j] * 0.97: c_ = 0
            st[j] = c_
        F_ = BOT_IN.get("fredm"); stress = np.zeros(n, bool); kred = None
        if F_ is not None and {"BAA", "AAA"} <= set(F_.columns):
            m_ = F_[["BAA", "AAA"]].dropna(); cs = m_["BAA"] - m_["AAA"]; cs.index = cs.index + pd.offsets.MonthBegin(2)
            thr = cs.rolling(12, min_periods=12).mean() + 0.10
            stress = (cs > thr).reindex(pd.DatetimeIndex(idx), method="ffill").fillna(False).values.astype(bool)
            kred = {"jetzt": round(float(cs.iloc[-1]), 2), "grenze": round(float(thr.iloc[-1]), 2) if thr.iloc[-1] == thr.iloc[-1] else None, "stress": bool(stress[-1])}
        lin = {"pct": round((s[-1] / ma[-1] - 1) * 100, 1) if ma[-1] == ma[-1] else None}
        for key, ok in (("zwei", st == 1), ("zweik", (st == 1) | ~stress)):
            if key == "zweik" and kred is None: continue
            stg = np.where(ok, 1, 0)
            ev = []; prev = None
            for j in range(n):
                v = "nq" if stg[j] else "cash"
                if v != prev: ev.append((str(idx[j].date()), v)); prev = v
            hm = [(str(idx[me[k_]].date()), "nq" if stg[me[k_]] else "cash") for k_ in range(max(0, len(me) - 24), len(me))]
            alt[key] = {"stage": "nq" if stg[-1] else "cash", "since": ev[-1][0], "hist": hm, "ev": ev[-40:], "daily": 1, "sp200": lin, "kred": kred}
    except Exception as e:
        log(f"Altersvorsorge-Regeln: {e}")
    out["alt"] = alt
    return out


def tg_aktien(rows, strat_out):
    tg = TG("site")
    if not tg.on():
        return tg.info
    today = dt.date.today().strftime("%d.%m.%Y")
    hs = set(tg.cfg.get("dep") or [])
    isdep = lambda sym: (notify_hash(sym) in hs) if (hs and notify_hash(sym)) else (sym in DEPS)
    # v83: Eckert-Alarm entfernt (Test: kein Vorteil bei Aktien)
    for nm, sym, kind, px, fs in ZNEW:
        if kind == "b":
            tg.once(f"zb-{sym}-{today}", ("💼 " if isdep(sym) else "") + f"🟢 {nm} ({sym}) ist in die Kaufzone gelaufen: {px:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
                    + (f" (KGV {str(fs['pe']).replace('.', ',')})" if fs.get("pe") else "") + (" · Qualität ok" if fs.get("q") == 1 else " · Qualität nicht bestanden" if fs.get("q") == 0 else ""), "zbd" if isdep(sym) else "zba")
        elif kind == "n":
            tg.once(f"zn-{sym}-{today}", f"✅ {nm} ({sym}): alle 3 Kauf-Hürden erfüllt (Qualität, günstig, stabilisiert) bei {px:,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."), "n3")
        else:
            tg.once(f"zs-{sym}-{today}", f"🔴 {nm} ({sym}) ist in die Verkaufszone gelaufen (teuer bewertet)" + (f", KGV {str(fs['pe']).replace('.', ',')}" if fs.get("pe") else "") + ".", "zs")
    # v49: gestaffelte Limits – Kauf-Limits für Depot und Favoriten, Verkaufs-Limits nur für Aktien im Depot („hold“)
    try:
        hh = set(tg.cfg.get("hold") or []); ishold = lambda sym: bool(hh) and notify_hash(sym) in hh
        first = "lim" not in tg.st; LS_ = tg.st.setdefault("lim", {}); fmt = lambda v: f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
        for r in rows:
            f = r.get("f") or {}; px = r.get("p"); sym = r.get("sym")
            if not px or not sym or r.get("susp"): continue
            for side, L, ok, typ in (("b", f.get("lb") or [], isdep(sym), "lb"), ("s", f.get("ls") or [], ishold(sym), "ls")):
                if not ok: continue
                for i, x in enumerate(L):
                    lim = x[0]; k = f"{sym}|{side}{i}"; st0 = LS_.get(k, 0)
                    hit = px <= lim if side == "b" else px >= lim; near = (px <= lim * 1.03) if side == "b" else (px >= lim * 0.97)
                    far = (px > lim * 1.08) if side == "b" else (px < lim * 0.92)
                    lv = 2 if hit else 1 if near else 0
                    if first: LS_[k] = lv; continue        # erster Lauf: nur merken, nicht alles auf einmal melden
                    if lv > st0:
                        what = ("Kauf" if side == "b" else "Verkauf") + f"-Limit {i + 1}"
                        tg.once(f"lim-{k}-{lv}-{today}", (("🟢 " if side == "b" else "🔴 ") + f"{r['n']} ({sym}): {what} {fmt(lim)} " + ("erreicht" if hit else "fast erreicht") + f" – Kurs {fmt(px)}."), typ)
                        LS_[k] = lv
                    elif far and st0:
                        LS_[k] = 0
    except Exception as e:
        log(f"Limit-Meldungen: {e}")
    w = next((r for r in rows if r["sym"] == "VWCE.DE"), None)
    if w and w.get("sig"):
        a = w["sig"]["a"]; prev = tg.st.get("allw")
        if prev and prev != a and a in ("kaufen", "verkaufen"):
            tg.once(f"allw-{a}-{today}", ("🟢 Welt-ETF wieder über der 10-Monats-Linie – Crash-Schutz-Regel: wieder investieren." if a == "kaufen"
                                          else "🔴 Welt-ETF unter der 10-Monats-Linie – Crash-Schutz-Regel: verkaufen bzw. absichern."), "crash")
        tg.st["allw"] = "verkaufen" if a == "verkaufen" else "halten"
    try:   # v71: Altersvorsorge – neue Stufe am Monatsende → umschichten
        NM = {"nq": "Nasdaq-100-ETF", "w": "Welt-ETF", "cash": "Geldmarkt-ETF"}; ALT = AVD.get("alt") or {}
        ak0 = tg.cfg.get("avds") or "drei"
        if ak0 in AVG and ak0 not in ALT:         # v83: beliebige Strategie aus der Altersvorsorge-Rangliste
            G_ = AVG[ak0]; hk = "|".join(f"{k}:{round(v, 1)}" for k, v in sorted(G_["hold"].items())) or "cash"; pv = tg.st.get(f"avdg_{ak0}")
            NMR = {**{r.get('sym'): r.get('n') for r in rows}, 'ALLW': 'All-World-ETF', 'SXRV.DE': 'Nasdaq-100-ETF', 'SXR8.DE': 'S&P-500-ETF'}
            nmo = lambda w: ", ".join(f"{round(v * 100)} % {NMR.get(k, k)}" for k, v in sorted(w.items(), key=lambda x: -x[1])) or "alles Geldmarkt"
            if pv and pv != hk:
                tg.once(f"avdg-{ak0}-{G_['since']}-{hk}", f"🏦 Altersvorsorge ({G_['n']}): umschichten! Seit {G_['since']} gilt: {nmo(G_['hold'])}. Auch der Sparplan geht ab jetzt so hinein.", "avd")
            tg.st[f"avdg_{ak0}"] = hk
            raise StopIteration
        ak = ak0 if ak0 in ALT else "drei"        # v82: gewählte Regel aus der App (notify.json)
        X = ALT.get(ak) or {"stage": AVD.get("stage"), "since": AVD.get("asof")}
        st_ = X.get("stage"); sk = "avd" if ak == "drei" else f"avd_{ak}"; prev_ = tg.st.get(sk); RN = {"drei": "Drei Stufen", "zwei": "Zwei Stufen", "zweik": "Nasdaq mit Kredit-Regel"}
        if st_ and prev_ and st_ != prev_:
            wann = f"nach dem Monatsschluss {AVD.get('asof')}" if ak == "drei" else f"nach dem Börsenschluss {X.get('since')}"
            tg.once(f"avd-{ak}-{X.get('since')}-{st_}", f"🏦 Altersvorsorge ({RN.get(ak, ak)}): umschichten! {wann}: alles in den {NM.get(st_)} (vorher {NM.get(prev_)}). Auch der Sparplan geht ab jetzt dorthin.", "avd")
        if st_: tg.st[sk] = st_
    except StopIteration:
        pass
    except Exception as e:
        log(f"Altersvorsorge-Meldung: {e}")
    try:   # v42: Crash-Barometer springt auf „hoch“ (ab 70) oder neuer Trendbruch beim S&P 500
        b = BARO_G or {}; sc = b.get("score"); tr = bool((b.get("trend") or {}).get("on"))
        if sc is not None:
            if sc >= 70 and (tg.st.get("baro") or 0) < 70:
                tg.once(f"baro-{today}", f"⚠️ Crash-Risiko-Barometer jetzt hoch: {sc} von 100 (Bewertung, Zinskurve, Kredit, Arbeitsmarkt, VIX).", "crash")
            tg.st["baro"] = sc
        if tr and tg.st.get("trend") is False:
            tg.once(f"trend-{today}", "⚠️ Trendbruch: S&P 500 schließt den Monat unter seiner 10-Monats-Linie.", "crash")
        tg.st["trend"] = tr
    except Exception:
        pass
    now = dt.datetime.utcnow()
    if now.weekday() == 6 or (now.weekday() == 4 and now.hour >= 20):
        wk = now.strftime("%G-%V"); zone = [r for r in rows if r.get("f") and r["f"].get("lo") and r["p"] <= r["f"]["lo"]]
        best = None
        try:
            B = strat_out["allw"]["5"]["net"]
            best = max(((k, v["5"]["net"]) for k, v in strat_out.items() if k not in ("allw", "cash", "holdsp", "holdnq", "_avd") and "5" in v), key=lambda x: x[1])
        except Exception:
            pass
        tg.once(f"week-{wk}", "📊 Wochenbericht Aktien\n" + (f"Beste Strategie (5 Jahre): {PSTRATS.get(best[0], best[0])} – {best[1]:,.0f} € aus 10.000 € (All-World {B:,.0f} €)\n".replace(",", ".") if best else "")
                + f"In der Kaufzone: {len(zone)} Aktien" + (": " + ", ".join(r["n"] for r in zone[:8]) if zone else "") + ".", "week")
    return tg.flush("Aktien-Dashboard", ASAMPLES)


# ------------------------------------------------------------------ Hauptlauf
PERIODS = [("1", 1), ("3", 3), ("5", 5), ("10", 10), ("max", None)]


def jdef(o):
    return o.item() if hasattr(o, "item") else str(o)


# ------------------------------------------------------------------ v73: kurze Kerzen für den Chart (1 Min, 5 Min, 1 Std von Yahoo; 15/30 Min und 4 Std rechnet die App daraus)
#   je Wert eine kleine Datei site/data/i/<id>.json, Kurse in derselben Währung wie der Tageschart. Nur Anzeige, fließt in keine Berechnung ein.
def intra_one(sym):
    out = {}
    for key, iv, rg in (("1m", "1m", "1d"), ("5m", "5m", "1mo"), ("1h", "60m", "6mo")):
        try:
            j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"interval": iv, "range": rg, "includePrePost": "false"}, tries=2, timeout=15)
            r = j["chart"]["result"][0]; ts = r.get("timestamp") or []; q = r["indicators"]["quote"][0]; rows = []
            for i, t in enumerate(ts):
                o, h, l, c = (q[k][i] for k in ("open", "high", "low", "close"))
                if None in (o, h, l, c) or c <= 0: continue
                rows.append([int(t), o, h, l, c, int(q["volume"][i] or 0)])
            if rows: out[key] = rows
        except Exception:
            pass
    return sym, out


def intra_all(syms):
    if OFFLINE: return {}
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time(); R = {}
    with ThreadPoolExecutor(6) as ex:
        for sym, o in ex.map(intra_one, syms):
            if o: R[sym] = o
    log(f"Kurze Kerzen: {len(R)}/{len(syms)} Werte in {time.time() - t0:.0f} s")
    return R


def sid(sym):
    return re.sub(r"[^A-Za-z0-9]+", "_", sym)


def sig(v):
    return float(f"{v:.5g}")


def main():
    t0 = time.time()
    os.makedirs("site/data", exist_ok=True)
    rf, rf_src = ecb_rate(); infl, infl_src = hicp()
    ext, xinfo = extras(list(UNIVERSE))
    DEPS.update(x[3] for x in ext)
    for x in xinfo:
        log(f"Depot-Wert {x}")
    log(f"Depot-Werte ergänzt: {len(ext)} von {len(EXTRA)}")
    wish, winfo = wishlist(list(UNIVERSE) + ext)
    DEPS.update(x[3] for x in wish)
    allv = list(UNIVERSE) + ext + wish
    S, meta, rows, ok = {}, {}, [], 0
    for (nm, isin, wkn, sym, art, tf, tile) in allv:
        try:
            alts = sym.split("|"); last = None
            alts = [x for a in alts for x in (isin_syms(a[5:], alts) if a.startswith("ISIN:") else [a])]   # v35: Kürzel über die ISIN bei Yahoo suchen
            for a in alts:
                try:
                    s, cur, yn = prices(a); sym = a; break
                except Exception as e:
                    last = e
            else:
                sym = alts[0]; raise last
            if sym != alts[0]:
                log(f"  {alts[0]}: bei Yahoo nicht verfügbar – {sym} verwendet")
            s = to_eur(s, cur)
            if len(s) < 120:
                raise RuntimeError("zu wenige Kurse")
            susp = ""   # v36: Handel ausgesetzt? – Kurs fällt plötzlich auf fast null oder kommt seit Wochen nicht mehr
            try:
                if len(s) > 100:
                    med = float(s.iloc[-100:-25].median()); tail = s.iloc[-25:]; bad = tail[tail < med * 0.03]
                    if len(bad) and med > 0:
                        s = s[s.index < bad.index[0]]; susp = "ausgesetzt"
                if (pd.Timestamp.now(tz=s.index[-1].tz) - s.index[-1]).days > 21:
                    susp = susp or "ausgesetzt"
                t15 = s.iloc[-12:]   # v37: Kurs bewegt sich seit Wochen gar nicht oder liegt praktisch bei null
                if len(t15) >= 10 and float(t15.max()) <= float(t15.min()) * 1.0005:
                    susp = susp or "ausgesetzt"
                if float(s.iloc[-1]) < 0.002:
                    susp = susp or "ausgesetzt"
                if susp:
                    log(f"  {sym}: kein aktueller Kurs (Handel wohl ausgesetzt) – letzter Kurs vom {s.index[-1].strftime('%d.%m.%Y')} gilt")
            except Exception:
                pass
            if art == "A" and YMETA.get(sym) == "ETF":
                art, tf = "E", 0.7
            S[sym] = s; meta[sym] = {"n": nm if not (nm == sym and yn) else yn, "isin": isin, "wkn": wkn, "art": art, "tf": tf, "tile": tile, "cur": cur, "susp": susp, "lastd": s.index[-1].strftime("%d.%m.%Y")}
            ok += 1; log(f"{sym}: ok ({len(s)} Tage)")
        except Exception as e:
            log(f"{sym}: {str(e)[:120]}")
        if not OFFLINE:
            time.sleep(0.35)
    # Messlatte: All-World, verkettet (Vanguard FTSE All-World ab 2019, davor MSCI ACWI, davor MSCI World)
    chain = [k for k in ("EUNL.DE", "IUSQ.DE", "VWCE.DE") if k in S]
    if not chain:
        raise RuntimeError("keine Daten für die Messlatte")
    allw = S[chain[0]].copy(); src = [chain[0]]
    for k in chain[1:]:
        s = S[k]; st = s.index[0] + pd.Timedelta(days=30)
        if st >= allw.index[-1]: continue
        base = allw[allw.index <= st].iloc[-1]; seg = s[s.index >= st]; seg = seg / seg.iloc[0] * base
        allw = pd.concat([allw[allw.index < st], seg]); src.append(k)
    S["ALLW"] = allw; meta["ALLW"] = {"n": "All-World (verkettet)", "isin": "", "wkn": "", "art": "E", "tf": 0.7, "tile": "bench", "cur": "EUR"}
    # gemeinsamer Kalender ab dem Start der Messlatte
    cal = pd.bdate_range(allw.index[0], max(s.index[-1] for s in S.values()))
    P = {k: s.reindex(s.index.union(cal)).ffill().reindex(cal).where(lambda x: x.index >= s.index[0]).values.astype(float) for k, s in S.items()}
    calD = np.array([int(d.timestamp() // 86400) for d in cal]); rfd = np.array([rf_at(rf, d) for d in calD]); n = len(cal)
    i_min = 260
    try:   # v78: nachgebildeter 2×-Nasdaq-Fonds (täglich gehebelt, Finanzierung zum Tagesgeld-Zins, 1 % Kosten p.a.) – nur für die Strategie „nq2“
        if "SXRV.DE" in P:
            q_ = P["SXRV.DE"]; r_ = np.r_[np.nan, q_[1:] / q_[:-1] - 1]; f_ = np.where(np.isnan(r_), 1.0, 1 + 2 * np.nan_to_num(r_) - rfd / 100 / 252 - 0.01 / 252)
            P["NQ2X"] = np.where(np.isnan(q_), np.nan, np.cumprod(f_) * 100); meta["NQ2X"] = {"n": "Nasdaq 100 2× (nachgebildet)", "isin": "", "wkn": "", "art": "E", "tf": 1.0, "tile": "lev", "cur": "EUR"}
        if "SXR8.DE" in P:   # v83: dasselbe für den S&P 500 (Strategie „sp2“)
            q_ = P["SXR8.DE"]; r_ = np.r_[np.nan, q_[1:] / q_[:-1] - 1]; f_ = np.where(np.isnan(r_), 1.0, 1 + 2 * np.nan_to_num(r_) - rfd / 100 / 252 - 0.01 / 252)
            P["SP2X"] = np.where(np.isnan(q_), np.nan, np.cumprod(f_) * 100); meta["SP2X"] = {"n": "S&P 500 2× (nachgebildet)", "isin": "", "wkn": "", "art": "E", "tf": 1.0, "tile": "lev", "cur": "EUR"}
    except Exception as e:
        log(f"NQ2X: {e}")
    # ---- Bewertung je Aktie (Kurs ohne Dividendenbereinigung in Originalwährung, Splits zurückgerechnet)
    stocks = [(sym, meta[sym]["tile"], meta[sym]["cur"]) for sym in S if sym != "ALLW" and meta[sym]["art"] == "A"]
    try:   # v62: Werteliste für das Kursarchiv (Minutenkurse, eigener Lauf)
        with open("site/data/syms.json", "w") as f:
            json.dump([k for k in S if k != "ALLW"], f)
    except Exception:
        pass
    F = load_fund(stocks); VS = {}
    for sym, tile, cur in stocks:
        if sym not in F or sym not in YX:
            continue
        try:
            df, sp = YX[sym]; s = S[sym]
            df = df.reindex(s.index)
            t = np.array([int(i.timestamp() // 86400) for i in s.index]); craw = df["c"].values.astype(float)
            mult = np.ones(len(t))
            for d, r in sp:
                mult[t < int(d.timestamp() // 86400)] *= r
            fd = F[sym]
            if fd.get("fcur") and fd.get("fcur") != fd.get("pcur"):   # v27: auch GBP-Gewinn bei Kurs in Pence (GBp) umrechnen – sonst KGV ×100 (National Grid)
                # Gewinn je Aktie in die Handelswährung umrechnen (Tageskurs) und bei ADRs mit dem Verhältnis multiplizieren
                def rate(c):                                            # Einheiten der Währung c je Euro, auf die Tage t gelegt
                    if c == "EUR": return np.ones(len(t))
                    q = fx({"GBp": "GBP", "GBX": "GBP"}.get(c, c)); q = q.reindex(q.index.union(s.index)).sort_index().ffill().reindex(s.index).values
                    return q * (100 if c in ("GBp", "GBX") else 1)
                conv = rate(fd["pcur"]) / rate(fd["fcur"]) * ADR.get(sym, 1)
                ff = dict(fd)
                for key in ("eps",):
                    if fd.get(key):
                        # Umrechnung zum Veröffentlichungstag: Wert × Kurs (Preiswährung je Berichtswährung)
                        tt = np.array(t); out = []
                        for a, val, e in fd[key]:
                            i = int(np.clip(np.searchsorted(tt, a), 0, len(tt) - 1)); out.append((a, val * conv[i], e))
                        ff[key] = out
                v = val_series(ff, t, craw * mult, craw, minh=630 if F[sym].get('src') == 'Yahoo' else None)
                v["note"] = f"Gewinn in {fd['fcur']}, umgerechnet" + (f", ADR = {ADR[sym]} Aktien" if sym in ADR else "")
            else:
                v = val_series(fd, t, craw * mult, craw, minh=630 if F[sym].get('src') == 'Yahoo' else None)
            v["conv"] = s.values / v["px"]; v["t"] = t; VS[sym] = v
            ix = np.searchsorted(t, calD, side="right") - 1
            take = lambda a: np.where(ix >= 0, a[np.clip(ix, 0, None)], np.nan)
            FV[sym] = {"pe": take(v["pe"]), "lo": take(v["lo"]), "hi": take(v["hi"]), "q": take(v["q"])}
        except Exception as e:
            log(f"{sym}: Bewertung fehlgeschlagen ({str(e)[:80]})")
    log(f"Bewertung: {len(VS)} von {len(stocks)} Aktien mit Kennzahlen")
    try:   # v88: Qualitäts-/Bewertungs-Filter und Quartalszahlen-Test
        t8_ = time.time(); us_ = [k for k, _, c_ in stocks if c_ == "USD"]
        X88["qual"] = qual_test(cal, calD, P, VS, F, us_); X88["pead"] = pead_test(cal, calD, P, F, us_); log(f"Qualitäts-/Quartalszahlen-Test: {round(time.time() - t8_)} s")
        try:
            t9_ = time.time(); X88["earn"] = earn_test(calD, P, F, us_); log(f"Quartalszahlen kurzfristig: {round(time.time() - t9_)} s, {X88['earn'].get('n', X88['earn'].get('err'))}")
        except Exception as e:
            X88["earn"] = {"err": str(e)[:120]}; log(f"Quartalszahlen kurzfristig: {e}")
    except Exception as e:
        X88["qual"] = {"err": str(e)[:120]}; log(f"Qualitäts-Test: {e}")
    paper_main(calD, P, rfd, [k for k, _, c_ in stocks if c_ == "USD"])   # v90: Papierdepot Kurssprung
    with open("site/data/fund.json", "w") as f:
        json.dump({"day": str(dt.date.today()), "v": APP_VERSION, "fmt": FUND_FMT, "f": F, "log": FUNDLOG}, f, separators=(",", ":"), default=jdef)
    # Bewertungs-Schnappschuss je Lauf (wächst mit der Zeit, auch für Europa)
    vh = prev_site("valhist.json") or {}
    today = str(dt.date.today()); vh[today] = {k: [round(float(v["pe"][-1]), 2) if v["pe"][-1] > 0 else None, sig(float(v["eps"][-1])) if v["eps"][-1] == v["eps"][-1] else None] for k, v in VS.items()}
    with open("site/data/valhist.json", "w") as f:
        json.dump(vh, f, separators=(",", ":"))
    try:
        LT = longterm()
    except Exception as e:
        LT = {"french": None, "shiller": None, "err": [f"Langzeit: {str(e)[:100]}"]}
    if not LT.get("french") or not LT.get("shiller"):
        old = prev_site("lt.json") or {}
        for k in ("french", "shiller"):
            if not LT.get(k) and old.get(k):
                LT[k] = old[k]; LT["err"].append(f"{k}: Daten aus dem letzten Lauf")
    for e in LT.get("err", []):
        log(e)
    try:   # v30: Crash-Risiko-Barometer
        BARO = crash_baro()
        if BARO:
            BARO_G.update(BARO)
            with open("site/data/baro.json", "w") as f:
                json.dump(BARO, f, separators=(",", ":"), default=jdef)
            log(f"Barometer: {BARO['score']} · Trendbruch {BARO['trend'].get('on')}")
    except Exception as e:
        log(f"Barometer: {str(e)[:150]}")
    if not MF.get("factors") and LT.get("shiller"):
        MF["use"] = [k for k in LT["shiller"].get("use", []) if k != "cape" or MF.get("cape")]
    strat_out = {}
    for key in PSTRATS:
        res = {}
        for pk, yrs in PERIODS:
            i0 = i_min if yrs is None else int(np.searchsorted(calD, calD[-1] - yrs * 365.25))
            if i0 < i_min:
                continue
            r = portfolio(P, cal, meta, rfd, i0, key, log_trades=(pk == "max"))
            if r is None:
                continue
            step = 1 if n - i0 < 400 else 5
            idx = list(range(i0, n, step)) + ([n - 1] if (n - 1 - i0) % step else [])
            o = {"s": int(calD[i0]), "y": round((calD[-1] - calD[i0]) / 365.25, 2), "net": round(r["net"], 2), "mdd": round(r["mdd"], 1), "trades": r["trades"],
                 "c": [[int(calD[j]), round(float(r["eq"][j]), 2)] for j in idx if not np.isnan(r["eq"][j])]}
            if pk == "max":
                try: o["hb"] = hold_band(r["tl"], r["eq"], P, cal)
                except Exception: pass
                o["hold"] = r["hold"]; o["tl"] = r["tl"][-60:]; o["eqfull"] = r["eq"]
            res[pk] = o
        if "max" in res:
            strat_out[key] = res
        log(f"Strategie {key}: fertig")
    # rollierende 1-Jahres-Fenster gegen die Messlatte (aus dem längsten Lauf, vor Steuern)
    b = strat_out["allw"]["max"]["eqfull"]
    for key, res in strat_out.items():
        e = res["max"].pop("eqfull"); w = d = 0
        for j in range(i_min, n - 252, 21):
            if e[j] > 0 and b[j] > 0:
                d += 1; w += (e[j + 252] / e[j]) > (b[j + 252] / b[j])
        res["max"]["roll"] = [w, d]
        # 5-Jahres-Abschnitte (jeden Monat ein neuer Start) gegen All-World + Vorsprung pro Jahr
        w5 = d5 = 0; ex = []
        for j in range(i_min, n - 1260, 21):
            if e[j] > 0 and b[j] > 0 and e[j + 1260] > 0:
                d5 += 1; gs, gb = e[j + 1260] / e[j], b[j + 1260] / b[j]; w5 += gs > gb; ex.append((gs ** 0.2 - gb ** 0.2) * 100)
        res["max"]["roll5"] = [w5, d5, round(float(np.mean(ex)), 2) if ex else None, round(float(np.min(ex)), 2) if ex else None]
    # v82: Rangliste fürs Altersvorsorgedepot – ohne Abgeltungsteuer (dort steuerfrei), nur ETF-Strategien ohne Hebel
    AVDK = [k for k in ("allw", "holdsp", "holdnq", "drei", "dreiu", "zwei", "zweik", "zweiu", "nqeigu", "nqbeideu", "crashspu", "sp23", "nq23", "mixk", "spk", "spu", "nqeig", "nqbeide", "crash", "crashs", "crashsp", "crashdax", "reserve", "etfrot", "secrot", "multi", "revetf", "revcty") if k in PSTRATS]
    AVR = {}; AVTL = {}
    try:
        NOTAX[0] = True; t0_ = time.time()
        for key in AVDK:
            r = portfolio(P, cal, meta, rfd, i_min, key, log_trades=True)
            if r is None: continue
            AVTL[key] = (r["tl"], r["eq"])
            idx = list(range(i_min, n, 5)) + ([n - 1] if (n - 1 - i_min) % 5 else [])
            AVR[key] = {"e": r["eq"], "o": {"s": int(calD[i_min]), "net": round(r["net"], 2), "mdd": round(r["mdd"], 1), "trades": r["trades"],
                                            "c": [[int(calD[j]), round(float(r["eq"][j]), 2)] for j in idx if not np.isnan(r["eq"][j])]}}
        log(f"Altersvorsorge-Rangliste: {len(AVR)} Strategien, {round(time.time() - t0_)} s")
    except Exception as e:
        log(f"Altersvorsorge-Rangliste: {e}")
    finally:
        NOTAX[0] = False
    AVRANK, AVSCORE = [], {}
    if "allw" in AVR:
        bA = AVR["allw"]["e"]
        for key, x in AVR.items():
            e = x["e"]; w5 = d5 = 0; ex = []
            for j in range(i_min, n - 1260, 21):
                if e[j] > 0 and bA[j] > 0 and e[j + 1260] > 0:
                    d5 += 1; gs, gb = e[j + 1260] / e[j], bA[j + 1260] / bA[j]; w5 += gs > gb; ex.append((gs ** 0.2 - gb ** 0.2) * 100)
            x["o"]["roll5"] = [w5, d5, round(float(np.mean(ex)), 2) if ex else None, round(float(np.min(ex)), 2) if ex else None]
            j10 = int(np.searchsorted(calD, calD[-1] - 10 * 365.25)); x["o"]["n10"] = float(e[n - 1] / e[j10]) if e[j10] > 0 else 0.0
        cA = [k for k in AVR if k not in ("allw", "holdsp", "holdnq")]
        if cA:
            nzA = lambda vals: (lambda lo, hi: {k: (v - lo) / (hi - lo) if hi > lo else 0.5 for k, v in vals.items()})(min(vals.values()), max(vals.values()))
            A_ = nzA({k: AVR[k]["o"]["roll5"][0] / AVR[k]["o"]["roll5"][1] if AVR[k]["o"]["roll5"][1] else 0 for k in cA})
            B_ = nzA({k: AVR[k]["o"]["roll5"][2] or 0 for k in cA}); C_ = nzA({k: AVR[k]["o"]["mdd"] for k in cA}); D_ = nzA({k: AVR[k]["o"]["n10"] for k in cA})
            AVSCORE = {k: round((0.4 * A_[k] + 0.25 * B_[k] + 0.15 * D_[k] + 0.2 * C_[k]) * 100) for k in cA}
            AVRANK = sorted(cA, key=lambda k: -AVSCORE[k])
        strat_out["_avd"] = {k: x["o"] for k, x in AVR.items()}
        for k in AVR:
            try: strat_out["_avd"][k]["hb"] = hold_band(AVTL[k][0], AVTL[k][1], P, cal)
            except Exception: pass
    try:   # v83: Haltung und Wechsel je wählbarer Altersvorsorge-Strategie (Top der Rangliste + bisherige drei), für Depot-Karte, Tabelle und Meldung
        sel_ = list(dict.fromkeys(AVRANK[:8] + [k for k in ("drei", "zwei", "zweik") if k in AVTL]))
        for key in sel_:
            tl, eq = AVTL[key]; u = {}; ev = []; byd = {}
            for t_, sym, buy, amt, px_, _r in tl:
                byd.setdefault(t_, []).append((sym, buy, amt, px_))
            jx = {int(calD[j]): j for j in range(n)}
            wts = lambda j: {k: round(float(u[k] * P[k][j] / eq[j]), 3) for k in u if u[k] > 1e-9 and eq[j] > 0 and P[k][j] > 0}
            for t_ in sorted(byd):
                for sym, buy, amt, px_ in byd[t_]:
                    if buy: u[sym] = u.get(sym, 0.0) + amt * (1 - FEE) / px_
                    else: u[sym] = max(0.0, u.get(sym, 0.0) - amt / (px_ * (1 - FEE)))
                j = jx.get(t_)
                if j is not None: ev.append([str(cal[j].date()), {k: v for k, v in wts(j).items() if v >= 0.02}])
            # Monatsstand (Monatsende): größter Anteil, sonst Geldmarkt
            hist = []; k_ = 0; cur = {}
            evd = [(dt.date.fromisoformat(d_), w_) for d_, w_ in ev]
            for j in range(i_min, n - 1):
                if cal[j + 1].month == cal[j].month and j != n - 2: continue
                dj = cal[j].date()
                while k_ < len(evd) and evd[k_][0] <= dj: cur = evd[k_][1]; k_ += 1
                tot = sum(cur.values()); top = max(cur, key=cur.get) if cur else None
                hist.append([str(dj), top if top and tot >= 0.5 else "cash"])
            last = ev[-1] if ev else [str(cal[i_min].date()), {}]
            AVG[key] = {"n": PSTRATS.get(key, key), "hold": last[1], "since": last[0], "ev": ev[-60:], "hist": hist, "rk": AVRANK.index(key) + 1 if key in AVRANK else None}
    except Exception as e:
        log(f"Altersvorsorge-Haltungen: {e}")
    ARCH = {"mom10", "lowvol", "core", "rev", "revq", "value"}       # Einzelaktien: Liste aus heutigen Großkonzernen → geschönt
    cand = [k for k in strat_out if k not in ("allw", "cash", "_avd", "holdsp", "holdnq")]
    def nz(vals):
        lo, hi = min(vals.values()), max(vals.values()); return {k: (v - lo) / (hi - lo) if hi > lo else 0.5 for k, v in vals.items()}
    A = nz({k: (strat_out[k]["max"]["roll5"][0] / strat_out[k]["max"]["roll5"][1]) if strat_out[k]["max"]["roll5"][1] else 0 for k in cand})
    Bx = nz({k: strat_out[k]["max"]["roll5"][2] or 0 for k in cand})
    Cm = nz({k: strat_out[k]["max"]["mdd"] for k in cand})
    D10 = nz({k: (strat_out[k].get("10") or strat_out[k]["max"])["net"] for k in cand})
    LTR = sorted(cand, key=lambda k: -(0.4 * A[k] + 0.25 * Bx[k] + 0.15 * D10[k] + 0.2 * Cm[k]))
    LTS = {k: round((0.4 * A[k] + 0.25 * Bx[k] + 0.15 * D10[k] + 0.2 * Cm[k]) * 100) for k in cand}
    # einzelne Werte: Kurse für die Detailansicht + Kennzahlen + alte Regeln (Archiv) gegen die Messlatte
    bt, bc = calD, P["ALLW"]; BRF = rfd
    try:   # v57: Gegenprobe der Trend-Varianten am All-World (gleiche Regeln wie beim S&P 500)
        aw = np.asarray(bc, float); okw = np.isfinite(aw) & (aw > 0); dW = np.asarray(calD)[okw]; cW = aw[okw]
        if len(cW) > 600:
            hb = BARO_G.get("hist") or []; hx = np.array([h[0] + 31 for h in hb]) if hb else np.array([]); hv = np.array([h[1] for h in hb]) if hb else np.array([])
            te = np.array([(hv[np.searchsorted(hx, d, side="right") - 1] >= 60) if len(hx) and np.searchsorted(hx, d, side="right") > 0 else False for d in dW])
            rfW = np.interp(dW, calD, rfd) / 100 / 252
            mi = [j for j in range(1, len(dW)) if dt.date.fromordinal(719163 + int(dW[j])).month != dt.date.fromordinal(719163 + int(dW[j - 1])).month]
            TVI["aw"] = tv_report(cW, dW, rfW, te, "epbtd", mi); TVI["aw"]["src"] = "All-World (Messlatte der App)"
        if BARO_G.get("tt"): TVI["spx"] = BARO_G["tt"]
    except Exception as e:
        log(f"Trend-Varianten All-World: {e}")
    try:
        INTRA = intra_all([x for x in S if x != "ALLW"]); os.makedirs("site/data/i", exist_ok=True)
    except Exception as e:
        INTRA = {}; log(f"Kurze Kerzen: {e}")
    for sym, s in S.items():
        if sym == "ALLW": continue
        m = meta[sym]; t = np.array([int(i.timestamp() // 86400) for i in s.index]); c = s.values.astype(float); nn = len(c)
        fid = sid(sym)
        _ok = np.isfinite(c) & (c > 0)   # v29: Lücken (NaN/0) mit dem letzten gültigen Kurs füllen – NaN im JSON macht die Datei unlesbar, dann fehlte z. B. die Trade-Republic-Linie im Depot
        if _ok.any() and not _ok.all():
            _ix = np.where(_ok, np.arange(nn), 0); np.maximum.accumulate(_ix, out=_ix); c = c[_ix]; _f = int(np.argmax(_ok)); c[:_f] = c[_f]
        dj = {"t": [int(x) for x in t], "c": [sig(x) for x in c]}
        if sym in YX:
            df = YX[sym][0].reindex(s.index); kf = c / df["c"].values
            for col in "ohl":
                a = df[col].values * kf
                if np.isfinite(a).all():
                    dj[col] = [sig(x) for x in a]
        fs = None
        if sym in VS:
            v = VS[sym]; es = np.where(v["eps_s"] > 0, v["eps_s"], v["eps"]); zl = es * v["lo"] * v["conv"]; zh = es * v["hi"] * v["conv"]; z = []   # v27: Zonen aus geglättetem Gewinn
            kuv = not (v["pe"][-1] > 0) and v.get("ps") is not None and v["ps"][-1] > 0 and v["pslo"][-1] > 0     # kein Gewinn → Zonen nach Umsatz (KUV)
            if kuv:
                zl = np.where(v["eps"] > 0, zl, v["rps"] * v["pslo"] * v["conv"]); zh = np.where(v["eps"] > 0, zh, v["rps"] * v["pshi"] * v["conv"])
            mon = (t // 30.44).astype(int)
            for j in range(len(t)):
                if (j == len(t) - 1 or mon[j] != mon[j - 1] or j % 10 == 0) and zl[j] > 0 and zh[j] > 0:
                    z.append([int(t[j]), sig(zl[j]), sig(zh[j])])
            if z and z[-1][0] == int(t[-1]):
                z.append([int(t[-1]) + 182, z[-1][1], z[-1][2]])          # Zone in die Zukunft verlängert (bei gleichem Gewinn)
            dj["z"] = z
            # v23: neue Kauf-Regel – drei Hürden, alle müssen erfüllt sein
            eps_a = v["eps"]; fair = eps_a * v["md"] * v["conv"]
            bz = np.where((fair > 0) & (zl > 0), np.minimum(zl, 0.7 * fair), np.nan)                     # günstig: Kaufzone UND mind. 30 % unter fairem Wert (Median-KGV der letzten 10 Jahre)
            eps_up = np.array([bool(eps_a[j] > 0 and j >= 252 and eps_a[j - 252] == eps_a[j - 252] and eps_a[j] >= eps_a[j - 252] * 0.97) for j in range(len(c))])   # Gewinn je Aktie nicht gefallen
            sma50 = pd.Series(c).rolling(50).mean().values
            new_in = lambda j: bool(bz[j] > 0 and c[j] <= bz[j] and eps_up[j] and sma50[j] == sma50[j] and c[j] > sma50[j])
            pe = v["pe"][-1]; ql = v["q"][-1]
            rg = (v["rev"][-1] / v["rev_old"][-1] - 1) * 100 if v["rev_old"][-1] > 0 else None
            fs = {"pe": round(float(pe), 1) if pe > 0 else None, "pct": round(v["pct"]) if v["pct"] is not None and v["pct"] == v["pct"] else None, "src": F[sym].get("src"),
                  "lo": sig(zl[-1]) if zl[-1] > 0 else None, "hi": sig(zh[-1]) if zh[-1] > 0 else None, "pelo": round(float(v["lo"][-1]), 1) if v["lo"][-1] > 0 else None,
                  "pehi": round(float(v["hi"][-1]), 1) if v["hi"][-1] > 0 else None, "prov": 1 if v.get("short") and zl[-1] > 0 else 0, "wild": 1 if v.get("wild") else 0, "q": None if ql != ql else int(ql), "ni": sig(float(v["ni"][-1])) if v["ni"][-1] == v["ni"][-1] else None,
                  "rg": round(rg, 1) if rg is not None and rg == rg else None, "de": round(float(v["li"][-1] / v["assets"][-1]) * 100) if v["assets"][-1] > 0 and v["li"][-1] == v["li"][-1] else None,
                  "eps": sig(float(v["eps"][-1])) if v["eps"][-1] == v["eps"][-1] else None, "cur": (F[sym].get("pcur") if v.get("note") else F[sym].get("cur")), "note": v.get("note"),
                  "since": int(t[np.flatnonzero(v["pe"] > 0)[0]]) if (v["pe"] > 0).any() else None}
            # v49: alte Zone (nur eigenes KGV, 10 Jahre gleich gewichtet) zum Vergleich, Wachstum und ob es eingerechnet wurde
            try:
                zl0 = es * v["lo0"] * v["conv"]; zh0 = es * v["hi0"] * v["conv"]
                fs.update({"lo0": sig(zl0[-1]) if zl0[-1] > 0 else None, "hi0": sig(zh0[-1]) if zh0[-1] > 0 else None,
                           "g3": round(float(v["g3"][-1]) * 100, 1) if v["g3"][-1] == v["g3"][-1] else None, "gok": 1 if v["gok"][-1] else 0})
            except Exception as e:
                log(f"Zone alt {sym}: {e}")
            try:
                mm, qs, qp = fmetrics(F[sym], float(v["px"][-1]) if v["px"][-1] == v["px"][-1] else None, float(pe) if pe > 0 else None, float(v["ps"][-1]) if v.get("ps") is not None and v["ps"][-1] > 0 else None)
                fs.update({"m": mm, "qs": qs, "qp": qp})
            except Exception as e:
                log(f"Kennzahlen {sym}: {e}")
            if kuv:
                fs.update({"kuv": 1, "ps": round(float(v["ps"][-1]), 2), "pslo": round(float(v["pslo"][-1]), 2), "pshi": round(float(v["pshi"][-1]), 2) if v["pshi"][-1] > 0 else None,
                           "pct": round(v["ps_pct"]) if v["ps_pct"] is not None else None})
            # v49: je drei gestaffelte Kauf- und Verkaufs-Limits; „erreicht“ = in wie vielen der letzten 10 Jahre der Kurs mind. einmal so tief (bzw. hoch) relativ zur damaligen Zone stand
            try:
                lk = v.get("lk") if not kuv else None; lk = lk if lk and all(x == x and x > 0 for x in lk) else (0.9, 0.8, 1.1, 1.2)
                kb = (1.0, min(0.97, max(0.6, lk[0])), min(0.94, max(0.45, lk[1]))); ks = (1.0, max(1.03, min(1.6, lk[2])), max(1.06, min(2.2, lk[3])))
                yr = (t // 365.25).astype(int); last10 = yr >= yr[-1] - 9; ny = len(set(yr[last10]))
                def hits(zz, k, below):
                    m = last10 & (zz > 0) & (c <= zz * k if below else c >= zz * k); return [len(set(yr[m])), ny]
                LB = []; LS = []
                if fs.get("lo"):
                    for k in kb: LB.append([sig(fs["lo"] * k)] + hits(zl, k, True))
                if fs.get("hi"):
                    for k in ks: LS.append([sig(fs["hi"] * k)] + hits(zh, k, False))
                fs.update({"lb": LB, "ls": LS})
            except Exception as e:
                log(f"Limits {sym}: {e}")
        # Eintritte in Kauf- und Verkaufszone mit Ergebnis nach 1 und 3 Jahren
        if sym in VS:
            ev = []; st = {}
            for kind, zz, inside in (("b", zl, lambda j: c[j] <= zl[j]), ("s", zh, lambda j: c[j] >= zh[j]), ("n", np.where(bz > 0, bz, 0), new_in)):
                last_in = -999; was = False; R1 = []; R3 = []
                for j in range(1, len(c)):
                    if not (zz[j] > 0): was = False; continue
                    now_in = inside(j)
                    if now_in and not was and j - last_in > 20:
                        r1 = (c[j + 252] / c[j] - 1) * 100 if j + 252 < len(c) else None; r3 = (c[j + 756] / c[j] - 1) * 100 if j + 756 < len(c) else None
                        ev.append([int(t[j]), kind, sig(c[j]), None if r1 is None else round(r1, 1), None if r3 is None else round(r3, 1)])
                        if r1 is not None: R1.append(r1)
                        if r3 is not None: R3.append(r3)
                    if now_in: last_in = j
                    was = now_in
                ZBT.setdefault(kind, {"r1": [], "r3": []}); ZBT[kind]["r1"] += R1; ZBT[kind]["r3"] += R3
                st[kind] = {"n": sum(1 for e in ev if e[1] == kind), "r1": round(float(np.mean(R1)), 1) if R1 else None, "r3": round(float(np.mean(R3)), 1) if R3 else None,
                            "h1": round(sum(1 for x in R1 if x > 0) / len(R1) * 100) if R1 else None, "n1": len(R1)}
            dj["ev"] = sorted(e for e in ev if e[1] != "n"); fs["ev"] = st
            # v53: Zonen-Test – ohne Blick in die Zukunft: Zone so, wie sie am jeweiligen Tag berechnet war. Ergebnis nach 1 und 3 Jahren
            #      gegen den All-World im selben Zeitraum. Kauf gilt als Treffer, wenn er den All-World schlägt; Verkauf, wenn die Aktie danach schlechter lief.
            try:
                zl0 = es * v["lo0"] * v["conv"]; zh0 = es * v["hi0"] * v["conv"]
                if kuv: zl0, zh0 = zl, zh
                bv = lambda d: (lambda x: x if x == x and x > 0 else None)(float(np.interp(d, bt, bc))) if len(bt) and d >= bt[0] else None
                zt = {}; zfull = {}; s200 = pd.Series(c).rolling(200).mean().values
                def evs(ZZ, buy, var):
                    # var e = Eintritt in die Zone, x = Zone wieder verlassen (Kauf: nach oben, Verkauf: nach unten), t = danach Trendwechsel an der 200-Tage-Linie (binnen 1 Jahr)
                    out = []; was = False; last_in = -999; last_ev = -999; armed = -999
                    for j in range(1, len(c)):
                        if not (ZZ[j] > 0): was = False; continue
                        now_in = c[j] <= ZZ[j] if buy else c[j] >= ZZ[j]
                        hit = False
                        if var == "e": hit = now_in and not was and j - last_in > 20
                        elif var == "x": hit = was and not now_in and j - last_ev > 20
                        else:
                            if now_in: armed = j
                            ok = s200[j] == s200[j] and s200[j - 1] == s200[j - 1]
                            cross = ok and ((c[j] > s200[j] and c[j - 1] <= s200[j - 1]) if buy else (c[j] < s200[j] and c[j - 1] >= s200[j - 1]))
                            hit = cross and j - armed <= 252 and j - last_ev > 20
                        if hit: out.append(j); last_ev = j
                        if now_in: last_in = j
                        was = now_in
                    return out
                for mk, ZL, ZH in (("n", zl, zh), ("o", zl0, zh0)):
                    for kind, ZZ in (("b", ZL), ("s", ZH)):
                        for var in ("e", "x", "t"):
                            L = []
                            for j in evs(ZZ, kind == "b", var):
                                b0 = bv(t[j]); row = [int(t[j])]
                                for h in (252, 756):
                                    if j + h < len(c) and b0:
                                        b1 = bv(t[j + h]); r = (c[j + h] / c[j] - 1) * 100; x = r - ((b1 / b0 - 1) * 100 if b1 else 0); row += [round(r, 1), round(x, 1)]
                                    else: row += [None, None]
                                L.append(row)
                            key = mk + kind + ("" if var == "e" else var); zt[key] = L[-12:]; zfull[key] = L
                            A = ZT.setdefault(key, {"x1": [], "x3": [], "r1": [], "r3": [], "syms": 0}); A["syms"] += 1 if L else 0
                            for e in L:
                                if e[1] is not None: A["r1"].append(e[1]); A["x1"].append(e[2])
                                if e[3] is not None: A["r3"].append(e[3]); A["x3"].append(e[4])
                fs["zt"] = zt
                try:
                    yrs = max(1.0, (t[-1] - t[0]) / 365.25); ZREC.append(((c[-1] / c[0]) ** (1 / yrs) - 1 if c[0] > 0 else 0, zfull))
                except Exception:
                    pass
                try:   # v57: Trend-Varianten auf diese Aktie – „teuer“ = Kurs in ihrer (damaligen) Verkaufszone
                    if len(c) > 900:
                        rfS = np.interp(t, calD, rfd) / 100 / 252; teS = np.array([bool(zh[j] > 0 and c[j] >= zh[j]) for j in range(len(c))])
                        TR = tv_report(c, t, rfS, teS, "epbt"); TVS.append((sym, TR))
                        fs["tv"] = {k: [v["all"][0] if v["all"] else None, v["h2"][0] if v["h2"] else None, v["all"][1] if v["all"] else None, v["py"]] for k, v in TR["res"].items()}
                except Exception as e:
                    log(f"Trend-Varianten {sym}: {e}")
            except Exception as e:
                log(f"Zonen-Test {sym}: {e}")
            fs["evn"] = sorted([e for e in ev if e[1] == "n"])[-4:]; fs["evb"] = sorted([e for e in ev if e[1] == "b"])[-4:]
            qs0 = fs.get("qs"); h_q = bool(eps_up[-1] and (qs0 is None or qs0 >= 70)) if (fs.get("qs") is not None or eps_up[-1]) else False
            fs["hd"] = {"q": h_q, "qs": qs0, "eu": bool(eps_up[-1]), "g": bool(bz[-1] > 0 and c[-1] <= bz[-1]), "s": bool(sma50[-1] == sma50[-1] and c[-1] > sma50[-1]),
                        "bz": sig(bz[-1]) if bz[-1] > 0 else None, "fair": sig(fair[-1]) if fair[-1] > 0 else None, "m50": sig(sma50[-1]) if sma50[-1] == sma50[-1] else None}
            for e in ev:
                if e[0] == int(t[-1]):
                    ZNEW.append((m["n"], sym, e[1], c[-1], fs))
        # Ampel: Kaufen / Halten / Verkaufen
        m200 = pd.Series(c).rolling(200).mean().values[-1] if len(c) >= 200 else None
        sc, why = 0, []
        if m200:
            if c[-1] > m200: sc += 1; why.append("Aufwärtstrend: über der 200-Tage-Linie")
            else: sc -= 1; why.append("Abwärtstrend: unter der 200-Tage-Linie")
        if m["art"] == "A" and fs:
            if fs["lo"] and c[-1] <= fs["lo"]: sc += 2; why.insert(0, "in der Kaufzone (günstig bewertet)")
            elif fs["lo"] and c[-1] <= fs["lo"] * 1.1: sc += 1; why.insert(0, "nahe der Kaufzone")
            elif fs["hi"] and c[-1] >= fs["hi"]: sc -= 2; why.insert(0, "in der Verkaufszone (teuer bewertet)")
            else: why.insert(0, "normal bewertet")
            qs = fs.get("qs")
            if qs is not None:
                if qs < 35: sc -= 1
                why.append(f"Qualitäts-Note {qs} von 100")
            elif fs["q"] == 0: sc -= 1; why.append("Qualitäts-Check nicht bestanden")
            elif fs["q"] == 1: why.append("Qualitäts-Check bestanden")
            sg = "kaufen" if sc >= 2 else "verkaufen" if sc <= -2 else "halten"
            hd = fs.get("hd")
            if hd:                                                   # v23: Kaufen nur, wenn alle drei Hürden erfüllt sind
                n3 = int(hd["q"]) + int(hd["g"]) + int(hd["s"])
                if n3 == 3: sg = "kaufen"; why.insert(0, "alle 3 Kauf-Hürden erfüllt: Qualität, günstig, stabilisiert")
                else:
                    if sg == "kaufen": sg = "halten"
                    why.append(f"Kauf-Hürden {n3} von 3 – noch nicht kaufen")
            mm = fs.get("m") or {}
            if qs is not None and qs >= 75 and mm.get("peg") and mm["peg"] <= 1.5 and not (fs["hi"] and c[-1] >= fs["hi"]):
                why.append(f"Variante „fair bewertet + Top-Qualität“: PEG {str(mm['peg']).replace('.', ',')} – wird noch ehrlich getestet")
        elif m["art"] != "A":
            _ss = pd.Series(c, index=s.index); mt = _ss.groupby(s.index.year * 12 + s.index.month).last(); why = []
            if len(mt) >= 11:
                ma10 = mt.iloc[-11:-1].mean(); above = mt.iloc[-1] > ma10; was = mt.iloc[-2] > mt.iloc[-12:-2].mean()
                sg = ("kaufen" if not was else "halten") if above else "verkaufen"
                why.append(("über" if above else "unter") + " der 10-Monats-Linie (Crash-Schutz-Regel)")
                if above and not was: why.append("gerade wieder darüber gestiegen")
            else:
                sg = "halten"; why.append("zu wenig Historie")
        else:
            sg = "halten" if sc >= 0 else "verkaufen"; why.append("keine Bewertungszahlen – nur Trend")
        sigo = {"a": sg, "w": why}
        with open(f"site/data/{fid}.json", "w") as f:
            json.dump(dj, f, separators=(",", ":"))
        if sym in INTRA:     # v73: kurze Kerzen in derselben Währung/Bereinigung wie der Tageschart
            try:
                kf_ = float(c[-1]) / float(INTRA[sym].get("5m", INTRA[sym].get("1h"))[-1][4])
                if not (0 < kf_ < 1e6): kf_ = 1.0
                io_ = {k: [[r_[0]] + [sig(x_ * kf_) for x_ in r_[1:5]] + [r_[5]] for r_ in v] for k, v in INTRA[sym].items()}
                io_["k"] = round(kf_, 6)        # v74: Umrechnung für die Archiv-Monate (Kursarchiv, US-Dollar) im Chart
                with open(f"site/data/i/{fid}.json", "w") as f: json.dump(io_, f, separators=(",", ":"))
            except Exception as e:
                log(f"Kurze Kerzen {sym}: {e}")
        ch = {}
        for lab, days in (("1m", 30), ("1j", 365), ("3j", 1095), ("5j", 1826)):
            a = int(np.searchsorted(t, t[-1] - days))
            if t[-1] - t[0] >= days - 5:
                ch[lab] = round((c[-1] / c[a] - 1) * 100, 1)
        arch = {}
        if nn > 260:
            rfv = np.array([rf_at(rf, d) for d in t]); bma = pd.Series(bc, index=bt).reindex(np.union1d(bt, t)).ffill().reindex(t).values; bma = np.where(np.isnan(bma), 0.0, bma)
            W = {k: weights(k, c, t, 0, bma) for k in STRATS if k not in START_DEP}
            for pk, yrs in PERIODS:
                if yrs is not None and (t[-1] - t[0]) < yrs * 365.25 - 10: continue
                i0 = 200 if yrs is None else int(np.searchsorted(t, t[-1] - yrs * 365.25)); i0 = max(0, min(i0, nn - 2))
                b0 = int(np.searchsorted(bt, t[i0]))
                bnet = run(bc, bt, np.ones(len(bc)), b0, 0.7, BRF)[0] / 10000 if b0 < len(bt) - 1 and bt[b0] - t[i0] <= 10 else None
                st = {}
                for k in STRATS:
                    v = run(c, t, W[k] if k in W else weights(k, c, t, i0, bma), i0, m["tf"], rfv)
                    st[k] = round(v[0] / 10000, 4)
                arch[pk] = {"s": int(t[i0]), "b": round(bnet, 4) if bnet else None, "st": st}
        rows.append({"id": fid, "n": m["n"], "isin": m["isin"], "wkn": m["wkn"], "sym": sym, "art": m["art"], "tf": m["tf"], "tile": m["tile"], "cur": m["cur"], "susp": m.get("susp") or "", "lastd": m.get("lastd", ""),
                     "p": sig(c[-1]), "ch": round((c[-1] / c[-2] - 1) * 100, 2), "d": int(t[-1]), "first": int(t[0]), "chg": ch, "arch": arch,
                     "sec": SECT.get(sym) or SECT_ETF.get(sym) or (yf_sector(sym) if meta[sym]["art"] == "A" else None), "f": fs, "sig": sigo,
                     "sp": [[int(d.timestamp() // 86400), round(r_, 6)] for d, r_ in (YX.get(sym, (None, []))[1] or []) if r_ and abs(r_ - 1) > 1e-6]})
    with open("site/data/lt.json", "w") as f:
        json.dump(LT, f, separators=(",", ":"), default=jdef)
    ltsum = {k: ({"lines": {a: {x: y for x, y in b.items() if x != "c"} for a, b in LT[k]["lines"].items()}, **{x: y for x, y in LT[k].items() if x != "lines"}} if LT.get(k) else None) for k in ("french", "shiller")}
    try:
        AVD.clear(); AVD.update(avd_signal())       # v71
    except Exception as e:
        log(f"Altersvorsorge: {e}")
    try:   # v78: Tageskurse der ETFs fürs eigene Altersvorsorge-Konto auf dem Handy (ab Dezember 2026) + aktueller Zins
        j0 = int(np.searchsorted(calD, (dt.date(2026, 12, 1) - dt.date(1970, 1, 1)).days))
        pxs = {}
        for k_, u_ in (("nq", "SXRV.DE"), ("w", "ALLW")):
            if u_ in P:
                pxs[k_] = [[int(calD[j]), round(float(P[u_][j]), 4)] for j in range(j0, n) if P[u_][j] == P[u_][j]]
        syms_ = set()                       # v83: Kurse aller ETFs, die eine wählbare Strategie halten kann
        for g_ in AVG.values():
            for _d, w_ in g_["ev"]: syms_ |= set(w_)
        for u_ in syms_:
            if u_ in P: pxs[u_] = [[int(calD[j]), round(float(P[u_][j]), 4)] for j in range(j0, n) if P[u_][j] == P[u_][j]]
        if AVD: AVD["px"] = pxs; AVD["rf"] = round(float(rfd[-1]), 3)
    except Exception as e:
        log(f"Altersvorsorge-Kurse: {e}")
    try:
        log("Telegram: " + tg_aktien(rows, strat_out))
    except Exception as e:
        log(f"Telegram: {e}")
    with open("site/data/bm.json", "w") as f:
        json.dump({"t": [int(x) for x in calD], "c": [sig(x) if x > 0 else None for x in P["ALLW"]]}, f, separators=(",", ":"))
    with open("site/data/strat.json", "w") as f:
        json.dump(strat_out, f, separators=(",", ":"), default=jdef)
    try:   # v58: Ausbruchs-Test (dauert etwas)
        t0_ = time.time(); KQ.update(kq_backtest(calD, np.asarray(P["ALLW"], float), [k for k in S if meta.get(k, {}).get("art") == "A"])); log(f"Ausbruchs-Test: {round(time.time() - t0_)} s, {KQ.get('n')} Aktien")
    except Exception as e:
        log(f"Ausbruchs-Test: {e}")
    try:   # v59: Turtle-Test
        t0_ = time.time(); TT5.update(turtle_test()); log(f"Turtle-Test: {round(time.time() - t0_)} s, {', '.join(TT5.get('assets', []))}")
    except Exception as e:
        log(f"Turtle-Test: {e}")
    try:   # v60: Price-Action-Test (Tages- und Stundenkurse)
        PA.clear(); PA["aus"] = "v76"; log("Price-Action-Test: gestrichen (v76) – in allen Varianten weit hinter dem Halten")
    except Exception as e:
        log(f"Price-Action-Test: {e}")
    try:
        BNF.clear(); BNF["aus"] = "v78"
        try:   # v78: Marktbreite = Anteil der Aktien über ihrer 200-Tage-Linie (für den Schalter-Test)
            ks_ = [k for k in S if meta.get(k, {}).get("art") == "A" and k in P]; M_ = np.vstack([P[k] for k in ks_]).T
            ma_ = pd.DataFrame(M_).rolling(200, min_periods=200).mean().values; ok_ = np.isfinite(M_) & np.isfinite(ma_); cnt = ok_.sum(1)
            fr_ = np.where(cnt >= 50, ((M_ > ma_) & ok_).sum(1) / np.maximum(cnt, 1), np.nan)
            BOT_IN["breadth"] = pd.Series(fr_, index=cal).dropna()
        except Exception as e:
            log(f"Marktbreite: {e}")
        t0_ = time.time(); ECK.clear(); ECK.update(eckert_aktien(cal, P, [k for k in S if meta.get(k, {}).get("art") == "A"])); log(f"Eckert-Test: {round(time.time() - t0_)} s")
    except Exception as e:
        BNF.clear(); BNF["err"] = str(e)[:120]; log(f"BNF-Test: {e}")
    try:   # v65: Boden-Test (früherer Wiedereinstieg)
        t0_ = time.time()
        if OFFLINE:
            rng = np.random.default_rng(65)
            if BOT_IN.get("spx") is None:
                ix = pd.date_range("1928-01-03", "2026-12-17", freq="B"); BOT_IN["spx"] = pd.Series(17 * np.exp(np.cumsum(rng.normal(.0003, .011, len(ix)))), index=ix); BOT_IN["rfd"] = np.full(len(ix), 0.03 / 252)
            ix = BOT_IN["spx"].index
            BOT_IN["vix"] = pd.Series(np.clip(18 + np.cumsum(rng.normal(0, 1.2, len(ix))) * 0.3, 9, 80), index=ix)[ix >= "1990-01-01"]
            BOT_IN["sect"] = pd.DataFrame({f"S{i}": 100 * np.exp(np.cumsum(rng.normal(.0003, .012, len(ix)))) for i in range(9)}, index=ix)[ix >= "1998-12-22"]
            BOT_IN["ind49"] = pd.DataFrame(rng.normal(.0003, .013, (len(ix), 49)), index=ix)
        else:
            try:
                BOT_IN["vix"] = yahoo_long("^VIX", 631152000)
            except Exception as e:
                log(f"Boden-Test VIX: {e}")
            try:
                BOT_IN["ind49"] = french_daily("49_Industry_Portfolios_daily_CSV.zip")
            except Exception as e:
                log(f"Boden-Test 49 Branchen: {e}")
            try:
                BOT_IN["sect"] = pd.DataFrame({s_: yahoo_long(s_, 913000000) for s_ in ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]})
            except Exception as e:
                log(f"Boden-Test Branchen: {e}")
        BOT.clear(); BOT.update(bottom_test()); log(f"Boden-Test: {round(time.time() - t0_)} s")
        try:   # v68: Drei-Stufen-Test (Nasdaq → S&P → Tagesgeld)
            if OFFLINE:
                ix_ = BOT_IN["spx"].index; ix_ = ix_[ix_ >= "1985-10-01"]; BOT_IN["ndx"] = pd.Series(100 * np.exp(np.cumsum(rng.normal(.0005, .016, len(ix_)))), index=ix_)
            else:
                BOT_IN["ndx"] = yahoo_long("^NDX", 496000000)
            STG.clear(); STG.update(three_stage()); log("Drei-Stufen-Test: fertig")
            try:
                STG["mix"] = mix_test(); log("Nasdaq-Anteil-Test: fertig")
                SAV.clear(); SAV.update(sav_test()); log("Sparplan-Test: fertig")
                ROB.clear(); ROB.update(stage_rob()); log("Drei-Stufen-Gegenprobe: fertig")
            except Exception as e:
                STG["mix"] = {"err": str(e)[:120]}
            try:   # v76: Hebel-Test
                t1_ = time.time(); LEV.clear(); LEV.update(lever_test()); log(f"Hebel-Test: {round(time.time() - t1_)} s")
                try:
                    LONGS.clear(); LONGS.update(long_strats()); log(f"Langzeit-Strategien: {len(LONGS.get('s', {}))}")
                except Exception as e:
                    LONGS.clear(); LONGS["err"] = str(e)[:120]; log(f"Langzeit-Strategien: {e}")
                try:
                    t2_ = time.time(); EARLY.clear(); EARLY.update(early_test()); log(f"Breiten-/Frühwarn-Test: {round(time.time() - t2_)} s")
                except Exception as e:
                    EARLY.clear(); EARLY["err"] = str(e)[:120]; log(f"Breiten-/Frühwarn-Test: {e}")
                try:   # v88: Saisonalität und Fibonacci
                    t3_ = time.time(); X88["saison"] = season_test(); X88["fibo"] = fibo_test(P, [k for k in S if meta.get(k, {}).get("art") == "A"]); log(f"Saison-/Fibonacci-Test: {round(time.time() - t3_)} s")
                except Exception as e:
                    X88["saison"] = {"err": str(e)[:120]}; log(f"Saison-/Fibonacci-Test: {e}")
            except Exception as e:
                LEV.clear(); LEV["err"] = str(e)[:120]; log(f"Hebel-Test: {e}")
        except Exception as e:
            log(f"Drei-Stufen-Test: {e}")
    except Exception as e:
        log(f"Boden-Test: {e}")
    try:   # v61: Momentum-Test (Kenneth French, ab 1926)
        t0_ = time.time(); MOMT.clear(); MOMT.update(mom_test()); log(f"Momentum-Test: {round(time.time() - t0_)} s")
    except Exception as e:
        log(f"Momentum-Test: {e}")
    ITEST = itest_load("m1")
    live_begin(); t0_ = time.time(); today_ = (dt.datetime.now(dt.timezone.utc).date() - DAY0).days          # v92: Live-Mitschrift aller Strategien
    try:
        live_ports(LIVE_ST, "lt", list(PSTRATS), P, cal, calD, meta, rfd, today_)
        try:
            NOTAX[0] = True; live_ports(LIVE_ST, "av", AVDK, P, cal, calD, meta, rfd, today_)
        finally:
            NOTAX[0] = False
        C_ = dict(TT_LIVE)
        for sy_, q_ in ((ITEST or {}).get("syms") or {}).items():
            for k_, x_ in [("H", {"cl": q_.get("hcl")})] + [(a_, (b_ or {}).get("all") or {}) for a_, b_ in (q_.get("s") or {}).items()]:
                live_reg(LIVE_ST, f"tr:it:{sy_}:{k_}", today_)          # auch ohne Kurve schon anmelden (kommt mit dem wöchentlichen Kursarchiv-Lauf)
                if x_.get("cl"): C_[f"it:{sy_}:{k_}"] = tuple(np.array(z_) for z_ in zip(*x_["cl"]))
        live_curves(LIVE_ST, C_, today_)
    except Exception as e:
        log(f"Live-Mitschrift: {e}")
    live_end(); log(f"Live-Mitschrift: {round(time.time() - t0_)} s")
    now = dt.datetime.now(dt.timezone.utc)
    names = {k: meta[k]["n"] for k in meta}
    payload = {"v": APP_VERSION, "updated": now.isoformat(timespec="seconds"), "rows": rows, "strats": STRATS, "pstrats": PSTRATS, "prules": PRULES, "names": names,
               "rf": rf, "rfsrc": rf_src, "infl": infl, "inflsrc": infl_src, "bmsrc": " → ".join(src), "repo": os.environ.get("GITHUB_REPOSITORY", ""),
               "kq": KQ, "tt5": TT5, "pa": PA, "mom": MOMT, "bot": BOT, "stg": STG, "sav": SAV, "rob": ROB, "lev": LEV, "early": EARLY, "x88": X88, "paper": PAPER, "bnf": BNF, "eck": ECK, "itest": ITEST, "live": LIVE, "avd": AVD, "avg": AVG, "lstr": LONGS, "tv": tv_out(), "zts": zt_surv(), "zt": {k: {"syms": v["syms"], "n1": len(v["x1"]), "n3": len(v["x3"]), "r1": round(float(np.mean(v["r1"])), 1) if v["r1"] else None, "r3": round(float(np.mean(v["r3"])), 1) if v["r3"] else None,
                          "x1": round(float(np.mean(v["x1"])), 1) if v["x1"] else None, "x3": round(float(np.mean(v["x3"])), 1) if v["x3"] else None,
                          "m1": round(float(np.median(v["x1"])), 1) if v["x1"] else None, "m3": round(float(np.median(v["x3"])), 1) if v["x3"] else None,
                          "w1": round(sum(1 for x in v["x1"] if (x > 0) == (k[1] == "b")) / len(v["x1"]) * 100) if v["x1"] else None,
                          "w3": round(sum(1 for x in v["x3"] if (x > 0) == (k[1] == "b")) / len(v["x3"]) * 100) if v["x3"] else None} for k, v in ZT.items()},
               "zbt": {k: {"n": len(v["r1"]), "r1": round(float(np.mean(v["r1"])), 1) if v["r1"] else None, "h1": round(sum(1 for x in v["r1"] if x > 0) / len(v["r1"]) * 100) if v["r1"] else None,
                           "r3": round(float(np.mean(v["r3"])), 1) if v["r3"] else None, "n3": len(v["r3"])} for k, v in ZBT.items()},
               "ltrank": [k for k in LTR if k not in ARCH] + [k for k in LTR if k in ARCH], "ltscore": LTS, "avdrank": AVRANK, "avdscore": AVSCORE, "arch": sorted(ARCH), "wish": winfo, "log": [x for x in LOG if ": ok (" not in x and "fertig" not in x][:500], "lt": ltsum, "sectn": SECT_N, "nval": len(VS), "secs": round(time.time() - t0), "tax": {"rate": RATE, "free": FREE, "fee": FEE},
               "sum": {k: {pk: {kk: vv for kk, vv in o.items() if kk not in ("c", "tl")} for pk, o in r.items()} for k, r in strat_out.items()}}
    html = HTML.replace("__DATA__", json.dumps(payload, separators=(",", ":"), ensure_ascii=False, default=jdef)).replace("__VER__", APP_VERSION)
    with open("site/index.html", "w", encoding="utf-8") as f:
        f.write(html)
    write_icons()
    log(f"fertig: {ok}/{len(allv)} Werte in {time.time() - t0:.0f} s")


def write_icons():
    import base64
    for nm, b64 in ICONS.items():
        with open(f"site/{nm}", "wb") as f:
            f.write(base64.b64decode(b64))
    with open("site/manifest.webmanifest", "w", encoding="utf-8") as f:
        json.dump({"name": "Aktien Score", "short_name": "Aktien", "start_url": "./", "display": "standalone", "background_color": "#f6f7f9", "theme_color": "#0f9d8a",
                   "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"}, {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                             {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, f, ensure_ascii=False)



def tg_send(title):
    """Letzter Schritt der Steuerdatei (läuft immer): bei Erfolg die gesammelten Meldungen senden, bei Fehler eine ❌ FEHLERMELDUNG."""
    tok = os.environ.get("TELEGRAM_TOKEN", "").strip(); cfg = notify_cfg()
    if not cfg.get("tg", 1):
        tok = ""                                  # v42/v115: Telegram in der App ausgeschaltet
    try:
        q = json.load(open("tg_out.json", encoding="utf-8"))
    except Exception:
        q = {}
    steps0 = [os.environ.get("S_BUILD", ""), os.environ.get("S_UPLOAD", ""), os.environ.get("S_DEPLOY", "")]
    bad0 = any(o and o != "success" for o in steps0)
    pm = ([f"❌ Lauf fehlgeschlagen · Version {APP_VERSION}"] if bad0 and notify_on("fail", cfg) else
          (q.get("msgs") or [])[:8] if not bad0 else [])
    try:
        print(push_send(pm, title))
    except Exception as e:
        print("App-Meldung:", str(e)[:120])
    if not tok:
        print("Telegram: aus"); return
    chat = os.environ.get("TELEGRAM_CHAT", "").strip() or q.get("chat")
    api = lambda m, **p: requests.post(f"https://api.telegram.org/bot{tok}/{m}", data=p, timeout=20).json()
    if not chat:
        try:
            for u in reversed(api("getUpdates").get("result") or []):
                c = ((u.get("message") or u.get("my_chat_member") or {}).get("chat") or {}).get("id")
                if c: chat = str(c); break
        except Exception:
            pass
    if not chat:
        print("Telegram: Chat unbekannt"); return
    steps = [("Daten laden und Seite bauen", os.environ.get("S_BUILD", "")), ("Seite hochladen", os.environ.get("S_UPLOAD", "")), ("Auf GitHub Pages veröffentlichen", os.environ.get("S_DEPLOY", ""))]
    bad = [n for n, o in steps if o and o != "success"]
    run_url = os.environ.get("RUN_URL", "")
    if bad and not notify_on("fail", cfg):
        print("Telegram: Fehlermeldung ausgeschaltet"); return
    if bad:
        tail = ""
        try:
            lines = [l.rstrip() for l in open("build.log", encoding="utf-8", errors="replace").read().splitlines() if l.strip()]
            tail = "\n".join(lines[-15:])[-1500:]
        except Exception:
            tail = "(kein Protokoll – Fehler vermutlich beim Hochladen/Veröffentlichen)"
        msg = (f"❌ FEHLERMELDUNG\n{title} · Version {APP_VERSION}\nFehlgeschlagen: {bad[0]}" + (f" (danach übersprungen: {', '.join(bad[1:])})" if len(bad) > 1 else "")
               + f"\n\nLetzte Zeilen:\n{tail}\n\nLauf: {run_url}\n→ Diese Nachricht einfach an Claude weiterleiten.")
        r = api("sendMessage", chat_id=chat, text=msg[:4000], disable_web_page_preview="true")
        print("Telegram Fehlermeldung:", r.get("ok"))
        return
    sent = 0
    for m in (q.get("msgs") or [])[:8]:
        try:
            sent += 1 if api("sendMessage", chat_id=chat, text=m[:4000], disable_web_page_preview="true").get("ok") else 0
        except Exception as e:
            print("Telegram:", e)
    print(f"Telegram: {sent} Meldung(en) gesendet")


if len(sys.argv) > 1 and sys.argv[1] == "--telegram":
    tg_send(sys.argv[2] if len(sys.argv) > 2 else "Dashboard")
    sys.exit(0)

HTML = r'''<!DOCTYPE html>
<html lang="de" data-theme="dark" data-app="ak"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>Aktien</title><script>(function(){try{var LS=localStorage,SS=sessionStorage,P=Storage.prototype,g=P.getItem,s=P.setItem,r=P.removeItem,V=['pos','ksig','kimp','hub_acc','hub_set','hub_hist','sync_cfg','sync_base','bg_cfg','bg_st'];
var isV=function(k){k=String(k);return V.indexOf(k)>=0||k.indexOf('ak_')===0};window.__LSraw={g:function(k){return g.call(LS,k)},s:function(k,v){return s.call(LS,k,v)},r:function(k){return r.call(LS,k)},isV:isV};
var lk=g.call(LS,'lock_cfg'),unl=g.call(SS,'unl')==='1',on=!!(lk&&g.call(LS,'vault'));window.__VON=on;if(lk&&!unl)document.documentElement.classList.add('locked');if(!on)return;
P.getItem=function(k){if(this===LS&&isV(k))return unl?g.call(SS,'d:'+k):null;return g.call(this,k)};
P.setItem=function(k,v){if(this===LS&&isV(k)){if(!unl)return;s.call(SS,'d:'+k,String(v));s.call(SS,'vdirty','1');if(window.__vseal)window.__vseal();return}return s.call(this,k,v)};
P.removeItem=function(k){if(this===LS&&isV(k)){if(!unl)return;r.call(SS,'d:'+k);s.call(SS,'vdirty','1');if(window.__vseal)window.__vseal();return}return r.call(this,k)};}catch(e){}})();</script><!--GLOSS--><script>
/* v29/v102/v20: kleines „i“ hinter Fachbegriffen – Maus drüber (PC) oder antippen (Handy) zeigt eine kurze Erklärung.
   Gilt in allen drei Apps gleich. Erklärt werden nur echte Fachbegriffe, nichts Alltägliches. */
(function(){
  const G = {
    'KGV': 'Kurs-Gewinn-Verhältnis: Aktienkurs geteilt durch den Gewinn je Aktie. Sagt, wie viele Jahresgewinne du für die Aktie bezahlst – niedriger heißt günstiger.',
    'KUV': 'Kurs-Umsatz-Verhältnis: Börsenwert geteilt durch den Jahresumsatz. Nützlich bei Firmen mit wenig oder gar keinem Gewinn.',
    'PEG': 'KGV geteilt durch das erwartete Gewinnwachstum in Prozent. Um 1 gilt als fair, darunter bekommst du das Wachstum günstig.',
    'KGV-Lage': 'Wo das heutige KGV in der eigenen Spanne der letzten Jahre liegt: 0 % = so günstig wie lange nicht, 100 % = so teuer wie lange nicht.',
    'Note': 'Qualitäts-Note von 0 bis 100 aus Gewinn, Margen, Schulden und Wachstum der Firma. Ab etwa 70 gilt sie als solide.',
    'Hürden': 'Drei Prüfungen vor einem Kauf: Qualität, Bewertung und Trend. 3/3 heißt, alle sind bestanden.',
    'Marge': 'Wie viel vom Umsatz am Ende als Gewinn übrig bleibt, in Prozent.',
    'Operative Marge': 'Gewinn aus dem Kerngeschäft (vor Zinsen und Steuern) im Verhältnis zum Umsatz.',
    'FCF-Marge': 'Free Cashflow im Verhältnis zum Umsatz: Geld, das nach allen Ausgaben und Investitionen wirklich übrig bleibt.',
    'Zinsdeckung': 'Wie oft der operative Gewinn die Zinskosten der Schulden deckt. Unter 3 wird es eng.',
    'Dividendenrendite': 'Jährliche Ausschüttung im Verhältnis zum aktuellen Kurs, in Prozent.',
    'Kaufzone': 'Kursbereich, in dem die Aktie gemessen an ihrem üblichen KGV und ihren geglätteten Gewinnen günstig ist.',
    'Verkaufszone': 'Kursbereich, in dem die Aktie deutlich teurer ist als üblich.',
    '200-Tage-Linie': 'Durchschnittskurs der letzten 200 Tage. Liegt der Kurs darüber, gilt das als Aufwärtstrend.',
    '10-Monats-Linie': 'Durchschnitt der Monats-Schlusskurse der letzten 10 Monate. Fällt der Kurs darunter, rät die Crash-Schutz-Regel zum Verkaufen.',
    'Score': 'Zahl von 0 bis 100, die mehrere Trend- und Bewertungssignale bündelt. Die Farbe zeigt, ob sie eher für Kaufen oder Verkaufen spricht.',
    'RP': 'Realized Price: der durchschnittliche Einstandspreis aller Bitcoin im Netzwerk. Ein Kurs nahe oder unter dem RP war bisher günstig.',
    'Hebel': 'Mit Hebel bewegt sich dein Einsatz um ein Vielfaches des Kurses – Gewinne genauso wie Verluste.',
    'Long': 'Long: du gewinnst, wenn der Kurs steigt.',
    'Short': 'Short: du gewinnst, wenn der Kurs fällt.',
    'Futures': 'Verträge auf den Kurs eines Coins, meist mit Hebel. Du besitzt den Coin dabei nicht selbst.',
    'Liquidation': 'Zwangsschließung einer Hebel-Position, wenn der Verlust deine hinterlegte Sicherheit aufbraucht.',
    'Spot': 'Du kaufst den Coin direkt und besitzt ihn – ohne Hebel.',
    'ETP': 'Börsengehandeltes Produkt, das den Kurs eines Coins abbildet. Du handelst es wie eine Aktie, z. B. bei Scalable.',
    'Saveback': 'Trade Republic legt automatisch einen Teil deiner Kartenzahlungen (meist 1 %) in einen Sparplan an.',
    'Realisiert': 'Gewinn oder Verlust aus Positionen, die du schon verkauft hast.',
    'Drawdown': 'Größter Rückgang vom Höchststand bis zum folgenden Tiefpunkt, in Prozent.',
    'Vorsprung': 'Wie viel besser (oder schlechter) die Strategie lief als einfaches Kaufen und Halten.',
    'Tranchen': 'Strategie, die in mehreren Teilkäufen investiert statt alles auf einmal.',
    'Bruttomarge': 'Umsatz minus direkte Herstellungskosten, im Verhältnis zum Umsatz. Hoch heißt: Die Firma hat Preismacht.',
    'Nettomarge': 'Gewinn nach allen Kosten, Zinsen und Steuern im Verhältnis zum Umsatz.',
    'Eigenkapitalrendite': 'Gewinn im Verhältnis zum Eigenkapital der Aktionäre. Über 15 % gilt als stark.',
    'Gewinn je Aktie': 'Der Jahresgewinn der Firma geteilt durch die Zahl der Aktien (englisch EPS).',
    'Umsatzwachstum': 'Wie stark der Umsatz pro Jahr gewachsen ist, in Prozent.',
    'Schulden ÷ Bilanzsumme': 'Welcher Teil des Firmenvermögens mit Schulden finanziert ist. Je niedriger, desto robuster.',
    'Schulden ÷ Eigenkapital': 'Schulden im Verhältnis zum Eigenkapital. Über 2 heißt: deutlich mehr Fremd- als Eigengeld.',
    'Freier Cashflow': 'Geld, das nach laufenden Kosten und Investitionen wirklich in der Kasse bleibt.',
    'Cashflow-Marge': 'Freier Cashflow im Verhältnis zum Umsatz.',
    'Cashflow-Rendite': 'Freier Cashflow im Verhältnis zum Börsenwert – wie eine „Rendite“ aus dem Geschäft.',
    'KBV': 'Kurs-Buchwert-Verhältnis: Börsenwert geteilt durch das Eigenkapital laut Bilanz.',
    'KCV': 'Kurs-Cashflow-Verhältnis: Börsenwert geteilt durch den freien Cashflow.',
    'Ausschüttungsquote': 'Welcher Teil des Gewinns als Dividende ausgezahlt wird.',
    'Aktienzahl zum Vorjahr': 'Ändert sich die Zahl der Aktien? Minus heißt Aktienrückkäufe (gut für Aktionäre), Plus heißt neue Aktien (verwässert).',
    'Börsenwert': 'Aktienkurs mal Zahl aller Aktien – so viel ist die ganze Firma an der Börse wert.',
    'Qualitäts-Note': 'Note von 0 bis 100 aus Gewinn, Margen, Schulden und Wachstum der Firma. Ab etwa 70 gilt sie als solide.',
    'Fairer Wert': 'Gewinn je Aktie mal dem üblichen KGV der letzten Jahre – grobe Schätzung, was die Aktie „normal“ kosten würde.',
    'Shiller-KGV': 'KGV des US-Marktes mit dem Durchschnittsgewinn der letzten 10 Jahre (inflationsbereinigt). Glättet Gewinnschwankungen; sehr hohe Werte gab es vor 1929 und 2000.',
    'Zinskurve': 'Abstand zwischen langen und kurzen Zinsen. Liegen kurze über langen (invertiert), folgte bisher oft eine Rezession.',
    'Volatilität': 'Wie stark der Kurs schwankt. Steigt sie plötzlich stark, ist Angst im Markt.',
    'VIX': 'Angstbarometer der US-Börse: erwartete Schwankung des S&P 500 für die nächsten 30 Tage.',
    'Fear & Greed': 'Stimmungsindex für Krypto von 0 (extreme Angst) bis 100 (extreme Gier).',
    'Funding': 'Gebühr zwischen Long- und Short-Händlern bei Futures. Hoch und positiv heißt: viele wetten mit Hebel auf steigende Kurse.',
    'MVRV': 'Bitcoin-Kurs geteilt durch den Realized Price. Über 3 war Bitcoin bisher stark überhitzt.',
    'Teilfreistellung': 'Bei Aktien-ETFs sind 30 % des Gewinns steuerfrei – deshalb ist die Steuer dort niedriger.',
    'Nachlauf-Stop': 'Verkauft automatisch, wenn der Kurs um einen festen Prozentsatz unter sein bisheriges Hoch fällt.',
    'Crash-Schutz': 'Regel, die bei einem Trendbruch (Kurs unter der 10-Monats-Linie) aussteigt und erst nach Erholung wieder einsteigt.',
    'All-World': 'Weltweiter Aktien-ETF mit rund 3.000 Firmen – unsere Messlatte, ob sich eine Strategie lohnt.',
    'Sparplan': 'Regelmäßiger automatischer Kauf mit festem Betrag, z. B. monatlich.',
    'Überhitzung': 'Wie viele Warnsignale gerade gleichzeitig anschlagen, die vor früheren Crashs oft auftraten. Keine Prognose, nur ein Risiko-Hinweis.',
    'Trendbruch': 'Der Kurs ist unter seine langfristige Durchschnittslinie gefallen. Bei großen Crashs kam der Großteil des Verlusts oft erst danach.',
    'Buffett-Indikator': 'Börsenwert aller US-Firmen geteilt durch die Wirtschaftsleistung der USA. Weit über 100 % heißt: Die Börse ist im Verhältnis zur Wirtschaft teuer.',
    'Kreditaufschläge': 'Wie viel mehr Zinsen riskantere Firmen zahlen müssen als sehr sichere. Steigt der Abstand schnell, werden Geldgeber nervös – oft ein frühes Warnsignal.',
    'Sahm-Regel': 'Steigt die Arbeitslosenquote (3-Monats-Schnitt) um 0,5 Prozentpunkte über ihr Tief der letzten 12 Monate, hatte bisher fast immer eine Rezession begonnen.',
    'Open Interest': 'Summe aller offenen Futures-Positionen. Viel offenes Interesse heißt viel Hebel – bei einem Kursrutsch drohen Massen-Liquidationen.',
    'LTH-MVRV': 'Wie stark Langzeit-Halter (Bitcoin seit über 155 Tagen) im Gewinn liegen. Sehr hoch hieß bisher: Sie fangen an zu verkaufen.',
    'Realized Price': 'Durchschnittlicher Einstandspreis aller Bitcoin im Netzwerk. Ein Kurs nahe oder unter diesem Wert war bisher günstig.',
    'Trendfolge': 'Strategie: investiert, solange der Kurs im Aufwärtstrend ist, und steigt im Abwärtstrend aus.'
  };
  const A = {'qualitäts-note': 'Note', 'kauf-hürden': 'Hürden', 'nettomarge': 'Marge', 'netto-marge': 'Marge', 'op. marge': 'Operative Marge', 'operative marge': 'Operative Marge', 'fcf-m': 'FCF-Marge', 'fcf marge': 'FCF-Marge', 'free cashflow': 'FCF-Marge',
    'div.-rendite': 'Dividendenrendite', '200t': '200-Tage-Linie', '200 tage': '200-Tage-Linie', '200-tage': '200-Tage-Linie', '10-monats-linie': '10-Monats-Linie', 'hauptscore': 'Score', 'realized price': 'RP',
    'liquidationspreis': 'Liquidation', 'max. drawdown': 'Drawdown', 'max drawdown': 'Drawdown', 'realisiert': 'Realisiert', 'teuer ab': 'Verkaufszone', 'kaufzone bis': 'Kaufzone', 'kurs-gewinn (kgv)': 'KGV', 'kurs-umsatz (kuv)': 'KUV', 'kurs-buchwert (kbv)': 'KBV', 'kurs-cashflow (kcv)': 'KCV', 'freier cashflow (12 m.)': 'Freier Cashflow', 'gewinn je aktie, 3 jahre': 'Gewinn je Aktie', 'umsatz, 3 jahre': 'Umsatzwachstum', 'eps': 'Gewinn je Aktie', 'cape': 'Shiller-KGV', 'funding-rate': 'Funding', 'fear & greed index': 'Fear & Greed', 'zinsdeckung': 'Zinsdeckung', 'kurs ÷ realized price': 'MVRV'};
  const M = {}; Object.keys(G).forEach(k => M[k.toLowerCase()] = k); Object.entries(A).forEach(([a, k]) => M[a] = k);
  const PRE = Object.keys(M).filter(a => a.length >= 3).sort((a, b) => b.length - a.length);
  const MID = ['shiller-kgv', 'buffett-indikator', 'zinskurve', 'kreditaufschläge', 'sahm-regel', 'vix', 'fear & greed', 'funding', 'open interest', 'lth-mvrv', 'realized price', '200-tage-linie', '10-monats-linie'].filter(a => M[a]);
  const norm = t => t.replace(/[▲▼↑↓]/g, '').replace(/[:·]+\s*$/, '').replace(/\s+/g, ' ').trim().toLowerCase();
  const css = document.createElement('style');
  css.textContent = `.ii{display:inline-grid;place-items:center;width:15px;height:15px;margin-left:5px;border-radius:50%;border:1px solid currentColor;font:italic 700 10px/1 Georgia,serif;opacity:.5;cursor:help;vertical-align:1px;font-style:italic;text-transform:none;letter-spacing:0}
.ii::before{content:'i'}.ii:hover,.ii.on{opacity:1}
.iipop{position:fixed;z-index:200;max-width:290px;padding:10px 12px;border-radius:12px;background:#1f2430;color:#e8ebf1;border:1px solid rgba(255,255,255,.14);box-shadow:0 10px 30px rgba(0,0,0,.45);font:500 13px/1.45 system-ui,-apple-system,sans-serif;text-align:left;white-space:normal;pointer-events:none}
.iipop b{display:block;margin-bottom:3px;font-size:13.5px}
/* v30: Umschalter in allen drei Apps gleich – gut lesbar, Auswahl klar hervorgehoben */
.seg.seg,.pseg.pseg{display:inline-flex;flex-wrap:nowrap;max-width:100%;overflow-x:auto;scrollbar-width:none;gap:2px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);border-radius:12px;padding:3px}
.seg.seg button,.pseg.pseg button{white-space:nowrap;flex:none;border:0;background:transparent;color:#aeb5c1;font-family:inherit;font-weight:650;font-size:13px;line-height:1.2;padding:6px 12px;border-radius:9px;cursor:pointer;box-shadow:none}
@media (max-width:420px){.seg.seg button,.pseg.pseg button{padding:6px 9px}}
.seg.seg button:hover,.pseg.pseg button:hover{color:#e8ebf1}
.seg.seg button.on,.pseg.pseg button.on{background:#e8ebf1;color:#0b0d12}
/* v30: Crash-Risiko-Barometer – gleich in Aktien und Krypto */
.baro{margin-top:12px}.baro .bh{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap}
.baro .bv{font-size:30px;font-weight:800;line-height:1}.baro .bl{font-weight:700}
.baro .bg{position:relative;height:10px;border-radius:6px;margin:10px 0 4px;background:linear-gradient(90deg,#22c55e,#eab308 50%,#f97316 70%,#ef4444)}
.baro .bg i{position:absolute;top:-4px;width:4px;height:18px;margin-left:-2px;border-radius:2px;background:#fff;box-shadow:0 0 0 2px rgba(0,0,0,.5)}
.baro .bs{display:flex;justify-content:space-between;font-size:11.5px;opacity:.6}
.baro .bp{display:grid;grid-template-columns:1fr auto;gap:2px 12px;align-items:center;padding:8px 0;border-top:1px solid rgba(255,255,255,.07);font-size:13.5px}
.baro .bp small{grid-column:1/-1;opacity:.65;font-size:12px}.baro .bp .bpm{grid-column:1/-1;height:6px!important;padding:0!important;border:0!important;border-radius:3px;background:rgba(255,255,255,.08)!important;overflow:hidden;display:block}.baro .bp .bpf{display:block;height:6px;border-radius:3px}
.baro .tb{margin-top:10px;padding:9px 11px;border-radius:10px;font-size:13.5px;background:rgba(255,255,255,.05)}.baro .tb.on{background:rgba(239,68,68,.14);color:#fecaca}
.baro details{margin-top:10px}.baro summary{cursor:pointer;font-weight:650;font-size:13.5px}.baro svg{width:100%;height:110px;display:block;margin-top:8px}
.baro table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}.baro td,.baro th{padding:6px 4px;border-bottom:1px solid rgba(255,255,255,.07);text-align:left}.baro td.r,.baro th.r{text-align:right}
.baro .note{font-size:12.5px;opacity:.7;margin:8px 0 0}
.baro .btg{margin:10px 0 6px}.baro .btg button i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:1px}.baro .btg button:not(.on) i{opacity:.35}
.baro .binfo{font-size:12.5px;min-height:2.8em;line-height:1.4;opacity:.9}.baro .bch{height:260px;margin-top:4px}
.baro .btw{overflow-x:auto}.baro .btw table{min-width:520px}.baro td.nd{opacity:.4}.baro .nsig{display:block;font-size:10.5px;opacity:.65;white-space:nowrap}
/* v33: Zeitleiste unter jedem Chart in allen drei Apps gleich */
.tstrip.tstrip{margin:2px 0 6px;height:26px;padding:0 8px;border:0;border-radius:9px;background:rgba(255,255,255,.05);color:#8b93a1;font-size:11px;display:flex;align-items:center;justify-content:center;text-align:center;touch-action:none;user-select:none;cursor:ew-resize;overflow:hidden;white-space:nowrap}
/* v33: am Handy reagiert die Preisskala nicht aufs Wischen (sonst verschiebt man sie beim Scrollen der Seite aus Versehen) */
@media (pointer:coarse){.pstrip{pointer-events:none!important;touch-action:auto!important}}
/* v32: in breiten Tabellen bleibt die erste Spalte beim seitlichen Wischen stehen – in allen drei Apps */
.baro .btw tr>:first-child,.tw table tr>:first-child,.atab tr>:first-child,.ftab tr>:first-child,.dtab tr>:first-child,.rtab tr>:first-child,.rank tr>:first-child,.mem tr>:first-child,.stab tr>:first-child{position:sticky;left:0;z-index:2;background:var(--card,#15171c);box-shadow:6px 0 6px -6px rgba(0,0,0,.6)}`;
  document.head.appendChild(css);
  // v30: Crash-Risiko-Barometer (gleich in Aktien und Krypto). B kommt aus dem täglichen Lauf.
  const col = v => v == null ? '#6b7280' : v < 35 ? '#22c55e' : v < 55 ? '#eab308' : v < 70 ? '#f97316' : '#ef4444';
  const lab = v => v == null ? 'keine Daten' : v < 35 ? 'niedrig' : v < 55 ? 'mittel' : v < 70 ? 'erhöht' : 'hoch';
  const E = x => String(x == null ? '' : x).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
  const PC = {bew: '#f59e0b', curve: '#38bdf8', credit: '#a78bfa', sahm: '#f472b6', fear: '#f87171', lth: '#34d399', fng: '#fbbf24', hebel: '#fb7185'};
  const fD = d => new Date(d * 864e5).toLocaleDateString('de-DE', {month: '2-digit', year: 'numeric'});
  window.baroHtml = function(B, title){ if (!B || !B.parts) return ''; const v = B.score, tr = B.trend || {}, P = B.parts;
    const ev = B.ev || [], cell = x => x == null ? '<td class="r nd">–</td>' : `<td class="r" style="color:${col(x)}">${x}</td>`;
    return `<div class="card baro"><div class="bh"><b>${E(title || 'Crash-Risiko')} <span>Überhitzung</span></b><small style="opacity:.6">${E(B.base || '')}</small></div>
      <div class="bh" style="margin-top:8px"><span class="bv" style="color:${col(v)}">${v == null ? '–' : v}</span><span class="bl" style="color:${col(v)}">${lab(v)}</span></div>
      <div class="bg">${v == null ? '' : `<i style="left:${Math.max(0, Math.min(100, v))}%"></i>`}</div><div class="bs"><span>0 ruhig</span><span>100 stark überhitzt</span></div>
      ${P.map(p => `<div class="bp"><span>${E(p.l)}</span><b style="color:${col(p.s)}">${p.s == null ? '–' : p.s}</b><div class="bpm"><span class="bpf" style="width:${p.s == null ? 0 : p.s}%;background:${col(p.s)}"></span></div><small>${E(p.t)}</small></div>`).join('')}
      <div class="tb${tr.on ? ' on' : ''}"><b>Trendbruch: ${tr.on == null ? 'unbekannt' : tr.on ? 'ja' : 'nein'}</b> – ${E(tr.t || '')}</div>
      ${(B.notes || []).map(n => `<p class="note">Hinweis: ${E(n)}</p>`).join('')}
      <details class="bdet"><summary>Rückblick: Wie stand das Barometer vor früheren Crashs?</summary>
        <div class="btg"><span class="pseg">${[['s', 'Barometer', '#e8ebf1']].concat(P.map(p => [p.k, p.sl || p.k, PC[p.k] || '#9aa3af'])).concat([['px', B.pname || 'Kurs', '#9aa3af']]).map(([k, l, c]) => `<button data-bv="${k}" style="--c:${c}"><i style="background:${c}"></i>${E(l)}</button>`).join('')}</span></div>
        <div class="binfo">Fahre mit der Maus über den Chart oder tippe hinein.</div><div class="bch"></div>
        <p class="note">Rote Markierungen = Hochs vor früheren Crashs · gestrichelt = 70. Ziehen = verschieben, Mausrad oder zwei Finger = zoomen. ${E(B.pname || 'Kurs')} auf der linken Skala (logarithmisch).</p>
        ${ev.length ? `<div class="btw"><table><tr><th>Hoch vor dem Crash</th>${P.map(p => `<th class="r">${E(p.sl || p.k)}</th>`).join('')}<th class="r">Barometer</th><th class="r">Rückgang danach</th></tr>
          ${ev.map(e => `<tr><td>${E(e[0])}</td>${P.map(p => cell((e[4] || {})[p.k])).join('')}${(() => { const nn = P.filter(p => (e[4] || {})[p.k] != null).length; return e[2] == null ? cell(null) : `<td class="r" style="color:${col(e[2])}">${e[2]}${nn < P.length ? `<small class="nsig">${nn} von ${P.length}</small>` : ''}</td>`; })()}<td class="r" style="color:#f87171">${e[3] == null ? '–' : '−' + Math.round(e[3]) + ' %'}</td></tr>`).join('')}</table></div><p class="note">– = für diesen Zeitpunkt gab es das Signal noch nicht (keine Daten). „1 von 4“ = das Barometer beruht damals nur auf so vielen Signalen und ist entsprechend unsicher.</p>` : ''}
        <p class="note">${E(B.fa || '')}</p>
        <p class="note">Ehrlich: Kein Indikator sagt Crashs zuverlässig voraus. Das Barometer zeigt nur, wie viele Warnsignale gleichzeitig anschlagen. Hohe Werte können lange anhalten, während die Kurse weiter steigen.</p></details>
      <p class="note">Stand ${E(B.at || '')} · Quellen: ${E(B.src || '')}</p></div>`; };
  // Verlauf als richtiger Chart: Barometer 0–100 rechts, Signale zuschaltbar, Kurs links (log), Fadenkreuz mit Datum und Werten
  const BV = () => { try { return Object.assign({s: 1, px: 1}, JSON.parse(localStorage.getItem('baro_vis') || '{}')); } catch (e) { return {s: 1, px: 1}; } };
  function baroChart(card, B){ const el = card.querySelector('.bch'), LW = window.LightweightCharts; if (!el || !LW || !B.hist || !B.hist.length) return; if (el._ch) { try { el._ch.remove(); } catch (e) {} el._ch = null; }
    const vis = BV(), H = B.hist, P = B.parts, T = d => d * 86400;
    card.querySelectorAll('[data-bv]').forEach(b => b.classList.toggle('on', !!vis[b.dataset.bv]));
    const ch = LW.createChart(el, {autoSize: true, layout: {background: {type: 'solid', color: 'transparent'}, textColor: '#aeb5c1', fontSize: 11}, grid: {vertLines: {color: 'rgba(255,255,255,.04)'}, horzLines: {color: 'rgba(255,255,255,.05)'}},
      rightPriceScale: {visible: true, borderVisible: false, scaleMargins: {top: .05, bottom: .05}}, leftPriceScale: {visible: !!vis.px, borderVisible: false, mode: 1}, timeScale: {borderVisible: false}, crosshair: {mode: 0},
      handleScroll: {vertTouchDrag: false}, localization: {locale: 'de-DE', dateFormat: 'MM.yyyy'}});
    el._ch = ch; const fix = () => ({priceRange: {minValue: 0, maxValue: 100}}), S = {};
    const PF = {type: 'custom', minMove: 1, formatter: v => Math.round(v).toLocaleString('de-DE')};
    const add = (k, c, w, data) => { const s = ch.addLineSeries({color: c, lineWidth: w, priceLineVisible: false, lastValueVisible: k === 's', crosshairMarkerVisible: true, autoscaleInfoProvider: fix, priceScaleId: 'right', priceFormat: PF}); s.setData(data); S[k] = s; return s; };
    const main = add('s', '#e8ebf1', 2, H.map(h => ({time: T(h[0]), value: h[1]})));
    main.createPriceLine({price: 70, color: 'rgba(239,68,68,.7)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: ''});
    try { main.setMarkers((B.ev || []).filter(e => e[1] >= H[0][0]).map(e => { let h = H.find(x => x[0] >= e[1]) || H[H.length - 1]; return {time: T(h[0]), position: 'aboveBar', color: '#ef4444', shape: 'arrowDown', text: String(e[0]).slice(-4)}; })); } catch (e) {}
    P.forEach(p => { if (vis[p.k]) add(p.k, PC[p.k] || '#9aa3af', 1.3, H.filter(h => h[2] && h[2][p.k] != null).map(h => ({time: T(h[0]), value: h[2][p.k]}))); });
    if (vis.px) { const ps = ch.addLineSeries({color: 'rgba(160,170,185,.55)', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, priceScaleId: 'left', priceFormat: PF}); ps.setData(H.filter(h => h[3] > 0).map(h => ({time: T(h[0]), value: h[3]}))); S.px = ps; }
    ch.timeScale().fitContent();
    const info = card.querySelector('.binfo'), idx = new Map(H.map((h, i) => [T(h[0]), i]));
    const EVD = (B.ev || []).map(e => [e[1], e[0]]), near = d => { const e = EVD.find(x => Math.abs(x[0] - d) <= 45); return e ? `<b style="color:#f87171">Hoch vor dem Crash ${E(e[1])}</b> · ` : ''; };
    const show = i => { const h = H[i]; if (!h) return; const nn = P.filter(p => h[2] && h[2][p.k] != null).length; info.innerHTML = near(h[0]) + `<b>${fD(h[0])}</b> · Barometer <b style="color:${col(h[1])}">${h[1]}</b>` + P.map(p => { const x = h[2] && h[2][p.k]; return ` · <span style="color:${PC[p.k] || '#9aa3af'}">${E(p.sl || p.k)}</span> ${x == null ? '–' : x}`; }).join('') + (h[3] > 0 ? ` · ${E(B.pname || 'Kurs')} ${h[3].toLocaleString('de-DE', {maximumFractionDigits: 0})}` : '') + (nn < P.length ? ` <span style="opacity:.6">(nur ${nn} von ${P.length} Signalen)</span>` : ''); };
    show(H.length - 1); ch.subscribeCrosshairMove(p => { if (!p || p.time == null) { show(H.length - 1); return; } const i = idx.get(p.time); if (i != null) show(i); });
  }
  document.addEventListener('toggle', e => { const d = e.target; if (!d.classList || !d.classList.contains('bdet') || !d.open) return; const card = d.closest('.baro'); if (card && card._B) baroChart(card, card._B); }, true);
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-bv]'); if (!b) return; const v = BV(); v[b.dataset.bv] = v[b.dataset.bv] ? 0 : 1; if (b.dataset.bv === 's') v.s = 1; try { localStorage.setItem('baro_vis', JSON.stringify(v)); } catch (x) {} const card = b.closest('.baro'); if (card && card._B) baroChart(card, card._B); });
  // nach dem Einfügen aufrufen: verbindet die Karte mit ihren Daten (für den Chart beim Aufklappen)
  window.baroMount = function(host, B, title){ if (!host) return; host.innerHTML = baroHtml(B, title); const c = host.querySelector('.baro'); if (c) c._B = B; };
  const SKIP = '.binfo,button,a,input,select,textarea,svg,canvas,option,script,style,.iipop,.toast,.tv-lightweight-charts,.plb,.sgb,.pill,.mytip,.tbox';
  let pend = 0;
  function scan(){ pend = 0; const els = document.body.querySelectorAll('th,td,b,span,small,label,dt,dd,h2,h3,h4,div,p,summary');
    for (const el of els) { const n = el.childElementCount; if (n > 1) continue; if (n === 1 && !el.firstElementChild.classList.contains('ii')) continue;
      const t = el.textContent; if (!t || t.length > 48) continue; const nt = norm(t); let k = M[nt];
      // v30: auch „KGV heute“, „Gewinn je Aktie (12 Monate)“ usw. – Begriff am Anfang, danach Leerzeichen oder Klammer
      if (!k) for (const a of PRE) if (nt.length > a.length && nt.startsWith(a) && /[\s(,:·]/.test(nt[a.length])) { k = M[a]; break; }
      // v31: unverwechselbare Begriffe auch mitten im Text (z. B. „Bewertung: Shiller-KGV“)
      if (!k && nt.length <= 90) for (const a of MID) { const ix = nt.indexOf(a); if (ix >= 0 && (ix === 0 || /[\s(:,·÷]/.test(nt[ix - 1])) && (ix + a.length === nt.length || /[\s(),:·÷-]/.test(nt[ix + a.length]))) { k = M[a]; break; } }
      if (!k) continue; if (el.closest(SKIP)) continue;
      if (el.querySelector('.ii')) continue; const i = document.createElement('i'); i.className = 'ii'; i.dataset.ii = k; i.setAttribute('aria-label', 'Erklärung: ' + k); el.appendChild(i); } }
  const kick = () => { if (!pend) pend = setTimeout(scan, 250); };
  new MutationObserver(kick).observe(document.documentElement, {childList: true, subtree: true});
  document.addEventListener('DOMContentLoaded', kick); kick();
  let pop = null, sticky = false;
  const hide = () => { if (pop) pop.remove(); pop = null; sticky = false; document.querySelectorAll('.ii.on').forEach(x => x.classList.remove('on')); };
  const show = i => { hide(); const k = i.dataset.ii; pop = document.createElement('div'); pop.className = 'iipop'; pop.innerHTML = '<b></b><span></span>'; pop.firstChild.textContent = k; pop.lastChild.textContent = G[k] || '';
    document.body.appendChild(pop); i.classList.add('on'); const r = i.getBoundingClientRect(), W = innerWidth, w = pop.offsetWidth, h = pop.offsetHeight;
    pop.style.left = Math.max(8, Math.min(W - w - 8, r.left + r.width / 2 - w / 2)) + 'px'; pop.style.top = (r.bottom + 8 + h > innerHeight ? Math.max(8, r.top - h - 8) : r.bottom + 8) + 'px'; };
  // Klick/Tipp auf das „i“: Erklärung anzeigen, ohne dass z. B. die Tabelle sortiert oder eine Zeile geöffnet wird
  ['pointerdown', 'mousedown', 'touchstart'].forEach(ev => document.addEventListener(ev, e => { if (e.target.closest && e.target.closest('.ii')) e.stopPropagation(); }, true));
  document.addEventListener('click', e => { const i = e.target.closest && e.target.closest('.ii'); if (i) { e.preventDefault(); e.stopPropagation(); if (sticky && i.classList.contains('on')) { hide(); return; } show(i); sticky = true; return; } if (pop) hide(); }, true);
  document.addEventListener('mouseover', e => { if (sticky) return; const i = e.target.closest && e.target.closest('.ii'); if (i) show(i); });
  document.addEventListener('mouseout', e => { if (sticky) return; const i = e.target.closest && e.target.closest('.ii'); if (i && pop) hide(); });
  addEventListener('scroll', () => { if (pop) hide(); }, true);
})();
</script>
<script>
/* v34/v107/v25: Charts in allen drei Apps gleich – Leiste oben (Zeitraum · Intervall · Ansicht), darunter eine feste Infozeile.
   In der Infozeile stehen Wert und Messergebnis, damit nichts den Chart verdeckt. */
(function(){
  const css = document.createElement('style');
  css.textContent = `.cinf{height:56px;overflow:hidden;padding:4px 2px 2px;font-size:12.5px;line-height:17px;font-variant-numeric:tabular-nums;color:var(--txt,#e6e9ef)}
.cinf .cih{display:flex;justify-content:space-between;align-items:baseline;gap:8px;white-space:nowrap}.cinf .cih b{font-weight:750}.cinf .cih small{color:var(--mut,#8b919c);font-size:11px;overflow:hidden;text-overflow:ellipsis}
.cinf .cis{display:flex;flex-wrap:wrap;column-gap:12px;margin-top:2px}.cinf .cis span{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}.cinf .cis i{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}.cinf .cis small{color:var(--mut,#8b919c)}
.cinf .up{color:var(--up,#22c55e)}.cinf .dn{color:var(--dn,#ef4444)}
.shotbtn.shotbtn{display:block;width:100%;margin:10px 0 6px;border:1px solid rgba(255,255,255,.12);border-radius:16px;padding:14px;font-weight:750;font-size:15px;color:var(--txt,#e6e9ef);background:rgba(255,255,255,.05);cursor:pointer;font-family:inherit}
.gml,.gmt{position:absolute;z-index:6;pointer-events:none;font:700 11px/1 Inter,system-ui,sans-serif;color:#fff;padding:3px 5px;border-radius:5px;white-space:nowrap;font-style:normal}.gml{transform:translateY(-50%)}.gmt{transform:translateX(-50%);background:#2a3140}
a#tv-attr-logo,.tv-lightweight-charts a[href*="tradingview"]{display:none!important}
.gband{position:absolute;top:0;bottom:26px;z-index:2;pointer-events:none;display:none;border-left:1px dashed #8b919c;border-right:1px dashed #8b919c}
.cbar{display:flex;align-items:center;gap:6px;padding:6px 0;z-index:8;flex-wrap:nowrap}.cbar .seg.seg,.cbar .pseg.pseg{flex-wrap:nowrap;display:inline-flex}.cbar .seg.seg button,.cbar .pseg.pseg button{padding:5px 7px;font-size:12.5px;min-width:0;white-space:nowrap}
.cbar .cbr{margin-left:auto;display:flex;gap:6px;align-items:center}
.cbar.stk{position:sticky;background:var(--bg,#0b0e14);margin:0 -16px;padding:6px 16px}
.vwrap{position:relative;display:inline-block}
.vbtn{border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.06);color:var(--txt,#e6e9ef);font-weight:650;font-size:12.5px;padding:6px 9px;border-radius:11px;cursor:pointer;white-space:nowrap;font-family:inherit}
.vbtn[aria-expanded=true]{background:color-mix(in srgb,var(--acc,#60a5fa) 24%,transparent)}
.vpan{position:absolute;right:0;top:calc(100% + 6px);z-index:40;min-width:240px;max-width:86vw;background:var(--card2,#1c1f26);border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:6px;box-shadow:0 12px 30px rgba(0,0,0,.5);text-align:left}
.vpan .vrow{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:9px 8px;font-size:13.5px;border-radius:9px;color:var(--txt,#e6e9ef)}
.vpan .vrow+.vrow{border-top:1px solid rgba(255,255,255,.06)}.vpan .vrow.tg{cursor:pointer}.vpan .vrow small{display:block;color:var(--mut,#8b919c);font-size:11.5px}
.vsw{width:36px;height:21px;border-radius:11px;background:rgba(255,255,255,.16);position:relative;flex:none;display:inline-block}.vsw::after{content:'';position:absolute;top:2px;left:2px;width:17px;height:17px;border-radius:50%;background:#fff;transition:left .15s}
.vsw.on{background:var(--acc,#60a5fa)}.vsw.on::after{left:17px}
.vpan .vopt{display:block;width:100%;text-align:left;border:0;background:none;color:var(--txt,#e6e9ef);padding:9px 10px;border-radius:9px;font-size:13.5px;cursor:pointer;font-family:inherit}.vpan .vopt.on{background:color-mix(in srgb,var(--acc,#60a5fa) 22%,transparent);font-weight:700}`;
  document.head.appendChild(css);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const FINE = () => matchMedia('(pointer:fine)').matches;
  // Text auf der Zeitleiste unter dem Chart – überall gleich und kurz
  window.STRIPTXT = () => FINE() ? '◂ ziehen = verschieben · Mausrad = zoomen ▸' : '◂ ziehen = verschieben · zwei Finger = zoomen ▸';
  // Leiste über dem Chart: links Zeitraum, rechts Intervall und Ansicht
  window.cbarHtml = (left, right, stk) => `<div class="cbar${stk ? ' stk' : ''}">${left || ''}<span class="cbr">${right || ''}</span></div>`;
  // Klappfenster („Ansicht ▾“, „Tag ▾“) – bleibt offen, wenn darin umgeschaltet wird
  window.vwBtn = (key, label, inner) => { const o = window.__VWO === key; return `<span class="vwrap"><button class="vbtn" data-vw="${key}" aria-expanded="${o}">${label} ▾</button><div class="vpan"${o ? '' : ' hidden'}>${inner}</div></span>`; };
  window.vwTog = (attr, on, label, sub) => `<div class="vrow tg" ${attr}><span>${label}${sub ? `<small>${sub}</small>` : ''}</span><i class="vsw${on ? ' on' : ''}"></i></div>`;
  window.vwRow = (label, html) => `<div class="vrow"><span>${label}</span>${html}</div>`;
  document.addEventListener('pointerdown', e => { window.__VWDN = e.target.closest && e.target.closest('.vpan') ? Date.now() : 0; }, true);
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-vw]');
    if (b) { const p = b.parentNode.querySelector('.vpan'), op = p.hidden; document.querySelectorAll('.vpan').forEach(x => x.hidden = true); document.querySelectorAll('[data-vw]').forEach(x => x.setAttribute('aria-expanded', 'false')); p.hidden = !op; b.setAttribute('aria-expanded', String(op)); window.__VWO = op ? b.dataset.vw : null; return; }
    // v45/118: nicht schließen, wenn der Finger in der Ansicht aufgesetzt hat (Ansicht wurde zwischendurch neu gezeichnet) oder das Ziel schon weg ist
    if (!document.contains(e.target) || Date.now() - (window.__VWDN || 0) < 900) return;
    if (!(e.target.closest && e.target.closest('.vpan'))) { document.querySelectorAll('.vpan').forEach(x => x.hidden = true); document.querySelectorAll('[data-vw]').forEach(x => x.setAttribute('aria-expanded', 'false')); window.__VWO = null; } }, true);
  // Infozeile und Messen. S = [{nm, col, d: [[Tag, Wert], …]}], die erste Linie ist die Hauptlinie
  window.gMeasure = function(el, ch, o){ if (!el || !ch || !o || !o.S) return null; const S = o.S.filter(x => x && x.d && x.d.length), M = S[0]; if (!M) return null;
    const RF = S.reduce((b, x) => (x.d[0][0] < b.d[0][0] || (x.d[0][0] === b.d[0][0] && x.d.length > b.d.length)) ? x : b, S[0]);   // v35: Messen über den ganzen Zeitraum, nicht nur dort, wo die erste Linie beginnt
    el.style.position = 'relative'; el.style.touchAction = 'pan-y';
    let inf = el.previousElementSibling; if (!inf || !inf.classList.contains('cinf')) { inf = document.createElement('div'); inf.className = 'cinf'; el.before(inf); }
    el.querySelectorAll(':scope > .mk, :scope > .gband').forEach(x => x.remove());
    const mk = document.createElement('div'); mk.className = 'mk'; const band = document.createElement('div'); band.className = 'gband'; el.append(mk, band);
    const ts = ch.timeScale(), nf = (v, d) => v.toLocaleString('de-DE', {maximumFractionDigits: d}), cs = getComputedStyle(document.documentElement), UP = cs.getPropertyValue('--up').trim() || '#22c55e', DN = cs.getPropertyValue('--dn').trim() || '#ef4444';
    const fv = o.fv || (v => o.pct ? nf(v, 1) + ' %' : nf(v, Math.abs(v) >= 1000 ? 0 : 2) + ' €');
    const at = (d, q) => { if (!d.length || q < d[0][0]) return null; let lo = 0, hi = d.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (d[m][0] <= q) lo = m; else hi = m - 1; } return d[lo]; };
    const tday = t => Math.round((typeof t === 'number' ? t : Date.UTC(t.year, t.month - 1, t.day) / 1000) / 86400);
    const plotW = () => el.clientWidth - ((ch.priceScale('right').width && ch.priceScale('right').width()) || 0);
    // v35: Finger am Rand – der Punkt bleibt am Rand des sichtbaren Charts, statt hängen zu bleiben
    const dayX = x => { const W = plotW(); x = Math.max(1, Math.min(W - 2, x)); let t = ts.coordinateToTime(x);
      if (t == null) { try { const vr = ts.getVisibleRange(); if (vr) t = x > W / 2 ? vr.to : vr.from; } catch (e) {} }
      return t == null ? null : tday(t); };
    const pick = x => { const d = dayX(x); if (d == null) return null; const p = at(RF.d, d) || RF.d[0]; return RF === M ? p : [p[0], (at(M.d, p[0]) || [0, null])[1]]; };
    const ds = d => new Date(d * 864e5).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'});
    const HINT = FINE() ? 'Klicken: Wert · ziehen: messen' : '1 Finger Wert · 2 Finger messen';
    const chip = (s, h) => `<span><i style="background:${s.col}"></i>${s.nm ? esc(s.nm) + ' ' : ''}${h}</span>`, hideV = o.priv && !o.pct;
    const chg = (a, b) => { if (o.pct) { const d = b - a; return `<b class="${d >= 0 ? 'up' : 'dn'}">${d >= 0 ? '+' : '−'}${nf(Math.abs(d), 1)} %-Pkt.</b>`; } const p = a ? (b / a - 1) * 100 : 0;
      return `<b class="${p >= 0 ? 'up' : 'dn'}">${p >= 0 ? '+' : '−'}${nf(Math.abs(p), 1)} %</b>${hideV ? '' : ` <small>${b - a >= 0 ? '+' : '−'}${fv(Math.abs(b - a))}</small>`}`; };
    const draw = qs => { const W = el.clientWidth - ((ch.priceScale('right').width && ch.priceScale('right').width()) || 0), H = el.clientHeight - ((ts.height && ts.height()) || 26), MC = M.col;
      mk.innerHTML = qs.map(q => { const x = ts.timeToCoordinate(q[0] * 86400), y = o.main && q[1] != null ? o.main.priceToCoordinate(q[1]) : null; if (x == null) return '';
        return `<i class="mkv" style="left:${x}px;height:${H}px"></i>` + (y == null ? '' : `<i class="mkh" style="left:${x}px;top:${y}px;width:${Math.max(0, W - x)}px;border-color:${MC}"></i><i class="mkd" style="left:${x}px;top:${y}px;background:${MC}"></i>${hideV ? '' : `<b class="gml" style="left:${W + 2}px;top:${y}px;background:${MC}">${fv(q[1])}</b>`}`)
          + `<b class="gmt" style="left:${x}px;top:${H + 3}px">${ds(q[0])}</b>`; }).join(''); };   // v37: Preis an der Skala und Datum an der Zeitachse – direkt im Chart ablesbar
    let state = 0, cur = null;
    const idle = () => { state = 0; cur = null; const l = M.d[M.d.length - 1]; inf.innerHTML = `<div class="cih"><span>${hideV || o.noIdleVal ? '' : `<b>${fv(l[1])}</b> `}<small>${ds(l[0])}</small></span><small>${HINT}</small></div><div class="cis"></div>`; mk.innerHTML = ''; band.style.display = 'none'; };
    const OH = o.ohlc || null;
    const one = a => { if (!a) return; state = 1; cur = a[0];
      if (OH) { const k = at(OH, a[0]); if (k) { const pc = k[1] ? (k[4] / k[1] - 1) * 100 : 0, sp = o.span ? o.span(k[0]) : 1;   // v35: Kerze – Schluss groß, Eröffnung/Hoch/Tief klein darunter
        inf.innerHTML = `<div class="cih"><span><b>${sp > 1 ? ds(k[0]).slice(0, 6) + '–' + ds(k[0] + sp - 1) : ds(k[0])}</b> · <b>${hideV ? '' : fv(k[4])}</b> <b class="${pc >= 0 ? 'up' : 'dn'}">${pc >= 0 ? '+' : '−'}${nf(Math.abs(pc), 2)} %</b></span><small>${HINT}</small></div><div class="cis"><small>${hideV ? '' : `Eröffn. ${fv(k[1])} · Hoch ${fv(k[2])} · Tief ${fv(k[3])}`}</small></div>`; draw([[k[0], k[4]]]); band.style.display = 'none'; return; } }
      inf.innerHTML = `<div class="cih"><b>${ds(a[0])}</b><small>${HINT}</small></div><div class="cis">${S.map(s => { const v = at(s.d, a[0]); return v ? chip(s, hideV ? '' : `<b>${fv(v[1])}</b>`) : ''; }).join('')}</div>`; draw([a]); band.style.display = 'none'; };
    const two = (a, b) => { if (!a || !b || a[0] === b[0]) return; if (a[0] > b[0]) [a, b] = [b, a]; state = 2;
      inf.innerHTML = `<div class="cih"><b>${ds(a[0])} → ${ds(b[0])}</b><small>${b[0] - a[0]} Tage</small></div><div class="cis">${S.map(s => { const va = at(s.d, a[0]), vb = at(s.d, b[0]); return va && vb ? chip(s, chg(va[1], vb[1])) : ''; }).join('')}</div>`; draw([a, b]);
      const x1 = ts.timeToCoordinate(a[0] * 86400), x2 = ts.timeToCoordinate(b[0] * 86400), up = b[1] >= a[1]; if (x1 != null && x2 != null) { band.style.left = Math.min(x1, x2) + 'px'; band.style.width = Math.abs(x2 - x1) + 'px'; band.style.background = `color-mix(in srgb,${up ? UP : DN} 12%,transparent)`; band.style.display = 'block'; } };
    const rx = cx => cx - el.getBoundingClientRect().left; let tw = false, tap = null, scrub = null;
    el.addEventListener('touchstart', e => { if (e.target.closest('.pstrip')) return; if (e.touches.length >= 2) { tw = true; tap = null; scrub = null; two(pick(rx(e.touches[0].clientX)), pick(rx(e.touches[1].clientX))); e.preventDefault(); }
      else { tap = {x: e.touches[0].clientX, y: e.touches[0].clientY, t: Date.now()}; scrub = null; } }, {passive: false});
    el.addEventListener('touchmove', e => { if (tw && e.touches.length >= 2) { two(pick(rx(e.touches[0].clientX)), pick(rx(e.touches[1].clientX))); e.preventDefault(); return; }
      if (tap && e.touches.length === 1) { const dx = e.touches[0].clientX - tap.x, dy = e.touches[0].clientY - tap.y; if (scrub == null && Math.hypot(dx, dy) > 6) scrub = Math.abs(dx) >= Math.abs(dy);   // waagerecht = Wert mitziehen, senkrecht = Seite scrollen
        if (scrub) { one(pick(rx(e.touches[0].clientX))); e.preventDefault(); } } }, {passive: false});
    el.addEventListener('touchend', e => { if (tw) { if (!e.touches.length) tw = false; return; } if (scrub) { scrub = null; tap = null; return; }
      if (tap && Date.now() - tap.t < 400 && e.changedTouches[0]) { const a = pick(rx(e.changedTouches[0].clientX)); if (a && state === 1 && cur === a[0]) idle(); else one(a); } tap = null; });
    let md = null, mv = false; el.addEventListener('mousedown', e => { if (e.target.closest('.pstrip') || e.button) return; md = e.clientX; mv = false; e.preventDefault(); });
    el.addEventListener('mousemove', e => { if (md != null) { if (Math.abs(e.clientX - md) > 6) { mv = true; two(pick(rx(md)), pick(rx(e.clientX))); } } else if (state !== 2) one(pick(rx(e.clientX))); });
    addEventListener('mouseup', e => { if (md == null) return; const x = md; md = null; if (!mv) { const a = pick(rx(x)); if (state === 2) one(a); else one(a); } });
    el.addEventListener('mouseleave', () => { if (md == null && state === 1) idle(); });
    try { ts.subscribeVisibleLogicalRangeChange(() => { if (state === 0) return; mk.innerHTML = ''; band.style.display = 'none'; }); } catch (e) {}
    idle(); return {idle}; };
})();
</script><script>
/* v74/v136/v48: Sicherheitsabfrage vor allem, was Daten, Schlüssel oder Verbindungen löscht – alle drei Apps gleich */
window.sure = m => { try { return window.confirm(m + '\n\nDas lässt sich nicht rückgängig machen.'); } catch (e) { return false; } };
/* v35/v108/v26: „Bilder für Claude“ – alle drei Apps gleich. Schaltet Inkognito ein (Beträge als Punkte), geht die wichtigsten Seiten durch,
   macht von jeder ein Bild und zeigt sie zuerst als Vorschau. Die Bilder entstehen nur auf diesem Gerät; erst „Teilen“ oder „Speichern“ gibt sie heraus. */
(function(){
  const SS = (k, v) => { try { if (v === undefined) return sessionStorage.getItem(k); if (v === null) sessionStorage.removeItem(k); else sessionStorage.setItem(k, v); } catch (e) { return null; } };
  // v36: Inkognito blendet auch Zahlen in Eingabefeldern aus (z. B. Notreserve) – Eintippen geht weiter
  try { if (SS('incog') === '1') document.documentElement.classList.add('incog'); } catch (e) {}
  const icss = document.createElement('style'); icss.textContent = `html.incog input[type=number],html.incog input[inputmode=decimal],html.incog input[inputmode=numeric]{-webkit-text-security:disc}
html.shotwide *{overflow-x:visible!important}html.shotwide .wrap{max-width:none!important}.shotini{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;background:#2a3140;color:#e6e9ef;font-weight:750;font-size:12px;flex:none}`; document.head.appendChild(icss);
  window.claudeShots = () => { SS('shots_prev', SS('incog') || '0'); SS('incog', '1'); SS('shots', '1'); location.reload(); };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const lib = () => window.htmlToImage ? Promise.resolve() : new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/html-to-image@1.11.11/dist/html-to-image.js'; s.onload = ok; s.onerror = () => no(new Error('Bild-Baustein nicht ladbar')); document.head.appendChild(s); });
  const SKIP = new Set(['shotov', 'tabbar', 'nav', 'appbar', 'toast']);
  async function snap(el){ const full = el === document.body || el === document.documentElement;
    // v36: breite Tabellen in voller Breite, fremde Logos als Anfangsbuchstaben, Zahlen in Eingabefeldern als Punkte
    let ex = 0; el.querySelectorAll('*').forEach(n => { if (n.scrollWidth > n.clientWidth + 4 && n.getClientRects().length && n.querySelector('table')) { const ox = getComputedStyle(n).overflowX; if (ox === 'auto' || ox === 'scroll') ex = Math.max(ex, n.scrollWidth - n.clientWidth); } });
    el.querySelectorAll('table').forEach(tb => { if (!tb.getClientRects().length) return; const w = Math.max(tb.scrollWidth, tb.getBoundingClientRect().width); ex = Math.max(ex, Math.ceil(w - el.clientWidth + 48)); });   // v39: Breite direkt an der Tabelle messen
    const undo = []; el.querySelectorAll('img').forEach(im => { const src = im.currentSrc || im.src || ''; if (!src || src.startsWith('data:') || src.startsWith(location.origin)) return; const r = im.getBoundingClientRect(), sz = Math.max(16, Math.round(r.width || 28));
      const par = im.parentElement, own = par ? [...par.childNodes].some(c => c !== im && (c.nodeType === 3 || (c.nodeType === 1 && c.tagName !== 'IMG')) && /^[A-Za-zÄÖÜ0-9]{1,3}$/.test(c.textContent.trim())) : false;   // v38: nur echte Logo-Buchstaben (1–3 Zeichen), nicht der Name daneben
      if (own) { const d0 = im.style.display; im.style.display = 'none'; undo.push(() => { im.style.display = d0; }); return; }   // v37: Buchstaben stehen schon darunter – nur das Bild ausblenden
      const tx = im.alt || im.title || ((im.closest('tr,li,a,button,.row,.card') || {}).innerText || ''), m = tx.match(/[A-Za-zÄÖÜäöü]/), t = m ? m[0].toUpperCase() : '·';   // v37: erster Buchstabe, nicht die Rangnummer
      const sp = document.createElement('span'); sp.className = 'shotini'; sp.style.width = sp.style.height = sz + 'px'; sp.textContent = t; im.before(sp); const d0 = im.style.display; im.style.display = 'none'; undo.push(() => { sp.remove(); im.style.display = d0; }); });
    el.querySelectorAll('input').forEach(i => { const ty = (i.type || '').toLowerCase(); if (!(ty === 'number' || /decimal|numeric/.test(i.inputMode || '') || (ty === 'text' && /\d{3}/.test(i.value)))) return; if (!i.value) return; const v = i.value; i.type = 'text'; i.value = '••••'; undo.push(() => { i.type = ty; i.value = v; }); });
    if (ex) { document.documentElement.classList.add('shotwide');
      // v40: Eltern der Tabellen dürfen nichts abschneiden – „overflow-x: visible“ allein reicht nicht, wenn oben/unten „hidden“ steht (Apple „Meine Transaktionen“)
      el.querySelectorAll('table').forEach(tb => { if (!tb.getClientRects().length) return; for (let n = tb.parentElement; n && n !== el.parentElement; n = n.parentElement) { const cs = getComputedStyle(n); if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible' || cs.maxWidth !== 'none') { const o0 = n.style.overflow, m0 = n.style.maxWidth, h0 = n.style.maxHeight, hh = n.style.height; n.style.setProperty('overflow', 'visible', 'important'); n.style.setProperty('max-width', 'none', 'important');
        // v45/118: auch keine feste Höhe – sonst ragt die Tabelle über den Text darunter (Krypto „Meine Transaktionen“)
        if (cs.maxHeight !== 'none') n.style.setProperty('max-height', 'none', 'important'); if (n.style.height || /px$/.test(cs.height) && n.scrollHeight > n.clientHeight + 2) n.style.setProperty('height', 'auto', 'important');
        undo.push(() => { n.style.overflow = o0; n.style.maxWidth = m0; n.style.maxHeight = h0; n.style.height = hh; }); } } }); }
    // v74/v136/v48: Charts (Canvas) vorher als Bild einsetzen – sonst fehlen sie auf dem Bild
    el.querySelectorAll('canvas').forEach(cv => { try { const r = cv.getBoundingClientRect(); if (!r.width || !r.height) return; const url = cv.toDataURL('image/png'); if (!url || url.length < 200) return;
      const im = document.createElement('img'); im.src = url; im.style.cssText = cv.style.cssText; im.style.width = r.width + 'px'; im.style.height = r.height + 'px'; im.width = cv.width; im.height = cv.height;
      cv.before(im); const d0 = cv.style.display; cv.style.display = 'none'; undo.push(() => { im.remove(); cv.style.display = d0; }); } catch (e) {} });
    try { await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const H = full ? document.documentElement.scrollHeight : el.scrollHeight, W = (full ? document.documentElement.clientWidth : el.clientWidth) + Math.min(900, ex);
    const pr = Math.max(0.6, Math.min(1.5, 15000 / Math.max(1, H)));
    const bg = getComputedStyle(document.body).backgroundColor || '#0b0e14';
    return await window.htmlToImage.toPng(el, {pixelRatio: pr, backgroundColor: bg, skipFonts: true, cacheBust: false, imagePlaceholder: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', width: W, height: H,
      style: full ? {width: W + 'px'} : {position: 'static', inset: 'auto', overflow: 'visible', width: W + 'px', height: H + 'px', maxHeight: 'none', transform: 'none'},
      filter: n => !(n && n.id && SKIP.has(n.id)) && !(n && n.classList && (n.classList.contains('vpan') || n.classList.contains('tbox')))}); }
    finally { document.documentElement.classList.remove('shotwide'); undo.reverse().forEach(f => { try { f(); } catch (e) {} }); } }
  async function run(){ const ov = document.createElement('div'); ov.id = 'shotov';
    ov.style.cssText = 'position:fixed;inset:0;z-index:99999;background:rgba(5,7,12,.96);color:#e6e9ef;overflow:auto;padding:18px 16px 40px;font:14px/1.45 Inter,system-ui,sans-serif';
    ov.innerHTML = '<b style="font-size:17px">Bilder für Claude</b><p id="shst" style="color:#8b919c">Bilder werden erstellt …</p>'; document.body.appendChild(ov);
    const st = t => { const e = document.getElementById('shst'); if (e) e.textContent = t; }, out = [];
    try { await lib(); const steps = (window.SHOT_STEPS || (() => [{nm: 'Seite'}]))();
      for (let i = 0; i < steps.length; i++) { const s = steps[i]; st(`Bild ${i + 1} von ${steps.length}: ${s.nm} …`); ov.style.visibility = 'hidden';
        try { if (s.go) await s.go(); if (s.ready) { const t0 = Date.now(); await sleep(250); while (!s.ready() && Date.now() - t0 < (s.max || 20000)) await sleep(200); await sleep(150); } else await sleep(s.wait || 900);   /* v45/118: warten, bis der Inhalt da ist, statt fest 1,6 s */ window.scrollTo(0, 0); const el = (s.el && s.el()) || document.body; out.push({nm: s.nm, url: await snap(el)}); } catch (e) { out.push({nm: s.nm, err: String(e && (e.message || (e.type && 'Bild konnte nicht geladen werden: ' + ((e.target && e.target.src) || e.type).slice(0, 60))) || e).slice(0, 140)}); }
        ov.style.visibility = ''; }
      try { const s0 = (window.SHOT_DONE || (() => {})); await s0(); } catch (e) {}
    } catch (e) { out.push({nm: 'Start', err: String(e && e.message || e)}); }
    for (const x of out) { if (x.url) { try { x.blob = await (await fetch(x.url)).blob(); x.burl = URL.createObjectURL(x.blob); } catch (e) {} } }   // v74/v136/v48: Speichern über Blob – große Bilder klappen so auch am PC
    const ok = out.filter(x => x.url), ts = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '');
    const app = (document.title || 'App').split(/[ ·–-]/)[0].toLowerCase();
    ov.innerHTML = `<b style="font-size:17px">Bilder für Claude</b>
      <p style="color:#8b919c;margin:6px 0 12px">Inkognito war an: Beträge erscheinen als Punkte, Prozente und Kurse bleiben sichtbar. Bitte prüfe die Bilder, bevor du sie schickst. Sie liegen nur auf diesem Gerät. Am einfachsten: „Teilen“ – das schickt alle auf einmal. Chrome speichert oft nur ein Bild pro Tipp, deshalb gibt es unter jedem Bild einen eigenen Knopf.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;position:sticky;top:-18px;background:rgba(5,7,12,.96);padding:8px 0;z-index:2">
        <button id="shsh" style="padding:10px 14px;border-radius:12px;border:0;background:#60a5fa;color:#071018;font-weight:700">Teilen</button>
        <button id="shsv" style="padding:10px 14px;border-radius:12px;border:1px solid #333a46;background:#1c1f26;color:#e6e9ef;font-weight:700">Speichern</button>
        <button id="shcl" style="padding:10px 14px;border-radius:12px;border:1px solid #333a46;background:#1c1f26;color:#e6e9ef;font-weight:700">Schließen</button></div>
      ${out.map((x, i) => `<p style="margin:14px 0 6px"><b>${i + 1}. ${x.nm}</b>${x.err ? ` <span style="color:#ef4444">– fehlgeschlagen: ${x.err.replace(/</g, '&lt;')}</span>` : ''}</p>${x.url ? `<img src="${x.url}" style="width:100%;border:1px solid #333a46;border-radius:10px"><a href="${x.burl || x.url}" download="${app}-${ts}-${i + 1}.png" style="display:inline-block;margin:6px 0 0;color:#60a5fa;font-weight:700">⤓ Dieses Bild speichern</a>` : ''}`).join('')}`;
    const files = async () => Promise.all(ok.map(async (x, i) => new File([x.blob || await (await fetch(x.url)).blob()], `${app}-${ts}-${i + 1}.png`, {type: 'image/png'})));
    document.getElementById('shsh').onclick = async () => { try { const f = await files(); if (navigator.canShare && navigator.canShare({files: f})) await navigator.share({files: f, title: 'Bilder für Claude'}); else alert('Teilen geht hier nicht – bitte „Speichern“.'); } catch (e) {} };
    document.getElementById('shsv').onclick = async () => { for (const [i, x] of ok.entries()) { const a = document.createElement('a'); a.href = x.burl || x.url; a.download = `${app}-${ts}-${i + 1}.png`; document.body.appendChild(a); a.click(); a.remove(); await sleep(450); } };
    document.getElementById('shcl').onclick = () => { const p = SS('shots_prev'); SS('incog', p === '1' ? '1' : null); SS('shots_prev', null); location.reload(); }; }
  window.addEventListener('load', () => { if (SS('shots') !== '1') return; SS('shots', null); setTimeout(run, 2500); });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('[data-shots]')) window.claudeShots(); });
  window.SHOT_BTN = () => `<button class="bigrep shotbtn" data-shots="1" style="text-align:left;width:100%">📷 Bilder für Claude<br><small style="font-weight:400;opacity:.75">Wichtige Seiten als Bilder – Beträge ausgeblendet, erst Vorschau, dann teilen</small></button>`;
})();
</script><script>
/* v42/v115/v33: „Update einspielen“ und „Benachrichtigungen“ – in allen drei Apps gleich (unter „Mehr“).
   Der GitHub-Schlüssel liegt nur im Speicher dieses Browsers (alle drei Apps teilen ihn, gleiche Adresse) und steht nie im Code. */
(function(){
  const OW = (() => { try { const o = localStorage.getItem('ops_owner'); if (o) return o; } catch (e) {} return /\.github\.io$/.test(location.hostname) ? location.hostname.split('.')[0] : 'tomhaecker'; })();
  const REPOS = {Aktien: 'Aktien-Dashboard', Krypto: 'Krypto-Dashboard', Finanzen: OW + '.github.io'};
  const LG = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const LP = (k, v) => { try { if (v == null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) {} };
  const E = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const tok = () => LG('gh_tok') || '';
  const css = document.createElement('style');
  css.textContent = `.ops .orow{display:flex;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid rgba(255,255,255,.07);font-size:13.5px}.ops .orow:last-child{border-bottom:0}
.ops .orow b{font-weight:700}.ops .orow small{display:block;color:var(--mut,#8b919c);font-size:11.5px;margin-top:1px}.ops .orow .grow{flex:1;min-width:0}
.ops .ost{font-size:12px;font-weight:700;white-space:nowrap;padding:3px 8px;border-radius:999px;background:rgba(255,255,255,.08)}.ops .ost.ok{background:rgba(34,197,94,.18);color:#86efac}.ops .ost.bad{background:rgba(239,68,68,.18);color:#fca5a5}.ops .ost.run{background:rgba(96,165,250,.16);color:#93c5fd}
.ops .obtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.06);color:var(--txt,#e6e9ef);border-radius:12px;padding:10px 14px;font:inherit;font-weight:700;font-size:14px;cursor:pointer}
.ops .obtn.pri{background:var(--acc,#60a5fa);border-color:transparent;color:#0b0c0f}.ops .obtn:disabled{opacity:.45}.ops .obar{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 2px}
.ops input.otk{width:100%;box-sizing:border-box;margin-top:8px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);border-radius:12px;color:var(--txt,#e6e9ef);padding:11px 12px;font:inherit;font-size:14px}
.ops .ohd{font-size:12px;font-weight:750;letter-spacing:.04em;text-transform:uppercase;color:var(--mut,#8b919c);margin:14px 0 2px}.ops .note{font-size:12px;color:var(--mut,#8b919c);line-height:1.5;margin:8px 0 0}
.ops .vrow{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:9px 0;font-size:13.5px;color:var(--txt,#e6e9ef);cursor:pointer}.ops .vrow+.vrow{border-top:1px solid rgba(255,255,255,.06)}.ops .vrow small{display:block;color:var(--mut,#8b919c);font-size:11.5px}.ops a{color:var(--acc,#60a5fa)}
#opsPill{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(74px + env(safe-area-inset-bottom));z-index:60;background:#1c2230;border:1px solid rgba(255,255,255,.14);color:#e6e9ef;border-radius:999px;padding:7px 13px;font:700 12.5px/1.2 Inter,system-ui,sans-serif;box-shadow:0 6px 20px rgba(0,0,0,.45);display:none;white-space:nowrap}
#opsPill.on{display:block}
/* v90: Knöpfe sichtbar drücken – in allen drei Apps gleich */
button, .obtn, .chip, [role="button"] { transition: filter .3s ease, transform .3s ease, background-color .3s ease; -webkit-tap-highlight-color: transparent; }
button:active, .obtn:active, .chip:active, [role="button"]:active { filter: brightness(1.35); transform: scale(.97); transition: none; }`;
  document.head.appendChild(css);
  document.addEventListener('touchstart', () => {}, {passive: true});   // damit :active auch bei Touch greift

  // ---------- GitHub
  async function gh(path, opt){ opt = opt || {};
    const r = await fetch('https://api.github.com' + path, {method: opt.method || 'GET', body: opt.body ? JSON.stringify(opt.body) : undefined,
      headers: Object.assign({'Accept': opt.raw ? 'application/vnd.github.raw' : 'application/vnd.github+json', 'Authorization': 'Bearer ' + tok(), 'X-GitHub-Api-Version': '2022-11-28'}, opt.body ? {'Content-Type': 'application/json'} : {}), cache: 'no-store'});
    if (!r.ok) { let m = ''; try { m = (await r.json()).message || ''; } catch (e) {} const er = new Error(r.status + ' ' + m); er.status = r.status; throw er; }
    return opt.raw ? r.text() : (r.status === 204 ? {} : r.json()); }
  const b64 = str => { const b = new TextEncoder().encode(str); let s = ''; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); return btoa(s); };
  const ub64 = s => { const bin = atob((s || '').replace(/\n/g, '')); const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return new TextDecoder().decode(u); };
  const errTxt = e => e && e.status === 401 ? 'Schlüssel ungültig oder abgelaufen' : e && (e.status === 403 || e.status === 404) ? 'kein Zugriff – Rechte des Schlüssels prüfen' + (String(e.message).includes('workflow') ? ' (für die Steuerdatei: „Workflows: Lesen und Schreiben“)' : '') : String(e && e.message || e).slice(0, 120);

  // Datei erkennen – an der ersten Zeile, nicht am Dateinamen („update (1).py“ ist egal)
  function ident(txt){ const h = txt.slice(0, 4000); let m;
    if ((m = h.match(/^#\s*(Aktien|Krypto)-Dashboard\s+–\s+Version\s+(\d+)/m))) return {app: m[1], repo: REPOS[m[1]], path: 'update.py', v: +m[2], what: 'update.py'};
    if ((m = h.match(/^#\s*(Aktien|Krypto)-Dashboard Steuerdatei(?:\s+–\s+Version\s+(\d+))?/m))) return {app: m[1], repo: REPOS[m[1]], path: '.github/workflows/update.yml', v: +(m[2] || 0), what: 'Steuerdatei'};
    if ((m = h.match(/<meta name="app-version" content="Finanzen Version (\d+)/))) return {app: 'Finanzen', repo: REPOS.Finanzen, path: 'index.html', v: +m[1], what: 'index.html'};
    if ((m = h.match(/^\/\/ Finanzen Service Worker – Version (\d+)/m))) return {app: 'Finanzen', repo: REPOS.Finanzen, path: 'sw.js', v: +m[1], what: 'sw.js'};
    if ((m = h.match(/"name":\s*"(Finanzen|Aktien|Krypto)"[\s\S]*"x_version":\s*(\d+)/))) return {app: m[1], repo: REPOS[m[1]], path: 'manifest.webmanifest', v: +m[2], what: 'App-Symbol-Einstellung'};
    return null; }

  // ---------- Aufträge (bleiben gespeichert, damit jede App den Stand zeigt)
  const JK = 'ops_jobs';
  const jobs = () => { try { return JSON.parse(LG(JK) || '[]').filter(j => !(['up', 'pushed', 'run', 'wait'].includes(j.st) && Date.now() - (j.t || 0) > 60 * 60e3)); } catch (e) { return []; } };   // v55: über 1 Stunde „läuft“ = nicht mehr verfolgt → weg
  const saveJobs = J => { LP(JK, JSON.stringify(J.slice(-12))); paint(); };
  const ST = {wait: ['erkannt', ''], up: ['wird hochgeladen …', 'run'], pushed: ['hochgeladen · Lauf startet …', 'run'], run: ['läuft …', 'run'], ok: ['fertig ✓', 'ok'], bad: ['Fehler ✗', 'bad'], rwait: ['Lauf wartet …', 'run'], skip: ['schon drauf', ''], old: ['älter – nicht hochgeladen', 'bad']};
  let pick = [];   // ausgewählte Dateien, noch nicht hochgeladen

  async function onFiles(list){ pick = []; paint();
    for (const f of list) { let im = f.name.match(/^(finanzen|aktien|krypto)-icon-(192|512|maskable-512)(?: ?\(\d+\))?\.png$/i);
      // v45/118: Bilder am Inhalt erkennen (PNG-Kennung und Größe), nicht am Namen – Handys benennen Dateien beim Auswählen oft um
      if (!im) { try { const h = new Uint8Array(await f.slice(0, 32).arrayBuffer()); if (h[0] === 0x89 && h[1] === 0x50 && h[2] === 0x4E && h[3] === 0x47) { const w = (h[16] << 24 | h[17] << 16 | h[18] << 8 | h[19]) >>> 0, hh = (h[20] << 24 | h[21] << 16 | h[22] << 8 | h[23]) >>> 0;
          const app = (f.name.match(/aktien|krypto|finanzen/i) || ['finanzen'])[0];
          if (w === hh && (w === 192 || w === 512)) { let sz = String(w); if (w === 512) { let mask = /mask/i.test(f.name); if (!/mask|icon-512/i.test(f.name)) { try { const bm = await createImageBitmap(f), cv = document.createElement('canvas'); cv.width = cv.height = 8; const cx = cv.getContext('2d'); cx.drawImage(bm, 0, 0, 8, 8); mask = cx.getImageData(0, 0, 1, 1).data[3] > 200; } catch (e) {} } if (mask) sz = 'maskable-512'; }
            im = [f.name, app, sz]; }
          else { pick.push({name: f.name, bad: `Bild ${w}×${hh} – kein App-Symbol (192 oder 512)`}); continue; } } } catch (e) {} }
      if (im) { const app = im[1][0].toUpperCase() + im[1].slice(1).toLowerCase(), bin = new Uint8Array(await f.arrayBuffer()); let s = ''; for (let i = 0; i < bin.length; i += 0x8000) s += String.fromCharCode.apply(null, bin.subarray(i, i + 0x8000));
        pick.push({app, repo: REPOS[app], path: `${im[1].toLowerCase()}-icon-${im[2]}.png`, v: 0, what: 'App-Symbol ' + im[2], name: f.name, b64: btoa(s), cur: 0, chk: 'Bild', go: true, img: 1}); continue; }
      const txt = await f.text(), id = ident(txt);
      pick.push(id ? Object.assign(id, {name: f.name, txt, cur: null, chk: 'prüfe …'}) : {name: f.name, bad: 'unbekannte Datei'}); }
    paint();
    for (const p of pick) { if (p.bad || p.img) continue;
      try { const cur = await gh(`/repos/${OW}/${p.repo}/contents/${p.path}`, {raw: true}); const c = ident(cur); p.cur = c ? c.v : 0; }
      catch (e) { p.cur = e.status === 404 ? 0 : null; if (p.cur === null) p.err = errTxt(e); }
      p.chk = p.err ? p.err : p.cur == null ? '' : p.v < p.cur ? `älter als im Repo (${p.cur})` : p.v === p.cur && p.cur ? 'gleiche Version schon im Repo' : `${p.cur || '–'} → ${p.v}`;
      p.go = !p.err && !(p.cur && p.v < p.cur) && !(p.cur && p.v === p.cur); paint(); } }

  async function upload(){ const todo = pick.filter(p => p.go); if (!todo.length) return;
    const J = jobs(), byRepo = {}; todo.forEach(p => { (byRepo[p.repo] = byRepo[p.repo] || []).push(p); });
    pick = []; const now = Date.now();
    Object.entries(byRepo).forEach(([repo, L]) => J.push({id: now + repo, repo, app: L[0].app, what: L.map(p => p.what + (p.img ? '' : ' ' + p.v)).join(' + '), st: 'up', t: now, files: L.map(p => ({path: p.path, v: p.v}))}));
    saveJobs(J);
    for (const [repo, L] of Object.entries(byRepo)) { const jid = now + repo;
      try {   // alle Dateien eines Repos in einem Schritt → nur ein GitHub-Lauf
        const info = await gh(`/repos/${OW}/${repo}`), br = info.default_branch || 'main';
        const ref = await gh(`/repos/${OW}/${repo}/git/ref/heads/${br}`), head = ref.object.sha, cm = await gh(`/repos/${OW}/${repo}/git/commits/${head}`);
        const tree = [];
        for (const p of L) { const bl = await gh(`/repos/${OW}/${repo}/git/blobs`, {method: 'POST', body: {content: p.b64 || b64(p.txt), encoding: 'base64'}}); tree.push({path: p.path, mode: '100644', type: 'blob', sha: bl.sha}); }
        const tr = await gh(`/repos/${OW}/${repo}/git/trees`, {method: 'POST', body: {base_tree: cm.tree.sha, tree}});
        const nc = await gh(`/repos/${OW}/${repo}/git/commits`, {method: 'POST', body: {message: `Update über die App: ${L.map(p => p.what + ' ' + p.v).join(', ')}`, tree: tr.sha, parents: [head]}});
        await gh(`/repos/${OW}/${repo}/git/refs/heads/${br}`, {method: 'PATCH', body: {sha: nc.sha}});
        setJob(jid, {st: 'pushed', sha: nc.sha, tp: Date.now()});
      } catch (e) { setJob(jid, {st: 'bad', msg: errTxt(e)}); } }
    poll(); }
  function setJob(id, o){ const J = jobs(), j = J.find(x => x.id === id); if (j) Object.assign(j, o); saveJobs(J); }

  // übliche Dauer in Sekunden: Median der letzten 10 erfolgreichen Läufe derselben Art (6 Stunden gemerkt)
  async function durOf(repo, wid){ try { const k = repo + '|' + wid, C = JSON.parse(LG('ops_dur') || '{}'); let d = C[k];
      if (!d || d.n !== 10 || Date.now() - d.at > 6 * 3600e3) { const q = await gh(`/repos/${OW}/${repo}/actions/workflows/${wid}/runs?status=success&per_page=10`);
        const L = (q.workflow_runs || []).map(x => (Date.parse(x.updated_at) - Date.parse(x.run_started_at || x.created_at)) / 1000).filter(x => x > 5 && x < 6 * 3600).sort((a, b) => a - b), m = L.length >> 1;
        d = {s: L.length ? (L.length % 2 ? L[m] : (L[m - 1] + L[m]) / 2) : null, at: Date.now(), n: 10}; C[k] = d; localStorage.setItem('ops_dur', JSON.stringify(C)); }
      return d.s; } catch (e) { return null; } }

  // ---------- Läufe, die durch Zusammenführen/Hochladen oder per Hand gestartet wurden (v92/Aktien) – direkt von GitHub, regelmäßige Läufe zählen nicht
  let GR = [], grT = null, grBusy = false, grSig = '';
  async function verAt(repo, app, sha){ const k = repo + '|' + sha; let C = {}; try { C = JSON.parse(LG('ops_ver') || '{}'); } catch (e) {} if (C[k]) return C[k];
    try { const c = ident(await gh(`/repos/${OW}/${repo}/contents/${app === 'Finanzen' ? 'index.html' : 'update.py'}?ref=${sha}`, {raw: true})); if (!c || !c.v) return null;
      C[k] = c.v; const K = Object.keys(C); K.slice(0, Math.max(0, K.length - 30)).forEach(x => { delete C[x]; }); LP('ops_ver', JSON.stringify(C)); return c.v; } catch (e) { return null; } }
  async function runsLoad(){ clearTimeout(grT); if (grBusy) return; if (!tok()) { GR = []; return; } grBusy = true; const out = [];
    for (const [app, repo] of Object.entries(REPOS)) { const fin = app === 'Finanzen';
      try { let L = []; for (const ev of fin ? [''] : ['event=push&', 'event=workflow_dispatch&']) L = L.concat((await gh(`/repos/${OW}/${repo}/actions/runs?${ev}per_page=10`)).workflow_runs || []);
        const seen = {};
        L = L.filter(x => (fin ? /pages/i.test((x.name || '') + (x.path || '')) && x.event !== 'schedule' : true) && /^(main|master)$/.test(x.head_branch || '') && (x.triggering_actor || x.actor || {}).login !== 'github-actions[bot]' || (fin && x.event === 'dynamic' && /pages/i.test(x.name || '')))
          .filter(x => { const old = seen[x.workflow_id]; seen[x.workflow_id] = 1; return !(old && x.conclusion === 'cancelled'); })          // von einem neueren Lauf abgelöst
          .filter(x => x.status !== 'completed' ? Date.now() - Date.parse(x.created_at) < 6 * 3600e3 : Date.now() - Date.parse(x.updated_at) < 60 * 60e3);
        for (const x of L) { const v = await verAt(repo, app, x.head_sha), done = x.status === 'completed', ok = x.conclusion === 'success';
          const o = {id: 'r' + x.id, gh: 1, app, repo, sha: x.head_sha, t: Date.parse(x.created_at), url: x.html_url, rs: Date.parse(x.run_started_at || x.created_at),
            what: (v ? 'Version ' + v : 'Version ?') + (/kurse\.ya?ml$/.test(x.path || '') ? ' · Kursarchiv' : ''),
            st: done ? (ok ? 'ok' : 'bad') : x.status === 'in_progress' ? 'run' : 'rwait',
            msg: done ? (ok ? '' : x.conclusion === 'cancelled' ? 'von GitHub abgebrochen' : 'Lauf: ' + (x.conclusion || '?')) : fin ? 'neue Version im Repo, Seite wird veröffentlicht' : x.event === 'workflow_dispatch' ? 'per Hand gestartet' : ''};
          if (!done) o.dur = await durOf(repo, x.workflow_id);
          out.push(o); } }
      catch (e) { GR.filter(x => x.app === app).forEach(x => out.push(x)); } }          // GitHub gerade nicht erreichbar: letzten Stand behalten
    GR = out; grBusy = false; const act = GR.some(x => x.st === 'run' || x.st === 'rwait'), sig = JSON.stringify(GR.map(x => [x.id, x.st, x.what, etaTxt(x)]));
    if (sig !== grSig) { grSig = sig; paint(); }
    if (document.getElementById('opsbox')) grT = setTimeout(runsLoad, act ? 20000 : 60000); }
  const runRows = J => { const cl = +(LG('ops_rclr') || 0), sh = new Set(J.filter(j => j.sha).map(j => j.repo + j.sha)); return GR.filter(x => x.t > cl && !sh.has(x.repo + x.sha)); };          // eigene Uploads stehen schon in der Liste

  let pt = null;
  async function poll(){ clearTimeout(pt); const J = jobs(), act = J.filter(j => j.sha && (j.st === 'pushed' || j.st === 'run'));
    if (!act.length || !tok()) return;
    for (const j of act) { try { const r = await gh(`/repos/${OW}/${j.repo}/actions/runs?head_sha=${j.sha}&per_page=10`), RR = r.workflow_runs || [];
        // v52/124/40: alle Abläufe zu diesem Upload beachten – der Hauptlauf (update.yml) zählt; „fertig“ erst, wenn keiner mehr läuft
        const main = RR.find(x => /update\.ya?ml$/.test(x.path || '')) || RR.find(x => !/pages/i.test(x.name || '')) || RR[0], busy = RR.find(x => x.status !== 'completed');
        let run = main; if (run && run.status === 'completed' && busy) run = Object.assign({}, busy);
        if (run && run.status === 'completed' && run.conclusion === 'cancelled') { setJob(j.id, {st: 'bad', url: run.html_url, msg: 'von GitHub abgebrochen – unter „Daten neu holen“ bzw. bei GitHub neu starten', te: Date.now()}); continue; }
        if (!run) { if (Date.now() - (j.tp || j.t) > 6 * 60e3) setJob(j.id, {st: 'ok', msg: 'kein Lauf nötig'}); continue; }
        if (run.status !== 'completed') { const o = {st: 'run', url: run.html_url, rs: Date.parse(run.run_started_at || run.created_at) || null};
          // v47/120/38: geschätzte Restzeit aus der Dauer der letzten erfolgreichen Läufe desselben Ablaufs (Median)
          const d_ = await durOf(j.repo, run.workflow_id); if (d_) o.dur = d_;
          setJob(j.id, o); }
        else setJob(j.id, {st: run.conclusion === 'success' ? 'ok' : 'bad', url: run.html_url, msg: run.conclusion === 'success' ? '' : 'Lauf: ' + run.conclusion, te: Date.now()});
      } catch (e) {} }
    pt = setTimeout(poll, 10000); }

  // ---------- Benachrichtigungen
  const NT = {
    Aktien: [['fail', 'Lauf fehlgeschlagen', 1], ['ver', 'Update fertig (neue Version online)', 1], ['zbd', 'Depotwert oder Favorit in der Kaufzone', 1], ['crash', 'Crash-Barometer „hoch“, Trendbruch, Welt-ETF unter 10-Monats-Linie', 1],
      ['avd', 'Altersvorsorge: umschichten (gewählte Strategie)', 1], ['lb', 'Kauf-Limit erreicht oder nah (Depot und Favoriten)', 1], ['ls', 'Verkaufs-Limit erreicht oder nah (nur Depot, vorerst nur zur Info)', 0], ['zba', 'Andere Aktie in der Kaufzone', 0], ['zs', 'Aktie in der Verkaufszone', 0], ['n3', 'Alle 3 Kauf-Hürden erfüllt', 0], ['week', 'Wochenbericht', 0]],
    Krypto: [['fail', 'Lauf fehlgeschlagen', 1], ['ver', 'Update fertig (neue Version online)', 1], ['sig', 'Bitcoin-Signal der Haupt-Strategie (Kauf, Verkauf, Stop, Nachkauf)', 1], ['week', 'Wochenbericht', 0]]};
  const NC = {}, NS = {};   // geladene Einstellungen je Sparte, Speicher-Status
  async function nLoad(app){ if (!tok()) return; NS[app] = 'lädt …'; paint();
    try { const j = await gh(`/repos/${OW}/${REPOS[app]}/contents/notify.json`); NC[app] = Object.assign({tg: 1, push: 1, t: {}}, JSON.parse(ub64(j.content))); NC[app]._sha = j.sha; NS[app] = '';
      // v49: in der Aktien-App Depot und Favoriten still nachtragen, wenn sie sich geändert haben (nur Prüfsummen, keine Beträge)
      if (app === 'Aktien' && typeof window.OPS_HOLD === 'function' && (JSON.parse(LG('ops_vapid') || 'null') || {}).d) { const a = await depHashes(), b = await depHashes(window.OPS_HOLD), c = NC[app];
        if (a && b && (JSON.stringify(a.slice().sort()) !== JSON.stringify((c.dep || []).slice().sort()) || JSON.stringify(b.slice().sort()) !== JSON.stringify((c.hold || []).slice().sort()))) setTimeout(() => nSave(app), 0); } }
    catch (e) { if (e.status === 404) { NC[app] = {tg: 1, push: 1, t: {}}; NS[app] = ''; } else NS[app] = errTxt(e); }
    paint(); }
  const nGet = (app, k) => { const c = NC[app] || {}; if (k === 'tg' || k === 'push') return c[k] !== 0; const d = (NT[app].find(x => x[0] === k) || [])[2]; return (c.t || {})[k] != null ? !!c.t[k] : !!d; };
  function nSet(app, k, v){ const c = NC[app]; if (!c) return; if (k === 'tg' || k === 'push') c[k] = v ? 1 : 0; else { c.t = c.t || {}; c.t[k] = v ? 1 : 0; } c._dirty = 1; paint(); }
  async function depHashes(fn){ fn = fn || window.OPS_DEP; const d = (JSON.parse(LG('ops_vapid') || 'null') || {}).d; if (!d || typeof fn !== 'function') return null;
    try { const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(d), {name: 'HMAC', hash: 'SHA-256'}, false, ['sign']), out = [];
      for (const s of fn()) { const sg = new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(s))); out.push(Array.from(sg.slice(0, 8)).map(x => x.toString(16).padStart(2, '0')).join('')); }
      return out; } catch (e) { return null; } }
  async function nSave(app, extra){ const c = NC[app]; if (!c) return; NS[app] = 'speichert …'; paint();
    try { const o = {tg: c.tg !== 0 ? 1 : 0, push: c.push !== 0 ? 1 : 0, t: c.t || {}, subs: c.subs || [], dep: c.dep || []};
      if (extra) Object.assign(o, extra(o));
      if (app === 'Aktien') { const av = localStorage.getItem('ak_avd_strat') || c.avds; if (av) o.avds = av;   // v82 (Hub 51): gewählte Altersvorsorge-Strategie für die Benachrichtigung
        const h = await depHashes(); if (h) o.dep = h; const hh = await depHashes(window.OPS_HOLD); if (hh) o.hold = hh; else if (c.hold) o.hold = c.hold; }   // v49: „hold“ = nur Depot (für Verkaufs-Limits)
      const body = {message: 'Benachrichtigungen geändert (über die App)', content: b64(JSON.stringify(o, null, 1))}; if (c._sha) body.sha = c._sha;
      const r = await gh(`/repos/${OW}/${REPOS[app]}/contents/notify.json`, {method: 'PUT', body});
      Object.assign(c, o, {_sha: r.content && r.content.sha, _dirty: 0}); NS[app] = 'gespeichert ✓ – gilt ab dem nächsten Lauf'; }
    catch (e) { NS[app] = errTxt(e); }
    paint(); }
  const u8 = s => { const p = '='.repeat((4 - s.length % 4) % 4), b = atob((s + p).replace(/-/g, '+').replace(/_/g, '/')); return Uint8Array.from(b, c => c.charCodeAt(0)); };
  const b64u = buf => btoa(String.fromCharCode.apply(null, new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  let pushMsg = '';
  async function pushSetup(){ pushMsg = 'richte ein …'; paint();
    try {
      if (!('serviceWorker' in navigator) || !('PushManager' in window)) throw new Error('Dieser Browser kann keine App-Benachrichtigungen');
      const sw = await fetch('/sw.js', {cache: 'no-store'}).catch(() => null); if (!sw || !sw.ok) throw new Error('Erst die Datei sw.js oben über „Update einspielen“ hochladen, 1–2 Minuten warten, dann noch einmal „Einrichten“.');
      const perm = await Notification.requestPermission(); if (perm !== 'granted') throw new Error('Benachrichtigungen wurden nicht erlaubt (Chrome-Einstellungen → Website → Benachrichtigungen)');
      let K = JSON.parse(LG('ops_vapid') || 'null');
      if (!K) { const kp = await crypto.subtle.generateKey({name: 'ECDSA', namedCurve: 'P-256'}, true, ['sign', 'verify']);
        const pub = await crypto.subtle.exportKey('raw', kp.publicKey), jwk = await crypto.subtle.exportKey('jwk', kp.privateKey); K = {pub: b64u(pub), d: jwk.d}; LP('ops_vapid', JSON.stringify(K)); }
      const reg = await navigator.serviceWorker.register('/sw.js', {scope: '/'}); await navigator.serviceWorker.ready;
      let sub = await reg.pushManager.getSubscription();
      if (sub && sub.options && sub.options.applicationServerKey && b64u(sub.options.applicationServerKey) !== K.pub) { await sub.unsubscribe(); sub = null; }
      if (!sub) sub = await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: u8(K.pub)});
      const sj = sub.toJSON();
      for (const app of ['Aktien', 'Krypto']) { if (!NC[app]) await nLoad(app); if (!NC[app]) continue;
        await nSave(app, o => ({push: 1, vpub: K.pub, subs: (o.subs || []).filter(s => s.endpoint !== sj.endpoint).concat([sj]).slice(-3)})); }
      pushMsg = 'Handy angemeldet ✓ – jetzt noch einmal das Secret VAPID_PRIVATE anlegen (siehe unten).'; LP('ops_push', '1');
    } catch (e) { pushMsg = String(e.message || e).slice(0, 160); }
    paint(); }
  // Steuerdateien: nur die Zeile für das Secret VAPID_PRIVATE ergänzen – alles andere (z. B. FRED_KEY) bleibt, wie es ist
  let ymlMsg = '';
  async function ymlPatch(){ ymlMsg = 'prüfe …'; paint(); const out = [];
    for (const app of ['Aktien', 'Krypto']) { const repo = REPOS[app], path = '.github/workflows/update.yml';
      try { const j = await gh(`/repos/${OW}/${repo}/contents/${path}`), y = ub64(j.content);
        let n = y.includes('secrets.VAPID_PRIVATE') ? y : y.replace(/^(\s*)TELEGRAM_TOKEN: \$\{\{ secrets\.TELEGRAM_TOKEN \}\}[ \t]*$/gm, (m, ind) => m + '\n' + ind + 'VAPID_PRIVATE: ${{ secrets.VAPID_PRIVATE }}');
        if (!n.includes('secrets.VAPID_PRIVATE')) { out.push(app + ': Stelle nicht gefunden – bitte Claude Bescheid geben'); continue; }
        n = n.replace(/timeout-minutes:\s*(\d+)/, (m, x) => +x < 60 ? 'timeout-minutes: 60' : m);   // v43: Aktien-Lauf braucht inzwischen fast 30 Minuten
        if (n === y) { out.push(app + ': schon aktuell ✓'); continue; }
        await gh(`/repos/${OW}/${repo}/contents/${path}`, {method: 'PUT', body: {message: 'Steuerdatei: Secret VAPID_PRIVATE für App-Benachrichtigungen', content: b64(n), sha: j.sha}});
        out.push(app + ': ergänzt ✓ (Secret-Zeile, Zeitlimit 60 Min. – startet einen Lauf)'); }
      catch (e) { out.push(app + ': ' + errTxt(e)); } }
    ymlMsg = out.join(' · '); paint(); }
  // v63/131/45: Test mit Prüfbericht – zeigt, woran es auf dem Handy hängt (Erlaubnis, Dienst, sw.js-Version, Anmeldung)
  async function pushTest(){ const d = []; pushMsg = 'prüfe …'; paint();
    try { d.push('Erlaubnis: ' + ({granted: 'ja', denied: 'BLOCKIERT', default: 'noch nicht gefragt'}[Notification.permission] || Notification.permission));
      const reg = await navigator.serviceWorker.getRegistration('/'); if (!reg) throw new Error('kein Hintergrund-Dienst – erst „Einrichten“ tippen');
      try { await reg.update(); } catch (x) {}
      const sv = await fetch('/sw.js', {cache: 'no-store'}).then(r => r.ok ? r.text() : '').then(t => (t.match(/Version (\d+)/) || [])[1] || '?').catch(() => '?');
      d.push('sw.js ' + sv + (reg.active ? '' : ' (noch nicht aktiv)'));
      const sub = await reg.pushManager.getSubscription(); d.push(sub ? 'Handy angemeldet' : 'Handy NICHT angemeldet – „Erneut anmelden“');
      if (Notification.permission !== 'granted') throw new Error('Benachrichtigungen erlauben: Chrome → ⋮ → Einstellungen → Website-Einstellungen → Benachrichtigungen');
      const nm = /Aktien-Dashboard/i.test(location.pathname) ? 'Aktien' : /Krypto-Dashboard/i.test(location.pathname) ? 'Krypto' : 'Finanzen';
      const wait = ms => new Promise(r => setTimeout(r, ms));
      if (reg.active && +sv >= 3) { reg.active.postMessage({test: 1, title: 'Test · ' + nm, url: location.pathname}); await wait(1200); }
      let n = await reg.getNotifications({tag: 'test'});
      if (!n.length) { await reg.showNotification('Test · ' + nm, {body: 'So sieht eine App-Benachrichtigung aus.', icon: '/finanzen-icon-192.png', tag: 'test'}); await wait(500); n = await reg.getNotifications({tag: 'test'}); }
      d.push(n.length ? 'Meldung erzeugt ✓ – siehst du sie nicht, blockiert Android sie: Handy-Einstellungen → Apps → Chrome (bzw. Finanzen) → Benachrichtigungen, und „Nicht stören“ prüfen' : 'Meldung konnte nicht erzeugt werden');
      pushMsg = d.join(' · '); }
    catch (e) { pushMsg = d.concat([String(e.message || e).slice(0, 160)]).join(' · '); } paint(); }

  // ---------- Darstellung
  let showKey = false, tokMsg = '';
  const etaTxt = j => { if (!['run', 'rwait'].includes(j.st) || !j.dur || !j.rs) return ''; const left = (j.dur * 1000 - (j.st === 'run' ? Date.now() - j.rs : 0)) / 60000;
    return left > 0 ? `noch ca. ${Math.max(1, Math.round(left))} Min.` : 'dauert länger als sonst'; };
  // v62/130/45: Kursarchiv – eigene Steuerdatei kurse.yml in beiden Repos, sammelt täglich Minutenkurse in den Zweig „kurse“
  const KURSE_YML = "# Kursarchiv – Minutenkurse sammeln (eigener kleiner Lauf, getrennt vom großen) – Stand v63/v131 · Finanzen 46: macht von selbst weiter, bis die Historie komplett ist · Finanzen 55: 240 Min statt 300, damit GitHub den Lauf nicht abbricht\nname: Kursarchiv\n\non:\n  schedule:\n    - cron: \"41 6 * * *\"   # täglich früh (UTC), nach US-Börsenschluss\n  workflow_dispatch:\n\npermissions:\n  contents: write\n  actions: write      # nur um sich selbst noch einmal zu starten, solange Historie fehlt\n\nconcurrency:\n  group: kurse\n  cancel-in-progress: false\n\njobs:\n  archiv:\n    runs-on: ubuntu-latest\n    timeout-minutes: 340\n    steps:\n      - name: Code holen\n        uses: actions/checkout@v4\n        with:\n          path: code\n      - name: Archiv-Zweig vorbereiten (nur die Liste, ohne die Dateien herunterzuladen)\n        env:\n          TOKEN: ${{ github.token }}\n        run: |\n          URL=\"https://x-access-token:${TOKEN}@github.com/${GITHUB_REPOSITORY}\"\n          if git ls-remote --exit-code --heads \"$URL\" kurse >/dev/null 2>&1; then\n            git clone -q --depth 1 --filter=blob:none --no-checkout --branch kurse \"$URL\" data\n            cd data && git reset -q\n            git ls-tree -r -l HEAD > ../vorhanden.txt\n            git checkout HEAD -- m1/status.json 2>/dev/null || true\n            git checkout HEAD -- k1m/status.json 2>/dev/null || true\n          else\n            mkdir data && cd data && git init -q -b kurse && git remote add origin \"$URL\" && : > ../vorhanden.txt\n          fi\n          git config user.name \"Kursarchiv\"\n          git config user.email \"kursarchiv@users.noreply.github.com\"\n      - name: Minutenkurse holen und speichern\n        env:\n          ALPACA_KEY: ${{ secrets.ALPACA_KEY }}\n          ALPACA_SECRET: ${{ secrets.ALPACA_SECRET }}\n          ARCHIV_MIN: \"240\"\n        run: python3 code/update.py --archiv data\n      - name: Weitermachen, falls noch Historie fehlt\n        env:\n          GH_TOKEN: ${{ github.token }}\n        run: |\n          python3 -c \"import json,os,sys;L=[json.load(open(p)) for p in ('data/m1/status.json','data/k1m/status.json') if os.path.exists(p)];s=L[0] if L else {};m=s.get('more') or (s.get('alpaca') or {}).get('more');sys.exit(0 if m and s.get('new',0)>0 else 1)\" && gh workflow run kurse.yml --ref main -R \"$GITHUB_REPOSITORY\" && echo \"nächster Lauf gestartet\" || echo \"fertig – kein weiterer Lauf nötig\"\n";
  let arcMsg = '', arcSt = {};
  async function arcSetup(){ arcMsg = 'richte ein …'; paint(); const out = [];
    for (const app of ['Aktien', 'Krypto']) { const repo = REPOS[app], path = '.github/workflows/kurse.yml';
      try { let sha; try { const j = await gh(`/repos/${OW}/${repo}/contents/${path}`); sha = j.sha; if (ub64(j.content) === KURSE_YML) { out.push(app + ': schon aktuell ✓'); continue; } } catch (e) { if (e.status !== 404) throw e; }
        await gh(`/repos/${OW}/${repo}/contents/${path}`, {method: 'PUT', body: Object.assign({message: 'Kursarchiv: Steuerdatei kurse.yml', content: b64(KURSE_YML)}, sha ? {sha} : {})});
        out.push(app + ': eingerichtet ✓'); }
      catch (e) { out.push(app + ': ' + errTxt(e)); } }
    arcMsg = out.join(' · ') + ' – läuft täglich gegen 7:41 Uhr, oder jetzt mit „Jetzt sammeln“.'; paint(); arcLoad(); }
  async function arcRun(){ const out = [];
    for (const app of ['Aktien', 'Krypto']) { try { await gh(`/repos/${OW}/${REPOS[app]}/actions/workflows/kurse.yml/dispatches`, {method: 'POST', body: {ref: 'main'}}); out.push(app + ': gestartet ✓'); }
      catch (e) { out.push(app + ': ' + (e.status === 403 ? 'Schlüssel darf keine Läufe starten (Recht „Actions: Read and write“ fehlt) – läuft dann morgen früh von selbst' : errTxt(e))); } }
    arcMsg = out.join(' · '); paint(); }
  async function arcLoad(){ if (!tok()) return;
    for (const [app, base] of [['Aktien', 'm1'], ['Krypto', 'k1m']]) { try { const j = await gh(`/repos/${OW}/${REPOS[app]}/contents/${base}/status.json?ref=kurse`); arcSt[app] = JSON.parse(ub64(j.content)); }
      catch (e) { arcSt[app] = e.status === 404 ? {none: 1} : {e: errTxt(e)}; } }
    paint(); }
  const arcLine = app => { const s = arcSt[app]; if (!s) return 'lädt …'; if (s.none) return 'noch nichts gesammelt'; if (s.e) return s.e;
    const a = s.alpaca, al = !a ? '' : a.info ? ' · Alpaca: ' + a.info : ` · Alpaca-Historie: ${a.done} von ${a.syms} Werten${a.more ? ' (läuft weiter)' : ' ✓'}, ${String(a.mb || 0).replace('.', ',')} MB`;
    const ageD = s.run ? (Date.now() - Date.parse(String(s.run).replace(' UTC', 'Z').replace(' ', 'T'))) / 864e5 : 0, stale = ageD > 2 ? `⚠ seit ${Math.floor(ageD)} Tagen kein Lauf mehr fertig geworden – bei GitHub unter Actions → Kursarchiv nachsehen (grau = abgebrochen) · ` : '';
    return `${stale}zuletzt ${s.run} · ${s.files} Dateien, ${String(s.mb).replace('.', ',')} MB${s.more ? ' · holt noch Historie nach' : ''}${al}${s.err && s.err.length ? ' · ' + s.err.length + ' Hinweis(e): ' + s.err.slice(0, 2).join(' / ') : ''}`; };
  window.OPS_ETA = etaTxt;
  function jobRow(j){ const s0 = ST[j.st] || ['', ''], et = etaTxt(j), s = s0; const age = Math.round((Date.now() - (j.te || j.t)) / 60000);
    return `<div class="orow"><div class="grow"><b>${E(j.app)}</b> · ${E(j.what)}<small>${new Date(j.t).toLocaleString('de-DE', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'})}${et ? ` · <b>${et}</b>` : ''}${j.msg ? ' · ' + E(j.msg) : ''}${j.url ? ` · <a href="${E(j.url)}" target="_blank" rel="noopener">Lauf ansehen</a>` : ''}</small></div><span class="ost ${s[1]}">${s[0]}</span></div>`; }
  // v87 (Hub 53): Stand im Repo – Version und letzter Lauf je App direkt von GitHub (auch auf Geräten ohne eigene Upload-Liste)
  let RS = null, RSt = 0, RSbusy = false;
  async function repoStat(){ if (RSbusy || !tok() || (RS && Date.now() - RSt < 5 * 60e3)) return; RSbusy = true; const o = {};
    for (const [a, r] of Object.entries(REPOS)) { const x = {};
      try { const c = ident(await gh(`/repos/${OW}/${r}/contents/${a === 'Finanzen' ? 'index.html' : 'update.py'}`, {raw: true})); x.v = c && c.v; } catch (e) { x.err = 'Version nicht lesbar'; }
      if (a !== 'Finanzen') try { const j = await gh(`/repos/${OW}/${r}/actions/runs?per_page=1`); const w = (j.workflow_runs || [])[0]; if (w) x.run = {st: w.status, c: w.conclusion, t: w.updated_at, nm: w.name, url: w.html_url}; } catch (e) {}
      o[a] = x; }
    RS = o; RSt = Date.now(); RSbusy = false; paint(); }
  const rsRow = a => { const x = (RS || {})[a]; if (!x) return `<div class="orow"><div class="grow"><b>${a}</b><small>lädt …</small></div></div>`; const R = x.run, when = R && R.t ? new Date(R.t).toLocaleString('de-DE', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'}) : '';
    return `<div class="orow"><div class="grow"><b>${a}</b> · ${x.v ? 'Version ' + x.v : E(x.err || '–')}<small>${R ? (R.st !== 'completed' ? 'Lauf läuft gerade' : R.c === 'success' ? 'letzter Lauf erfolgreich' : 'letzter Lauf: ' + E(R.c || '?')) + ' · ' + when + ' · ' + E(R.nm || '') : a === 'Finanzen' ? 'Seite ohne eigenen Lauf · online' : ''}</small></div>${R ? `<span class="ost ${R.st === 'completed' && R.c !== 'success' ? 'bad' : 'ok'}">${R.st === 'completed' && R.c === 'success' ? '✓' : R.st !== 'completed' ? '…' : '✗'}</span>` : x.v ? '<span class="ost ok">✓</span>' : ''}</div>`; };
  function html(){ const has = !!tok(), J0 = jobs(), J = J0.concat(has ? runRows(J0) : []).sort((a, b) => b.t - a.t), K = JSON.parse(LG('ops_vapid') || 'null'); if (has) setTimeout(repoStat, 0);
    const up = `<h2>Update einspielen</h2><div class="card ops">
      ${has ? `<p class="note" style="margin-top:0">Neue Dateien von Claude hier auswählen – auch mehrere auf einmal. Die App erkennt an der ersten Zeile, wohin jede Datei gehört, und lädt nur neuere Versionen hoch.</p>
        <div class="obar"><button class="obtn pri" data-opspick>Dateien auswählen</button></div>
        ${pick.length ? pick.map(p => `<div class="orow"><div class="grow"><b>${E(p.app || p.name)}</b>${p.what ? ' · ' + E(p.what) : ''}<small>${E(p.name)}</small></div><span class="ost ${p.bad || p.err || (p.cur && p.v <= p.cur) ? 'bad' : p.go ? 'ok' : ''}">${E(p.bad || p.chk || '')}</span></div>`).join('')
          + `<div class="obar"><button class="obtn pri" data-opsgo ${pick.some(p => p.go) ? '' : 'disabled'}>Hochladen (${pick.filter(p => p.go).length})</button><button class="obtn" data-opsclr>Abbrechen</button></div>` : ''}
        <div class="ohd">Stand im Repo</div>${['Finanzen', 'Aktien', 'Krypto'].map(rsRow).join('')}
        ${J.length ? `<div class="ohd">Uploads und Läufe</div>${J.slice(0, 8).map(jobRow).join('')}<div class="obar"><button class="obtn" data-opsjc>Liste leeren</button></div>` : ''}`
      : `<p class="note" style="margin-top:0">Dafür braucht die App einmal einen eigenen GitHub-Schlüssel („Fine-grained token“). Er bleibt nur in diesem Browser.</p>`}
      <div class="ohd">GitHub-Schlüssel</div>
      ${has ? `<div class="orow"><div class="grow">Schlüssel gespeichert<small>gilt in allen drei Apps · ${E(tokMsg)}</small></div><button class="obtn" data-opschk>Prüfen</button><button class="obtn" data-opsdel>Löschen</button></div>`
        : `<input class="otk" type="password" autocomplete="off" placeholder="github_pat_…" data-opstok><div class="obar"><button class="obtn pri" data-opssave>Speichern</button></div>${tokMsg ? `<p class="note">${E(tokMsg)}</p>` : ''}
          <p class="note">So bekommst du ihn: github.com → Profilbild → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token. Ablauf z. B. 90 Tage. Repository access: „Only select repositories“ → ${E(REPOS.Finanzen)}, Aktien-Dashboard, Krypto-Dashboard. Permissions: Contents „Read and write“, Actions „Read-only“, Workflows „Read and write“. Den Schlüssel nur hier eintragen – nie in einen Chat.</p>`}
    </div>`;
    const sec = app => { const c = NC[app]; if (!c) return `<div class="ohd">${app}</div><p class="note">${E(NS[app] || 'lädt …')}</p>`;
      return `<div class="ohd">${app}</div>${vwTog(`data-ont="${app}|tg"`, nGet(app, 'tg'), 'Telegram')}${vwTog(`data-ont="${app}|push"`, nGet(app, 'push'), 'App-Benachrichtigung', c.subs && c.subs.length ? c.subs.length + ' Gerät(e) angemeldet' : 'noch kein Handy angemeldet')}
        ${NT[app].map(([k, l]) => vwTog(`data-ont="${app}|${k}"`, nGet(app, k), l)).join('')}
        <div class="obar"><button class="obtn${c._dirty ? ' pri' : ''}" data-onsave="${app}">Speichern</button></div>${NS[app] ? `<p class="note">${E(NS[app])}</p>` : ''}`; };
    const no = `<h2>Benachrichtigungen</h2><div class="card ops">
      ${!has ? '<p class="note" style="margin-top:0">Erst oben unter „Update einspielen“ den GitHub-Schlüssel eintragen – die Einstellungen liegen im jeweiligen Repo (Datei notify.json, ohne Beträge).</p>'
        : `<p class="note" style="margin-top:0">Gilt für beide Sparten, egal in welcher App du es änderst. Die Meldungen verschickt der GitHub-Lauf, deshalb gilt eine Änderung ab dem nächsten Lauf.</p>${sec('Aktien')}${sec('Krypto')}
        <div class="ohd">App-Benachrichtigungen auf diesem Handy</div>
        <div class="obar"><button class="obtn pri" data-opush>${LG('ops_push') ? 'Erneut anmelden' : 'Einrichten'}</button><button class="obtn" data-optest>Test</button></div>${pushMsg ? `<p class="note">${E(pushMsg)}</p>` : ''}
        ${K ? `<p class="note">Einmalig nötig: In <b>beiden</b> Repos (Aktien-Dashboard und Krypto-Dashboard) unter Settings → Secrets and variables → Actions → New repository secret den Namen <b>VAPID_PRIVATE</b> anlegen und diesen Wert einfügen:</p>
          <div class="obar"><button class="obtn" data-opkey>${showKey ? 'Verbergen' : 'Wert zeigen'}</button><button class="obtn" data-opcopy>Kopieren</button></div>${showKey ? `<p class="note" style="word-break:break-all;font-family:monospace">${E(K.d)}</p>` : ''}
          <p class="note">Danach einmal die Steuerdateien ergänzen – die App fügt nur die Zeile für dieses Secret ein und setzt das Zeitlimit auf 60 Minuten, sonst ändert sich nichts:</p>
          <div class="obar"><button class="obtn" data-opyml>Steuerdateien ergänzen</button></div>${ymlMsg ? `<p class="note">${E(ymlMsg)}</p>` : ''}
          <p class="note">Android kann App-Benachrichtigungen im Stromsparmodus verzögern – Telegram läuft deshalb vorerst parallel weiter.</p>` : ''}`}
    </div>`;
    const arc = has ? `<h2>Kursarchiv</h2><div class="card ops"><p class="note" style="margin-top:0">Sammelt jeden Tag Minutenkurse in einem eigenen kleinen Lauf – Aktien täglich über Yahoo, US-Aktien zusätzlich ab 2016 über Alpaca nachgeholt (Secrets ALPACA_KEY und ALPACA_SECRET im Aktien-Repo), Bitcoin und Ethereum ab 2017, die 10 größten Coins ab jetzt. Liegt im Zweig „kurse“ der Repos, der große Lauf wird dadurch nicht langsamer. Nur öffentliche Kurse.</p>
      <div class="orow"><div class="grow"><b>Aktien</b><small>${E(arcLine('Aktien'))}</small></div></div><div class="orow"><div class="grow"><b>Krypto</b><small>${E(arcLine('Krypto'))}</small></div></div>
      <div class="obar"><button class="obtn pri" data-oparc>Einrichten</button><button class="obtn" data-oparcrun>Jetzt sammeln</button></div>${arcMsg ? `<p class="note">${E(arcMsg)}</p>` : ''}</div>` : '';
    if (has && !arcSt.Aktien && !arcLoad._t) { arcLoad._t = 1; setTimeout(arcLoad, 300); }
    return `<div id="opsbox">${up}${no}${arc}</div>`; }
  function paint(){ if (window.__opsPicking && Date.now() - window.__opsPicking < 120000) return; const b = document.getElementById('opsbox'); if (b) { const y = window.scrollY; b.outerHTML = html(); window.scrollTo(0, y);
      if (tok()) ['Aktien', 'Krypto'].forEach(a => { if (!NC[a] && NS[a] == null) setTimeout(() => nLoad(a), 0); }); if (window.MORE_RE) window.MORE_RE(); } pill(); }
  // v49/121/39: keine Statusleiste mehr auf allen Seiten – was läuft, steht nur unter „Mehr“ → „Update einspielen“
  function pill(){ const q = document.getElementById('opsPill'); if (q) q.remove(); return; }
  function pill0(){ let p = document.getElementById('opsPill'); const act = jobs().filter(j => j.st === 'up' || j.st === 'pushed' || j.st === 'run'), rec = jobs().filter(j => (j.st === 'ok' || j.st === 'bad') && Date.now() - (j.te || j.t) < 3 * 60e3);
    if (!p) { p = document.createElement('div'); p.id = 'opsPill'; document.body.appendChild(p); }
    if (act.length) { p.textContent = `⏳ Update: ${act.map(j => j.app + ' ' + (ST[j.st] || [''])[0] + (etaTxt(j) ? ' ' + etaTxt(j) : '')).join(' · ')}`; p.className = 'on'; }
    else if (rec.length) { p.textContent = rec.map(j => `${j.st === 'ok' ? '✅' : '❌'} ${j.app} ${j.st === 'ok' ? 'fertig' : 'Fehler'}`).join(' · '); p.className = 'on'; }
    else p.className = ''; }
  window.OPS_AVDSYNC = async () => { if (!tok()) return false; if (!NC.Aktien) await nLoad('Aktien'); if (!NC.Aktien) return false; await nSave('Aktien'); return /gespeichert/.test(NS.Aktien || ''); };
  window.OPS_HTML = () => { setTimeout(() => { if (tok()) { ['Aktien', 'Krypto'].forEach(a => { if (!NC[a] && !NS[a]) nLoad(a); }); poll(); runsLoad(); } }, 0); return html(); };

  // v46/119/37: das Auswahlfeld liegt fest außerhalb des Bereichs, der alle 10 s neu gezeichnet wird – sonst geht die Auswahl verloren, während ein Upload läuft
  const fin = () => { let i = document.getElementById('opsFileG'); if (!i) { i = document.createElement('input'); i.type = 'file'; i.multiple = true; i.id = 'opsFileG'; i.setAttribute('data-opsfile', '');
      i.accept = '.py,.html,.js,.json,.webmanifest,.yml,.txt,.png,text/plain,application/octet-stream,application/json,text/html,image/png'; i.style.cssText = 'position:fixed;left:-9999px;width:1px;height:1px;opacity:0';
      i.addEventListener('change', () => { window.__opsPicking = 0; if (i.files && i.files.length) onFiles([...i.files]); i.value = ''; }); document.body.appendChild(i); } return i; };
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('[data-opspick]')) { window.__opsPicking = Date.now(); fin().click(); } });
  window.addEventListener('focus', () => setTimeout(() => { window.__opsPicking = 0; }, 1500));
  document.addEventListener('click', async e => { const t = e.target.closest && e.target.closest('[data-opsgo],[data-opsclr],[data-opsjc],[data-opssave],[data-opsdel],[data-opschk],[data-ont],[data-onsave],[data-opush],[data-optest],[data-opkey],[data-opcopy],[data-opyml],[data-oparc],[data-oparcrun]'); if (!t || !t.closest('.ops')) return;
    const d = t.dataset;
    if (d.opsgo != null) upload();
    else if (d.opsclr != null) { pick = []; paint(); }
    else if (d.opsjc != null) { LP('ops_rclr', String(Date.now())); saveJobs(jobs().filter(j => j.st === 'up' && Date.now() - j.t < 5 * 60e3)); }   // v55: alles weg außer einem Upload, der gerade wirklich läuft   // v62/130/45: hängengebliebene Uploads mit wegräumen
    else if (d.opssave != null) { const v = (document.querySelector('[data-opstok]') || {}).value || ''; if (!/^(github_pat_|ghp_)/.test(v.trim())) { tokMsg = 'Das sieht nicht wie ein GitHub-Schlüssel aus (beginnt mit „github_pat_“).'; paint(); return; }
      LP('gh_tok', v.trim()); tokMsg = 'gespeichert – prüfe …'; paint(); check(); }
    else if (d.opsdel != null) { if (sure('GitHub-Schlüssel aus diesem Browser löschen? Danach musst du ihn neu eingeben.')) { LP('gh_tok', null); tokMsg = 'gelöscht'; paint(); } }
    else if (d.opschk != null) check();
    else if (d.ont) { const [app, k] = d.ont.split('|'); nSet(app, k, !nGet(app, k)); }
    else if (d.onsave) nSave(d.onsave);
    else if (d.opush != null) pushSetup();
    else if (d.optest != null) pushTest();
    else if (d.oparc != null) arcSetup();
    else if (d.oparcrun != null) arcRun();
    else if (d.opyml != null) ymlPatch();
    else if (d.opkey != null) { showKey = !showKey; paint(); }
    else if (d.opcopy != null) { const K = JSON.parse(LG('ops_vapid') || 'null'); try { await navigator.clipboard.writeText(K.d); pushMsg = 'Wert kopiert – jetzt bei GitHub als Secret VAPID_PRIVATE einfügen.'; } catch (x) { showKey = true; pushMsg = 'Kopieren ging nicht – Wert wird angezeigt.'; } paint(); }
  });
  async function check(){ const ok = [];
    for (const [a, r] of Object.entries(REPOS)) { try { const j = await gh(`/repos/${OW}/${r}`); ok.push(a + (j.permissions && j.permissions.push === false ? ' (nur lesen)' : ' ✓')); } catch (e) { ok.push(a + ' ✗'); } }
    tokMsg = ok.join(' · '); paint(); }
  // v62/130/45: Upload, der beim Hochladen unterbrochen wurde (App geschlossen, Netz weg), bleibt sonst ewig auf „wird hochgeladen“ –
  // nach 5 Minuten im Repo nachsehen: liegt die Version dort, gilt er als erledigt, sonst als unterbrochen.
  async function staleUp(){ const J = jobs(), S = J.filter(j => j.st === 'up' && Date.now() - j.t > 5 * 60e3); if (!S.length) return;
    for (const j of S) { let ok = false;
      if (tok()) try { ok = true; for (const f of (j.files || [])) { if (!f.v) { ok = false; break; } const c = ident(await gh(`/repos/${OW}/${j.repo}/contents/${f.path}`, {raw: true})); if (!c || c.v < f.v) { ok = false; break; } } } catch (e) { ok = false; }
      Object.assign(j, ok ? {st: 'ok', msg: 'Version liegt im Repo', te: Date.now()} : {st: 'bad', msg: 'Hochladen unterbrochen – Datei bitte nochmal einspielen', te: Date.now()}); }
    saveJobs(J); }
  setTimeout(() => { pill(); staleUp(); if (tok() && jobs().some(j => j.st === 'pushed' || j.st === 'run')) poll(); }, 800);
})();
</script><script>
/* v43/v116/v34: „Mehr“ als kurze Liste – jeder Punkt öffnet seine eigene Seite (alle drei Apps gleich). Bei „Bilder für Claude“ bleibt alles aufgeklappt. */
(function(){
  const css = document.createElement('style');
  css.textContent = `.mhid{display:none!important}.mmenu{margin:4px 0 10px}.mmenu .mi{display:flex;align-items:center;justify-content:space-between;width:100%;box-sizing:border-box;background:var(--card,#15181f);border:0;border-bottom:1px solid rgba(255,255,255,.06);color:var(--txt,#e6e9ef);font:inherit;font-size:15px;font-weight:650;padding:15px 16px;text-align:left;cursor:pointer}
.mmenu .mi:first-child{border-radius:16px 16px 0 0}.mmenu .mi:last-child{border-radius:0 0 16px 16px;border-bottom:0}.mmenu .mi:only-child{border-radius:16px}.mmenu .mi::after{content:'›';color:var(--mut,#8b919c);font-size:20px;font-weight:400;margin-left:10px}
.mback{display:inline-flex;align-items:center;gap:4px;background:none;border:0;color:var(--acc,#60a5fa);font:inherit;font-size:15px;font-weight:700;padding:6px 2px 2px;cursor:pointer}`;
  document.head.appendChild(css);
  const SS = (k, v) => { try { if (v === undefined) return sessionStorage.getItem(k); if (v === null) sessionStorage.removeItem(k); else sessionStorage.setItem(k, v); } catch (e) { return null; } };
  const title = el => (el.textContent || '').replace(/\s+/g, ' ').replace(/\s*i$/, '').trim();
  let last = null;
  // Abschnitte aus Überschriften: jede h2 samt allem bis zur nächsten h2 auf derselben Ebene
  window.MORE_H2 = root => { const out = [];
    root.querySelectorAll('h2').forEach(h => { if (h.closest('.mmenu')) return; const els = [h]; for (let n = h.nextElementSibling; n && n.tagName !== 'H2'; n = n.nextElementSibling) els.push(n); out.push({t: title(h), els}); });
    return out; };
  // host: wo die Liste hinkommt · secs: [{t, els}] · key: je App eigener Merker
  window.MORE_MENU = (host, secs, key) => { last = [host, secs, key]; if (!host) return;
    const all = secs.flatMap(s => s.els); all.forEach(e => e.classList.remove('mhid'));
    let menu = host.querySelector(':scope > .mmenu'); if (!menu) { menu = document.createElement('div'); menu.className = 'mmenu'; host.prepend(menu); }
    if (SS('shots') === '1' || !secs.length) { menu.innerHTML = ''; return; }
    const sel = SS('more_' + key), cur = secs.find(s => s.t === sel);
    if (cur) { menu.innerHTML = ''; secs.forEach(s => { if (s !== cur) s.els.forEach(e => e.classList.add('mhid')); });
      cur.els.forEach(e => { const d = e.matches('details') ? e : e.querySelector(':scope > details'); if (d && !d.open) d.open = true; }); }
    else { menu.innerHTML = secs.map(s => `<button class="mi" data-mopen="${key}" data-mt="${s.t.replace(/"/g, '&quot;')}">${s.t}</button>`).join(''); all.forEach(e => e.classList.add('mhid')); } };
  window.MORE_RE = () => { if (last && typeof window.MORE_REBUILD === 'function') window.MORE_REBUILD(); else if (last) window.MORE_MENU(...last); };
  // Zurück geht über die Zurück-Taste des Handys: beim Öffnen einer Unterseite kommt ein eigener Schritt in den Verlauf
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-mopen]'); if (!b) return;
    SS('more_' + b.dataset.mopen, b.dataset.mt); try { history.pushState(Object.assign({}, history.state || {}, {moreSub: b.dataset.mopen}), ''); } catch (x) {}
    window.MORE_RE(); window.scrollTo(0, 0); const ov = b.closest('.ov,#detail,.detail,#dmain'); if (ov) ov.scrollTop = 0; });
  window.MORE_POP = e => { if (!last) return false; const key = last[2]; if (!SS('more_' + key)) return false; if (e && e.state && e.state.moreSub === key) return false;
    SS('more_' + key, null); window.MORE_RE(); window.scrollTo(0, 0); return true; };
  window.addEventListener('popstate', e => { if (!window.MORE_POP_EXT) window.MORE_POP(e); });
  // v62/130/45: Die Zurück-Taste bleibt in der App. Ganz unten im Verlauf liegt ein eigener Stopp („appR“), darüber ein Schutz-Schritt („appG“).
  // Zurück auf der Startebene landet auf dem Stopp und wechselt nicht in eine andere App. Chrome zählt Verlaufsschritte nur, wenn sie nach
  // einer Berührung entstehen – darum wird bei der ersten Berührung „scharf“ gestellt, und auch eine nach Neustart noch offene Unterseite bekommt dann ihren Schritt.
  let armed = false;
  const arm = () => { if (armed) return; armed = true; try { const st = history.state || {};
      if (!st.appG && !st.moreSub) { history.replaceState(Object.assign({}, st, {appR: 1}), ''); history.pushState({appG: 1}, ''); }
      const key = last && last[2]; if (key && SS('more_' + key) && !((history.state || {}).moreSub === key)) history.pushState(Object.assign({}, history.state || {}, {moreSub: key}), '');
    } catch (x) {} };
  document.addEventListener('touchend', arm, true); document.addEventListener('click', arm, true);
  window.addEventListener('popstate', e => { if (e.state && e.state.appR) armed = false; });
  // Wer „Mehr“ über die Leiste verlässt, landet beim nächsten Mal wieder auf der Liste
  window.MORE_LEAVE = key => { SS('more_' + key, null); };
})();
</script><!--/GLOSS--><style>.vsd{margin-top:8px;border-top:1px solid var(--line)}.vsd>summary{cursor:pointer;padding:8px 0 4px;font-size:13px;color:var(--mut)}.rkg{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px 14px;margin:8px 0}.rkg>div{display:flex;flex-direction:column}.rkg b{font-size:17px}.rkc{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:6px 18px;margin-top:6px}.rkb>div{display:grid;grid-template-columns:minmax(110px,1.6fr) 1.2fr 44px;align-items:center;gap:8px;font-size:12.5px;margin:4px 0}.rkb span{overflow-wrap:anywhere;line-height:1.25}.rkb i{display:block;height:8px;border-radius:4px;background:var(--acc,#3b82f6);opacity:.75}.rkb b{text-align:right;font-weight:600}.stab tr.mlast td{border-bottom:2px solid var(--mut)!important}.sr.mlast{border-bottom:2px solid var(--mut)!important}
html.locked body>*:not(#lockov){visibility:hidden!important}
.dctl{margin:12px 0 0;gap:10px;flex-wrap:wrap}.dfl{display:inline-flex;align-items:center;gap:8px;font-size:13px;font-weight:700;color:var(--mut)}.dfl input{background:var(--card);color:var(--txt);border:1px solid var(--line2);border-radius:10px;padding:7px 10px;font:inherit;font-weight:600;color-scheme:dark}
.ybars{display:flex;align-items:flex-end;gap:3px;height:66px;margin-top:12px;overflow-x:auto}.yb{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;min-width:18px;flex:1}.yb span{width:70%;border-radius:3px 3px 0 0}.yb span.p{background:var(--up)}.yb span.n{background:var(--dn);opacity:.85}.yb small{font-size:9px;color:var(--mut);margin-top:2px}
.dfields{margin-top:10px}.dfields .kv.wide{grid-column:1/-1}.dfields .kv small.mut{display:block;font-size:11px;margin-top:2px}
.meas .mko{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;font-weight:600}.meas .mko i{width:8px;height:8px;border-radius:50%;display:inline-block}
.qpb{display:grid;grid-template-columns:1fr 90px 46px;align-items:center;gap:10px;margin-top:8px;font-size:13px}.qpb i{height:7px;border-radius:4px;background:var(--line);overflow:hidden}.qpb i em{display:block;height:100%;background:var(--acc)}.qpb b{text-align:right}
.mcards{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
@media (max-width:699px){.mcards{grid-template-columns:1fr}.mcards .msw{width:62%;max-width:none}.mcards .msp{height:64px}}   /* v30: am Handy untereinander, größerer Chart */.mcard{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:11px 12px;display:flex;flex-direction:column;gap:2px;cursor:pointer;min-width:0}
.mct{display:flex;justify-content:space-between;gap:8px;align-items:stretch}.mct>div{display:flex;flex-direction:column;gap:2px;min-width:0}.msw{position:relative;width:50%;max-width:220px;flex:none;align-self:stretch;display:flex;flex-direction:column;justify-content:center;padding:12px 0 13px;cursor:crosshair}.msp{width:100%;height:52px}.msl,.msh{position:absolute;left:0;right:0;display:flex;justify-content:space-between;font-size:9.5px;color:var(--mut);font-weight:600}.msl{bottom:0}.msh{top:0}.msl i,.msh i{font-style:normal}.mst{position:absolute;top:-2px;right:0;font-size:10.5px;font-weight:700;background:var(--card2);border:1px solid var(--line);border-radius:6px;padding:1px 6px;opacity:0;pointer-events:none;transition:opacity .12s}.mcard b{font-size:17px}.mcard span{font-size:12.5px;font-weight:700}.mcard .mtag{align-self:flex-start;margin-top:5px;font-size:10.5px;font-weight:800;padding:2px 8px;border-radius:999px;background:var(--line)}.mcard .mtag.up{background:color-mix(in srgb,var(--up) 18%,transparent);color:var(--up)}.mcard .mtag.dn{background:color-mix(in srgb,var(--dn) 18%,transparent);color:var(--dn)}
@media (min-width:1000px){.mcards{grid-template-columns:repeat(3,1fr)}}
</style><meta name="theme-color" content="#0b0c0f">
<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" type="image/png" sizes="192x192" href="/finanzen-icon-192.png"><link rel="apple-touch-icon" href="/finanzen-icon-192.png">
<style>
:root,html[data-theme=light]{--bg:#f6f7f9;--card:#fff;--card2:#f0f2f5;--line:rgba(16,24,40,.07);--line2:rgba(16,24,40,.13);--txt:#0d1117;--mut:#6b7280;--up:#0e9f6e;--dn:#e5484d;--acc:#0f9d8a;--acc2:#e6f6f3;--shadow:0 1px 2px rgba(16,24,40,.04),0 6px 20px rgba(16,24,40,.05);--chart:#fff}
html[data-theme=dark]{--bg:#0b0c0f;--card:#15171c;--card2:#1d2027;--line:rgba(255,255,255,.07);--line2:rgba(255,255,255,.13);--txt:#f3f4f6;--mut:#8b919c;--up:#2fd39a;--dn:#ff6369;--acc:#60a5fa;--acc2:rgba(96,165,250,.14);--shadow:0 8px 24px rgba(0,0,0,.35);--chart:#15171c}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{overflow-x:hidden;margin:0;background:var(--bg);color:var(--txt);font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:15px;letter-spacing:-.006em}
button,input,select{font:inherit;color:inherit}
.lsw{flex:none;width:34px;height:20px;border-radius:10px;border:1px solid var(--line2);background:var(--card2);position:relative;margin-right:8px;padding:0;cursor:pointer}.lsw::after{content:'';position:absolute;top:2px;left:2px;width:14px;height:14px;border-radius:50%;background:var(--mut);transition:left .15s}.lsw.on{background:var(--c);border-color:var(--c)}.lsw.on::after{left:16px;background:#fff}   /* v79: Linien-Schalter in der Tabelle */
.mrow{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)}.mrow:last-of-type{border-bottom:0}
.ctl input[type=number],.ctl input[type=text],.ctl select{background:var(--card2);color:var(--txt);border:1px solid var(--line2);border-radius:10px;padding:6px 8px}   /* v78: Felder waren weiß mit heller Schrift */
.wrap{max-width:760px;margin:0 auto;padding:0 16px 110px}
header{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
.hrow{display:flex;align-items:center;justify-content:space-between;max-width:760px;margin:0 auto;padding:14px 16px 8px}
.brand{display:flex;align-items:center;gap:10px}.brand img{width:34px;height:34px;border-radius:10px}
h1{margin:0;font-size:22px;font-weight:800;letter-spacing:-.02em}
.ver{font-size:11px;color:var(--mut)}
.ibtn{border:0;background:var(--card2);border-radius:12px;width:38px;height:38px;font-size:17px;cursor:pointer}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:16px;box-shadow:var(--shadow);margin:14px 0}
.mut{color:var(--mut)}.up{color:var(--up)}.dn{color:var(--dn)}
h2{font-size:18px;font-weight:800;margin:24px 2px 10px;letter-spacing:-.015em}
.big{font-size:34px;font-weight:800;letter-spacing:-.025em;font-variant-numeric:tabular-nums;line-height:1.1}
.sub{font-size:14px;margin-top:4px}
.chips{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding:2px 0}.chips::-webkit-scrollbar{display:none}
.chip{flex:none;border:0;background:transparent;border-radius:999px;padding:7px 12px;font-weight:650;font-size:13.5px;cursor:pointer;color:var(--mut)}
.chip.on{background:var(--acc2);color:var(--acc)}
.seg{display:inline-flex;background:var(--card2);border-radius:999px;padding:3px}.seg button{border:0;background:none;padding:6px 12px;border-radius:999px;font-weight:650;font-size:13px;color:var(--mut);cursor:pointer}.seg button.on{background:var(--card);color:var(--txt);box-shadow:0 1px 3px rgba(0,0,0,.12)}
.ctl{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.chart{height:220px;position:relative;margin:10px -6px 0}
.legend{display:flex;gap:14px;font-size:12px;color:var(--mut);margin-top:6px;flex-wrap:wrap}.legend i{display:inline-block;width:10px;height:3px;border-radius:2px;margin-right:5px;vertical-align:3px}
.rk{display:grid;grid-template-columns:22px 1fr 64px 36px;gap:10px;align-items:center;padding:12px 0;border-top:1px solid var(--line);cursor:pointer}
.rk:first-child{border-top:0}.rk .pos{color:var(--mut);font-weight:700}.rk .nm b{display:block;font-size:15px}.rk .nm small{color:var(--mut);font-size:12px}
.rk .bar{height:6px;border-radius:9px;background:var(--card2);overflow:hidden}.rk .bar em{display:block;height:100%;background:var(--acc);border-radius:9px}.rk>b{text-align:right;font-variant-numeric:tabular-nums}
.tag{display:inline-block;font-size:10.5px;font-weight:800;border-radius:99px;padding:2px 7px;background:var(--acc);color:#fff;margin-left:6px;vertical-align:2px}
.tag.l{background:var(--acc2);color:var(--acc)}
.ref{display:flex;justify-content:space-between;font-size:13px;color:var(--mut);padding:8px 0 0;border-top:1px dashed var(--line2);margin-top:4px}
.tiles{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:16px;box-shadow:var(--shadow);cursor:pointer;min-height:112px;display:flex;flex-direction:column;justify-content:space-between;transition:transform .12s}
.tile:active{transform:scale(.98)}.tile .ic{width:40px;height:40px;border-radius:12px;background:var(--acc2);color:var(--acc);display:flex;align-items:center;justify-content:center}.tile .ic svg{width:21px;height:21px}.tile b{font-size:16px;display:block;margin-top:6px}.tile small{color:var(--mut);font-size:12.5px}
.search{width:100%;border:1px solid var(--line2);background:var(--card);border-radius:14px;padding:12px 14px;font-size:15px;outline:none;margin:12px 0}
.search:focus{border-color:var(--acc)}
.row{display:grid;grid-template-columns:24px 1fr auto;gap:10px;align-items:center;padding:12px 4px;border-bottom:1px solid var(--line);cursor:pointer}
.row .nm{min-width:0}.rk .nm{min-width:0}.row .nm b{display:block;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.row .nm small{color:var(--mut);font-size:12px}
.row .rt{text-align:right}.row .rt b{display:block;font-variant-numeric:tabular-nums}.row .rt small{font-size:12.5px;font-weight:650}
.star{border:0;background:none;font-size:18px;color:var(--line2);cursor:pointer;padding:0}.star.on{color:#f5b301}
.back{border:0;background:none;color:var(--acc);font-weight:700;font-size:15px;padding:8px 0;cursor:pointer}
.ov{position:fixed;inset:0;z-index:20;background:var(--bg);overflow-y:auto;display:none}.ov.open{display:block}nav#nav button{min-height:54px}/* v56: Menüleiste so hoch wie in Finanzen und Krypto */nav#nav{z-index:30}.ov.open{padding-bottom:calc(72px + env(safe-area-inset-bottom))}/* v52: Menüleiste unten bleibt auch in der Einzelansicht sichtbar */
html:has(#ov.open),html:has(#ov.open) body{overflow:hidden!important}   /* v29: nur eine Scrollleiste, solange eine Aktie offen ist */
.otop{position:sticky;top:0;z-index:6;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);padding:10px 16px;display:flex;gap:10px;align-items:center}
.otop{padding-right:40px!important}.otop .t{flex:1;min-width:0}.otop .t b{display:block;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.otop .t small{color:var(--mut);font-size:12px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.kv{background:var(--card2);border-radius:14px;padding:10px 12px}.kv small{display:block;color:var(--mut);font-size:12px}.kv b{font-size:17px;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:8px 6px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{color:var(--mut);font-weight:600;font-size:12px}.v{text-align:right;font-variant-numeric:tabular-nums}.tw{overflow-x:auto}
.note{font-size:12.5px;color:var(--mut);line-height:1.5}
.pill{display:inline-block;font-size:11px;font-weight:700;border-radius:99px;padding:2px 8px;background:var(--acc2);color:var(--acc)}
.hold{display:grid;grid-template-columns:1fr 60px;gap:6px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line);font-size:14px}.hold .bar{height:6px;border-radius:9px;background:var(--card2);overflow:hidden;grid-column:1/3}.hold .bar em{display:block;height:100%;background:var(--acc)}
nav{position:fixed;left:0;right:0;bottom:0;z-index:10;background:color-mix(in srgb,var(--card) 94%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border-top:1px solid var(--line);display:flex;justify-content:space-around;padding:8px 6px calc(8px + env(safe-area-inset-bottom))}
nav button{border:0;background:none;display:flex;flex-direction:column;align-items:center;gap:3px;font-size:11.5px;font-weight:650;color:var(--mut);padding:4px 10px;cursor:pointer}nav button svg{width:22px;height:22px}nav button.on{color:var(--acc)}
details summary{cursor:pointer;font-weight:700;padding:4px 0}
footer{font-size:11.5px;color:var(--mut);text-align:center;padding:16px 10px;line-height:1.6}
a{color:var(--acc)}
.chart{touch-action:pan-y}
.meas{position:absolute;top:4px;left:50%;transform:translateX(-50%);z-index:3;background:var(--card);border:1px solid var(--line2);border-radius:12px;padding:6px 10px;font-size:13px;font-weight:700;white-space:nowrap;box-shadow:var(--shadow);pointer-events:none;display:none;font-variant-numeric:tabular-nums}
.mband{position:absolute;top:0;bottom:0;z-index:2;pointer-events:none;display:none;background:color-mix(in srgb,var(--acc) 12%,transparent);border-left:1px dashed var(--acc);border-right:1px dashed var(--acc)}
.chi{position:absolute;top:4px;left:8px;z-index:3;font-size:12px;color:var(--mut);pointer-events:none;font-variant-numeric:tabular-nums}
.pill.z{background:color-mix(in srgb,var(--up) 15%,transparent);color:var(--up)}.pill.r{background:color-mix(in srgb,var(--dn) 13%,transparent);color:var(--dn)}
.ql{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line);font-size:14px}.ql:last-child{border-bottom:0}
.zbar{position:relative;height:10px;border-radius:9px;background:linear-gradient(90deg,var(--up) 0 20%,var(--card2) 20% 80%,var(--dn) 80% 100%);margin:12px 0 4px;opacity:.85}.zbar i{position:absolute;top:-4px;width:4px;height:18px;border-radius:3px;background:var(--txt);transform:translateX(-50%)}
.sr{display:grid;grid-template-columns:auto 22px 1fr auto;gap:10px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line);cursor:pointer}.sr .pos{font-weight:800}.sr .nm{min-width:0}.sr .nm b{display:block;font-size:15px}.sr .nm small{color:var(--mut);font-size:12px;line-height:1.45}.sr .rt{text-align:right}.sr .rt b{display:block;font-size:17px;font-variant-numeric:tabular-nums}.sr .rt small{font-size:11.5px}
.lg button{border:1px solid var(--line2);background:var(--card);border-radius:99px;padding:4px 10px;font-size:12px;font-weight:600;color:var(--txt);cursor:pointer;display:inline-flex;align-items:center}.lg button.off{opacity:.38;text-decoration:line-through}.lg{gap:6px}
.more{display:block;width:100%;border:0;background:none;color:var(--acc);font-weight:700;padding:12px 0;cursor:pointer;text-align:left}
.tstrip{margin:2px -6px 6px;height:26px;border-radius:9px;background:var(--card2);color:var(--mut);font-size:11px;display:flex;align-items:center;justify-content:center;touch-action:none;user-select:none;cursor:ew-resize}
.chart{touch-action:none}.vln{position:absolute;top:0;bottom:24px;width:0;border-left:1px dashed var(--mut);z-index:2;pointer-events:none;display:none}
.sgs{display:block;font-size:10.5px;font-weight:800;margin-bottom:2px}.sgb{display:inline-block;font-size:10.5px;font-weight:800;line-height:1.2;padding:2px 7px;border-radius:7px;border:1px solid color-mix(in srgb,var(--mut) 55%,transparent);color:var(--txt);background:color-mix(in srgb,var(--mut) 12%,transparent);white-space:nowrap;align-self:flex-start}.sgb.up{color:var(--up);border-color:color-mix(in srgb,var(--up) 60%,transparent);background:color-mix(in srgb,var(--up) 13%,transparent)}.sgb.dn{color:var(--dn);border-color:color-mix(in srgb,var(--dn) 60%,transparent);background:color-mix(in srgb,var(--dn) 12%,transparent)}.sgb.lg{font-size:13px;padding:4px 12px;border-radius:9px}.phist{margin:6px 0 8px}.phist summary{cursor:pointer;font-size:13.5px}.phb{display:flex;gap:3px;align-items:stretch;margin-top:8px;overflow-x:auto;padding-bottom:2px}.phc{flex:1 0 22px;display:flex;flex-direction:column;align-items:center;font-size:9.5px}.phw{position:relative;height:70px;width:100%;border-bottom:0}.phw::after{content:'';position:absolute;left:0;right:0;top:50%;border-top:1px solid var(--line)}.phw i{position:absolute;left:18%;right:18%;border-radius:3px;max-height:50%}.phw i.up{background:var(--up)}.phw i.dn{background:var(--dn)}.phc small{font-size:9.5px;line-height:1.3}table.fvt td.f-n{white-space:nowrap;max-width:none;overflow:visible}.fvt .fsp{width:110px;height:30px;display:block}.fvt tr[data-id]{cursor:pointer}
@media (min-width:1000px){.ov .wrap.vwide{max-width:none!important;padding:0 36px 70px!important}}.ftab{table-layout:auto;min-width:760px}.ftab th{cursor:pointer;white-space:nowrap;font-size:11.5px}.ftab th.on{color:var(--acc)}.ftab td{font-size:13px;white-space:nowrap}.ftab td.f-n,.ftab th.f-n{text-align:left;max-width:200px;overflow:hidden;text-overflow:ellipsis}#fbox summary{cursor:pointer}.apl{position:relative;overflow:hidden}.apli{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#fff;padding:2px;box-sizing:border-box}.apc{margin-top:10px;border-top:1px solid var(--line);padding-top:8px}.aph .dhv{flex-wrap:wrap;justify-content:flex-end}.rt .sgb{display:block;width:max-content;margin:0 0 3px auto}.sgs.up{color:var(--up)}.sgs.dn{color:var(--dn)}
.pform label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--mut);font-weight:600}.pform #pBtn{grid-column:1/-1}.suf{position:relative;display:block}.suf input{padding-right:52px!important}.suf em{position:absolute;right:12px;top:50%;transform:translateY(-50%);font-style:normal;color:var(--mut);font-size:13px;pointer-events:none}
.imp{width:100%;border-collapse:collapse;font-size:13px}.btnrow{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.btnrow .chip{border:1px solid var(--line2)}
.why{margin:10px 0 0;padding-left:18px;font-size:14px;line-height:1.6}
.pform{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:12px}.pform input{width:100%;border:1px solid var(--line2);background:var(--card2);border-radius:12px;padding:10px;font-size:14px;outline:none}.pform input:focus{border-color:var(--acc)}
.plb{display:inline-block;margin-left:6px;padding:1px 7px;border-radius:7px;font-size:10.5px;font-weight:700;color:#7dd3fc;border:1px solid #38bdf866;background:#38bdf814;vertical-align:1px;white-space:nowrap}.planrow{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:10px}
.tbox{position:absolute;z-index:7;max-width:min(280px,70%);padding:8px 10px;border-radius:10px;background:rgba(18,20,26,.96);border:1px solid var(--line);box-shadow:0 8px 24px rgba(0,0,0,.45);font-size:12.5px;line-height:1.45;cursor:pointer}.tbox[hidden]{display:none}.tbox b{display:block;margin-bottom:2px}.tbox small{display:block;margin-top:4px;font-size:11px}
.ql .qsc{flex:0 0 64px;height:6px;margin:0 10px 0 auto;border-radius:3px;position:relative;align-self:center;background:linear-gradient(90deg,#ef4444,#eab308,#22c55e)}.ql .qsc:empty:not(:has(em)){background:rgba(255,255,255,.06)}.ql .qsc em{position:absolute;top:-3px;width:4px;height:12px;margin-left:-2px;border-radius:2px;background:#fff;box-shadow:0 0 0 1.5px rgba(0,0,0,.6)}
.spr{display:block;font-size:11px;color:#7dd3fc;opacity:.85;margin-top:1px}.planrow .suf{display:inline-flex;align-items:center;gap:4px}.planrow .suf em{position:static}.planrow .inp{width:90px;padding:7px 9px;border-radius:9px;border:1px solid var(--line2);background:var(--card2);color:var(--txt);font:inherit}
.limh{padding:9px 11px;border-radius:10px;background:rgba(125,211,252,.08);border:1px solid rgba(125,211,252,.25);font-size:13.5px;line-height:1.5;margin-bottom:10px}.limh small{display:block;margin-top:3px;font-size:11.5px}
.ql .qsc.qmid{background:linear-gradient(90deg,#eab308 0%,#22c55e 25%,#22c55e 50%,#eab308 66%,#ef4444 85%,#ef4444 100%)}
.toast.terr{display:flex;align-items:flex-start;gap:12px;max-width:min(560px,calc(100vw - 24px));width:max-content;background:#3a1219;color:#fde2e6;border:1px solid #f43f5e;text-align:left;font-weight:600;line-height:1.4;z-index:300}.toast.terr button{border:0;background:none;color:inherit;font-size:22px;line-height:1;cursor:pointer;padding:0 2px;margin:-2px -4px 0 0}
.toast{position:fixed;left:50%;bottom:90px;transform:translateX(-50%);z-index:50;background:var(--txt);color:var(--bg);padding:10px 16px;border-radius:12px;font-size:14px;font-weight:600}
.pk{display:grid;grid-template-columns:44px 1fr;gap:12px;align-items:center;padding:12px 0;border-top:1px solid var(--line);cursor:pointer}.pk:first-of-type{border-top:0}.pk .n{width:44px;height:44px;border-radius:14px;background:var(--acc2);color:var(--acc);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:18px}.pk b{display:block}.pk small{color:var(--mut);font-size:12.5px}
/* v11: gemeinsame App-Leiste unten (Vermögen · Aktien · Krypto), Seiten-Menü direkt darüber */
:root{--ab-bg:color-mix(in srgb,var(--card) 96%,transparent);--ab-line:var(--line);--ab-mut:var(--mut);--ab-acc:#60a5fa}
nav#nav{bottom:0;padding:7px 4px calc(6px + env(safe-area-inset-bottom));touch-action:pan-y;border-top:1px solid var(--line);background:color-mix(in srgb,var(--bg) 94%,transparent)}
nav#nav button{font-size:10.5px;padding:3px 4px;flex:1;min-width:0}nav#nav button svg{width:19px;height:19px}
.wrap{padding-bottom:120px}
.atab{width:100%;border-collapse:collapse;font-size:13px}.atab th{font-size:11px;color:var(--mut);font-weight:650;text-align:right;padding:6px;border-bottom:1px solid var(--line);cursor:pointer;user-select:none;white-space:nowrap}.atab th.on{color:var(--acc)}.atab th.c-n{text-align:left}
.atab td{padding:9px 6px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.atab td.c-n{text-align:left;white-space:normal}.atab tr[data-id]{cursor:pointer}.atab tr[data-id]:hover td{background:color-mix(in srgb,var(--card2) 60%,transparent)}
.acn{display:flex;align-items:center;gap:10px}.acn b{display:block;font-size:14px}.acn small{color:var(--mut);font-size:11.5px}.alg{flex:none;width:32px;height:32px;border-radius:10px;display:grid;place-items:center;font-size:12px;font-weight:800;position:relative;overflow:hidden}.alg-i{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#3a404c;padding:3px;box-sizing:border-box}.lgi{width:18px;height:18px;border-radius:5px;object-fit:contain;background:#3a404c;padding:1px;vertical-align:-4px;margin-right:7px;box-sizing:border-box}
@media (max-width:699px){.atab .c-q,.atab .c-a{display:none}.atab td,.atab th{padding:8px 4px}}
.legend.lg button{flex-shrink:0;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}   /* v36: „All-World“ bricht nicht mehr im Knopf um */
.suspr td{opacity:.6}.susp{display:inline-block;font-size:10.5px;font-weight:700;padding:1px 6px;border-radius:7px;background:rgba(148,163,184,.18);color:#cbd5e1;white-space:nowrap}   /* v36: Handel ausgesetzt – letzter Kurs gilt */
.mgp{display:none}@media (max-width:699px){.atab .c-q,.atab .c-a,.atab .c-gp,.atab .c-t,.atab .c-ga,.atab .c-k{display:none!important}.atab th.c-n{width:auto!important}.atab th.c-v,.atab th.c-g{width:28%!important}.atab td,.atab th{font-size:13.5px!important}.mgp{display:block;font-size:12px}.atab .c-n small{font-size:11.5px}}   /* v30: am Handy nur Name, Wert, Gewinn (€ und %) – Rest beim Antippen */
.pstrip{position:absolute;top:0;right:0;width:58px;bottom:26px;z-index:5;cursor:ns-resize;border-left:1px dashed transparent;touch-action:none}.pstrip:hover{background:color-mix(in srgb,var(--card2) 50%,transparent);border-left-color:var(--line)}.pstrip.on{border-left-color:var(--acc)}
/* v24: Depot wie bei Krypto – Beschriftungen, Block je Anbieter, gleiche Spaltenbreiten, „Verkauft“ einklappbar */
.dvl{display:flex;gap:28px;flex-wrap:wrap;align-items:flex-end}.dvl .big{font-size:30px;font-weight:800}.dvl small.mut{font-size:11.5px}
.aph{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:6px}.aph>b{display:flex;align-items:center;gap:8px;font-size:15px}.apl{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;color:#0b0c0f;font-weight:800;font-size:13px}
.aph .dhv{display:flex;gap:18px;text-align:right}.aph .dhv>span{display:flex;flex-direction:column;align-items:flex-end}.aph .dhv small{font-size:11px}
.atab{table-layout:fixed}.atab th.c-n{width:22%}.atab th.c-q{width:7%}.atab th.c-a{width:9%}.atab th.c-v{width:12%}.atab th.c-g{width:11%}.atab th.c-gp{width:9%}.atab th.c-t{width:10%}.atab th.c-ga{width:11%}.atab th.c-k{width:9%}.atab th{white-space:normal;line-height:1.2}.atab td.c-n{overflow:hidden}
@media (max-width:699px){.atab .c-k{display:none}.atab th.c-n{width:25%}.atab th.c-v{width:18%}.atab th.c-g{width:16%}.atab th.c-gp{width:12%}.atab th.c-t{width:14%}.atab th.c-ga{width:15%}.atab td,.atab th{font-size:12px}.dvl .big{font-size:24px}}
details.sold>summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center}details.sold>summary::-webkit-details-marker{display:none}details.sold>summary b:first-child::before{content:'▸ ';color:var(--mut)}details.sold[open]>summary b:first-child::before{content:'▾ '}details.sold[open]>summary{margin-bottom:8px}
.sugd{position:fixed;inset:0;z-index:95;background:rgba(0,0,0,.55);display:grid;place-items:center;padding:16px}.sugc{max-width:420px;width:100%}.sugc .pform{display:grid;grid-template-columns:1fr 1fr;gap:8px}.sugc label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:4px}.sugc input{width:100%;padding:9px;border-radius:10px;border:1px solid var(--line2);background:var(--card2);color:var(--txt)}.toast{bottom:100px}
.brand .bi{width:36px;height:36px;border-radius:11px;background:var(--acc2);color:var(--acc);display:grid;place-items:center}.brand .bi svg{width:21px;height:21px}
.dleg{display:flex;flex-wrap:wrap;gap:12px;font-size:12.5px;margin-top:8px}.dleg i{display:inline-block;width:10px;height:3px;border-radius:3px;margin-right:5px;vertical-align:middle}
</style></head><body>
<header><div class="hrow"><div class="brand"><span class="bi"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></svg></span><div><h1>Aktien</h1><div class="ver">Version __VER__ · <span id="upd"></span></div></div></div></div></header>
<div class="wrap" id="main"></div>
<div class="ov" id="ov"></div>
<nav id="nav">
  <button data-tab="home"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>Übersicht</button>
  <button data-tab="mkt" hidden style="display:none"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></svg>Märkte</button>
  <button data-tab="dep"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M8 7V5.5A1.5 1.5 0 0 1 9.5 4h5A1.5 1.5 0 0 1 16 5.5V7"/><path d="M3 12.5h18"/></svg>Depot</button>
  <button data-tab="paper"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h7l5 5v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/></svg>Papier</button>
  <button data-tab="strat"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></svg>Strategien</button>
  <button data-tab="more"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/></svg>Mehr</button>
</nav>
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<script>
const D = __DATA__;
const $ = id => document.getElementById(id), esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const store = (k, v) => { try { if (v === undefined) return localStorage.getItem('ak_' + k); localStorage.setItem('ak_' + k, v); } catch (e) { return null; } };
const INC = (() => { try { return sessionStorage.getItem('incog') === '1'; } catch (e) { return false; } })(), DESK = matchMedia('(pointer:fine)').matches;
const eurP = v => INC && v != null && isFinite(v) ? '•••• €' : eur(v);
const eur = v => v == null || !isFinite(v) ? '–' : (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('de-DE') : v.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2})) + ' €';
const pc = v => v == null || !isFinite(v) ? '–' : (v >= 0 ? '+' : '−') + Math.abs(Math.round(v)).toLocaleString('de-DE') + ' %';
const pc1 = v => v == null || !isFinite(v) ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' %';
const dstr = d => new Date(d * 864e5).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'});
const cls = v => v == null ? '' : v >= 0 ? 'up' : 'dn';
const PER = [['1', '1 J'], ['3', '3 J'], ['5', '5 J'], ['10', '10 J'], ['max', 'Max']];
const TILES = [['usa', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 21V4"/><path d="M4 4h13l-2 4 2 4H4"/></svg>', 'USA', 'S&P 500, Nasdaq und die größten US-Firmen'], ['eu', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8"/><path d="M12 4v16M4 12h16"/></svg>', 'Europa', 'DAX, Euro Stoxx, Stoxx 600 und große Werte'], ['asia', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>', 'Asien & Schwellenländer', 'Japan, China, Indien, Schwellenländer'],
  ['world', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8"/><path d="M12 3a15 15 0 0 1 4 9 15 15 0 0 1-4 9 15 15 0 0 1-4-9 15 15 0 0 1 4-9z"/></svg>', 'Welt', 'All-World, MSCI ACWI und MSCI World'], ['raw', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l8 5v8l-8 5-8-5V8z"/><path d="M12 12l8-4M12 12v9M12 12L4 8"/></svg>', 'Rohstoffe', 'Gold, Silber, Uran, Öl, Kupfer'], ['sector', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 21h18"/><path d="M5 21V10l5 3V10l5 3V6l4 2v13"/></svg>', 'Sektoren', 'Die 11 Branchen des MSCI World'], ['wish', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/></svg>', 'Wunschliste', 'Deine eigenen Werte'], ['zone', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l5-5 4 3 8-8"/><path d="M14 7h6v6"/></svg>', 'In der Kaufzone', 'Aktien, die gerade günstig bewertet sind']];
const inZone = r => r.f && r.f.lo && r.p <= r.f.lo;
const tileRows = k => k === 'zone' ? D.rows.filter(inZone).sort((a, b) => a.p / a.f.lo - b.p / b.f.lo) : D.rows.filter(r => r.tile === k);
const PS = D.pstrats, PORDER = Object.keys(PS).filter(k => k !== 'allw' && k !== 'cash');
let tab = (s => s === 'mkt' || s === 'fav' ? 'home' : s)(store('tab') || 'home'), per = store('per2') || '5', real = store('real') === '1', tileSel = null, query = '', favs = new Set(JSON.parse(store('favs') || '[]'));
let STR = null, BM = null, charts = [];
document.documentElement.dataset.theme = 'dark';
document.querySelectorAll('.hver, header .ver').forEach(e => { const n = e.firstChild; if (n && n.nodeType === 3) n.nodeValue = n.nodeValue.replace(/\s*\([^)]*\)/, ''); });   // v56: Kopfzeile wie Finanzen – nur Version und Stand
$('upd').textContent = 'Stand ' + new Date(D.updated).toLocaleString('de-DE', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'}) + ' Uhr';
// ---------- Inflation: Werte in Kaufkraft vom Startdatum
const CPI = D.infl || [];
function cpiAt(d){ let v = null; for (const [x, i] of CPI) { if (x > d) break; v = i; } return v || (CPI[0] && CPI[0][1]) || 100; }
const realF = (d0, d) => real ? cpiAt(d0) / cpiAt(d) : 1;
// ---------- Kennzahlen der Depot-Strategien (vorberechnet)
function sumOf(k, p){ return D.sum[k] && D.sum[k][p]; }
function perChips(){ return `<div class="chips">${PER.map(([k, l]) => `<button class="chip${per === k ? ' on' : ''}" data-per="${k}">${l}</button>`).join('')}</div>`; }
const realSeg = () => `<span class="seg"><button data-real="0" class="${real ? '' : 'on'}">nominal</button><button data-real="1" class="${real ? 'on' : ''}">nach Inflation</button></span>`;
function scoreRows(p, withArch){ const B = sumOf('allw', p); if (!B) return []; const ARCH = new Set(D.arch || []), ORD = (D.ltrank || PORDER).filter(k => withArch ? ARCH.has(k) : !ARCH.has(k));
  return ORD.map(k => { const s = sumOf(k, p); if (!s) return null; const m = sumOf(k, 'max') || {}, ro = m.roll || [0, 0], r5 = m.roll5 || [0, 0, null, null];
    const ret = (s.net / 10000 - 1) * 100, bret = (B.net / 10000 - 1) * 100;
    return {k, ret, bret, diff: ret - bret, vs: (s.net / B.net - 1) * 100, mdd: s.mdd, tr: s.trades / Math.max(0.5, s.y), ro, ro5: r5, roll: ro[1] ? ro[0] / ro[1] : 0, net: s.net, y: s.y, s: s.s, sc: ((D.ltscore || {})[k] ?? 50) / 100}; }).filter(Boolean); }
const SCOL = ['#0f9d8a', '#6366f1', '#f59e0b', '#ec4899', '#0ea5e9', '#84cc16', '#a855f7', '#f97316', '#14b8a6', '#64748b'];
let hidden = new Set(JSON.parse(store('hid') || '[]')), moreOpen = false;
// v79: welche Strategie-Linien im Chart zu sehen sind – Schalter direkt in der Tabelle (Standard: die Top 5)
let shownS = (() => { try { const v = store('shown'); return v ? new Set(JSON.parse(v)) : null; } catch (e) { return null; } })();
const lineOn = (k, i) => shownS ? shownS.has(k) : i < 5;
const pp = v => v == null || !isFinite(v) ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {maximumFractionDigits: v >= 100 || v <= -100 ? 0 : 1}) + ' %';
const ppk = v => v == null || !isFinite(v) ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {maximumFractionDigits: Math.abs(v) >= 100 ? 0 : 1}) + ' %-Pkt.';
function stRow(r, i, col){ const r5 = r.ro5;
  const on = lineOn(r.k, i); return `<div class="sr" data-st="${r.k}"><button class="lsw${on ? ' on' : ''}" data-sw="${r.k}" style="--c:${col}" aria-label="Linie im Chart ${on ? 'ausblenden' : 'einblenden'}" title="Linie im Chart"></button><span class="pos" style="color:${col}">${i + 1}</span><span class="nm"><b>${esc(PS[r.k])}</b><small>All-World ${pp(r.bret)} · <span class="${cls(r.diff)}">Vorsprung ${ppk(r.diff)}</span>${r5[1] ? ` · 5-J.-Abschnitte vorn ${Math.round(r5[0] / r5[1] * 100)} %` : ''}</small></span><span class="rt"><b class="${cls(r.ret)}">${pp(r.ret)}</b><small class="mut">Note ${Math.round(r.sc * 100)}</small></span></div>`; }
// v21: Zeitraum der Strategien frei per Datum – gerechnet aus der Gesamtkurve, ab dem Datum neu auf 10.000 € gesetzt
const AST = () => store('astart') || isoD(Math.floor(Date.now() / 864e5) - 1826);
const aDay = () => { const d = Math.floor(Date.parse(AST() + 'T12:00:00Z') / 864e5); return isFinite(d) ? d : Math.floor(Date.now() / 864e5) - 1826; };
function curveA(k){ const o = STR && STR[k] && STR[k].max; if (!o || !o.c || !o.c.length) return []; const d0 = aDay(); let L = o.c.filter(([d, v]) => d >= d0 && v > 0); if (L.length < 2) L = o.c.filter(([, v]) => v > 0).slice(-2); if (!L.length) return []; const b = L[0][1], s0 = L[0][0];
  return L.map(([d, v]) => [d, 10000 * v / b * realF(s0, d)]); }
const mddOf = c => { let pk = -Infinity, m = 0; c.forEach(([, v]) => { pk = Math.max(pk, v); m = Math.min(m, (v / pk - 1) * 100); }); return m; };
function rowsA(withArch){ const B = curveA('allw'); if (!B.length) return []; const ARCH = new Set(D.arch || []), ORD = (D.ltrank || PORDER).filter(k => withArch ? ARCH.has(k) : !ARCH.has(k)), bret = (B[B.length - 1][1] / 10000 - 1) * 100;
  return ORD.map(k => { const c = curveA(k); if (c.length < 2) return null; const m = sumOf(k, 'max') || {}, r5 = m.roll5 || [0, 0, null, null], ret = (c[c.length - 1][1] / 10000 - 1) * 100;
    return {k, ret, bret, diff: ret - bret, mdd: mddOf(c), ro5: r5, s: c[0][0], sc: ((D.ltscore || {})[k] ?? 50) / 100}; }).filter(Boolean); }
// v82: Rangliste fürs Altersvorsorgedepot (ohne Steuer, nur ETF-Strategien ohne Hebel) und Trading-Tests
function curveAV(k){ const o = STR && STR._avd && STR._avd[k]; if (!o || !o.c || !o.c.length) return []; const d0 = aDay(); let L = o.c.filter(([d, v]) => d >= d0 && v > 0); if (L.length < 2) L = o.c.filter(([, v]) => v > 0).slice(-2); if (!L.length) return []; const b = L[0][1], s0 = L[0][0];
  return L.map(([d, v]) => [d, 10000 * v / b * realF(s0, d)]); }
function rowsAV(){ const B = curveAV('allw'); if (!B.length) return []; const bret = (B[B.length - 1][1] / 10000 - 1) * 100;
  return (D.avdrank || []).map(k => { const c = curveAV(k); if (c.length < 2) return null; const o = STR._avd[k] || {}, ret = (c[c.length - 1][1] / 10000 - 1) * 100;
    return {k, ret, bret, diff: ret - bret, mdd: mddOf(c), ro5: o.roll5 || [0, 0, null, null], s: c[0][0], sc: ((D.avdscore || {})[k] ?? 50) / 100}; }).filter(Boolean); }
function avRow(r, i){ const r5 = r.ro5, sel = (localStorage.getItem('ak_avd_strat') || 'drei') === r.k;
  return `<div class="sr" data-st="${r.k}" style="grid-template-columns:auto 1fr auto"><span class="pos">${i + 1}</span><span class="nm"><b>${esc(PS[r.k])}</b>${sel ? ' <span class="tag">gewählt</span>' : ''}<small>All-World ${pp(r.bret)} · <span class="${cls(r.diff)}">Vorsprung ${ppk(r.diff)}</span> · Rückgang ${pp(r.mdd)}${r5[1] ? ` · 5-J.-Abschnitte vorn ${Math.round(r5[0] / r5[1] * 100)} %` : ''}</small></span><span class="rt"><b class="${cls(r.ret)}">${pp(r.ret)}</b><small class="mut">Note ${Math.round(r.sc * 100)}</small></span></div>`; }
let moreAV = false, moreTR = false;
// v83: am PC sortierbare Tabellen über die volle Breite (am Handy bleiben die Zeilen)
const isPC = () => matchMedia('(min-width:1000px)').matches, SORT = {};
function sTab(id, cols, rows, extra){ const S = SORT[id] || {}, k = S.k, d = S.d || -1;
  const R = k ? rows.slice().sort((a, b) => { const x = a[k], y = b[k]; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y) : x - y) * d; }) : rows;
  return `<div class="tw"><table class="stab"><thead><tr>${cols.map(c => c.s === false ? `<th>${c.l}</th>` : `<th data-stk="${id}:${c.k}" class="${c.v ? 'v' : ''}${k === c.k ? ' on' : ''}" style="cursor:pointer">${c.l}${k === c.k ? (d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}</tr></thead>
    <tbody>${R.map(r => `<tr${r.k ? ` data-st="${r.k}" style="cursor:pointer"` : ''}>${cols.map(c => `<td class="${c.v ? 'v ' : ''}${c.c ? c.c(r) : ''}">${c.f ? c.f(r) : esc(String(r[c.k] ?? '–'))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>${extra || ''}`; }
document.addEventListener('click', e => { const t = e.target.closest && e.target.closest('[data-stk]'); if (!t) return; e.stopPropagation(); const [id, k] = t.dataset.stk.split(':'), S = SORT[id] || {}; SORT[id] = {k, d: S.k === k ? -(S.d || -1) : -1}; render(); }, true);
const tpy = k => { const m = sumOf(k, 'max'); return m && m.y ? m.trades / m.y : null; }, r5p = r => r.ro5 && r.ro5[1] ? r.ro5[0] / r.ro5[1] * 100 : null;
const f1n = v => v == null || !isFinite(v) ? '–' : v.toLocaleString('de-DE', {maximumFractionDigits: 1});
function ltCols(sw){ return [...(sw ? [{k: 'sw', l: '', s: false, f: r => { const on = lineOn(r.k, r.i); return `<button class="lsw${on ? ' on' : ''}" data-sw="${r.k}" style="--c:${SCOL[r.i % SCOL.length]}" title="Linie im Chart"></button>`; }}] : []),
  {k: 'i', l: 'Platz', v: 1, f: r => r.i + 1}, {k: 'nm', l: 'Strategie', f: r => `<b>${esc(r.nm)}</b>${r.tag || ''}`}, {k: 'ret', l: 'Rendite', v: 1, f: r => pp(r.ret), c: r => cls(r.ret)},
  {k: 'diff', l: 'Vorsprung', v: 1, f: r => ppk(r.diff), c: r => cls(r.diff)}, {k: 'mdd', l: '<span title="tiefster Fall vom vorherigen Hoch (Datum: Hoch → Tief)">größter Rückgang</span>', v: 1, f: r => `${pp(r.mdd)}${r.mhi ? `<br><small class="mut">${ddTxt(r)}</small>` : ''}`, c: () => 'dn'}, {k: 'p5', l: '5-J. vorn', v: 1, f: r => r.p5 == null ? '–' : Math.round(r.p5) + ' %'},
  {k: 'a5', l: 'Ø Vorsprung/J.', v: 1, f: r => r.a5 == null ? '–' : ppk(r.a5)}, {k: 'tpy', l: 'Trades/J.', v: 1, f: r => f1n(r.tpy)}, {k: 'note', l: 'Note', v: 1, f: r => r.note}]; }
const ltRowsX = (R, tagf) => R.map((r, i) => ({...r, i, nm: PS[r.k], p5: r5p(r), a5: r.ro5 ? r.ro5[2] : null, tpy: tpy(r.k), note: Math.round(r.sc * 100), tag: tagf ? tagf(r) : ''}));
function tradeRows(){ const R = [], f1 = x => x == null ? null : Math.round(x * 10) / 10, T = D.tt5 || {};
  if (T.H) { const yrs = T.from && T.to ? (T.to - T.from) / 365.25 : null, N = {L: 'Turtle mit Hebel (Ausbruch, wie im Video)', N: 'Turtle ohne Hebel', Nx: 'Turtle ohne Hebel, ohne Bitcoin'}, HH = {L: T.H, N: T.H, Nx: T.Hx || T.H};
    Object.keys(N).forEach(k => { const x = T[k]; if (!x || !x.all) return; const h = HH[k] || {}, both = x.h1 && x.h2 && h.h1 && h.h2 && x.h1.cagr > h.h1.cagr && x.h2.cagr > h.h2.cagr;
      R.push({nm: N[k], src: (k === 'Nx' ? 'Gold, Silber, S&P, Nasdaq ' : 'Gold, Silber, S&P, Nasdaq, Bitcoin ') + new Date(T.from * 864e5).getFullYear() + '–heute' + (k === 'L' ? ' · Hebel ohne Finanzierungskosten gerechnet, in echt deutlich weniger' : ''), ret: f1(x.all.cagr), hold: f1(h.all && h.all.cagr), dd: f1(x.all.dd), py: yrs && x.all.n != null ? f1(x.all.n / yrs) : null, ok: both}); }); }
  const IT = D.itest, NI = {r80: '80-%-Regel (Value Area)', rand: 'Rand-Abpraller an der Value Area', aus: 'Ausbruch angenommen (2× 30 Min.)', rs15: 'Rücksetzer, Ziel 1,5R', rshi: 'Rücksetzer, Ziel Hoch', rsoh: 'Rücksetzer ohne Volumenfilter', rsnv: 'Rücksetzer ohne Value Area'};
  if (IT && IT.syms) Object.keys(IT.syms).forEach(sy => { const q = IT.syms[sy]; if (!q || q.err || !q.s) return; Object.keys(NI).forEach(k => { const x = q.s[k]; if (!x || !x.all) return;
      R.push({k: `it:${sy}:${k}`, nm: `Intraday ${sy}: ` + NI[k], src: sy + ', Minutenkurse', ret: f1(x.all.cagr), hold: f1(q.halten && q.halten.all), dd: f1(x.all.dd), py: f1(x.all.py), ok: !!(x.h1 && x.h2 && x.h1.cagr > 0 && x.h2.cagr > 0 && x.all.cagr > (q.halten ? q.halten.all : 0))}); }); });
  else R.push({nm: 'Intraday-Regeln aus den Trading-Videos (7 Regeln)', src: 'QQQ, SPY 2016–2026', txt: 'keine Regel verdient Geld (−12 % bis +0,1 % im Jahr)', ok: false});
  R.push({nm: 'Price Action (Tages- und 4-Stunden-Kerzen)', src: 'gestrichen', txt: 'weit hinter Halten', ok: false});
  R.push({nm: 'BNF (Abweichung vom 25-Tage-Schnitt)', src: 'gestrichen', txt: '1–2 % im Jahr mit sauberen Kursen', ok: false});
  return R.sort((a, b) => (b.ok - a.ok) || ((b.ret ?? -1e9) - (a.ret ?? -1e9))); }
function trRow(r, i){ const n = v => v == null ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' %';
  return `<div class="sr" style="grid-template-columns:auto 1fr auto"><span class="pos">${i + 1}</span><span class="nm"><b>${esc(r.nm)}</b> <span class="tag${r.ok ? '' : ' l'}">${r.ok ? 'bestanden' : 'durchgefallen'}</span><small>${esc(r.src)}${r.txt ? ' · ' + esc(r.txt) : ` · Halten ${n(r.hold)} im Jahr · Rückgang ${r.dd == null ? '–' : '−' + String(r.dd).replace('.', ',') + ' %'}${r.py != null ? ` · ${String(r.py).replace('.', ',')} Trades/J.` : ''}`}</small></span><span class="rt">${r.ret != null ? `<b class="${cls(r.ret)}">${n(r.ret)}</b><small class="mut">im Jahr</small>` : ''}</span></div>`; }
const yrsTxt = () => { const y = (Date.now() / 864e5 - aDay()) / 365.25; return y >= 1.95 ? `${Math.round(y)} Jahre bis heute` : y >= 0.95 ? '1 Jahr bis heute' : `${Math.max(1, Math.round(y * 12))} Monate bis heute`; };
function dateCtl(){ const m = STR && STR.allw && STR.allw.max, first = m && m.c && m.c.length ? isoD(m.c[0][0]) : '2000-01-01';
  return `<div class="ctl dctl"><label class="dfl">Zeitraum ab <input type="date" id="astart" value="${AST()}" min="${first}" max="${isoD(Math.floor(Date.now() / 864e5) - 30)}"></label><small class="mut">${yrsTxt()}</small></div>`; }
document.addEventListener('change', e => { if (e.target && e.target.id === 'astart' && e.target.value) { store('astart', e.target.value); if ($('ov').classList.contains('open')) reopen(); else render(); } });
// Bilanz: in wie vielen Monaten, Jahren und 5-Jahres-Abschnitten die Strategie den All-World geschlagen hat
function balOf(k){ const a = STR && STR[k] && STR[k].max, b = STR && STR.allw && STR.allw.max; if (!a || !b) return null; const d0 = aDay(), bm = new Map(b.c.map(x => [x[0], x[1]]));
  const M = new Map(); let lb = null; a.c.forEach(([d, v]) => { if (bm.has(d)) lb = bm.get(d); if (d < d0 || lb == null) return; const dt = new Date(d * 864e5), key = dt.getUTCFullYear() * 12 + dt.getUTCMonth(); M.set(key, [v, lb, dt.getUTCFullYear()]); });
  const mo = [...M.entries()].sort((x, y) => x[0] - y[0]).map(x => x[1]); if (mo.length < 3) return null;
  const cmp = step => { let w = 0, n = 0, sum = 0; for (let i = step; i < mo.length; i += (step === 1 ? 1 : step === 12 ? 12 : 1)) { const rs = mo[i][0] / mo[i - step][0] - 1, rb = mo[i][1] / mo[i - step][1] - 1; n++; if (rs > rb) w++; sum += (rs - rb) * 100; } return {w, n, avg: n ? sum / n : null}; };
  const Y = []; const byY = new Map(); mo.forEach(x => byY.set(x[2], x)); const ys = [...byY.keys()].sort(); for (let i = 1; i < ys.length; i++) { const p = byY.get(ys[i - 1]), q = byY.get(ys[i]); Y.push([ys[i], ((q[0] / p[0]) - (q[1] / p[1])) * 100]); }
  return {m: cmp(1), y: (() => { let w = 0, sum = 0; Y.forEach(([, d]) => { if (d > 0) w++; sum += d; }); return {w, n: Y.length, avg: Y.length ? sum / Y.length : null}; })(), f: cmp(60), Y}; }
function balHtml(k){ if (k === 'allw') return ''; const B = balOf(k); if (!B) return '';
  const row = (l, x, u) => x.n ? `<tr><td>${l}</td><td class="v">${x.w} von ${x.n} <small class="mut">(${Math.round(x.w / x.n * 100)} %)</small></td><td class="v ${cls(x.avg)}">${x.avg == null ? '–' : (x.avg >= 0 ? '+' : '−') + Math.abs(x.avg).toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' %-Pkt.'}</td></tr>` : '';
  const mx = Math.max(1, ...B.Y.map(y => Math.abs(y[1])));
  return `<h2>Bilanz gegen All-World</h2><div class="card"><div class="tw"><table><tr><th>Abschnitt</th><th class="v">besser als All-World</th><th class="v">Ø Vorsprung</th></tr>${row('Monate', B.m)}${row('Kalenderjahre', B.y)}${row('5-Jahres-Abschnitte', B.f)}</table></div>
    ${B.Y.length ? `<div class="ybars">${B.Y.map(([y, d]) => `<div class="yb" title="${y}: ${d >= 0 ? '+' : '−'}${Math.abs(d).toFixed(1).replace('.', ',')} %-Pkt."><span class="${d >= 0 ? 'p' : 'n'}" style="height:${Math.max(2, Math.abs(d) / mx * 46)}px"></span><small>${String(y).slice(2)}</small></div>`).join('')}</div><p class="note">Balken je Kalenderjahr: grün = besser als All-World, rot = schlechter. Ab ${dstr(aDay())}, nach Steuern.</p>` : ''}</div>`; }
// v22: Übersicht oben – die wichtigsten Märkte mit Kurs, Tagesveränderung und Einschätzung
const HCARDS = [['VWCE_DE', 'All-World'], ['SXR8_DE', 'S&P 500'], ['SXRV_DE', 'Nasdaq 100'], ['EXS1_DE', 'DAX'], ['2800_HK', 'Hang Seng'], ['XCS6_DE', 'MSCI China']];
// v24: kleine Charts in den Index-Kacheln, Zeitraum oben umschaltbar
const MPERS = [['1T', '1T'], ['1W', '1W'], ['1M', '1M'], ['1J', '1J'], ['5J', '5J'], ['Max', 'Max']], MPER = () => store('mper') || '1J', MPD = {'1T': 5, '1W': 7, '1M': 30, '1J': 365, '5J': 1826, Max: 1e7}, MSD = {};
async function mcFill(){ const P = MPER(), days = MPD[P] || 365; for (const el of document.querySelectorAll('[data-msp]')) { const id = el.dataset.msp, j = await pxOf(id); if (!j || !j.t || !j.t.length) continue;
    const end = j.t[j.t.length - 1], from = end - days; let i0 = j.t.findIndex(x => x >= from); if (i0 < 0) i0 = 0; const c = j.c.slice(Math.max(0, i0 - (P === '1T' ? 0 : 1))).filter(v => v > 0); if (c.length < 2) continue;
    const r = D.rows.find(x => x.id === id), lo = Math.min(...c), hi = Math.max(...c), chg = P === '1T' && r ? r.ch : (c[c.length - 1] / c[0] - 1) * 100, col = getComputedStyle(document.documentElement).getPropertyValue(chg >= 0 ? '--up' : '--dn').trim();
    const pts = c.map((v, k) => `${(k / (c.length - 1) * 100).toFixed(2)},${(38 - (hi > lo ? (v - lo) / (hi - lo) : 0.5) * 36).toFixed(2)}`).join(' ');
    el.innerHTML = `<polyline points="${pts}" fill="none" stroke="${col}" stroke-width="1.6" vector-effect="non-scaling-stroke" stroke-linejoin="round"/><line class="msx" x1="-5" x2="-5" y1="0" y2="40" style="stroke:var(--mut)" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    const tt = j.t.slice(j.t.length - c.length), fd = d => new Date(d * 864e5).toLocaleDateString('de-DE', days >= 300 ? {month: '2-digit', year: '2-digit'} : {day: '2-digit', month: '2-digit'});
    MSD[id] = {c, t: tt}; const q = a => document.querySelector(`[data-${a}="${id}"]`);
    if (q('msl')) q('msl').innerHTML = `<i>${fd(tt[0])}</i><i>${fd(tt[tt.length - 1])}</i>`; if (q('msh')) q('msh').innerHTML = `<i>H ${eur(hi)}</i><i>T ${eur(lo)}</i>`;
    const pe = document.querySelector(`[data-mpc="${id}"]`); if (pe) { pe.textContent = pc1(chg) + (P === '1T' ? ' heute' : ' · ' + P); pe.className = cls(chg); } } }
// Antippen oder Drüberfahren im kleinen Chart zeigt Datum und Kurs (ein Tipp daneben öffnet den ETF)
function msShow(w, x){ const id = w.dataset.msw, d = MSD[id], sv = w.querySelector('svg'); if (!d || !sv) return; const R = sv.getBoundingClientRect(), f = Math.min(1, Math.max(0, (x - R.left) / R.width)), i = Math.round(f * (d.c.length - 1));
  const ln = sv.querySelector('.msx'); if (ln) { ln.setAttribute('x1', f * 100); ln.setAttribute('x2', f * 100); } const t = w.querySelector('.mst'); if (t) { t.textContent = `${new Date(d.t[i] * 864e5).toLocaleDateString('de-DE')} · ${eur(d.c[i])}`; t.style.opacity = 1; } }
function msHide(w){ const ln = w.querySelector('.msx'); if (ln) { ln.setAttribute('x1', -5); ln.setAttribute('x2', -5); } const t = w.querySelector('.mst'); if (t) t.style.opacity = 0; }
document.addEventListener('pointermove', e => { const w = e.target.closest && e.target.closest('[data-msw]'); document.querySelectorAll('[data-msw]').forEach(x => { if (x !== w) msHide(x); }); if (w) msShow(w, e.clientX); });
document.addEventListener('click', e => { const w = e.target.closest('[data-msw]'); if (w) { e.stopPropagation(); e.preventDefault(); msShow(w, e.clientX); } }, true);
document.addEventListener('click', e => { const b = e.target.closest('[data-mper]'); if (!b) return; store('mper', b.dataset.mper); document.querySelectorAll('#mperseg button').forEach(x => x.classList.toggle('on', x === b)); mcFill(); });
function mcardsHtml(){ const L = HCARDS.map(([id, nm]) => [D.rows.find(r => r.id === id) || (id === 'VWCE_DE' ? D.rows.find(r => r.id === 'IUSQ_DE') : null), nm]).filter(x => x[0]); if (!L.length) return '';
  const SN = {kaufen: ['Kaufen', 'up'], halten: ['Halten', ''], verkaufen: ['Verkaufen', 'dn']};
  setTimeout(mcFill, 0); const P = MPER();
  return `<div class="ctl" style="margin-top:14px"><span class="seg" id="mperseg">${MPERS.map(([k, l]) => `<button data-mper="${k}" class="${P === k ? 'on' : ''}">${l}</button>`).join('')}</span></div>
    <div class="mcards">${L.map(([r, nm]) => { const sg = r.sig && SN[r.sig.a]; return `<div class="mcard" data-id="${r.id}"><div class="mct"><div><small class="mut">${esc(nm)}</small><b>${eur(r.p)}</b><span class="${cls(r.ch)}" data-mpc="${r.id}">${P === '1T' ? pc1(r.ch) : '…'}</span>${r.sig ? sgBadge(r.sig.a) : ''}</div><div class="msw" data-msw="${r.id}"><span class="msh" data-msh="${r.id}"></span><svg class="msp" data-msp="${r.id}" viewBox="0 0 100 40" preserveAspectRatio="none"></svg><span class="msl" data-msl="${r.id}"></span><span class="mst" data-mst="${r.id}"></span></div></div></div>`; }).join('')}</div>
    <p class="note" style="margin-top:6px">Einschätzung je Index nach der Crash-Schutz-Regel (10-Monats-Linie). Kurse der ETFs in Euro. Antippen öffnet den ETF.</p>`; }
// v25: Aktienfilter – alle Aktien mit Kennzahlen, sortierbar und filterbar
const FS = {k: 'qs', d: -1, q: 0, z: 0, g: 0, open: false};
const FCOL = [['n', 'Aktie'], ['qs', 'Note'], ['hd', 'Hürden'], ['pe', 'KGV'], ['ps', 'KUV'], ['pct', 'KGV-Lage'], ['rg', 'Umsatz-Wachstum'], ['om', 'Marge'], ['dy', 'Dividende'], ['sg', 'Einschätzung']];
function fVal(r, k){ const f = r.f || {}, m = f.m || {}, h = f.hd;
  return k === 'n' ? r.n : k === 'qs' ? f.qs : k === 'hd' ? (h ? (h.q ? 1 : 0) + (h.g ? 1 : 0) + (h.s ? 1 : 0) : null) : k === 'pe' ? (f.pe > 0 ? f.pe : null) : k === 'ps' ? (f.ps > 0 ? f.ps : f.pe > 0 && m.nm > 0 ? f.pe * m.nm / 100 : m.fcfy > 0 && m.fcfm > 0 ? m.fcfm / m.fcfy : null)
    : k === 'pct' ? f.pct : k === 'rg' ? m.rg3 : k === 'om' ? (m.om ?? m.nm) : k === 'dy' ? (m.dy > 0 ? m.dy : 0) : k === 'sg' ? ({kaufen: 3, halten: 2, verkaufen: 1}[r.sig && r.sig.a] || 0) : null; }
function filtRender(){ const el = $('ftab'); if (!el) return; let L = D.rows.filter(r => r.art === 'A' && r.f);
  if (FS.q) L = L.filter(r => r.f.qs >= 70); if (FS.z) L = L.filter(r => inZone(r)); if (FS.g) L = L.filter(r => r.f.pe > 0);
  L.sort((a, b) => { const x = fVal(a, FS.k), y = fVal(b, FS.k); if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'de') : x - y) * FS.d; });
  const n1 = (x, d, u) => x == null ? '<span class="mut">–</span>' : x.toLocaleString('de-DE', {maximumFractionDigits: d}) + (u || '');
  el.innerHTML = `<p class="note" style="margin:0 0 6px">${L.length} Aktien. Tipp auf eine Überschrift sortiert, nochmal tippen dreht um. KGV-Lage: 0 % = so günstig wie nie in 10 Jahren, 100 % = so teuer wie nie.</p>
    <div class="tw"><table class="atab ftab"><thead><tr>${FCOL.map(([k, l]) => `<th class="f-${k}${FS.k === k ? ' on' : ''}" data-fs="${k}">${l}${FS.k === k ? (FS.d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}</tr></thead><tbody>
    ${L.map(r => { const h = fVal(r, 'hd'), q = r.f.qs; return `<tr data-id="${r.id}"><td class="f-n">${esc(r.n)}</td><td class="${q == null ? '' : q >= 70 ? 'up' : q < 40 ? 'dn' : ''}">${n1(q, 0)}</td><td class="${h === 3 ? 'up' : ''}">${h == null ? '<span class="mut">–</span>' : h + '/3'}</td>
      <td>${n1(fVal(r, 'pe'), 1)}</td><td>${n1(fVal(r, 'ps'), 2)}</td><td class="${r.f.pct <= 20 ? 'up' : r.f.pct >= 80 ? 'dn' : ''}">${n1(r.f.pct, 0, ' %')}</td><td class="${cls(fVal(r, 'rg'))}">${n1(fVal(r, 'rg'), 1, ' %')}</td><td>${n1(fVal(r, 'om'), 1, ' %')}</td><td>${n1(fVal(r, 'dy') || null, 2, ' %')}</td><td>${r.sig ? sgBadge(r.sig.a) : ''}</td></tr>`; }).join('')}</tbody></table></div>`; }
function filtHtml(){ setTimeout(filtRender, 0); return `<details class="card" id="fbox"${FS.open ? ' open' : ''}><summary><b>🔎 Aktienfilter</b> <small class="mut">alle Aktien nach Qualität, Bewertung und Kauf-Hürden</small></summary>
    <div class="chips" style="margin:10px 0 8px">${[['q', 'Note ab 70'], ['z', 'in der Kaufzone'], ['g', 'mit Gewinn']].map(([k, l]) => `<button class="chip sm${FS[k] ? ' on' : ''}" data-ff="${k}">${l}</button>`).join('')}</div><div id="ftab"></div></details>`; }
document.addEventListener('click', e => { const h = e.target.closest('[data-fs]'), f = e.target.closest('[data-ff]');
  if (h) { const k = h.dataset.fs; if (FS.k === k) FS.d = -FS.d; else { FS.k = k; FS.d = k === 'n' || k === 'pe' || k === 'ps' || k === 'pct' ? 1 : -1; } filtRender(); }
  if (f) { FS[f.dataset.ff] = FS[f.dataset.ff] ? 0 : 1; f.classList.toggle('on', !!FS[f.dataset.ff]); filtRender(); } });
document.addEventListener('toggle', e => { if (e.target.id === 'fbox') FS.open = e.target.open; }, true);
// v30: Crash-Risiko-Barometer (US-Gesamtmarkt) aus dem täglichen Lauf
let BARO = null; (async () => { try { BARO = await (await fetch('data/baro.json?v=' + encodeURIComponent(D.updated))).json(); const el = $('baro'); if (el && window.baroMount) baroMount(el, BARO, 'Crash-Risiko-Barometer'); } catch (e) {} })();
function homeHtml(){ const zoneN = D.rows.filter(r => r.art === 'A' && inZone(r)).length;
  setTimeout(() => { const q = $('hq'); if (q) q.oninput = e => { const v = e.target.value.trim().toLowerCase(), L = v ? D.rows.filter(r => [r.n, r.isin, r.wkn, r.sym].some(x => String(x || '').toLowerCase().includes(v))).slice(0, 10) : []; $('hqr').innerHTML = v ? (L.length ? `<div class="card" style="padding:4px 12px">${L.map(rowHtml).join('')}</div>` : '<p class="note">Nichts gefunden.</p>') : ''; }; }, 0);
  return `<input class="search" id="hq" type="search" placeholder="Aktie oder ETF suchen: Name, ISIN, WKN oder Kürzel" autocomplete="off" style="margin-top:12px"><div id="hqr"></div>${mcardsHtml()}
    ${favHtml()}
    <h2>Marktlage</h2>${mktList()}
    <div id="baro"></div>${(setTimeout(() => { if (BARO && window.baroMount) baroMount($('baro'), BARO, 'Crash-Risiko-Barometer'); }, 0), '')}
    ${filtHtml()}
    <p class="note">${zoneN ? `${zoneN} Aktien sind gerade in ihrer Kaufzone. ` : ''}Die Strategien und ihr Vergleich stehen unter „Strategien“.</p>`; }
async function homeChart(){ await strLoad(); const R = rowsA(); if (!R.length) return; const sh = R.map((r, i) => [r.k, SCOL[i % SCOL.length], PS[r.k], i]).filter(([k, , , i]) => lineOn(k, i)).map(([k, c, n]) => [k, c, n]);
  const ser = sh.map(([k, col, nm], i) => ({col, nm, d: curveA(k), w: i === 0 ? 2.2 : 1.8, area: i === 0}));
  if (!hidden.has('allw')) ser.push({col: GREY, nm: 'All-World', d: curveA('allw'), w: 1.5});
  const A = curveA('allw'); if (!hidden.has('infl') && A.length) { const d0 = A[0][0]; ser.push({col: getComputedStyle(document.documentElement).getPropertyValue('--dn').trim(), nm: 'Inflation', d: A.map(([d]) => [d, 10000 * cpiAt(d0) / cpiAt(d)]), w: 1.3, dash: 1}); }
  if (ser.length) lineChart($('hc'), ser, {strip: $('hcs')}); }
// v57: Trend-Varianten – ETF (S&P 500 lang, All-World Gegenprobe) und Einzelaktien (Median gegen Halten), in zwei Hälften geprüft
const tvY = d => new Date(d * 864e5).getFullYear();
function tvTable(T, keys){ const N = (D.tv || {}).names || {}, H = T.res.h || {}, f = x => x == null ? '–' : x.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1});
  const cl = (v, h) => v == null || h == null ? '' : v > h + 0.05 ? 'up' : v < h - 0.05 ? 'dn' : '';
  return `<div class="tw"><table class="tbl" style="font-size:12.5px"><tr><th>Variante</th><th class="v">${tvY(T.from)}–${tvY(T.mid)}</th><th class="v">${tvY(T.mid)}–${tvY(T.to)}</th><th class="v">gr. Rückgang</th><th class="v">Wechsel/J.</th></tr>
    ${keys.filter(k => T.res[k]).map(k => { const v = T.res[k]; return `<tr${k === 'h' ? ' style="font-weight:700"' : ''}><td>${esc(N[k] || k)}</td><td class="v ${k === 'h' ? '' : cl(v.h1 && v.h1[0], H.h1 && H.h1[0])}">${f(v.h1 && v.h1[0])} %</td><td class="v ${k === 'h' ? '' : cl(v.h2 && v.h2[0], H.h2 && H.h2[0])}">${f(v.h2 && v.h2[0])} %</td><td class="v">${f(v.all && v.all[1])} %</td><td class="v">${k === 'h' ? '–' : f(v.py)}</td></tr>`; }).join('')}</table></div>`; }
function tvHtml(){ const V = D.tv || {}, I = V.idx || {}, S = V.stk || {}, X = V.stk_x10 || {}, N = V.names || {}; if (!I.spx && !I.aw && !Object.keys(S).length) return '';
  const K = ['h', 'e', 'p', 'b', 't', 'd'], f = x => x == null ? '–' : (x > 0 ? '+' : '') + x.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1});
  return `<h2>Trend-Varianten · ETF</h2><div class="card"><p class="note" style="margin-top:0">Vorher festgelegte Regeln, nichts nachträglich eingestellt. Rendite pro Jahr in zwei Hälften – zählt nur, was auch in der zweiten Hälfte vor „Halten“ liegt. „Teuer“ = Crash-Barometer ab 60. Kosten 0,1 % je Wechsel, ohne Steuern und Dividenden, Bargeld mit Zins.</p>
    ${I.spx ? `<b>S&P 500</b> <small class="mut">(${tvY(I.spx.from)}–${tvY(I.spx.to)})</small>${tvTable(I.spx, K)}` : ''}${I.aw ? `<b style="display:block;margin-top:10px">Gegenprobe All-World</b> <small class="mut">(${tvY(I.aw.from)}–${tvY(I.aw.to)})</small>${tvTable(I.aw, K)}` : ''}</div>
    ${Object.keys(S).length ? `<h2>Trend-Varianten · Einzelaktien</h2><div class="card"><p class="note" style="margin-top:0">Dieselben Regeln auf jede der ${V.n} Aktien, jeweils mit ihrer eigenen 200-Tage-Linie; „teuer“ = die Aktie stand in ihrer Verkaufszone. Werte = Median gegen einfaches Halten derselben Aktie, in Prozentpunkten pro Jahr.</p>
      <div class="tw"><table class="tbl" style="font-size:12.5px"><tr><th>Variante</th><th class="v">1. Hälfte</th><th class="v">2. Hälfte</th><th class="v">besser als Halten</th><th class="v">Rückgang</th><th class="v">ohne Top 10 %</th></tr>
      ${['e', 'p', 'b', 't'].filter(k => S[k]).map(k => { const a = S[k], x = X[k] || {}; return `<tr><td>${esc(N[k] || k)}</td><td class="v ${a.h1 > 0 ? 'up' : 'dn'}">${f(a.h1)}</td><td class="v ${a.h2 > 0 ? 'up' : 'dn'}">${f(a.h2)}</td><td class="v">${a.win ?? '–'} %</td><td class="v">${f(a.dd)}</td><td class="v">${f(x.h2)}</td></tr>`; }).join('')}</table></div>
      <p class="note">„Rückgang“ = Unterschied beim größten Rückgang (minus = kleiner als beim Halten). „ohne Top 10 %“ = 2. Hälfte ohne die 10 % Aktien mit der besten Rendite (Überlebenden-Test). Die Liste enthält nur heutige Firmen.</p></div>` : ''}`; }
// ====== v84: Strategieseite – drei Ranglisten mit je eigenem Chart, Messlatten in der Tabelle, feste Farben, Startkapital + Sparplan, 30-Jahre-Ausblick, „wo investiert“-Band
const MESS = ['allw', 'holdsp', 'holdnq'], MCOL = {allw: '#eab308', holdsp: '#fb7185', holdnq: '#38bdf8'};
const KPAL = ['#0f9d8a', '#6366f1', '#f59e0b', '#ec4899', '#0ea5e9', '#84cc16', '#a855f7', '#f97316', '#14b8a6', '#ef4444', '#22c55e', '#8b5cf6', '#06b6d4', '#d946ef', '#facc15', '#10b981', '#f43f5e', '#3b82f6', '#a3e635', '#fb923c', '#c084fc', '#2dd4bf', '#e11d48', '#65a30d'];
const KCOL = k => MCOL[k] || (k.startsWith('tt:') || k.startsWith('it:') ? KPAL[[...k].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) % KPAL.length] : KPAL[Math.max(0, Object.keys(D.pstrats || {}).filter(x => !MESS.includes(x)).indexOf(k)) % KPAL.length]);
const ACOL = {'SXRV.DE': '#60a5fa', ALLW: '#34d399', 'SXR8.DE': '#a78bfa', NQ2X: '#1d4ed8', SP2X: '#7c3aed', 'EXS1.DE': '#f59e0b', 'EXSA.DE': '#f472b6', 'IS3N.DE': '#fb923c', '4GLD.DE': '#eab308', cash: '#94a3b8', Aktien: '#14b8a6', mix: '#e879f9'};
const ANM = {'SXRV.DE': 'Nasdaq 100', ALLW: 'Welt', 'SXR8.DE': 'S&P 500', NQ2X: 'Nasdaq 2×', SP2X: 'S&P 2×', 'EXS1.DE': 'DAX', 'EXSA.DE': 'Europa', 'IS3N.DE': 'Schwellenländer', '4GLD.DE': 'Gold', cash: 'Geldmarkt', Aktien: 'Einzelaktien', mix: 'gemischt'};
const CAP = () => Math.max(0, +(store('cap') || 10000) || 0), SPR = () => Math.max(0, +(store('spar') || 0) || 0);
// Kurve (Start 10.000) → mit Startkapital und monatlichem Sparplan; Rate kauft am ersten Kurspunkt jedes neuen Monats Anteile der Strategie (Steuer dabei nur näherungsweise)
function scaleC(c){ if (!c || c.length < 2) return {d: c || [], paid: CAP(), end: 0}; const C = CAP(), S = SPR(); let u = C / c[0][1], paid = C, lastM = new Date(c[0][0] * 864e5).getUTCMonth(); const d = [];
  for (const [t, v] of c) { const m = new Date(t * 864e5).getUTCMonth(); if (S > 0 && m !== lastM) { u += S / v; paid += S; lastM = m; } d.push([t, u * v]); }
  return {d, paid, end: d[d.length - 1][1]}; }
const CHV = {}, LASTACT = {};   // v87: Chart-Ausschnitt merken – Ausschalten ändert nichts, Einschalten erweitert nur
const SHOWN = {}; function shownOf(id, def){ if (!SHOWN[id]) { try { const v = store('sh_' + id); SHOWN[id] = v ? new Set(JSON.parse(v)) : new Set(def); } catch (e) { SHOWN[id] = new Set(def); } } return SHOWN[id]; }
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-sw2]'); if (!b) return; e.stopPropagation(); e.preventDefault(); const [id, k] = b.dataset.sw2.split('|'), S = SHOWN[id]; if (!S) return;
  LASTACT[id] = {act: S.has(k) ? 'off' : 'on', k}; S.has(k) ? S.delete(k) : S.add(k); store('sh_' + id, JSON.stringify([...S])); const y = window.scrollY; render(); window.scrollTo(0, y); }, true);
const swBtn = (id, k) => { const on = SHOWN[id] && SHOWN[id].has(k); return `<button class="lsw${on ? ' on' : ''}" data-sw2="${id}|${k}" style="--c:${KCOL(k)}" title="Linie im Chart ein/aus"></button>`; };
// v87: größter Rückgang mit Datum (Hoch → Tief) und Ø pro Jahr (mit Zinseszins; mit Sparplan geldgewichtet)
function mddInfo(c){ let pk = -Infinity, pt = null, m = 0, hi = null, lo = null; (c || []).forEach(([t, v]) => { if (v > pk) { pk = v; pt = t; } const d = (v / pk - 1) * 100; if (d < m) { m = d; hi = pt; lo = t; } }); return {mdd: m, hi, lo}; }
const mY = t => t == null ? '' : new Date(t * 864e5).toLocaleDateString('de-DE', {month: '2-digit', year: 'numeric'});
const ddTxt = r => r.mhi ? `${mY(r.mhi)} → ${mY(r.mlo)}` : '';
function paOf(d){ if (!d || d.length < 2) return null; const C = CAP(), S = SPR(), t0 = d[0][0], T = d[d.length - 1][0], end = d[d.length - 1][1], yrs = (T - t0) / 365.25; if (yrs < 0.2 || !(C > 0 || S > 0)) return null;
  if (!S) return (Math.pow(end / C, 1 / yrs) - 1) * 100;
  const F = C > 0 ? [[t0, C]] : []; let lastM = new Date(t0 * 864e5).getUTCMonth(); for (const [t] of d) { const m = new Date(t * 864e5).getUTCMonth(); if (m !== lastM) { F.push([t, S]); lastM = m; } }
  const fv = r => F.reduce((a, [t, x]) => a + x * Math.pow(1 + r, (T - t) / 365.25), 0) - end; let lo = -0.99, hi = 3; for (let i = 0; i < 80; i++) { const mid = (lo + hi) / 2; if (fv(mid) > 0) hi = mid; else lo = mid; } return (lo + hi) / 2 * 100; }
// v92: Live-Mitschrift – Ergebnis seit dem Stichtag, getrennt vom Rückblick
const LVM = {allw: 'Welt', holdsp: 'S&P', holdnq: 'Nasdaq', 'tt:H': 'Halten', 'tt:Hx': 'Halten'};
const dkurz = d => new Date(d * 864e5).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit'});
const lvOf = (g, k) => (((D.live || {}).g || {})[g] || {})[k] || null, LV0 = () => (D.live || {}).s0 || 20815;
const lvDiff = x => Object.keys(x.h || {}).map(m => `${LVM[m] || 'Halten'} <span class="${cls(x.r - x.h[m])}">${ppk(x.r - x.h[m]).replace(' %-Pkt.', '')}</span>`).join(' · ');
const lvSince = x => x.s !== LV0() ? `seit ${dkurz(x.s)} · ` : '';
const lvCell = (r, g) => { const x = lvOf(g, r.k); return x ? `<span title="Stand ${dstr(x.d)}">${pp(x.r)}</span>${r.mess ? '' : `<br><small class="mut" title="Unterschied zu Halten im selben Zeitraum, in Prozentpunkten">${lvSince(x)}${lvDiff(x)}</small>`}` : '–'; };
const lvCol = g => ({k: 'live', l: `<span title="Ab diesem Tag ohne Rückblick mitgeschrieben. Darunter der Unterschied zu Halten im selben Zeitraum (Prozentpunkte).">live seit ${dkurz(LV0())}</span>`, v: 1, f: r => lvCell(r, g), c: r => r.live == null ? '' : cls(r.live)});
const lvLine = (g, k, mess) => { const x = lvOf(g, k); return `<span class="mut" style="display:block;grid-column:1/-1;font-size:12px;line-height:1.4">live seit ${dkurz(x ? x.s : LV0())}: ${x ? `<b class="${cls(x.r)}" style="display:inline;font-size:inherit">${pp(x.r)}</b>${mess ? '' : ` · gegen ${lvDiff(x)} %-Pkt.`}` : 'noch kein Stand'}</span>`; };
const lvG = id => id === 'tr' ? 'tr' : id === 'av' ? 'av' : 'lt', lvNote = ' „Live“ = ab dem Stichtag jeden Tag mitgeschrieben, ohne Rückblick, vor Inflation. In den ersten Monaten sagt das noch wenig aus.';
function rowsX(src){ const cv = k => src === 'av' ? curveAV(k) : curveA(k), B = scaleC(cv('allw')); if (!B.d.length) return {M: [], R: []}; const bret = (B.end / B.paid - 1) * 100;
  const mk = (k, i, mess) => { const c = cv(k); if (c.length < 2) return null; const X = scaleC(c), o = src === 'av' ? ((STR._avd || {})[k] || {}) : (sumOf(k, 'max') || {}), r5 = o.roll5 || [0, 0, null, null], ret = (X.end / X.paid - 1) * 100;
    return {k, i, mess, live: (lvOf(src === 'av' ? 'av' : 'lt', k) || {}).r, nm: (PS[k] || k).replace(' (Messlatte)', ''), ret, end: X.end, paid: X.paid, bret, diff: ret - bret, mdd: mddOf(X.d.map(([t, v], j) => [t, c[j][1]])), ro5: r5, ...(i0 => ({mhi: i0.hi, mlo: i0.lo}))(mddInfo(c)), pa: paOf(X.d), p5: mess ? null : r5[1] ? r5[0] / r5[1] * 100 : null, a5: mess ? null : r5[2], tpy: src === 'av' ? (o.trades && c.length ? o.trades / ((c[c.length - 1][0] - c[0][0]) / 365.25 || 1) : null) : tpy(k), s: c[0][0],
      note: mess ? null : Math.round(((src === 'av' ? D.avdscore : D.ltscore) || {})[k] ?? 50)}; };
  const M = MESS.map(k => mk(k, null, true)).filter(Boolean), ord = src === 'av' ? (D.avdrank || []) : (D.ltrank || PORDER).filter(k => !new Set(D.arch || []).has(k) && !MESS.includes(k));
  return {M, R: ord.map((k, i) => mk(k, i, false)).filter(Boolean)}; }
const eur0 = v => v == null || !isFinite(v) ? '–' : Math.round(v).toLocaleString('de-DE') + ' €';
function colsX(id){ return [{k: 'sw', l: '', s: false, f: r => swBtn(id, r.k)}, {k: 'i', l: 'Platz', v: 1, f: r => r.mess ? '<span class="tag l">Messlatte</span>' : r.i + 1}, {k: 'nm', l: 'Strategie', f: r => `<b>${esc(r.nm)}</b>${r.tag || ''}`},
  {k: 'end', l: 'Endwert', v: 1, f: r => eur0(r.end)}, {k: 'ret', l: 'Rendite', v: 1, f: r => pp(r.ret), c: r => cls(r.ret)}, {k: 'pa', l: '<span title="Durchschnitt pro Jahr mit Zinseszins (mit Sparplan: geldgewichtet)">Ø pro Jahr</span>', v: 1, f: r => pp(r.pa), c: r => cls(r.pa)}, {k: 'diff', l: 'Vorsprung', v: 1, f: r => r.k === 'allw' ? '–' : ppk(r.diff), c: r => r.k === 'allw' ? '' : cls(r.diff)}, lvCol(lvG(id)),
  {k: 'mdd', l: '<span title="tiefster Fall vom vorherigen Hoch (Datum: Hoch → Tief)">größter Rückgang</span>', v: 1, f: r => `${pp(r.mdd)}${r.mhi ? `<br><small class="mut">${ddTxt(r)}</small>` : ''}`, c: () => 'dn'}, {k: 'p5', l: '5-J. vorn', v: 1, f: r => r.p5 == null ? '–' : Math.round(r.p5) + ' %'}, {k: 'a5', l: 'Ø Vorsprung/J.', v: 1, f: r => r.a5 == null ? '–' : ppk(r.a5)},
  {k: 'tpy', l: 'Trades/J.', v: 1, f: r => f1n(r.tpy)}, {k: 'note', l: 'Note', v: 1, f: r => r.note == null ? '–' : r.note}]; }
// Tabelle: Messlatten immer oben (nicht mitsortiert), dicke Linie darunter
function sTab2(id, cols, M, R, extra){ const S = SORT[id] || {}, k = S.k, d = S.d || -1;
  const RR = k ? R.slice().sort((a, b) => { const x = a[k], y = b[k]; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y) : x - y) * d; }) : R;
  const tr = (r, last) => `<tr${r.k && !r.k.includes(':') ? ` data-st="${r.k}" style="cursor:pointer"` : ''}${last ? ' class="mlast"' : ''}>${cols.map(c => `<td class="${c.v ? 'v ' : ''}${c.c ? c.c(r) : ''}">${c.f ? c.f(r) : esc(String(r[c.k] ?? '–'))}</td>`).join('')}</tr>`;
  return `<div class="tw"><table class="stab"><thead><tr>${cols.map(c => c.s === false ? `<th>${c.l}</th>` : `<th data-stk="${id}:${c.k}" class="${c.v ? 'v' : ''}${k === c.k ? ' on' : ''}" style="cursor:pointer">${c.l}${k === c.k ? (d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}</tr></thead>
    <tbody>${M.map((r, i) => tr(r, i === M.length - 1)).join('')}${RR.map(r => tr(r, false)).join('')}</tbody></table></div>${extra || ''}`; }
// Handy: Zeilen statt Tabelle
function mRow(id, r){ const r5 = r.ro5 || [];
  return `<div class="sr${r.mlast ? ' mlast' : ''}"${r.k && !r.k.includes(':') ? ` data-st="${r.k}"` : ''}>${swBtn(id, r.k)}<span class="pos" style="color:${KCOL(r.k)}">${r.mess ? '◆' : r.i + 1}</span><span class="nm"><b>${esc(r.nm)}</b>${r.tag || ''}<small>${r.mess ? 'Messlatte · ' : ''}${r.end != null ? eur0(r.end) + ' · ' : ''}${r.pa != null ? 'Ø ' + pp(r.pa) + '/J. · ' : ''}größter Rückgang ${pp(r.mdd)}${r.mhi ? ' (' + ddTxt(r) + ')' : ''}${r.k !== 'allw' && r.diff != null ? ` · <span class="${cls(r.diff)}">Vorsprung ${ppk(r.diff)}</span>` : ''}${r5[1] && !r.mess ? ` · 5-J. vorn ${Math.round(r5[0] / r5[1] * 100)} %` : ''}${r.txt ? ' · ' + esc(r.txt) : ''}</small></span><span class="rt"><b class="${cls(r.ret)}">${pp(r.ret)}</b>${r.note != null ? `<small class="mut">Note ${r.note}</small>` : ''}</span>${id !== 'tr' || lvOf('tr', r.k) ? lvLine(lvG(id), r.k, r.mess) : ''}</div>`; }
function tblX(id, M, R, open, more, extra){ const rest = R.slice(5), vis = open ? R : R.slice(0, 5), btn = rest.length ? `<button class="more" data-more="${more}">${open ? '▴ nur Top 5' : `▾ weitere Strategien (${rest.length})`}</button>` : '';
  if (M.length) M[M.length - 1].mlast = 1;
  return isPC() ? sTab2(id, colsX(id), M, vis, btn) : M.map(r => mRow(id, r)).join('') + vis.map(r => mRow(id, r)).join('') + btn + (extra || ''); }
// Trading: Kurven der Turtle-Tests (Halten derselben Werte als Messlatte)
function tradeX(){ const T = D.tt5 || {}, R0 = tradeRows(), M = [], R = []; const ck = {'Turtle mit Hebel (Ausbruch, wie im Video)': 'tt:L', 'Turtle ohne Hebel': 'tt:N', 'Turtle ohne Hebel, ohne Bitcoin': 'tt:Nx'};
  if (T.H && T.H.all) M.push({k: 'tt:H', mess: true, nm: 'Halten, 5 Werte gleich gewichtet', ret: T.H.all.cagr, dd: T.H.all.dd, mdd: -T.H.all.dd, src: (T.assets || []).join(', '), py: 0, ok: null, txt: 'Halten derselben Werte'});
  if (T.Hx && T.Hx.all) M.push({k: 'tt:Hx', mess: true, nm: 'Halten ohne Bitcoin', ret: T.Hx.all.cagr, dd: T.Hx.all.dd, mdd: -T.Hx.all.dd, src: 'ohne Bitcoin', py: 0, ok: null, txt: 'Halten derselben Werte'});
  const IT = D.itest; if (IT && IT.syms) Object.keys(IT.syms).forEach(sy => { const q = IT.syms[sy]; if (q && q.hc && q.halten) M.push({k: `it:${sy}:H`, mess: true, nm: `Halten ${sy}`, ret: q.halten.all, dd: null, mdd: null, src: sy + ', Tagesschluss', py: 0, ok: null, txt: 'Messlatte für die Intraday-Regeln'}); });
  R0.forEach((r, i) => R.push({...r, i, k: r.k || ck[r.nm] || 'x:' + i, mdd: r.dd == null ? null : -r.dd}));
  [...M, ...R].forEach(r => { r.live = (lvOf('tr', r.k) || {}).r; const c = TRC(r.k); if (c) { const m = mddInfo(c); r.mhi = m.hi; r.mlo = m.lo; if (r.dd == null) { r.dd = -m.mdd; r.mdd = m.mdd; } } }); return {M, R}; }
const TRC = k => { if (k && k.startsWith('it:')) { const [, sy, r] = k.split(':'), q = ((D.itest || {}).syms || {})[sy]; if (!q) return null; if (r === 'H') return q.hc || null; const x = q.s && q.s[r] && q.s[r].all; return x && x.c ? x.c : null; }
  const T = D.tt5 || {}, m = {'tt:L': T.L, 'tt:N': T.N, 'tt:Nx': T.Nx, 'tt:H': T.H && T.H.all, 'tt:Hx': T.Hx && T.Hx.all}[k]; return m && m.c ? m.c : null; };
function stratListHtml(){ if (!STR) { strLoad().then(() => { if (tab === 'strat') render(); }); return '<div class="card note">lädt …</div>'; }
  const LT = rowsX('lt'); if (!LT.R.length) return '<div class="card">Noch keine Daten.</div>'; const best = LT.R[0], AVX = rowsX('av'), TRX = tradeX();
  shownOf('lt', [...LT.R.slice(0, 3).map(r => r.k), 'allw', 'holdnq']); shownOf('av', [...AVX.R.slice(0, 3).map(r => r.k), 'allw', 'holdnq']); shownOf('tr', ['tt:L', 'tt:N', 'tt:H']);
  const inp = 'background:var(--card2,#1f2430);color:var(--fg,#e5e7eb);border:1px solid var(--line);border-radius:10px;padding:6px 10px;color-scheme:dark;width:110px';
  const chartCard = id => `<div class="card"><div class="chart" id="ch_${id}" style="height:300px;position:relative"></div><div class="tstrip" id="cs_${id}">${HINT()}</div><div class="legend" id="lg_${id}"></div>
    <details class="vsd" data-vsd="${id}"${store('vs_' + id) === '1' ? ' open' : ''}><summary>Vorsprung gegenüber der Messlatte</summary><div class="chart" id="vs_${id}" style="height:160px;position:relative"></div><div class="legend" id="vl_${id}"></div></details></div>`;
  const trCols = [{k: 'sw', l: '', s: false, f: r => TRC(r.k) ? swBtn('tr', r.k) : ''}, {k: 'i', l: 'Platz', v: 1, f: r => r.mess ? '<span class="tag l">Messlatte</span>' : r.i + 1}, {k: 'nm', l: 'Regel', f: r => `<b>${esc(r.nm)}</b>`}, {k: 'src', l: 'Werte / Daten', f: r => `<small style="white-space:normal;display:block;max-width:300px">${esc(r.src || '')}${r.txt ? ' · ' + esc(r.txt) : ''}</small>`},
    {k: 'ret', l: '<span title="Durchschnitt pro Jahr mit Zinseszins">Ø pro Jahr</span>', v: 1, f: r => r.ret == null ? '–' : pp(r.ret), c: r => cls(r.ret)}, lvCol('tr'), {k: 'dd', l: '<span title="tiefster Fall vom vorherigen Hoch">größter Rückgang</span>', v: 1, f: r => (r.dd == null ? '–' : '−' + f1n(r.dd) + ' %') + (r.mhi ? `<br><small class="mut">${ddTxt(r)}</small>` : ''), c: () => 'dn'}, {k: 'py', l: 'Trades/J.', v: 1, f: r => f1n(r.py)}, {k: 'ok', l: 'Ergebnis', f: r => r.mess ? '' : `<span class="tag${r.ok ? '' : ' l'}">${r.ok ? 'bestanden' : 'durchgefallen'}</span>`}];
  if (TRX.M.length) TRX.M[TRX.M.length - 1].mlast = 1;
  return `<div class="ctl dctl" style="flex-wrap:wrap;gap:10px">${dateCtl().replace(/^<div class="ctl dctl">|<\/div>$/g, '')}<label class="dfl">Startkapital <input type="number" min="0" step="1000" id="scap" value="${CAP()}" style="${inp}"> €</label><label class="dfl">Sparplan je Monat <input type="number" min="0" step="25" id="sspar" value="${SPR()}" style="${inp}"> €</label></div>
    <div class="card"><div class="ctl"><small class="mut">Beste Strategie · nach Steuern</small>${realSeg()}</div>
      <div style="margin-top:8px"><b style="font-size:17px">${esc(PS[best.k])}</b></div>
      <div class="ctl" style="align-items:baseline;margin-top:4px"><span class="big ${cls(best.ret)}">${eur0(best.end)}</span><span class="mut" style="font-size:13px">${pp(best.ret)} seit ${dstr(best.s)}</span></div>
      <div class="sub">eingezahlt ${eur0(best.paid)} · All-World im selben Zeitraum ${pp(best.bret)} · <b class="${cls(best.diff)}">Vorsprung ${ppk(best.diff)}</b></div></div>
    <h2>Langfristig investieren · Top 5</h2>${chartCard('lt')}
    <div class="card" style="padding:6px 14px">${tblX('lt', LT.M, LT.R, moreOpen, 1)}
      <p class="note">Reihenfolge fest nach Langfrist-Wertung (5-Jahres-Abschnitte vor dem All-World, Vorsprung pro Jahr, 10 Jahre, Rückgang). Oben die Messlatten. Alles nach Steuern. Schalter vorn = Linie im Chart (mehrere möglich), Antippen der Zeile = Regeln, Trades und Bilanz. Rechts der heutigen Linie: Ausblick 30 Jahre aus der langen Geschichte seit 1929 (keine Vorhersage).${SPR() ? ' Mit Sparplan: Rendite = Endwert ÷ eingezahlt; Steuer beim Sparplan nur näherungsweise.' : ''}${lvNote}</p></div>
    ${AVX.R.length ? `<h2>Altersvorsorgedepot · Top 5</h2>${chartCard('av')}<div class="card" style="padding:6px 14px">${tblX('av', AVX.M, AVX.R.map(r => ({...r, tag: (localStorage.getItem('ak_avd_strat') || '') === r.k ? ' <span class="tag">gewählt</span>' : ''})), moreAV, 2)}
      <p class="note">So gerechnet, wie es im Altersvorsorgedepot läuft: <b>ohne Abgeltungsteuer</b> und nur ETF-Strategien <b>ohne Hebel</b>. Zulage nicht eingerechnet (bei jeder Strategie gleich). Welche Regel dein Altersvorsorgedepot fährt, stellst du im Depot unter „Altersvorsorge“ ein.</p></div>` : ''}
    ${TRX.R.length ? `<h2>Trading · kurzfristig</h2>${chartCard('tr')}<div class="card" style="padding:6px 14px">${isPC() ? sTab2('tr', trCols, TRX.M, moreTR ? TRX.R : TRX.R.slice(0, 5), TRX.R.length > 5 ? `<button class="more" data-more="3">${moreTR ? '▴ nur Top 5' : `▾ weitere Tests (${TRX.R.length - 5})`}</button>` : '')
        : TRX.M.map(r => mRow('tr', {...r, end: null})).join('') + (moreTR ? TRX.R : TRX.R.slice(0, 5)).map(r => mRow('tr', {...r, end: null, txt: (r.ok ? 'bestanden' : 'durchgefallen') + (r.txt ? ' · ' + r.txt : '')})).join('') + (TRX.R.length > 5 ? `<button class="more" data-more="3">${moreTR ? '▴ weniger' : `▾ weitere Tests (${TRX.R.length - 5})`}</button>` : '')}
      <p class="note">Kurzfristige Regeln aus Trading-Videos und Büchern, gegen Halten derselben Werte (Rendite pro Jahr). „Bestanden“ nur, wenn die Regel in beiden Hälften vorn lag. Ohne Steuern (Turtle mit Hebel zudem ohne Finanzierungskosten). Kurven gibt es für die Turtle-Tests; die Intraday-Tests liefern nur Endwerte.</p></div>` : ''}
    ${ltHtml()}
    <details class="card"><summary>Rangliste: alle Strategien im Detail (${LT.R.length})</summary>${LT.R.map((r, i) => `<div class="card" data-st="${r.k}" style="cursor:pointer"><div class="ctl"><b><span class="mut">${i + 1}.</span> ${esc(PS[r.k])}</b>${i === 0 ? '<span class="tag">Langfristig vorn</span>' : ''}</div><div class="ctl" style="margin-top:8px;align-items:baseline"><span class="big ${cls(r.ret)}" style="font-size:26px">${pp(r.ret)}</span><span style="text-align:right;font-size:13px">All-World ${pp(r.bret)}<br><b class="${cls(r.diff)}">Vorsprung ${ppk(r.diff)}</b></span></div><p class="note" style="margin:6px 0 0">${esc(D.prules[r.k][0])}</p></div>`).join('')}</details>
    ${(() => { const A = rowsA(true); return A.length ? `<details class="card"><summary>Archiv: Einzelaktien-Strategien (geschönt, ${A.length})</summary><p class="note">Diese Strategien wählen aus den heute größten Firmen. Firmen, die früher groß waren und abgestürzt sind, fehlen – dadurch sehen sie besser aus, als sie damals gewesen wären.</p>${A.map(r => `<div class="card" data-st="${r.k}" style="cursor:pointer"><div class="ctl"><b>${esc(PS[r.k])}</b><span class="tag l">geschönt</span></div><div class="ctl" style="margin-top:8px;align-items:baseline"><span class="big ${cls(r.ret)}" style="font-size:26px">${pp(r.ret)}</span><span style="text-align:right;font-size:13px">All-World ${pp(r.bret)}<br><b class="${cls(r.diff)}">Vorsprung ${ppk(r.diff)}</b></span></div><p class="note" style="margin:6px 0 0">${lvLine('lt', r.k)}</p><p class="note" style="margin:6px 0 0">${esc(D.prules[r.k][0])}</p></div>`).join('')}</details>` : ''; })()}`; }
document.addEventListener('change', e => { const t = e.target; if (!t || (t.id !== 'scap' && t.id !== 'sspar')) return; store(t.id === 'scap' ? 'cap' : 'spar', String(Math.max(0, +t.value || 0))); render(); });
// Ausblick: 30 Jahre aus allen historischen 30-Jahres-Zeiträumen (Monatswerte ab 1929), mit Startkapital + Sparplan; Steuer grob (Abgeltung auf den Gewinn, 30 % Teilfreistellung) außer im Altersvorsorgedepot
const LMAP = {allw: 'allw', holdsp: 'allw', holdnq: 'holdnq', zwei: 'zwei', zweik: 'zweik', spk: 'spk', zweiu: 'zweiu', spu: 'spu', nq2u: 'nq2u', sp2u: 'sp2u', nqeigu: 'nqeigu', nqbeideu: 'nqbeideu', crashspu: 'crashspu', dreiu: 'dreiu', sp23: 'sp23', nq23: 'nq23', drei: 'drei', crashsp: 'crashsp', nq2: 'nq2', mixk: 'mixk'};
function outlook(k, lastV, lastT, tax){ const L = D.lstr && D.lstr.s && D.lstr.s[LMAP[k]]; if (!L || !L.c || L.c.length < 400 || !(lastV > 0)) return null; const E = L.c.map(x => x[2]), H = 360, S = SPR(), N = E.length;
  const inv = [0]; for (let i = 0; i < N; i++) inv.push(inv[i] + 1 / E[i]); const Y = [];
  for (let y = 1; y <= 360; y++) { const h = y, v = []; for (let t = 0; t + H < N; t++) { const g = E[t + h] / E[t]; let x = lastV * g + (S ? S * E[t + h] * (inv[t + h] - inv[t]) : 0); if (tax) { const pd = lastV + S * h; x -= Math.max(0, x - pd) * 0.7 * 0.26375; } v.push(x); }
    v.sort((a, b) => a - b); Y.push([lastT + Math.round(y * 30.44), v[Math.floor(v.length * 0.1)], v[Math.floor(v.length * 0.5)], v[Math.floor(v.length * 0.9)]]); }
  return Y; }
// Chart mit Schaltern, Ausblick, Heute-Linie und Band „wo lag das Geld“
// v89: Vorsprung-Chart (zugeklappt): wie viel % die Strategie vor oder hinter der Messlatte liegt – steigt die Linie, baut sie Vorsprung auf
const VSD = {}; let vsCharts = {};
function drawVs(id){ const el = $('vs_' + id), V = VSD[id]; if (!el || !V) return; try { vsCharts[id] && vsCharts[id].remove(); } catch (e) {} el.innerHTML = ''; const L = window.LightweightCharts; if (!L) return;
  const on = V.on, ms = on.filter(x => x.mess); let base = null, lines = [];
  if (on.length === 2) { const A = ms.length === 1 ? on.find(x => !x.mess) : on[0]; base = on.find(x => x !== A); lines = [A]; }
  else { base = ms.find(x => x.k === 'allw') || ms[0] || (V.items || []).find(x => x.mess); lines = on.filter(x => x !== base && !x.mess); }
  if (!base || !lines.length) { el.innerHTML = '<p class="note" style="padding:14px">Schalte oben eine Strategie ein (verglichen wird mit der ersten Messlatte, bei genau zwei Linien die beiden miteinander).</p>'; $('vl_' + id).innerHTML = ''; return; }
  const Bd = base.d, bAt = t => { let lo = 0, hi = Bd.length - 1; if (t < Bd[0][0]) return null; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (Bd[m][0] <= t) lo = m; else hi = m - 1; } return Bd[lo][1]; };
  const ch = L.createChart(el, Object.assign(chartOpts(), {localization: {locale: 'de-DE', priceFormatter: v => (v > 0 ? '+' : '') + v.toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' %'}})); vsCharts[id] = ch;
  lines.forEach((A, i) => { const d = A.d.map(([t, v]) => { const w = bAt(t); return w > 0 ? {time: t * 86400, value: Math.round((v / w - 1) * 1000) / 10} : null; }).filter(Boolean);
    const sr = lines.length === 1 ? ch.addBaselineSeries({baseValue: {type: 'price', price: 0}, topLineColor: '#22c55e', topFillColor1: 'rgba(34,197,94,.28)', topFillColor2: 'rgba(34,197,94,.04)', bottomLineColor: '#ef4444', bottomFillColor1: 'rgba(239,68,68,.04)', bottomFillColor2: 'rgba(239,68,68,.28)', lineWidth: 2, priceLineVisible: false})
      : ch.addLineSeries({color: KCOL(A.k), lineWidth: 2, priceLineVisible: false, lastValueVisible: false});
    sr.setData(d); if (i === 0) sr.createPriceLine({price: 0, color: 'rgba(148,163,184,.7)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false}); });
  const cv = CHV[id]; try { if (cv) ch.timeScale().setVisibleRange({from: cv.from * 86400, to: Math.min(cv.to, ...lines.map(x => x.d[x.d.length - 1][0])) * 86400}); else ch.timeScale().fitContent(); } catch (e) { ch.timeScale().fitContent(); }
  try { V.ch.timeScale().subscribeVisibleTimeRangeChange(r => { if (r && vsCharts[id] === ch) try { ch.timeScale().setVisibleRange(r); } catch (e) {} }); } catch (e) {}
  $('vl_' + id).innerHTML = (lines.length === 1 ? `<span><i style="background:#22c55e"></i>über 0 = ${esc(lines[0].nm)} vorn</span><span><i style="background:#ef4444"></i>unter 0 = dahinter</span>` : lines.map(x => `<span><i style="background:${KCOL(x.k)}"></i>${esc(x.nm)}</span>`).join('')) + `<span class="mut">gegenüber ${esc(base.nm)} · steigt die Linie, wächst der Vorsprung</span>`; }
document.addEventListener('toggle', e => { const t = e.target; if (!t || !t.dataset || t.dataset.vsd == null) return; const id = t.dataset.vsd; store('vs_' + id, t.open ? '1' : '0'); if (t.open) drawVs(id); }, true);
function drawStratChart(id, items){ const el = $('ch_' + id); if (!el) return; const S = SHOWN[id] || new Set(); const on = items.filter(x => S.has(x.k) && x.d && x.d.length > 1); if (!on.length) { el.innerHTML = '<p class="note" style="padding:20px">Schalte in der Tabelle eine Linie ein.</p>'; $('lg_' + id).innerHTML = ''; return; }
  const ser = on.map((x, i) => ({col: KCOL(x.k), nm: x.nm, d: x.d, w: x.mess ? 1.6 : 2, area: false}));
  let lastT = 0; on.forEach(x => lastT = Math.max(lastT, x.d[x.d.length - 1][0])); const fut = [];
  on.forEach(x => { if (x.noOut) return; const Y = outlook(x.k, x.d[x.d.length - 1][1], x.d[x.d.length - 1][0], x.tax); if (!Y) return; const t0 = x.d[x.d.length - 1];
    ser.push({col: KCOL(x.k), nm: x.nm + ' · Ausblick Mitte', d: [t0, ...Y.map(y => [y[0], y[2]])], w: 1.6, dash: 1, area: false, noM: true});
    if (on.filter(z => !z.noOut).length <= 2) { ser.push({col: KCOL(x.k), nm: x.nm + ' · schlechteste 10 %', d: [t0, ...Y.map(y => [y[0], y[1]])], w: 1, dash: 1, area: false, noM: true}); ser.push({col: KCOL(x.k), nm: x.nm + ' · beste 10 %', d: [t0, ...Y.map(y => [y[0], y[3]])], w: 1, dash: 1, area: false, noM: true}); }
    fut.push(x.nm); });
  const bands = on.filter(x => x.hb && x.hb.length);
  const ch = lineChart(el, ser, {strip: $('cs_' + id)}); if (!ch) return; try { ch.priceScale('right').applyOptions({mode: 1, scaleMargins: {top: 0.06, bottom: bands.length ? Math.min(0.4, (bands.length * 8 + 10) / Math.max(200, el.clientHeight || 300)) : 0.06}}); } catch (e) {}
  const dR = (L, a, b) => { let lo = Infinity, hi = -Infinity; L.forEach(x => x.d.forEach(([t, v]) => { if (t >= a && t <= b && v > 0) { lo = Math.min(lo, v); hi = Math.max(hi, v); } })); return isFinite(lo) ? [lo, hi] : null; };
  { const pv = CHV[id], la = LASTACT[id]; delete LASTACT[id];
    const fix = r => { if (!r) return; ser.forEach(x => x._s && x._s.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: r[0], maxValue: r[1]}})})); };
    if (pv && la) { CHV[id] = {...pv, lock: 1}; setTimeout(() => { if (CHV[id]) delete CHV[id].lock; }, 400); try { ch.timeScale().setVisibleRange({from: pv.from * 86400, to: pv.to * 86400}); } catch (e) {}
      let r = pv.rng; if (la.act === 'on') { const nl = ser.filter(x => x.nm && on.some(o => o.k === la.k && x.nm.startsWith(o.nm))), nr = dR(nl, pv.from, pv.to); if (nr && r) r = [Math.min(r[0], nr[0]), Math.max(r[1], nr[1])]; else if (nr) r = nr; }
      fix(r); CHV[id] = {from: pv.from, to: pv.to, rng: r, lock: 1}; }
    else { const all = ser.flatMap(x => x.d.map(p => p[0])), a0 = Math.min(...all), a1 = fut.length ? lastT : Math.max(...all);   // v88: Start ohne Ausblick – die Zukunft liegt rechts daneben, per Wischen
      if (fut.length) try { ch.timeScale().setVisibleRange({from: a0 * 86400, to: a1 * 86400}); } catch (e) {}
      CHV[id] = {from: a0, to: a1, rng: dR(ser, a0, a1)}; }
    try { ch.timeScale().subscribeVisibleTimeRangeChange(v => { if (!v || CHV[id].lock) return; const f = v.from / 86400, t = v.to / 86400; if (Math.abs(f - CHV[id].from) > 1 || Math.abs(t - CHV[id].to) > 1) { CHV[id].from = f; CHV[id].to = t; CHV[id].rng = dR(ser, f, t); } }); } catch (e) {}
    const st = $('cs_' + id); if (st) st.addEventListener('dblclick', () => { delete CHV[id]; const y = window.scrollY; render(); window.scrollTo(0, y); }); }
  const used = new Set(); bands.forEach(x => x.hb.forEach(h => used.add(h[1])));
  $('lg_' + id).innerHTML = on.map(x => `<span><i style="background:${KCOL(x.k)}"></i>${esc(x.nm)}</span>`).join('') + (fut.length ? '<span class="mut">Ausblick 30 Jahre: Chart nach links wischen bzw. ziehen →</span>' : '') + (fut.length ? `<span><i style="background:transparent;border-top:2px dashed var(--mut);height:0"></i>Ausblick 30 Jahre (Mitte${on.filter(z => !z.noOut).length <= 2 ? ', schlechteste/beste 10 %' : ''}) – aus der Geschichte seit 1929, keine Vorhersage</span>` : '') + (used.size ? `<br><small class="mut">Band unten = wo lag das Geld: </small>${[...used].map(a => `<span><i style="background:${ACOL[a] || '#888'}"></i>${esc(ANM[a] || a)}</span>`).join('')}` : '');
  VSD[id] = {on, ch, items}; if (document.querySelector(`details[data-vsd="${id}"]`)?.open) drawVs(id);
  // Überlagerung: Heute-Linie, abgetönte Zukunft, Bänder
  const TT = [...new Set(ser.flatMap(x => x.d.map(p => p[0])))].sort((a, b) => a - b);
  const ov = document.createElement('canvas'); ov.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none;z-index:3'; el.appendChild(ov);
  const paint = () => { try { const W = el.clientWidth, Hh = el.clientHeight, dpr = window.devicePixelRatio || 1; ov.width = W * dpr; ov.height = Hh * dpr; ov.style.width = W + 'px'; ov.style.height = Hh + 'px'; const g = ov.getContext('2d'); g.scale(dpr, dpr); g.clearRect(0, 0, W, Hh);
      const ts = ch.timeScale(), X = t => { let lo = 0, hi = TT.length - 1; if (!TT.length) return null; if (t <= TT[0]) t = TT[0]; else { while (lo < hi) { const m = (lo + hi + 1) >> 1; if (TT[m] <= t) lo = m; else hi = m - 1; } t = TT[lo]; } return ts.timeToCoordinate(t * 86400); }, axH = 28, pw = W - (ch.priceScale('right').width ? ch.priceScale('right').width() : 60);
      if (fut.length) { const x0 = X(lastT); if (x0 != null && isFinite(x0)) { g.fillStyle = 'rgba(148,163,184,.08)'; g.fillRect(x0, 0, Math.max(0, pw - x0), Hh - axH); g.strokeStyle = 'rgba(148,163,184,.9)'; g.setLineDash([4, 3]); g.beginPath(); g.moveTo(x0 + .5, 0); g.lineTo(x0 + .5, Hh - axH); g.stroke(); g.setLineDash([]); g.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--mut') || '#999'; g.font = '11px Inter, sans-serif'; g.fillText('heute · ab hier Ausblick', Math.min(x0 + 4, pw - 130), 12); } }
      bands.forEach((x, bi) => { const y = Hh - axH - (bands.length - bi) * 8; g.fillStyle = KCOL(x.k); g.beginPath(); g.arc(4, y + 3, 3, 0, 7); g.fill();
        x.hb.forEach((h, j) => { const a = X(h[0]), nx = j + 1 < x.hb.length ? X(x.hb[j + 1][0]) : X(x.d[x.d.length - 1][0]); if (a == null || nx == null) return; const l = Math.max(10, a), r = Math.min(pw, nx); if (r > l) { g.fillStyle = ACOL[h[1]] || '#888'; g.fillRect(l, y, r - l, 6); } }); }); } catch (e) {} };
  setTimeout(paint, 30); try { ch.timeScale().subscribeVisibleLogicalRangeChange(() => requestAnimationFrame(paint)); } catch (e) {} }
function stratCharts(){ try { const it = (id, src) => { const X = rowsX(src); return [...X.M, ...X.R].map(r => { const c = src === 'av' ? curveAV(r.k) : curveA(r.k); const o = src === 'av' ? ((STR._avd || {})[r.k] || {}) : ((STR[r.k] || {}).max || {});
      const d0 = c.length ? c[0][0] : 0; return {k: r.k, nm: r.nm, mess: r.mess, d: scaleC(c).d, tax: src !== 'av', hb: (o.hb || []).filter((h, j, A) => j + 1 >= A.length || A[j + 1][0] > d0).map(h => [Math.max(h[0], d0), h[1]])}; }); };
    drawStratChart('lt', it('lt', 'lt')); if ($('ch_av')) drawStratChart('av', it('av', 'av'));
    if ($('ch_tr')) { const T = tradeX(); drawStratChart('tr', [...T.M, ...T.R].filter(r => TRC(r.k)).map(r => { const c = TRC(r.k), d0 = aDay(); let L = c.filter(([d]) => d >= d0); if (L.length < 2) L = c; const b = L[0][1]; return {k: r.k, nm: r.nm, mess: r.mess, noOut: true, d: L.map(([d, v]) => [d, CAP() * v / b])}; })); } } catch (e) { console.log('stratCharts', e); } }
// ---------- Charts
const HINT = () => window.STRIPTXT();
function clearCharts(){ charts.forEach(c => { try { c.remove(); } catch (e) {} }); charts = []; }
const eurAx = v => (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('de-DE') : v.toLocaleString('de-DE', {maximumFractionDigits: 2})) + ' €';
function chartOpts(){ const cs = getComputedStyle(document.documentElement); return {autoSize: true, layout: {background: {type: 'solid', color: 'transparent'}, textColor: cs.getPropertyValue('--mut').trim(), fontFamily: 'Inter, sans-serif', fontSize: 11},
    grid: {vertLines: {visible: false}, horzLines: {color: cs.getPropertyValue('--line').trim()}}, rightPriceScale: {borderVisible: false}, timeScale: {borderVisible: false, fixLeftEdge: true, fixRightEdge: true},
    crosshair: {mode: 0, vertLine: {labelVisible: false}, horzLine: {labelVisible: false}}, handleScroll: false, handleScale: false, localization: {locale: 'de-DE', priceFormatter: eurAx}}; }
function lineChart(el, series, opts){ const L = window.LightweightCharts; if (!L || !el) return null;
  const ch = L.createChart(el, chartOpts());
  if (opts && opts.pre) opts.pre(ch);
  series.forEach((s, i) => { const o = {lineWidth: s.w || 2, priceLineVisible: false, lastValueVisible: i === 0, crosshairMarkerVisible: i === 0};
    const x = i === 0 && s.area !== false ? ch.addAreaSeries(Object.assign(o, {lineColor: s.col, topColor: s.col + '33', bottomColor: s.col + '00'})) : ch.addLineSeries(Object.assign(o, {color: s.col, lineStyle: s.dash ? 2 : 0}));
    x.setData(s.d.map(([d, v]) => ({time: d * 86400, value: v}))); s._s = x; if (i === 0) ch._main = x; });
  if (opts && opts.fmt) ch.applyOptions({localization: {locale: 'de-DE', priceFormatter: opts.fmt}}); if (opts && opts.hideAx) ch.applyOptions({rightPriceScale: {visible: false}});
  ch.timeScale().fitContent(); charts.push(ch); attachPStrip(el, ch, series); if (series[0] && !opts?.noMeasure) attachMeasure(el, ch, series[0].d, ch._main, opts && opts.unit, opts && opts.priv, series); attachStrip(opts && opts.strip, ch); return ch; }
// v24: Preisleiste rechts (über der Preisskala): ziehen = hoch/runter verschieben, Mausrad oder zwei Finger = Preise zoomen, Doppelklick/-tipp = wieder automatisch
function attachPStrip(el, ch, series){ if (!el || !ch) return; const st = document.createElement('div'); st.className = 'pstrip'; st.title = 'Preisachse: ziehen = verschieben · Mausrad = zoomen · Doppelklick = automatisch'; el.appendChild(st);
  const S = () => (series || []).map(x => x._s).filter(Boolean), main = ch._main; let R = null;
  const cur = () => { if (R) return R; const H = el.clientHeight - 26; const a = main.coordinateToPrice(4), b = main.coordinateToPrice(H - 4); return a != null && b != null ? {lo: Math.min(a, b), hi: Math.max(a, b)} : null; };
  const set = r => { R = r; S().forEach(x => x.applyOptions({autoscaleInfoProvider: () => ({priceRange: {minValue: R.lo, maxValue: R.hi}})})); st.classList.add('on'); };
  const reset = () => { R = null; S().forEach(x => x.applyOptions({autoscaleInfoProvider: o => o()})); st.classList.remove('on'); };
  const H = () => Math.max(50, el.clientHeight - 26), pan = (r, dy) => { const sh = dy / H() * (r.hi - r.lo); set({lo: r.lo + sh, hi: r.hi + sh}); }, zoom = (r, f, y) => { let m = y == null ? null : main.coordinateToPrice(y); if (m == null || !isFinite(m) || m < r.lo || m > r.hi) m = (r.lo + r.hi) / 2; set({lo: m - (m - r.lo) * f, hi: m + (r.hi - m) * f}); };   // v29: der Preis unter der Maus bleibt stehen
  let g = null; st.addEventListener('mousedown', e => { e.preventDefault(); e.stopPropagation(); const r = cur(); if (r) g = {y: e.clientY, r}; });
  window.addEventListener('mousemove', e => { if (g) pan(g.r, e.clientY - g.y); }); window.addEventListener('mouseup', () => { g = null; });
  st.addEventListener('wheel', e => { e.preventDefault(); e.stopPropagation(); const r = cur(); if (r) zoom(r, e.deltaY > 0 ? 1.12 : 0.89, e.clientY - el.getBoundingClientRect().top); }, {passive: false});
  st.addEventListener('dblclick', e => { e.stopPropagation(); reset(); });
  let tg = null, lastTap = 0; st.addEventListener('touchstart', e => { e.preventDefault(); e.stopPropagation(); const r = cur(); if (!r) return; const now = Date.now(); if (e.touches.length === 1 && now - lastTap < 300) { reset(); tg = null; return; } lastTap = now;
    tg = {r, y: e.touches[0].clientY, d: e.touches.length > 1 ? Math.abs(e.touches[0].clientY - e.touches[1].clientY) : null}; }, {passive: false});
  st.addEventListener('touchmove', e => { if (!tg) return; e.preventDefault(); e.stopPropagation(); if (e.touches.length > 1 && tg.d) zoom(tg.r, tg.d / (Math.abs(e.touches[0].clientY - e.touches[1].clientY) || 1)); else pan(tg.r, e.touches[0].clientY - tg.y); }, {passive: false});
  st.addEventListener('touchend', e => { e.stopPropagation(); if (!e.touches.length) tg = null; }); }
// Zeitleiste unter dem Chart: ein Finger = verschieben, zwei Finger = zoomen
function attachStrip(st, ch){ if (!st || !ch) return; let g = null; const ts = ch.timeScale();
  const W = () => st.getBoundingClientRect().width || 300;
  st.addEventListener('touchstart', e => { e.preventDefault(); const r = ts.getVisibleLogicalRange(); if (!r) return; g = {r, x: e.touches[0].clientX, d: e.touches.length > 1 ? Math.abs(e.touches[0].clientX - e.touches[1].clientX) : null}; }, {passive: false});
  st.addEventListener('touchmove', e => { if (!g) return; e.preventDefault(); const span = g.r.to - g.r.from;
    if (e.touches.length > 1 && g.d) { const d = Math.abs(e.touches[0].clientX - e.touches[1].clientX) || 1, ns = Math.max(10, span * g.d / d), mid = (g.r.from + g.r.to) / 2; ts.setVisibleLogicalRange({from: mid - ns / 2, to: mid + ns / 2}); }
    else { const sh = -(e.touches[0].clientX - g.x) / W() * span; ts.setVisibleLogicalRange({from: g.r.from + sh, to: g.r.to + sh}); } }, {passive: false});
  st.addEventListener('touchend', e => { if (!e.touches.length) g = null; else { const r = ts.getVisibleLogicalRange(); g = {r, x: e.touches[0].clientX, d: null}; } });
  st.addEventListener('dblclick', () => ts.fitContent());
  let md = null; st.addEventListener('mousedown', e => { md = {x: e.clientX, r: ts.getVisibleLogicalRange()}; });
  window.addEventListener('mousemove', e => { if (!md || !md.r) return; const span = md.r.to - md.r.from, sh = -(e.clientX - md.x) / W() * span; ts.setVisibleLogicalRange({from: md.r.from + sh, to: md.r.to + sh}); });
  window.addEventListener('mouseup', () => { md = null; });
  st.addEventListener('wheel', e => { e.preventDefault(); const r = ts.getVisibleLogicalRange(); if (!r) return; const span = r.to - r.from, k = Math.max(10, span * (e.deltaY > 0 ? 1.15 : 0.87)) / span; let a = ts.coordinateToLogical(e.clientX - st.getBoundingClientRect().left); if (a == null || !isFinite(a)) a = (r.from + r.to) / 2; ts.setVisibleLogicalRange({from: a - (a - r.from) * k, to: a + (r.to - a) * k}); }, {passive: false}); }
// ---------- Messen: ein Finger = Blase mit Kurs und Datum (läuft mit), zwei Finger = Veränderung mit Linien zur Preisskala
// v34: Messen und Infozeile kommen aus dem gemeinsamen Baustein (gMeasure) – in allen drei Apps gleich, das Ergebnis steht über dem Chart
function attachMeasure(el, ch, data, main, UNIT, PRIV, ALL, XO){ if (!data || data.length < 2) return; const S = (ALL && ALL.length ? ALL : [{d: data}]).filter(x => x && x.d && x.d.length && !x.noM).map(x => ({nm: x.nm || '', col: x.col || ACC(), d: x.d.filter(z => z[1] != null && isFinite(z[1]))}));
  if (!S.length) S.push({nm: '', col: ACC(), d: data}); window.gMeasure(el, ch, Object.assign({S, main, pct: UNIT === '%', priv: PRIV}, XO || {})); }
const ACC = () => getComputedStyle(document.documentElement).getPropertyValue('--acc').trim(), GREY = '#9aa1ad', BMCOL = '#eab308';   // v33: Vergleichslinie (All-World/Bitcoin) überall Gold
// v33: Legende der Einzelansicht – Punkt antippen schaltet die All-World-Linie ein/aus (standardmäßig aus)
document.addEventListener('click', e => { const b = e.target.closest('[data-vleg]'); if (!b) return; let v = {}; try { v = JSON.parse(store('vleg') || '{}'); } catch (x) {} v[b.dataset.vleg] = v[b.dataset.vleg] === 1 ? 0 : 1; store('vleg', JSON.stringify(v)); reopen(); });
async function strLoad(){ if (STR) return STR; try { STR = await (await fetch('data/strat.json?v=' + encodeURIComponent(D.updated))).json(); } catch (e) { STR = {}; } return STR; }
async function bmLoad(){ if (BM) return BM; try { BM = await (await fetch('data/bm.json?v=' + encodeURIComponent(D.updated))).json(); } catch (e) { BM = {t: [], c: []}; } return BM; }
const curveOf = (k, p) => { const o = STR && STR[k] && STR[k][p]; if (!o) return []; const d0 = o.s; return o.c.map(([d, v]) => [d, v * realF(d0, d)]); };
// ---------- Seiten
function render(){ clearCharts(); document.querySelectorAll('#nav button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab || ((tab === 'fav' || tab === 'mkt') && b.dataset.tab === 'home'))); store('tab', tab);
  const M = $('main'); if (tab === 'home') M.innerHTML = homeHtml(); else if (tab === 'mkt') M.innerHTML = mktHtml(); else if (tab === 'strat') M.innerHTML = stratListHtml(); else if (tab === 'fav') M.innerHTML = favPage(); else if (tab === 'dep') M.innerHTML = depotHtml(); else if (tab === 'paper') M.innerHTML = paperHtml(); else M.innerHTML = moreHtml();
  if (!$('ov').classList.contains('open')) document.body.style.overflow = ''; if (window.deskGroup) deskGroup(M);
  if (tab === 'mkt' && tileSel === 'etfcmp') try { etfCmpChart(); } catch (e) { console.log('etf', e); }
  if (window.MORE_MENU) { if (['home', 'mkt', 'strat', 'fav', 'dep', 'paper'].includes(tab)) { window.MORE_REBUILD = null; if (window.MORE_LEAVE) MORE_LEAVE('aktien'); } else { window.MORE_REBUILD = () => MORE_MENU(M, MORE_H2(M), 'aktien'); MORE_REBUILD(); } }
  if (tab === 'dep') { depotChart(); riskCard(); } if (tab === 'strat' && STR) { stratCharts(); renderLT(); } if (tab === 'mkt') { const q = $('q'); if (q) { q.value = query; q.oninput = e => { query = e.target.value.trim(); $('mlist').innerHTML = mktList(); }; } } }
function favPage(){ const L = D.rows.filter(r => favs.has(r.id)); const bk = '<button class="back" data-tab="home">‹ Übersicht</button>';
  return `${bk}<h2 style="margin-top:4px">Favoriten</h2>${L.length ? `<div class="card" style="padding:4px 12px">${L.map(r => rowHtml(r).replace('<div class="rt">', `<div class="rt">${r.sig ? sgBadge(r.sig.a) : ''}`)).join('')}</div>` : '<div class="card note">Noch keine Favoriten. Tippe bei einem Wert auf den Stern ★ – dann erscheint er hier.</div>'}`; }
// v28: Favoriten am PC als breite Tabelle (wie der Aktienfilter, sortierbar), am Handy kompakte Liste
const FVS = {k: 'n', d: 1};
function favTab(){ const el = $('favtab'); if (el) { el.innerHTML = favTabHtml(); setTimeout(mcFill, 0); } }
function favTabHtml(){ const L = D.rows.filter(r => favs.has(r.id)), C = [['n', 'Name'], ['p', 'Kurs'], ['ch', 'Heute']].concat(FCOL.slice(1));
  const val = (r, k) => k === 'p' ? r.p : k === 'ch' ? r.ch : fVal(r, k); L.sort((a, b) => { const x = val(a, FVS.k), y = val(b, FVS.k); if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'de') : x - y) * FVS.d; });
  const n1 = (x, d, u) => x == null ? '<span class="mut">–</span>' : x.toLocaleString('de-DE', {maximumFractionDigits: d}) + (u || '');
  return `<div class="tw"><table class="atab ftab fvt"><thead><tr>${C.map(([k, l]) => `<th class="f-${k}${FVS.k === k ? ' on' : ''}" data-fvs="${k}">${l}${FVS.k === k ? (FVS.d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}<th>Verlauf</th></tr></thead><tbody>
    ${L.map(r => { const f = r.f || {}, h = fVal(r, 'hd'); return `<tr data-id="${r.id}"><td class="f-n">${logoImg(r)}${esc(r.n)}</td><td>${eur(r.p)}</td><td class="${cls(r.ch)}">${pc1(r.ch)}</td><td class="${f.qs == null ? '' : f.qs >= 70 ? 'up' : f.qs < 40 ? 'dn' : ''}">${n1(f.qs, 0)}</td><td class="${h === 3 ? 'up' : ''}">${h == null ? '<span class="mut">–</span>' : h + '/3'}</td><td>${n1(fVal(r, 'pe'), 1)}</td><td>${n1(fVal(r, 'ps'), 2)}</td><td>${n1(f.pct, 0, ' %')}</td><td class="${cls(fVal(r, 'rg'))}">${n1(fVal(r, 'rg'), 1, ' %')}</td><td>${n1(fVal(r, 'om'), 1, ' %')}</td><td>${n1(fVal(r, 'dy') || null, 2, ' %')}</td><td>${r.sig ? sgBadge(r.sig.a) : ''}</td><td><svg class="msp fsp" data-msp="${r.id}" viewBox="0 0 100 40" preserveAspectRatio="none"></svg></td></tr>`; }).join('')}</tbody></table></div>`; }
document.addEventListener('click', e => { const h = e.target.closest('[data-fvs]'); if (!h) return; const k = h.dataset.fvs; if (FVS.k === k) FVS.d = -FVS.d; else { FVS.k = k; FVS.d = k === 'n' || k === 'pe' || k === 'ps' || k === 'pct' ? 1 : -1; } favTab(); });
function favHtml(){ const L = D.rows.filter(r => favs.has(r.id)); if (!L.length) return '';
  if (matchMedia('(min-width:900px)').matches) return `<h2>Favoriten</h2><div class="card" style="padding:8px 12px"><div id="favtab">${favTabHtml()}</div></div>`;
  return `<h2>Favoriten</h2><div class="card" style="padding:4px 12px">${L.map(rowHtml).join('')}</div>`; }
// v26: Firmenlogos (freier Logo-Dienst nach Börsenkürzel); ohne Treffer bleiben die farbigen Anfangsbuchstaben
const logoUrl = r => { const s = String(r.sym || '').toUpperCase(); if (!s || r.art !== 'A') return ''; const b = s.replace(/\.(DE|F|XETRA|L|PA|AS|MI|MC|SW|VI|ST|CO|HE|OL|BR|LS|IR)$/, ''); return `https://financialmodelingprep.com/image-stock/${encodeURIComponent(b)}.png`; };
// v27: zuerst Logo nach ISIN (Parqet, deckt auch Europa ab), dann nach Börsenkürzel; grauer Hintergrund, damit weiße und dunkle Logos sichtbar sind
const logoImg = (r, cls) => { if (r.art !== 'A') return ''; const a = r.isin ? `https://assets.parqet.com/logos/isin/${encodeURIComponent(r.isin)}?format=png` : '', b = logoUrl(r); if (!a && !b) return '';
  return `<img class="${cls || 'lgi'}" src="${a || b}" ${a && b ? `data-alt="${b}"` : ''} alt="" loading="lazy" referrerpolicy="no-referrer" onerror="if(this.dataset.alt){this.src=this.dataset.alt;this.removeAttribute('data-alt')}else this.remove()">`; };
function rowHtml(r){ return `<div class="row" data-id="${r.id}"><button class="star${favs.has(r.id) ? ' on' : ''}" data-fav="${r.id}" aria-label="Favorit">★</button><div class="nm"><b>${logoImg(r)}${esc(r.n)}</b><small>${esc(r.sym)}${r.art !== 'A' ? ' · <span class="pill">' + (r.art === 'G' ? 'ETC' : 'ETF · Sparplan möglich') + '</span>' : ''}${inZone(r) ? ' · <span class="pill z">Kaufzone</span>' : r.f && r.f.hi && r.p >= r.f.hi ? ' · <span class="pill r">teuer</span>' : ''}</small></div><div class="rt"><b>${eur(r.p)}</b><small class="${cls(r.ch)}">${pc1(r.ch)}</small></div></div>`; }
// v44: ETF-Vergleich – alle ETFs/ETCs der App: Rendite über 1/5/10 Jahre, größter Rückgang, gegen All-World; ausgewählte als Chart übereinander (Start = 0 %)
const ECMP = {per: store('ecper') || '5', sort: store('ecsort') || 'r', sel: new Set(JSON.parse(store('ecsel') || 'null') || ['VWCE_DE', 'SXR8_DE', 'SXRV_DE', 'EXS1_DE', 'IS3N_DE']), H: {}, busy: false, unsel: new Set(JSON.parse(store('ecunsel') || '[]'))};
const ECOL = ['#60a5fa', '#f59e0b', '#a78bfa', '#34d399', '#f472b6', '#f87171', '#22d3ee', '#facc15', '#fb923c', '#c084fc'];
const eRows = () => D.rows.filter(r => r.art !== 'A');
function eStats(id, yrs){ const j = ECMP.H[id]; if (!j || !j.t || !j.t.length) return null; const t = j.t, c = j.c, n = t.length, d1 = t[n - 1], d0 = yrs ? d1 - Math.round(yrs * 365.25) : t[0];
  if (yrs && t[0] > d0 + 20) return null; let i = 0; while (i < n - 1 && t[i] < d0) i++;
  let pk = c[i], dd = 0; for (let k = i; k < n; k++) { if (c[k] > pk) pk = c[k]; const x = c[k] / pk - 1; if (x < dd) dd = x; }
  return {r: (c[n - 1] / c[i] - 1) * 100, dd: dd * 100, i}; }
async function eLoad(){ if (ECMP.busy) return; const need = eRows().filter(r => !ECMP.H[r.id]); if (!need.length) return; ECMP.busy = true;
  await Promise.all(need.map(async r => { const j = await pxOf(r.id); ECMP.H[r.id] = j || {t: []}; })); ECMP.busy = false; if (tileSel === 'etfcmp') render(); }
function etfCmpHtml(){ const L = eRows(), yrs = {'1': 1, '3': 3, '5': 5, '10': 10, max: 0}[ECMP.per]; if (L.some(r => !ECMP.H[r.id])) setTimeout(eLoad, 0);
  // v45: als Favorit markierte ETFs sind automatisch im Chart – außer du hast sie hier bewusst abgewählt
  L.forEach(r => { if (favs.has(r.id) && !ECMP.unsel.has(r.id) && !ECMP.sel.has(r.id) && ECMP.sel.size < 10) ECMP.sel.add(r.id); });
  const bw = eStats('VWCE_DE', yrs) || eStats('EUNL_DE', yrs);
  const rows = L.map(r => { const a = eStats(r.id, 1), b = eStats(r.id, 5), c = eStats(r.id, 10), q = eStats(r.id, yrs); return {r, a, b, c, q, vs: q && bw ? q.r - bw.r : null}; });
  const key = {f: x => (favs.has(x.r.id) ? 1e6 : 0) + (x.q ? x.q.r : -1e5), n: x => x.r.n, a: x => x.a ? x.a.r : -1e9, b: x => x.b ? x.b.r : -1e9, c: x => x.c ? x.c.r : -1e9, r: x => x.q ? x.q.r : -1e9, dd: x => x.q ? x.q.dd : -1e9, vs: x => x.vs == null ? -1e9 : x.vs}[ECMP.sort] || (x => 0);
  rows.sort((x, y) => ECMP.sort === 'n' ? String(key(x)).localeCompare(key(y)) : key(y) - key(x));
  const th = (k, l) => `<th data-ecs="${k}" class="${ECMP.sort === k ? 'on' : ''}" style="cursor:pointer">${l}${ECMP.sort === k ? ' ▾' : ''}</th>`, pl = PER.find(p => p[0] === ECMP.per)[1];
  const selL = [...ECMP.sel].filter(id => L.some(r => r.id === id)); const loaded = !L.some(r => !ECMP.H[r.id]);
  return `<button class="back" data-tile="">‹ Übersicht</button><h2 style="margin-top:4px">ETF-Vergleich</h2>
    <div class="card"><div class="chips">${PER.map(([k, l]) => `<button class="chip${ECMP.per === k ? ' on' : ''}" data-ecp="${k}">${l}</button>`).join('')}</div>
      <p class="note">Alle ausgewählten ETFs starten am selben Tag bei 0 %. Antippen in der Tabelle = in den Chart aufnehmen oder entfernen (höchstens 10).</p>
      ${loaded && !selL.length ? '<div class="chart" style="display:flex;align-items:center;justify-content:center;text-align:center;padding:20px;color:var(--mut,#8b919c)">Noch nichts ausgewählt – unten in der Tabelle ETFs antippen, dann erscheinen sie hier im Vergleich.<br>Als Favorit markierte ETFs (★) sind automatisch dabei.</div>' : loaded ? `<div class="chart" id="ecc"></div><div class="tstrip" id="eccs">${HINT()}</div><div class="legend lg">${selL.map((id, i) => `<button data-ect="${id}"><i style="background:${ECOL[i % ECOL.length]}"></i>${esc((L.find(r => r.id === id) || {}).n || id)}</button>`).join('')}</div>` : '<p class="note">Kurse werden geladen …</p>'}</div>
    <div class="card"><div class="tw"><table class="tbl" style="font-size:12.5px"><thead><tr>${th('f', '★')}${th('n', 'ETF')}${th('a', '1 J')}${th('b', '5 J')}${th('c', '10 J')}${th('dd', `größter Rückgang (${pl})`)}${th('vs', `gegen All-World (${pl})`)}</tr></thead><tbody>
      ${rows.map(x => { const on = ECMP.sel.has(x.r.id), ci = selL.indexOf(x.r.id); return `<tr data-ect="${x.r.id}" style="cursor:pointer${on ? ';background:rgba(255,255,255,.05)' : ''}"><td style="text-align:center;padding-left:4px;padding-right:2px;color:${favs.has(x.r.id) ? '#facc15' : 'rgba(255,255,255,.18)'}">★</td><td style="min-width:130px;max-width:150px;white-space:normal;line-height:1.25">${on ? `<i style="display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;background:${ECOL[ci % ECOL.length]}"></i>` : ''}${esc(x.r.n)}<small class="mut" style="display:block">${esc(x.r.sym)}${x.r.tf != null ? ' · ' + String(x.r.tf).replace('.', ',') + ' % Kosten' : ''}</small></td>
        <td class="${cls(x.a && x.a.r)}">${x.a ? pc1(x.a.r) : '–'}</td><td class="${cls(x.b && x.b.r)}">${x.b ? pc(x.b.r) : '–'}</td><td class="${cls(x.c && x.c.r)}">${x.c ? pc(x.c.r) : '–'}</td><td class="dn">${x.q ? pc1(x.q.dd) : '–'}</td><td class="${cls(x.vs)}">${x.vs == null ? '–' : (x.vs >= 0 ? '+' : '−') + Math.abs(Math.round(x.vs)).toLocaleString('de-DE') + ' %-Pkt.'}</td></tr>`; }).join('')}
    </tbody></table></div><p class="note">Kurse in Euro, ohne Dividenden-Ausschüttungen (bei ausschüttenden ETFs fehlt die Dividende). „–“ = Historie zu kurz. Keine Anlageberatung.</p></div>`; }
function etfCmpChart(){ const el = $('ecc'); if (!el) return; const L = eRows(), yrs = {'1': 1, '3': 3, '5': 5, '10': 10, max: 0}[ECMP.per];
  const ids = [...ECMP.sel].filter(id => ECMP.H[id] && ECMP.H[id].t && ECMP.H[id].t.length); if (!ids.length) return;
  const d1 = Math.max(...ids.map(id => { const t = ECMP.H[id].t; return t[t.length - 1]; })), firsts = ids.map(id => ECMP.H[id].t[0]);
  const d0 = Math.max(yrs ? d1 - Math.round(yrs * 365.25) : 0, ...firsts);
  const ser = ids.map((id, i) => { const j = ECMP.H[id]; let k = 0; while (k < j.t.length - 1 && j.t[k] < d0) k++; const b = j.c[k], d = [];
    for (let m = k; m < j.t.length; m++) d.push([j.t[m], (j.c[m] / b - 1) * 100]);
    return {col: ECOL[i % ECOL.length], nm: (L.find(r => r.id === id) || {}).n || id, d, area: false, w: i === 0 ? 2.2 : 1.6}; });
  ser[0].area = false; lineChart(el, ser, {strip: $('eccs'), unit: '%', fmt: v => (v >= 0 ? '+' : '−') + Math.abs(Math.round(v)) + ' %'}); }
document.addEventListener('click', e => { const g = s => e.target.closest && e.target.closest(s); let b;
  if ((b = g('[data-ecp]'))) { ECMP.per = b.dataset.ecp; store('ecper', ECMP.per); render(); return; }
  if ((b = g('[data-ecs]'))) { ECMP.sort = b.dataset.ecs; store('ecsort', ECMP.sort); render(); return; }
  if ((b = g('[data-ect]'))) { const id = b.dataset.ect; if (ECMP.sel.has(id)) { ECMP.sel.delete(id); ECMP.unsel.add(id); } else if (ECMP.sel.size < 10) { ECMP.sel.add(id); ECMP.unsel.delete(id); } store('ecsel', JSON.stringify([...ECMP.sel])); store('ecunsel', JSON.stringify([...ECMP.unsel])); const y = window.scrollY; render(); window.scrollTo(0, y); return; } });
function mktHtml(){ if (tileSel === 'etfcmp') return etfCmpHtml();
  if (tileSel === 'sector') { const SN = D.sectn || {};
    return `<button class="back" data-tile="">‹ Übersicht</button><h2 style="margin-top:4px">Sektoren</h2>` + Object.keys(SN).map(sc => { const L = D.rows.filter(r => r.sec === sc), E = L.filter(r => r.art !== 'A'), A = L.filter(r => r.art === 'A');
      return L.length ? `<div class="card" style="padding:4px 12px"><small class="mut" style="display:block;padding-top:10px">${esc(SN[sc])} · ${A.length} Aktien</small>${E.concat(A).map(rowHtml).join('')}</div>` : ''; }).join(''); }
  if (tileSel) { const t = TILES.find(x => x[0] === tileSel), L = tileRows(tileSel), E = L.filter(r => r.art !== 'A'), A = L.filter(r => r.art === 'A');
    if (tileSel === 'zone' && !L.length) return `<button class="back" data-tile="">‹ Übersicht</button><div class="card note">Gerade ist keine Aktie in ihrer Kaufzone.</div>`;
    return `<button class="back" data-tile="">‹ Übersicht</button><h2 style="margin-top:4px">${esc(t[2])}</h2>${tileSel === 'zone' ? '<p class="note">Kurs unter dem Preis, bei dem das KGV so niedrig ist wie in den günstigsten 20 % der eigenen Vergangenheit. Billig kann auch heißen, dass die Firma Probleme hat – darum den Qualitäts-Check auf der Detailseite beachten.</p>' : ''}${E.length ? `<div class="card" style="padding:4px 12px"><small class="mut" style="display:block;padding-top:10px">Indizes & ETFs</small>${E.map(rowHtml).join('')}</div>` : ''}${A.length ? `<div class="card" style="padding:4px 12px"><small class="mut" style="display:block;padding-top:10px">Aktien</small>${A.map(rowHtml).join('')}</div>` : ''}`; }
  return `<input class="search" id="q" type="search" placeholder="Suchen: Name, ISIN, WKN oder Kürzel" autocomplete="off"><div class="btnrow" style="margin:10px 0 0"><button class="chip" data-tab="fav">★ Favoriten (${favs.size})</button></div><div id="mlist">${mktList()}</div>`; }
function paperHtml(){ const X = D.paper || {}, sg = v => v == null ? '–' : (v > 0 ? '+' : '') + f1(v) + ' %', cl = v => v == null ? '' : v >= 0 ? 'up' : 'dn', dd = t => t.split('-').reverse().join('.');
  let o = `<h2>Papierdepot</h2><div class="card"><p class="note" style="margin-top:0">Hier laufen Strategien live mit, mit je 10.000 € auf dem Papier und ohne Rückblick. Es zählt nur, was ab dem Start-Tag passiert.</p></div>`;
  if (!X.s) return o + `<div class="card note">${X.err ? 'Der Stand konnte in diesem Lauf nicht berechnet werden. Beim nächsten Lauf geht es weiter.' : 'Startet mit dem nächsten Lauf.'}</div>`;
  o += `<h2>Kurssprung nach Quartalszahlen</h2>` + Object.values(X.s).map(s => { const r = (s.net / 1e4 - 1) * 100, a = (s.allw / 1e4 - 1) * 100;
    return `<div class="card"><b>${esc(s.nm)}</b><div class="big" style="margin-top:6px">${eur(s.net)}</div><div class="sub"><span class="${cl(r)}">${sg(r)}</span> <span class="mut">seit Start · All-World ${sg(a)}</span></div>
      <div class="grid" style="margin-top:12px"><div class="kv"><small>Fälle bisher</small><b>${s.zu + s.offen}</b><small>${s.offen} noch offen</small></div><div class="kv"><small>Treffer</small><b>${s.treffer == null ? '–' : s.treffer + ' %'}</b></div><div class="kv"><small>Ø Ergebnis je Fall</small><b>${sg(s.avg)}</b></div><div class="kv"><small>Größter Rückgang</small><b>${f1(s.mdd)} %</b></div></div>${s.skip ? `<p class="note">${s.skip} Fälle ohne Einsatz, weil kein Geld mehr frei war.</p>` : ''}</div>`; }).join('');
  o += `<div class="card"><b>Fälle</b>${X.cases.length ? `<div class="tw"><table><tr><th>Aktie</th><th>Einstieg</th><th class="v">Sprung</th><th class="v">Ergebnis</th></tr>${X.cases.map(c => `<tr><td>${esc(c.k)}</td><td>${dd(c.t)}</td><td class="v">${sg(c.gap)}</td><td class="v ${cl(c.r)}">${sg(c.r)}${c.x ? '' : ' (offen)'}</td></tr>`).join('')}</table></div>` : `<p class="note">Noch kein Fall. Gezählt wird ab ${dd(X.start)}.</p>`}</div>`;
  return o + `<div class="card note"><b>Regel:</b> Springt eine US-Aktie nach ihren Quartalszahlen zur Eröffnung um mehr als 10 %, wird zum Eröffnungskurs in Sprungrichtung eingestiegen und nach 5 Handelstagen zum Schlusskurs verkauft. Einsatz je Fall 1.000 €, Kosten 0,15 % je Kauf und Verkauf, der Rest liegt im Tagesgeld. Werte nach Steuer. Wechselkurs Dollar/Euro und Leihgebühren bei „nach unten“ sind nicht eingerechnet. Ein Fall erscheint erst nach Börsenschluss.</div>`; }
function mktList(){ if (query) { const q = query.toLowerCase(), L = D.rows.filter(r => [r.n, r.isin, r.wkn, r.sym].some(x => String(x || '').toLowerCase().includes(q))); return `<div class="card" style="padding:4px 12px">${L.map(rowHtml).join('') || '<p class="note">Nichts gefunden – unter „Mehr“ steht, wie du einen Wert ergänzt.</p>'}</div>`; }
  const nE = D.rows.filter(r => r.art !== 'A').length;
  return `<div class="tiles">${TILES.map(([k, ic, nm, d]) => { const L = tileRows(k); if (!L.length) return ''; const avg = L.reduce((a, r) => a + r.ch, 0) / L.length;
    return `<div class="tile" data-tile="${k}"><div><span class="ic">${ic}</span><b>${esc(nm)}</b><small>${esc(d)}</small></div><small>${L.length} ${k === 'zone' ? 'Aktien' : 'Werte'} · heute <b class="${cls(avg)}" style="display:inline;font-size:12.5px">${pc1(avg)}</b></small></div>`; }).join('')}
    <div class="tile" data-tile="etfcmp"><div><span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 20h18"/><path d="M4 16l5-5 3 3 7-7"/><path d="M4 12l5-2 3 1 7-5" opacity=".5"/></svg></span><b>ETF-Vergleich</b><small>Rendite, größter Rückgang, gegen All-World – als Chart übereinander</small></div><small>${nE} ETFs und ETCs</small></div></div>`; }
let ltSel = store('lt') || 'shiller', LT = null;
const LTC = {mkt: '#9aa1ad', hold: '#9aa1ad', cheap: '#0e9f6e', dear: '#e5484d', los: '#0f9d8a', win: '#6366f1', mom: '#f59e0b', strict: '#0f9d8a', benner: '#a855f7', multi: '#0e9f6e', soft: '#6366f1', cape: '#f59e0b', mix: '#0e9f6e'};
function ltHtml(){ return `<h2>Langzeit-Check: hält die Strategie auch in schlechten Zeiten?</h2><div class="card" id="ltc"><p class="note">lädt …</p><div class="chart" style="display:none"></div></div>`; }
// v83: Langzeit-Check mit den echten Strategien der Rangliste (so weit zurück wie die Daten reichen)
let lsSel = store('ls') || 'zweik';
function renderLS(el){ const X = D.lstr, S = X.s, md = (y, m) => Math.round(Date.UTC(y, m - 1, 1) / 864e5), Y = d => d ? d.slice(0, 4) : '–';
  const MN = {allw: 'S&P 500 halten (auch Ersatz für die Welt)', holdnq: 'Nasdaq 100 halten (vor 1985 S&P als Ersatz)'}, nm = k => MN[k] || PS[k] || k;
  const mk = k => { const L = S[k]; if (!L) return null; const c = L.c.map(([y, m, v]) => [md(y, m), v * 100]), X2 = scaleC(c);
    const mi = mddInfo(c); return {k, nm: nm(k), mess: !!MN[k], cagr: SPR() ? paOf(X2.d) : L.cagr, mdd: mi.mdd, mhi: mi.hi, mlo: mi.lo, w10: L.w10 && L.w10[1] ? L.w10[0] / L.w10[1] * 100 : null, end: X2.end, paid: X2.paid, d: X2.d, hb: (L.hb || []).map(([y, m, a]) => [md(y, m), a])}; };
  const M = ['allw', 'holdnq'].map(mk).filter(Boolean), R = Object.keys(S).filter(k => !MN[k]).map(mk).filter(Boolean).sort((a, b) => b.cagr - a.cagr).map((r, i) => ({...r, i}));
  shownOf('ls', ['allw', 'holdnq', 'zweik', 'zwei']); if (M.length) M[M.length - 1].mlast = 1;
  const yy = v => (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' %';
  const cols = [{k: 'sw', l: '', s: false, f: r => swBtn('ls', r.k)}, {k: 'i', l: 'Platz', v: 1, f: r => r.mess ? '<span class="tag l">Messlatte</span>' : r.i + 1}, {k: 'nm', l: 'Strategie', f: r => `<b>${esc(r.nm)}</b>`}, {k: 'end', l: 'Endwert', v: 1, f: r => eur0(r.end)},
    {k: 'cagr', l: '<span title="Durchschnitt pro Jahr mit Zinseszins (mit Sparplan: geldgewichtet)">Ø pro Jahr</span>', v: 1, f: r => yy(r.cagr), c: r => r.mess ? '' : r.cagr > S.allw.cagr ? 'up' : 'dn'}, {k: 'mdd', l: '<span title="tiefster Fall vom vorherigen Hoch (Datum: Hoch → Tief)">größter Rückgang</span>', v: 1, f: r => `${pc(r.mdd)}${r.mhi ? `<br><small class="mut">${ddTxt(r)}</small>` : ''}`, c: () => 'dn'}, {k: 'w10', l: '10-J.-Fenster vorn', v: 1, f: r => r.k === 'allw' ? '–' : Math.round(r.w10) + ' %'}];
  el.innerHTML = `<small class="mut">USA ab ${Y(X.from)} · Nasdaq 100 erst ab ${Y(X.nq_from)}, davor rechnet die Regel mit dem S&P 500 als Ersatz · vor Steuern, gehandelt am Folgetag, Bargeld zum Geldmarktzins · Startkapital ${eur0(CAP())}${SPR() ? ` + ${eur0(SPR())} im Monat` : ''}</small>
    <div class="chart" id="ch_ls" style="height:320px;position:relative;margin-top:8px"></div><div class="tstrip" id="cs_ls">${HINT()}</div><div class="legend" id="lg_ls"></div>
    ${isPC() ? sTab2('ls', cols, M, R) : M.map(r => mRow('ls', {...r, ret: r.cagr, diff: null})).join('') + R.map(r => mRow('ls', {...r, ret: r.cagr, diff: null})).join('')}
    <p class="note">Härtetest über fast 100 Jahre mit 1929, den 70ern, 2000 und 2008 – die Ranglisten oben zeigen nur die Jahre seit 2010. „10-J.-Fenster vorn“: Anteil aller 10-Jahres-Zeiträume, in denen die Strategie den Markt schlug. Ohne Steuern, Kosten und Zulage; der S&P steht vor 1985 für den Nasdaq und überall für die Welt.</p>`;
  drawStratChart('ls', [...M, ...R].map(r => ({...r, noOut: true}))); }
async function renderLT(){ const el = $('ltc'); if (!el) return; if (D.lstr && D.lstr.s && D.lstr.s.allw) { renderLS(el); return; } if (!LT) { try { LT = await (await fetch('data/lt.json?v=' + encodeURIComponent(D.updated))).json(); } catch (e) { LT = {}; } }
  const sel = LT[ltSel] ? ltSel : (LT.shiller ? 'shiller' : 'french'), X = LT[sel]; if (!X) { el.innerHTML = '<p class="note">Die Langzeitdaten konnten nicht geladen werden.</p>'; return; }
  const L = X.lines, keys = Object.keys(L), base = sel === 'french' ? 'mkt' : 'hold', yy = v => (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' %';
  const short = k => L[k].n.split(' (')[0].replace('US-Markt halten', 'Halten').replace('10-Monats-Regel', '10 Mon.').replace('US-Gesamtmarkt', 'Markt');
  el.innerHTML = `<div class="ctl"><span class="seg"><button data-lt="shiller" class="${sel === 'shiller' ? 'on' : ''}">Crash-Schutz</button><button data-lt="french" class="${sel === 'french' ? 'on' : ''}">Billig & Umkehr</button></span><small class="mut">USA seit ${sel === 'french' ? X.from.slice(3) : X.from}</small></div>
    <div class="chart" id="ltch" style="height:240px"></div><div class="legend">${keys.map(k => `<span><i style="background:${LTC[k]}"></i>${esc(L[k].n)}</span>`).join('')}</div>
    <div class="tw" style="margin-top:10px"><table><tr><th></th><th class="v">pro Jahr</th><th class="v">größter Rückgang</th><th class="v">10-J.-Fenster vorn</th></tr>${keys.map(k => `<tr><td style="white-space:normal">${esc(L[k].n)}</td><td class="v">${yy(L[k].cagr)}</td><td class="v dn">${pc(L[k].mdd)}</td><td class="v">${L[k].w10 ? Math.round(L[k].w10[0] / L[k].w10[1] * 100) + ' %' : '–'}</td></tr>`).join('')}</table></div>
    ${sel === 'shiller' && X.crash ? `<h3 style="font-size:15px;margin:16px 0 4px">Verlust in den großen Abstürzen</h3><div class="tw"><table><tr><th></th>${keys.map(k => `<th class="v">${esc(short(k))}</th>`).join('')}</tr>${X.crash.map(r => `<tr><td>${r.n}</td>${keys.map(k => `<td class="v dn">${r[k] == null ? '–' : pc(r[k])}</td>`).join('')}</tr>`).join('')}</table></div>
      <p class="note">Heute: US-Markt ${X.in ? '<b class="up">über</b>' : '<b class="dn">unter</b>'} seiner 10-Monats-Linie. Shiller-KGV ${X.cape ?? '–'} (Median der letzten 20 Jahre ${X.cape_med ?? '–'}). Die Regel wechselt im Schnitt ${String(X.switch_py).replace('.', ',')}-mal pro Jahr.</p>
      ${X.factors ? `<h3 style="font-size:15px;margin:16px 0 4px">Mehr-Faktoren: welcher Faktor trägt allein?</h3><div class="tw"><table><tr><th>Faktor</th><th>Test allein seit ${X.from}</th><th>heute</th></tr>${[['trend', 'Trend (10-Monats-Linie)'], ['cape', 'Bewertung (Shiller-KGV)'], ['benner', 'Benner-Zyklus']].map(([k, l]) => { const f = X.factors[k] || {}; return `<tr><td>${l}</td><td class="${f.ok ? 'up' : 'dn'}">${f.ok ? '✓ bringt etwas – dabei' : '✗ bringt allein nichts – nicht dabei'}</td><td>${f.now ? 'gut' : 'Vorsicht'}</td></tr>`; }).join('')}</table></div>
      <p class="note">Mehr-Faktoren heute: ${Math.round((X.expo_now || 0) * 100)} % investiert. ${X.benner_next ? `Benner: zurzeit ${X.benner_next.jetzt}, nächstes Verkaufsjahr ${X.benner_next.verkauf ?? '–'}, nächstes Kaufjahr ${X.benner_next.kauf ?? '–'}.` : ''} Benners Jahreszahlen stammen aus der bekannten Tafel (Zyklen 16/18/20 Jahre) und gelten hier ab 1924; davor zählt der Faktor als neutral.</p>` : ''}` : ''}
    ${sel === 'french' && X.dec ? `<h3 style="font-size:15px;margin:16px 0 4px">Rendite pro Jahr je Jahrzehnt</h3><div class="tw"><table><tr><th></th>${keys.map(k => `<th class="v">${esc(short(k))}</th>`).join('')}</tr>${X.dec.map(r => `<tr><td>${r.d}</td>${keys.map(k => `<td class="v ${r[k] != null && r[base] != null && k !== base ? (r[k] > r[base] ? 'up' : 'dn') : ''}">${r[k] == null ? '–' : yy(r[k])}</td>`).join('')}</tr>`).join('')}</table></div>` : ''}
    <p class="note">${sel === 'french' ? 'Daten: Kenneth R. French Data Library – US-Aktien, wertgewichtet, regelmäßig neu sortiert, vor Steuern und Kosten, in US-Dollar. Forschungs-Depots, keine kaufbaren Produkte – sie zeigen, ob die Idee über fast 100 Jahre trägt.' : 'Daten: Robert Shiller (Yale) – S&P-Composite mit Dividenden, monatlich, vor Steuern, in US-Dollar. Bargeld mit dem US-Geldmarktzins. Signal am Monatsende, Umsetzung im Folgemonat.'} „10-J.-Fenster vorn“: Anteil aller 10-Jahres-Zeiträume, in denen die Linie den Markt schlug.</p>`;
  const Lw = window.LightweightCharts, ce = $('ltch'); if (!Lw || !ce) return; const cs = getComputedStyle(document.documentElement);
  const chh = Lw.createChart(ce, {autoSize: true, layout: {background: {type: 'solid', color: 'transparent'}, textColor: cs.getPropertyValue('--mut').trim(), fontSize: 11}, grid: {vertLines: {visible: false}, horzLines: {color: cs.getPropertyValue('--line').trim()}},
    rightPriceScale: {borderVisible: false, mode: 1}, timeScale: {borderVisible: false, fixLeftEdge: true, fixRightEdge: true}, handleScroll: false, handleScale: false, crosshair: {mode: 0, vertLine: {labelVisible: false}},
    localization: {locale: 'de-DE', priceFormatter: v => v >= 100 ? Math.round(v).toLocaleString('de-DE') : v.toLocaleString('de-DE', {maximumFractionDigits: 2})}});
  keys.forEach(k => { const x = chh.addLineSeries({color: LTC[k], lineWidth: k === base ? 1.5 : 2, priceLineVisible: false, lastValueVisible: false}); x.setData(L[k].c.map(([y, m, v]) => ({time: {year: y, month: m, day: 1}, value: v}))); });
  chh.timeScale().fitContent(); charts.push(chh); }
// v35: Seiten für „Bilder für Claude“ (Inkognito ist dabei automatisch an)
window.SHOT_STEPS = () => { const tb = t => async () => { if ($('ov').classList.contains('open')) closeOv(); const b = document.querySelector(`#nav [data-tab="${t}"]`); if (b) b.click(); };
  const v = (D.rows.find(r => r.id === 'AAPL') || D.rows[0] || {}).id;
  return [{nm: 'Übersicht', go: tb('home')}, {nm: 'Depot', go: tb('dep'), wait: 2400}, {nm: 'Strategien', go: tb('strat')}, {nm: 'Einzelaktie', go: async () => { await openVal(v); }, el: () => $('ov'), wait: 2600}, {nm: 'Mehr', go: tb('more')}]; };
window.SHOT_DONE = async () => { if ($('ov').classList.contains('open')) closeOv(); const b = document.querySelector('#nav [data-tab="more"]'); if (b) b.click(); };
// ---------- Bericht für Claude (5 Pakete)
const PK = [[1, 'Übersicht', 'Rangliste aller Zeiträume, Messlatte, Langzeit-Kurzfassung'], [2, 'Strategien im Detail', 'Regeln, alle Zeiträume, Depot heute, letzte Trades'], [3, 'Bewertungen & Kaufzonen', 'KGV, Kaufzone, Qualität je Aktie'], [4, 'Daten & Fehler', 'Ladeprotokoll, fehlende Werte, Quellen'], [5, 'Alles zusammen', 'Pakete 1–4 plus Langzeit-Tabellen']];
const f1 = v => v == null || !isFinite(v) ? '–' : (Math.round(v * 10) / 10).toLocaleString('de-DE');
function repHead(n){ const now = new Date(); return `AKTIEN SCORE – PAKET ${n}: ${PK[n - 1][1].toUpperCase()}\nVersion ${D.v} · Datenstand ${new Date(D.updated).toLocaleString('de-DE')} · erstellt ${now.toLocaleString('de-DE')}\nAlle Werte aus 10.000 € Start, nach Abgeltungsteuer (${f1(D.tax.rate * 100)} %), Pauschbetrag ${D.tax.free} €, Gebühr ${f1(D.tax.fee * 100)} %, Bargeld mit EZB-Zins.\n`; }
function rep1(){ let o = '\n== RANGLISTE (fest nach Langfrist-Wertung: 5-Jahres-Abschnitte vorn, Vorsprung/Jahr, 10 Jahre, Rückgang) ==\n';
  for (const [p, lab] of PER) { const R = scoreRows(p), B = sumOf('allw', p), C = sumOf('cash', p); if (!B) continue; o += `\n-- ${lab} (Start ${dstr(B.s)}) --\nReihenfolge fest nach Langfrist-Wertung\n`;
    R.concat(scoreRows(p, true)).forEach((r, i) => { o += `${i + 1} | ${PS[r.k]}${(D.arch || []).includes(r.k) ? ' (Archiv, geschönt)' : ''} | Note ${Math.round(r.sc * 100)} | Rendite ${f1(r.ret)} % | All-World ${f1(r.bret)} % | Vorsprung ${f1(r.diff)} %-Pkt | Rückgang ${f1(r.mdd)} % | ${f1(r.tr)} Trades/J | 1-J vorn ${r.ro[0]}/${r.ro[1]} | 5-J vorn ${r.ro5[0]}/${r.ro5[1]} (Ø ${f1(r.ro5[2])} %-Pkt/J, schlechtestes ${f1(r.ro5[3])})\n`; });
    o += `Messlatte All-World: ${Math.round(B.net)} € (Rückgang ${f1(B.mdd)} %) · Tagesgeld: ${C ? Math.round(C.net) : '–'} €\n`; }
  o += ltText(false); return o; }
function ltText(full){ const X = D.lt || {}; let o = '\n== LANGZEIT-CHECK USA (vor Steuern, US-Dollar) ==\n';
  for (const k of ['shiller', 'french']) { const L = X[k]; if (!L) { o += `${k}: keine Daten\n`; continue; } o += `\n-- ${k === 'shiller' ? 'Shiller ab ' + L.from + ' (Crash-Schutz, Bewertung)' : 'French ab ' + L.from + ' (billig/teuer, Umkehr, Momentum)'} --\nLinie | pro Jahr | max. Rückgang | 10-J.-Fenster vorn\n`;
    for (const [kk, v] of Object.entries(L.lines)) o += `${v.n} | ${f1(v.cagr)} % | ${f1(v.mdd)} % | ${v.w10 ? v.w10[0] + '/' + v.w10[1] : '–'}\n`;
    if (k === 'shiller') o += `Heute: ${L.in ? 'über' : 'unter'} der 10-Monats-Linie, Shiller-KGV ${L.cape ?? '–'} (Median 20 J. ${L.cape_med ?? '–'}), Wechsel/Jahr ${L.switch_py}\n`;
    if (full && L.crash) { o += 'Abstürze (tiefster Stand):\n'; L.crash.forEach(r => { o += r.n + ': ' + Object.keys(L.lines).map(x => `${x} ${r[x] == null ? '–' : f1(r[x]) + ' %'}`).join(' · ') + '\n'; }); }
    if (full && L.dec) { o += 'Jahrzehnte (% pro Jahr):\n'; L.dec.forEach(r => { o += r.d + ': ' + Object.keys(L.lines).map(x => `${x} ${r[x] == null ? '–' : f1(r[x])}`).join(' · ') + '\n'; }); } }
  return o; }
async function rep2(){ await strLoad(); const nm = x => (D.names && D.names[x]) || x; let o = '\n== STRATEGIEN IM DETAIL ==\n';
  for (const k of Object.keys(PS)) { const S = STR[k]; if (!S) continue; o += `\n### ${PS[k]} [${k}]\nRegel: ${(D.prules[k] || []).join(' ')}\n`;
    for (const [p, lab] of PER) { const s = S[p]; if (!s) continue; o += `${lab}: ${Math.round(s.net)} € · Rückgang ${f1(s.mdd)} % · ${s.trades} Trades · ab ${dstr(s.s)}${s.roll ? ` · Jahresfenster vorn ${s.roll[0]}/${s.roll[1]}` : ''}\n`; }
    const m = S.max; if (m && m.hold) o += 'Depot heute: ' + (Object.entries(m.hold).sort((a, b) => b[1] - a[1]).map(([x, w]) => `${nm(x)} ${Math.round(w * 100)} %`).join(', ') || 'nur Bargeld') + '\n';
    if (m && m.tl && m.tl.length) { o += 'Letzte Trades:\n'; m.tl.slice(-25).forEach(([d, x, b, a, px, r]) => { o += `  ${dstr(d)} ${b ? 'Kauf' : 'Verkauf'} ${nm(x)} ${Math.round(a)} € @ ${f1(px)}${r == null ? '' : ' (' + f1(r) + ' %)'}\n`; }); } }
  return o; }
function rep3(){ const A = D.rows.filter(r => r.art === 'A'), W = A.filter(r => r.f), SN = D.sectn || {}; let o = `\n== BEWERTUNGEN & KAUFZONEN ==\n${W.length} von ${A.length} Aktien mit Kennzahlen. Kaufzone = KGV in den günstigsten 20 % der eigenen Historie, teuer = teuerste 20 %.\nZonen ab 5 Jahren KGV-Historie (außerhalb der USA vorläufig ab gut 2½ Jahren), aus geglättetem Gewinn (Mittel 3 Jahre), ohne Tage mit Gewinneinbruch; liegt „teuer“ über dem 5-Fachen der Kaufzone, gibt es keine Zone. Note = Qualitäts-Note 0–100, Hürden = Kauf-Hürden erfüllt.\nv49: Zone mit Wachstum (Gewinnwachstum 3 J., KGV ÷ (1+g)^5, jüngere Jahre zählen mehr, Halbwertszeit 3 J.) – „alt“ = bisherige Zone nur nach eigenem KGV. Methode „alt“ = Wachstum unsicher. Limits = Preis/erreicht in x von y Jahren.\nName | Kürzel | Sektor | Kurs € | KGV | KUV | KGV-Rang % | Kaufzone bis € | teuer ab € | Abstand % | alt: Kaufzone € | alt: teuer € | Wachstum % p. a. | Methode | Kauf-Limits | Verkaufs-Limits | Note | Hürden | Brutto-M. % | Op.-M. % | Netto-M. % | EK-Rendite % | Schulden/Bilanz % | Schulden/EK | Zinsdeckung | FCF-M. % | Div. % | profitabel Jahre | Quelle | KGV-Daten seit\n`;
  const st = r => r.f.lo && r.p <= r.f.lo ? 0 : r.f.hi && r.p >= r.f.hi ? 2 : 1;
  const GH = ['-- In der Kaufzone (Kurs unter „Kaufzone bis“) --', '-- Dazwischen (und ohne Zone) --', '-- Über der Teuer-Grenze (Kurs über „teuer ab“) --']; let lastG = -1;
  W.sort((a, b) => st(a) - st(b) || (a.f.lo ? a.p / a.f.lo : 9) - (b.f.lo ? b.p / b.f.lo : 9)).forEach(r => { const f = r.f; const g_ = st(r); if (g_ !== lastG) { o += GH[g_] + '\n'; lastG = g_; }
    const m = f.m || {}, h = f.hd, H = m.hist; o += `${r.n} | ${r.sym} | ${SN[r.sec] || '–'} | ${f1(r.p)} | ${f1(f.pe)} | ${f1(fVal(r, 'ps'))} | ${f.pct ?? '–'} | ${f.lo ? f1(f.lo) + (f.prov ? ' (vorläufig)' : '') : f.wild ? '– (Gewinn schwankt zu stark)' : '– (Historie zu kurz)'} | ${f.hi ? f1(f.hi) : '–'} | ${f.lo ? f1((f.lo / r.p - 1) * 100) : '–'} | ${f1(f.lo0)} | ${f1(f.hi0)} | ${f1(f.g3)} | ${f.kuv ? 'KUV' : f.gok ? 'Wachstum' : 'alt'} | ${(f.lb || []).map(x => f1(x[0]) + ' (' + x[1] + '/' + x[2] + ')').join(' · ') || '–'} | ${(f.ls || []).map(x => f1(x[0]) + ' (' + x[1] + '/' + x[2] + ')').join(' · ') || '–'} | ${f.qs ?? '–'} | ${h ? (h.q ? 1 : 0) + (h.g ? 1 : 0) + (h.s ? 1 : 0) + '/3' : '–'} | ${f1(m.gm)} | ${f1(m.om)} | ${f1(m.nm)} | ${f1(m.roe)} | ${f1(m.la)} | ${f1(m.de)} | ${f1(m.ic)} | ${f1(m.fcfm)} | ${f1(m.dy)} | ${H ? H.filter(x => x[2]).length + '/' + H.length + ' (' + H[0][0] + '–' + H[H.length - 1][0] + ')' : '–'} | ${f.src} | ${f.since ? new Date(f.since * 864e5).getFullYear() : '–'}\n`; });
  o += '\nOhne Kennzahlen: ' + A.filter(r => !r.f).map(r => r.sym).join(', ') + '\n';
  // v53: Zonen-Test – wie hätten die Zonen in der Vergangenheit getroffen (alte gegen neue Methode)
  const Z = D.zt || {}, zl = (k, l) => { const z = Z[k]; return z ? `${l}: ${z.n1} Eintritte bei ${z.syms} Aktien · nach 1 J. Ø ${f1(z.r1)} % (gegen All-World Ø ${f1(z.x1)} / Median ${f1(z.m1)} %-Pkt., Treffer ${z.w1 ?? '–'} %) · nach 3 J. Ø ${f1(z.r3)} % (gegen All-World Ø ${f1(z.x3)} / Median ${f1(z.m3)} %-Pkt., Treffer ${z.w3 ?? '–'} %, n=${z.n3})` : `${l}: –`; };
  o += `\n== ZONEN-TEST (Rückblick, ohne Blick in die Zukunft) ==\nZone so, wie sie am jeweiligen Tag berechnet war. Treffer Kauf = besser als All-World im selben Zeitraum; Treffer Verkauf = danach schlechter als All-World. Neuer Eintritt frühestens 20 Börsentage nach dem letzten Tag in der Zone. Aktienliste von heute (Überlebende) – geschönt nach oben.\n`
    + 'Varianten: Eintritt = am Tag, an dem der Kurs in die Zone läuft · Verlassen = wenn er sie wieder verlässt (Kauf nach oben, Verkauf nach unten) · Trend = erst wenn er danach (binnen 1 Jahr) die 200-Tage-Linie kreuzt (Kauf nach oben, Verkauf nach unten).\n'
    + [['nb', 'NEU Kauf · Eintritt'], ['nbx', 'NEU Kauf · Verlassen'], ['nbt', 'NEU Kauf · Trend'], ['ob', 'ALT Kauf · Eintritt'], ['obx', 'ALT Kauf · Verlassen'], ['obt', 'ALT Kauf · Trend'],
       ['ns', 'NEU Verkauf · Eintritt'], ['nsx', 'NEU Verkauf · Verlassen'], ['nst', 'NEU Verkauf · Trend'], ['os', 'ALT Verkauf · Eintritt'], ['osx', 'ALT Verkauf · Verlassen'], ['ost', 'ALT Verkauf · Trend']].map(([k, l]) => zl(k, l)).join('\n') + '\n';
  // v56: Überlebenden-Test
  const ZS = D.zts || {}; if (ZS.x10) { const sl = (k, l) => { const a = Z[k] || {}, b = (ZS.x10 || {})[k] || {}, c = (ZS.x25 || {})[k] || {}; return `${l}: 3 J. gegen All-World Median alle ${f1(a.m3)} · ohne Top 10 % ${f1(b.m3)} · ohne Top 25 % ${f1(c.m3)} %-Pkt. | Ø alle ${f1(a.x3)} · ${f1(b.x3)} · ${f1(c.x3)} | Treffer ${a.w3 ?? '–'} · ${b.w3 ?? '–'} · ${c.w3 ?? '–'} %`; };
    o += `\n== ÜBERLEBENDEN-TEST ==\nDer Zonen-Test noch einmal ohne die Aktien mit der besten Gesamtrendite (${ZS.n} Aktien). Fällt das Ergebnis dann deutlich, waren es vor allem die heutigen Gewinner.\n`
      + [['nb', 'NEU Kauf · Eintritt'], ['nbx', 'NEU Kauf · Verlassen'], ['nbt', 'NEU Kauf · Trend'], ['ns', 'NEU Verkauf · Eintritt'], ['nsx', 'NEU Verkauf · Verlassen'], ['nst', 'NEU Verkauf · Trend']].map(([k, l]) => sl(k, l)).join('\n') + '\n'; }
  { const V = D.tv || {}, I = V.idx || {}, N = V.names || {}, S = V.stk || {}, X = V.stk_x10 || {};
    const tl = (T, l) => T ? `${l} ${tvY(T.from)}–${tvY(T.to)} (Teilung ${tvY(T.mid)}): ` + Object.entries(T.res).map(([k, v]) => `${N[k] || k}: ${f1(v.h1 && v.h1[0])} | ${f1(v.h2 && v.h2[0])} % p.a., Rückgang ${f1(v.all && v.all[1])} %, ${k === 'h' ? '' : f1(v.py) + ' Wechsel/J.'}`).join(' · ') : `${l}: –`;
    o += `\n== TREND-VARIANTEN (v57) ==\nETF: ${tl(I.spx, 'S&P 500')}\n${tl(I.aw, 'All-World')}\nEinzelaktien (${V.n || 0}), Median gegen Halten in %-Pkt. p.a. (1. | 2. Hälfte, besser als Halten, Rückgang-Unterschied, ohne Top 10 % 2. Hälfte): `
      + ['e', 'p', 'b', 't'].filter(k => S[k]).map(k => `${N[k]}: ${f1(S[k].h1)} | ${f1(S[k].h2)}, ${S[k].win} %, ${f1(S[k].dd)}, ${f1((X[k] || {}).h2)}`).join(' · ') + '\n'; }
  { const K = D.kq || {}; if (K.hold) { const Y = d => new Date(d * 864e5).getFullYear(), N = {B: 'Ausbruch', Ba: 'Ausbruch + Ampel', E: 'Episodic Pivot', Ea: 'Episodic Pivot + Ampel', BE: 'beide', BEa: 'beide + Ampel'};
      const st = x => x ? `${f1(x.cagr)} % p.a., Rückgang ${f1(x.dd)} %, ${x.n} Trades (${f1(x.py)}/J.), Treffer ${x.win ?? '–'} %, Ø Gewinn ${f1(x.avgw)} R / Ø Verlust ${f1(x.avgl)} R` : '–';
      o += `\n== AUSBRUCHS-TEST nach Kullamägi (v58, nur Auswertung) ==\n${K.n} Aktien (Volumen bei ${K.volok}), ${Y(K.from)}–${Y(K.to)}, Teilung ${Y(K.mid)}. 0,5 % Risiko je Trade, max. 10 Positionen, ⅓ nach 3 Tagen, Rest bis Schluss unter 10-Tage-Linie. 1 € + 0,1 % je Order, Steuer jährlich. R = Vielfaches des Anfangsrisikos.\nAll-World halten: 1. Hälfte ${f1(K.hold.h1.cagr)} % p.a. (Rückgang ${f1(K.hold.h1.dd)} %) | 2. Hälfte ${f1(K.hold.h2.cagr)} % p.a. (Rückgang ${f1(K.hold.h2.dd)} %)\n`
        + ['B', 'Ba', 'E', 'Ea', 'BE', 'BEa'].filter(k => K[k]).map(k => `${N[k]}: 1. Hälfte ${st(K[k].h1)} | 2. Hälfte ${st(K[k].h2)} | Steuer gesamt ${K[k].tax} €`).join('\n') + '\n';
      const HT = {x10: 'ohne die 10 % erfolgreichsten Aktien', pess: 'Stopp-Verluste doppelt so teuer', r1: 'nur zufällige Hälfte A der Aktien', r2: 'nur zufällige Hälfte B der Aktien', x10p: 'ohne Top 10 % UND doppelte Stopp-Verluste', s25: 'v60: Stopp-Verluste +0,25 R', s50: 'v60: Stopp-Verluste +0,5 R', x10s25: 'v60: ohne Top 10 % UND Stopp-Verluste +0,25 R'};
      if (K.BE_x10) o += `-- Härtetests „beide Setups“ (v59) --\n` + Object.keys(HT).filter(k => K['BE_' + k]).map(k => `${HT[k]}: 1. Hälfte ${st(K['BE_' + k].h1)} | 2. Hälfte ${st(K['BE_' + k].h2)}`).join('\n') + '\n'; } }
  { const T = D.tt5 || {}; if (T.H) { const Y = d => new Date(d * 864e5).getFullYear(), st = x => x ? `${f1(x.cagr)} % p.a., Rückgang ${f1(x.dd)} %${x.n != null ? `, ${x.n} Trades, Treffer ${x.win ?? '–'} %, Profit-Faktor ${f1(x.pf)}` : ''}` : '–';
      const N = {L: 'Turtle mit Hebel (wie im Video)', N: 'Turtle ohne Hebel', Nx: 'Turtle ohne Hebel, ohne Bitcoin', H: 'Halten, 5 Werte gleich gewichtet', Hx: 'Halten, ohne Bitcoin gleich gewichtet'};
      o += `\n== TURTLE-TEST (v59, nur Auswertung) ==\nWerte: ${(T.assets || []).join(', ')} · ${Y(T.from)}–${Y(T.to)}, Teilung ${Y(T.mid)}. Kauf über 20-Tage-Hoch, Stopp 2 ATR bzw. 10-Tage-Tief, 2 % Risiko vom Höchststand, 0,1 % + 1 € je Order, Steuer jährlich. Gold/Silber als Terminkontrakt-Reihe von Yahoo, Hebel ohne Finanzierungskosten.\n`
        + ['L', 'N', 'Nx', 'H', 'Hx'].filter(k => T[k]).map(k => `${N[k]}: 1. Hälfte ${st(T[k].h1)} | 2. Hälfte ${st(T[k].h2)} | gesamt ${st(T[k].all)}`).join('\n') + '\n'; } }
  { const IT = D.itest; if (IT && IT.syms) { const N = {r80: '80-%-Regel (Henrik/Value Area)', rand: 'Rand-Abpraller an der Value Area', aus: 'Ausbruch angenommen (2× 30 Min außerhalb)', rs15: 'Rücksetzer Chris, Ziel 1,5R', rshi: 'Rücksetzer Chris, Ziel Hoch', rsoh: 'Rücksetzer Chris ohne Volumenfilter', rsnv: 'Rücksetzer Chris ohne Value-Area-Bedingung'}, f = x => String(x).replace('.', ','),
      g = x => x ? `${x.n} Trades (${f(x.py)}/J.), Treffer ${x.hit} %, Ø ${f(x.avgR)} R, PF ${x.pf == null ? '–' : f(x.pf)}, Topf ${f(x.cagr)} % p.a., Rückg. ${f(x.dd)} %` : '–';
      (x => o += x + "\n")(`\n## INTRADAY-TEST aus dem Kursarchiv (v73/v134, Regeln aus den Trading-Videos, nur Auswertung, OHNE Steuern) – Stand ${IT.stand || '?'}, Kosten je Seite ${f(IT.kosten)} %, Topf 0,5 % Risiko je Trade`);
      Object.keys(IT.syms).forEach(s => { const q = IT.syms[s]; if (q.err) { (x => o += x + "\n")(`${s}: ${q.err}`); return; }   // v77: hieß vorher auch „o“ und überdeckte den Berichtstext → Paket 3 und 5 brachen ab
        (x => o += x + "\n")(`-- ${s}: ${q.von} bis ${q.bis}, ${q.tage} Tage · Halten ${f(q.halten.all)} % p.a. (1. Hälfte ${f(q.halten.h1)} | 2. Hälfte ${f(q.halten.h2)}) --`);
        Object.keys(N).filter(k => q.s[k]).forEach(k => { const x = q.s[k]; (x => o += x + "\n")(`${N[k]}: gesamt ${g(x.all)} | 1. Hälfte Ø ${x.h1 ? f(x.h1.avgR) + ' R, ' + f(x.h1.cagr) + ' %' : '–'} | 2. Hälfte Ø ${x.h2 ? f(x.h2.avgR) + ' R, ' + f(x.h2.cagr) + ' %' : '–'} | doppelte Kosten Ø ${x.x2 ? f(x.x2.avgR) + ' R' : '–'}`); }); }); }
    else if (IT && IT.err) (x => o += x + "\n")(`\n## INTRADAY-TEST (v73/v134): ${IT.err}`); }
  { const B = D.bnf; if (B && B.aus) (x => o += x + "\n")('\n== BNF-TEST: gestrichen (v78) – brachte mit sauberen Kursen 1–2 % p.a.; die 15 % kamen fast nur von einem Wert mit Datenfehler (CLABF).'); }
  { const E = D.eck; if (E && E.ev) { const f = x => x == null ? '–' : String(x).replace('.', ','), dd = d => new Date(d * 864e5).toISOString().slice(0, 10), G = {norm: 'Markt normal (All-World höchstens 10 % unter Hoch)', fall: 'Markt selbst im Abschwung'};
      const z = x => x ? `Ø ${f(x.avg)} / Median ${f(x.med)} %-Punkte, schlechter als Markt ${x.schlechter} % (${x.n})` : '–';
      (x => o += x + "\n")(`\n== ECKERT-REGEL (v78, nur Auswertung): Aktie fällt unter ihr 52-Wochen-Hoch – was passiert danach? Aktie minus All-World nach 3 | 6 | 12 Monaten, ${E.n} Aktien ==`);
      Object.keys(E.ev).forEach(th => Object.keys(G).forEach(g => { const X = E.ev[th][g]; (x => o += x + "\n")(`−${th} %, ${G[g]}: ${z(X['63'])} | ${z(X['126'])} | ${z(X['252'])}`); }));
      const P = E.dep || {}; if (P.hold) { const q = x => `${f(x.cagr)} % p.a., Rückg. ${x.dd} %, ${f(x.tr)} Tausche je Aktie/J.`;
        (x => o += x + "\n")(`Als feste Regel im Depot (${P.n} Aktien gleich gewichtet ab ${dd(P.von)}, verkaufen → All-World, zurück über der 200-Tage-Linie, ohne Steuer): alles halten ${q(P.hold)} · Eckert −25 % bei normalem Markt ${q(P.e25)} · Eckert ohne Markt-Bedingung ${q(P.e25x)} · Nachlauf-Stopp 20 % ${q(P.t20)} · Stopp 20 % nur bei normalem Markt ${q(P.t20n)} · Stopp 30 % ${q(P.t30)}`); }
      (x => o += x + "\n")(`Jetzt im Alarm (25 % unter Hoch): ${(E.jetzt || []).length} Werte · Markt ${E.markt_normal ? 'normal' : 'im Abschwung (Alarm schweigt)'} · Hinweis: nur heute noch gelistete Werte – Pleiten fehlen, die Regel schützt in echt eher besser.`); } }
  { const B = D.bnf; if (B && B.v) { const N = {F15: 'fest −15 %', F20: 'fest −20 % (wie BNF)', F25: 'fest −25 %', F30: 'fest −30 %', Z2: 'nach Schwankung 2×', Z25: 'nach Schwankung 2,5×', Z3: 'nach Schwankung 3×', F20x: 'fest −20 % OHNE Docht/Volumen', WF: 'Jahr für Jahr gewählt (nur aus Vorjahren)', F20x10: '−20 % ohne die 10 % besten Werte', F20s25: '−20 %, Stopps +0,25 R teurer', WFx10: 'Jahr für Jahr, ohne die 10 % besten', WFs25: 'Jahr für Jahr, Stopps +0,25 R teurer'}, f = x => x == null ? '–' : String(x).replace('.', ','), Y = d => new Date(d * 864e5).getUTCFullYear();
    const st = x => x ? `${f(x.cagr)} % p.a., Rückg. ${f(x.dd)} %, ${x.n} Trades (${f(x.py)}/J.), Treffer ${x.win ?? '–'} %, Ø ${f(x.avgw)} / ${f(x.avgl)} R, PF ${f(x.pf)}` : '–', H = B.hold || {};
    (x => o += x + "\n")(`\n== BNF-TEST (v74/v136, Kauf weit unter der 25-Tage-Linie bei Docht + Volumen-Spitze, Stopp unter Tagestief, raus an der 25-Tage-Linie oder nach 5 Tagen; 1 % Risiko, max. 10 Positionen, mit Kosten und Steuer) – ${B.n} Werte, ${Y(B.from)}–${Y(B.to)}, Teilung ${Y(B.mid)}`);
    (x => o += x + "\n")(`Messlatte halten: 1. Hälfte ${H.h1 ? f(H.h1.cagr) + ' %' : '–'} | 2. Hälfte ${H.h2 ? f(H.h2.cagr) + ' %' : '–'} | gesamt ${H.all ? f(H.all.cagr) + ' % (Rückg. ' + f(H.all.dd) + ' %)' : '–'}`);
    Object.keys(N).filter(k => B.v[k]).forEach(k => { const x = B.v[k]; (x => o += x + "\n")(`${N[k]}: 1. Hälfte ${st(x.h1)} | 2. Hälfte ${st(x.h2)} | gesamt ${st(x.all)}`); });
    if (B.pick) (x => o += x + "\n")(`Jahr für Jahr gewählte Schwelle: ${Object.entries(B.pick).map(([y, k]) => y + ' ' + k).join(', ')}`);
    if (B.tr) { (x => o += x + "\n")('Einzeltrades vor Kosten, Ø R (Anzahl, Treffer): alle | Messlatte über 200-Tage-Linie (Bulle) | darunter (Bär) | ruhige Werte | wilde Werte');
      const a = x => x && x.n ? `${f(x.r)} R (${x.n}, ${x.win} %)` : '–';
      Object.keys(B.tr).forEach(k => { const t = B.tr[k]; (x => o += x + "\n")(`${N[k] || k}: ${a(t.alle)} | ${a(t.bulle)} | ${a(t.baer)} | ${a(t.ruhig)} | ${a(t.wild)}`); }); }
    const G = B.diag; if (G && G.n) { const dd = d => new Date(d * 864e5).toISOString().slice(0, 10);
      (x => o += x + "\n")(`Diagnose „ohne Docht/Volumen“ (v76): ${G.n} Einzeltrades, Ø ${f(G.avg_pct)} % je Trade vor Kosten (Treffer ${G.win} %), mittlerer Stopp-Abstand ${f(G.med_stop)} % · die 10 besten Trades liefern ${G.top10_anteil ?? '–'} % der Summe, ohne sie Ø ${f(G.ohne_top10)} % · Trades über +40 %: ${G.gross} · Stopp enger als 1 %: ${G.eng.n} Trades, Ø ${f(G.eng.avg)} %`);
      (x => o += x + "\n")(`beste Trades (Wert, Tag, Stopp-Abstand, R, Ergebnis): ${G.top.map(t => `${t[0]} ${dd(t[1])} ${f(t[2])} % ${f(t[3])} R +${f(t[4])} %`).join(' · ')}`);
      (x => o += x + "\n")(`größter Beitrag je Wert (Summe %): ${G.syms.map(t => `${t[0]} ${f(t[1])}`).join(', ')} · Nachrechnung mit sauberen US-Kursen (105 Großwerte, 2016–2026): nur 1,5 % p.a. – der Ausreißer ist dort nicht bestätigt.`); }
    else if (G && G.err) (x => o += x + "\n")(`Diagnose: ${G.err}`); }
  else if (B && B.err) (x => o += x + "\n")(`\n== BNF-TEST (v74/v136): ${B.err}`); }
  { const Lv = D.lev || {}; if (Lv.bl) { const e = x => Number(x).toLocaleString('de-DE') + ' €', P = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte', p00: 'ab 2000'};
      const NS = {hS: 'S&P 500 halten', h2: '2× halten', h3: '3× halten', t1: '1× über 200-Tage-Linie ±3 %, sonst Tagesgeld', t2: '2× über Linie ±3 %, sonst Tagesgeld', t3: '3× über Linie ±3 %, sonst Tagesgeld', t2l: '2× über Linie, 1 Tag später gehandelt', t3l: '3× über Linie, 1 Tag später gehandelt', m2: '2× über 10-Monats-Linie (Monatsende)', t2a: '2× über Linie, darunter 1×', ls: '1× über Linie, darunter Short 1×', v2: '2× über Linie nur bei Schwankung unter 25 %, sonst 1×', f2: '2× über Linie mit Futures (jedes Jahr versteuert)', r100: 'Gegenprobe 2×: 100-Tage-Linie', r150: 'Gegenprobe 2×: 150-Tage-Linie', r250: 'Gegenprobe 2×: 250-Tage-Linie', rb1: 'Gegenprobe 2×: Puffer ±1 %', rb5: 'Gegenprobe 2×: Puffer ±5 %'};
      const NQ = {hS: 'S&P 500 halten', hQ: 'Nasdaq 100 halten', hQ2: 'Nasdaq 2× halten', s3m: 'Drei Stufen (Monatsende, wie bisher)', s3d: 'Drei Stufen täglich (200-Tage-Linie ±3 %)', z2: 'Zwei Stufen: Nasdaq, solange S&P über Linie ±3 %, sonst Tagesgeld', z2l: 'Zwei Stufen, 1 Tag später gehandelt', zq: 'Nasdaq, solange Nasdaq über eigener Linie', t2: 'S&P 2× über Linie (zum Vergleich)', q2s: 'Nasdaq 2×, solange S&P über Linie ±3 %', q2sl: 'Nasdaq 2× (S&P-Schalter), 1 Tag später gehandelt', q2q: 'Nasdaq 2× nach eigener Linie', q2b: 'Nasdaq 2× nur wenn beide über Linie', q2v: 'Nasdaq 2× wenn beide über Linie und Schwankung unter 30 %, sonst 1×', q3s: 'Nasdaq 3×, solange S&P über Linie'};
      o += `\n== HEBEL-TEST (v76, nur Auswertung): gehebelte Fonds nur im Aufwärtstrend ==\nSchalter: S&P-500-Schluss über 200-Tage-Linie × 1,03 → rein, unter Linie × 0,97 → raus, sonst Tagesgeld. Gehebelter Fonds = Hebel × Tagesrendite − Finanzierung zum Tagesgeld-Zins − Kosten (2×: 1 %, 3×: 1,5 % p.a.). 0,1 % je Wechsel. „ohne Steuer“ = Altersvorsorgedepot/vor Steuer, „nach Steuer“ = normales Depot (26,4 %, 1.000 € frei, Hebel-Fonds ohne Teilfreistellung, am Ende alles verkauft). S&P mit Dividenden, Nasdaq ohne.\n`;
      for (const [bk, N, ttl] of [['S', NS, 'S&P 500'], ['Q', NQ, 'Nasdaq 100 mit S&P-Schalter']]) { const B = Lv.bl[bk]; if (!B) continue;
        o += `--- ${ttl} (${B.von} bis ${B.bis}) ---\n` + Object.keys(P).filter(k => B.per[k]).map(k => { const X = B.per[k]; return `-- ${P[k]} (${X.from}–${X.to}) --\n` + Object.keys(N).filter(v => X[v]).map(v => `${N[v]}: ohne Steuer ${f1(X[v].vor.cagr)} % p.a., nach Steuer ${f1(X[v].nach.cagr)} %, Rückgang ${f1(X[v].vor.dd)} %, ${f1(X[v].vor.swy)} Wechsel/J.`).join('\n'); }).join('\n') + '\n';
        const Z = B.z10 || {}; if (Object.keys(Z).length) o += `-- alle 10-Jahres-Zeiträume, ohne Steuer --\n` + Object.keys(Z).map(k => Object.keys(Z[k]).map(r => `${N[k]} gegen ${N[r]}: besser in ${Z[k][r].besser} % · Median ${f1(Z[k][r].med[0])} % vs ${f1(Z[k][r].med[1])} % p.a. · schlechtester ${f1(Z[k][r].schlecht[0])} % vs ${f1(Z[k][r].schlecht[1])} %`).join('\n')).join('\n') + '\n';
        if (B.sp) o += `-- Sparplan 150 €/Monat über 20 Jahre, ohne Steuer, ${B.sp.n} Zeiträume (Start ${B.sp.von}–${B.sp.bis}): Median / schlechteste 10 % / schlechtester Fall · wie oft besser als S&P halten --\n` + Object.keys(B.sp.v).map(k => { const x = B.sp.v[k]; return `${N[k]}: ${e(x.median)} / ${e(x.p10)} / ${e(x.schlecht)}${x.besser != null ? ` · ${x.besser} %` : ''}`; }).join('\n') + '\n';
        o += `Hebel-Regel (${bk === 'S' ? '2× S&P' : 'Nasdaq 2× mit S&P-Schalter'}, 1 Tag später gehandelt): investiert in ${B.drin} % der Zeit · schlechteste Tage ${(B.tage || []).map(t => `${t[0]} ${f1(t[1])} %`).join(', ')} · schlechteste Jahre ${(B.jahre || []).map(t => `${t[0]} ${t[1]} %`).join(', ')}\n`;
        const J = B.jetzt || {}; o += bk === 'S' ? `Stand jetzt: S&P ${J.sp_ueber ? 'ÜBER' : 'UNTER'} der Linie (Schalter ${J.sp_ueber ? 'an: Hebel' : 'aus: Tagesgeld'}${J.seit ? ' seit ' + J.seit : ''}), Abstand zur 200-Tage-Linie ${J.sp_abst != null ? f1(J.sp_abst) + ' %' : '–'}, Schwankung ${J.vol_sp != null ? f1(J.vol_sp) + ' %' : '–'}\n` : `Stand jetzt: Nasdaq ${J.nd_ueber ? 'über' : 'unter'} seiner Linie, Abstand ${J.nd_abst != null ? f1(J.nd_abst) + ' %' : '–'}, Schwankung ${J.vol_nd != null ? f1(J.vol_nd) + ' %' : '–'}\n`; } }
    if (Lv.sw && (Lv.sw.lang || Lv.sw.breit)) { const NS = {sp: 'S&P 500 über Linie', nq: 'Nasdaq über eigener Linie', beide: 'nur wenn beide über Linie', einer: 'wenn mindestens einer über Linie', breite: 'Marktbreite (über 55 % der Aktien über ihrer 200-Tage-Linie rein, unter 45 % raus)'}, P = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte'};
      o += `\n== SCHALTER-TEST (v78): welcher Schalter für den Nasdaq? Alle Varianten gleichzeitig, 200-Tage-Linie ±3 %, 1 Tag später gehandelt, sonst Tagesgeld. Je Variante: Nasdaq 1× ohne Steuer | 2× ohne Steuer | 2× nach Steuer ==\n`;
      for (const [bk, ttl] of [['lang', 'lange Historie'], ['breit', 'mit Marktbreite (Aktien der App)']]) { const B = Lv.sw[bk]; if (!B) continue; o += `--- ${ttl}: ${B.von} bis ${B.bis} ---\n`;
        Object.keys(P).forEach(pk => { const X = B.per[pk]; if (!X) return; o += `-- ${P[pk]} (${X.from}–${X.to}) · Nasdaq halten ${f1(X.hold.cagr)} % p.a., Rückg. ${f1(X.hold.dd)} % --\n` + Object.keys(NS).filter(k => X[k]).map(k => `${NS[k]}: ${f1(X[k]['1'].cagr)} % (Rückg. ${f1(X[k]['1'].dd)} %, ${f1(X[k]['1'].swy)} Wechsel/J.) | ${f1(X[k]['2'].cagr)} % (Rückg. ${f1(X[k]['2'].dd)} %) | ${f1(X[k]['2n'].cagr)} %`).join('\n') + '\n'; });
        o += `Stand jetzt: ${Object.keys(B.jetzt || {}).map(k => `${NS[k].split(' (')[0]} ${B.jetzt[k] ? 'AN' : 'aus'}`).join(' · ')}\n`; } }
    else if (Lv.sw && Lv.sw.err) o += `\nSCHALTER-TEST: ${Lv.sw.err}\n`;
    else if (Lv.err) o += `\n== HEBEL-TEST (v76) ==\n${Lv.err}\n`; }
  { const E = D.early || {}; if (E.per) { const N = {sp: 'S&P über 200-Tage-Linie ±3 % (wie bisher)', re85: 'dazu früher wieder rein, wenn 85 % der Branchen unter beiden Linien', re88: 'dazu früher wieder rein bei 88 %', re90: 'dazu früher wieder rein bei 90 %', re85k: 'früher rein bei 85 %, aber nur wenn der Kreditaufschlag nicht mehr steigt (v80)', re85d: 'früher rein erst, wenn die Breite deutlich dreht (v80)', re85kd: 'früher rein nur mit beiden Filtern (v80)', kred: 'nur Kreditaufschlag (raus bei Stress)', sp_kred: 'raus, wenn Linie ODER Kreditaufschlag warnt', sp_o_kred: 'raus nur, wenn Linie UND Kreditaufschlag warnen', kurve_eng: 'Zinskurve als Vorwarnung: dann ohne Puffer raus', kurve_kred: 'raus bei Linie oder (Zinskurven-Vorwarnung und Kreditstress)', sp_o_ur: 'raus nur, wenn Linie UND Arbeitslosigkeit (Sahm-Regel) warnen (v84)', sp_o_kur: 'raus nur, wenn Linie UND (Kredit ODER Arbeitslosigkeit) warnen (v84)', re85u: 'früher rein bei 85 %, aber nur wenn die Arbeitslosigkeit nicht mehr steigt (v84)', ur_kombi: 'KOMBI: raus nur bei Linie UND Sahm, früher rein bei 85 % wenn die Arbeitslosigkeit nicht mehr steigt (v88)', sp_o_ur3: 'Gegenprobe Sahm-Schwelle 0,3 Punkte (v88)', sp_o_ur4: 'Gegenprobe Sahm-Schwelle 0,4 Punkte (v88)', sp_o_ur6: 'Gegenprobe Sahm-Schwelle 0,6 Punkte (v88)', sp_o_ur7: 'Gegenprobe Sahm-Schwelle 0,7 Punkte (v88)', sp_o_cl: 'raus nur, wenn Linie UND Erstanträge (4-Wochen-Schnitt 20 % über Jahrestief) warnen (v88, ab 1967)', sp_o_ucl: 'raus nur, wenn Linie UND (Sahm ODER Erstanträge) warnen (v88, ab 1967)'}, P = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte', p48: 'ab 1948 (echte Arbeitslosenzahlen; davor nur grobe Ersatzreihe aus Jahreswerten)', p67: 'ab 1968 (Erstanträge vorhanden – Hauptvergleich für die Erstanträge)'};
      o += `\n== BREITEN- UND FRÜHWARN-TEST (v79, nur Auswertung): S&P 500 mit Dividenden, 1 Tag später gehandelt, sonst Tagesgeld, ohne Steuer. Je Regel: 1× | 2× ==\n`;
      Object.keys(P).forEach(pk => { const X = E.per[pk]; if (!X) return; o += `-- ${P[pk]} (${X.from}–${X.to}) · halten ${f1(X.hold['1'].cagr)} % p.a., Rückg. ${f1(X.hold['1'].dd)} % --\n` + Object.keys(N).filter(k => X[k]).map(k => `${N[k]}: ${f1(X[k]['1'].cagr)} % (Rückg. ${f1(X[k]['1'].dd)} %, ${f1(X[k]['1'].swy)} Wechsel/J.) | ${f1(X[k]['2'].cagr)} % (Rückg. ${f1(X[k]['2'].dd)} %)`).join('\n') + '\n'; });
      { const KS = ['sp', 'sp_o_ur', 'sp_o_ur3', 'sp_o_ur7', 'ur_kombi', 're85u', 'sp_o_kur', 'sp_o_cl', 'sp_o_ucl', 'sp_o_kred'];
        o += `-- v89: NACH STEUER (Abgeltung 26,375 %, 30 % Teilfreistellung, 1.000 € Freibetrag/Jahr, Zinsen voll, Gewinn bei jedem Ausstieg versteuert; Halten zahlt erst am Ende) – 1× --\n`;
        ['all', 'p48', 'p67'].forEach(pk => { const X = E.per[pk]; if (!X || !X.hold.s) return; o += `${P[pk]} (${X.from}–${X.to}): Halten ${f1(X.hold.s.cagr)} % nach Steuer (vor Steuer ${f1(X.hold['1'].cagr)} %) · ` + KS.filter(k => X[k] && X[k].s).map(k => `${N[k] || k}: ${f1(X[k].s.cagr)} % (vor Steuer ${f1(X[k]['1'].cagr)} %)`).join(' · ') + '\n'; }); }
      const B = E.breite; if (B) { o += `-- Kaufsignal Breite (49 US-Branchen, Kenneth French): S&P danach nach 1 | 3 | 6 Monaten (Ø / Median / Anteil im Plus / schlechtester) · alle Tage im Schnitt: ${f1(B.alle['21'])} | ${f1(B.alle['63'])} | ${f1(B.alle['126'])} % --\n`;
        const z = x => x ? `${f1(x.avg)} / ${f1(x.med)} % / ${x.pos} % / ${f1(x.worst)} %` : '–';
        Object.keys(B.sig).forEach(th => { const x = B.sig[th]; o += `ab ${th} % unter beiden Linien (${x.n} Signale): ${z(x['21'])} | ${z(x['63'])} | ${z(x['126'])} · schlechteste Fälle nach 6 Monaten: ${(x.schlecht || []).map(t => `${t[0]} ${f1(t[1])} %`).join(', ')} · letzte Signale: ${(x.fall || []).map(t => `${t[0]} ${f1(t[1])} %`).join(', ')}\n`; });
        o += `Stand jetzt: ${B.jetzt ?? '–'} % der Branchen unter beiden Linien\n`; }
      const K = E.kurve; if (K) { o += `-- Zinskurve (10 Jahre − 3 Monate): jede Umkehrung · Monate bis zum Börsenhoch | bis zum Bruch der 200-Tage-Linie | vom Ende der Umkehrung bis zum Hoch · größter Rückgang danach --\n` + (K.fälle || []).map(e => e.offen ? `${e.start}: läuft noch` : e.fehl ? `${e.start}: Fehlalarm (kein Rückgang von 20 % in 4 Jahren)` : `${e.start}${e.ende ? ' bis ' + e.ende : ''}: ${f1(e.mon_hoch)} | ${e.mon_bruch == null ? '–' : f1(e.mon_bruch)} | ${e.mon_hoch_ende == null ? '–' : f1(e.mon_hoch_ende)} Monate · ${e.tief} %`).join('\n') + `\nStand jetzt: Kurve ${f1(K.jetzt)} Prozentpunkte${K.invers ? ' (umgekehrt)' : ''}\n`; }
      if (E.re_ev) { const NR = {re85: 'ohne Filter', re85k: 'Kreditfilter', re85d: 'Dreh-Filter', re85kd: 'beide Filter', re85u: 'Arbeitslosigkeits-Filter (vor 1948 grobe Ersatzreihe)', ur_kombi: 'Kombi-Regel (v88)'}; o += `-- Früher Wiedereinstieg, jeder Fall: Datum, S&P 6 Monate danach, tiefster Stand in diesen 6 Monaten (schlechte Fälle = Einstieg mitten in den Crash) --\n`;
        Object.keys(NR).filter(k => E.re_ev[k]).forEach(k => { const L = E.re_ev[k]; const bad = L.filter(x => x[1] < 0).length; o += `${NR[k]} (${L.length} Einstiege, ${bad} danach im Minus): ${L.map(x => `${x[0]} ${f1(x[1])} % (tief ${f1(x[2])} %)`).join(' · ')}\n`; }); }
      if (E.ur_jetzt) o += `Arbeitslosigkeit USA jetzt: ${f1(E.ur_jetzt.wert)} % · Anstieg zum 12-Monats-Tief (3-Monats-Schnitt) ${E.ur_jetzt.anstieg == null ? '–' : f1(E.ur_jetzt.anstieg)} Punkte${E.ur_jetzt.sahm ? ' – Sahm-Regel ausgelöst' : ' – Sahm-Regel nicht ausgelöst'} (echte Monatswerte ab ${E.ur_jetzt.ab || '1948'}, davor Ersatzreihe)\n`;
      if (E.phasen) { const NP = {sp: 'nur 200-Tage-Linie', sp_o_ur: 'Linie UND Sahm', ur_kombi: 'Kombi-Regel', sp_o_ucl: 'Linie UND (Sahm ODER Erstanträge)'}; o += `-- v88: jede Phase draußen (raus · wieder rein · S&P in dieser Zeit · Monate). S&P im Minus = Aussteigen hat sich gelohnt, im Plus = verpasst --\n`;
        Object.keys(NP).filter(k => E.phasen[k]).forEach(k => { const L = E.phasen[k], good = L.filter(x => x[2] < 0).length, sum = L.reduce((a, x) => a * (1 + x[2] / 100), 1); o += `${NP[k]} (${L.length} Phasen, ${good} davon gelohnt, S&P über alle Phasen zusammen ${f1((sum - 1) * 100)} %): ${L.map(x => `${x[0]} → ${x[1] || 'läuft'} ${f1(x[2])} % (${f1(x[3])} M.)`).join(' · ')}\n`; }); }
      if (E.sahm_fälle) o += `-- v88: jede Sahm-Warnung (an → aus) --\n${E.sahm_fälle.map(x => `${x[0]} → ${x[1] || 'läuft'}`).join(' · ')}\n`;
      if (E.cl_jetzt) o += `Erstanträge jetzt: ${E.cl_jetzt.wert.toLocaleString('de-DE')} (4-Wochen-Schnitt ${E.cl_jetzt.schnitt4.toLocaleString('de-DE')}, Tief der letzten 52 Wochen ${E.cl_jetzt.tief52 == null ? '–' : E.cl_jetzt.tief52.toLocaleString('de-DE')})${E.cl_jetzt.warn ? ' – WARNUNG (20 % über Tief)' : ' – unauffällig'}, Stand ${E.cl_jetzt.stand}\n`;
      if (E.kred_jetzt) o += `Kreditaufschlag jetzt: ${f1(E.kred_jetzt.wert)} Prozentpunkte${E.kred_jetzt.stress ? ' – Stress (deutlich über seinem 12-Monats-Schnitt)' : ' – unauffällig'}\n`;
      if (E.br_err || E.fred_err || E.ur_err || E.cl_err || E.p67_err) o += `Hinweise: ${[E.br_err, E.fred_err, E.ur_err, E.cl_err, E.p67_err].filter(Boolean).join(' · ')}\n`; }
    else if (E.err) o += `\n== BREITEN- UND FRÜHWARN-TEST (v79): ${E.err}\n`; }
  { const X = D.x88 || {}, pf = v => v == null ? '–' : f1(v) + ' %';
    o += `\n== v88: IDEEN AUS DEN SCREENSHOTS (Saisonalität, Fibonacci, Qualität, Quartalszahlen) ==\n`;
    const S = X.saison; if (S && !S.err) { [['sp', 'S&P 500 mit Dividenden'], ['nq', 'Nasdaq 100']].forEach(([k, nm]) => { const A = S[k]; if (!A) return;
        o += `-- Saisonalität ${nm} (${A.von || S.von} bis ${S.bis}) · Monate: Ø / Median / Anteil im Plus · in Klammern Ø 1. Hälfte | 2. Hälfte (Grenze ${A.mitte}) --\n` + Object.keys(A.monate).map(m => `${m}: ${f1(A.monate[m].avg)} / ${f1(A.monate[m].med)} % / ${A.monate[m].pos} % (${f1(A.monate_h[m][0])} | ${f1(A.monate_h[m][1])})`).join(' · ') + '\n';
        o += `Wochentage (Ø Tagesrendite / Anteil im Plus): ` + Object.keys(A.tage).map(d => `${d} ${A.tage[d].avg.toLocaleString('de-DE')} % / ${A.tage[d].pos} %`).join(' · ') + '\n';
        const RN = {halten: 'Halten', sell_in_may: '„Sell in May“ (Nov–Apr investiert, Mai–Okt Tagesgeld)', monatswechsel: 'nur um den Monatswechsel (letzter + erste 3 Tage)', ohne_sep: 'nur September draußen'};
        o += `Regeln (0,1 % je Wechsel, Handel am Folgetag): ` + Object.keys(RN).filter(r => A.regeln[r]).map(r => { const x = A.regeln[r]; return `${RN[r]}: ${pf(x.cagr)} p.a. (Rückg. ${f1(x.dd)} %, 1. Hälfte ${pf(x.h1)}, 2. Hälfte ${pf(x.h2)}, ${x.inv} % der Zeit investiert)`; }).join(' · ') + '\n'; }); }
    else if (S && S.err) o += `Saisonalität: ${S.err}\n`;
    const Fi = X.fibo; if (Fi) { const row = (L) => Object.keys(L).map(l => { const x = L[l]; return x.n ? `${(+l * 100).toLocaleString('de-DE')} %: ${x.n} Trades, Ø ${f1(x.avg)} %, ${x.hit} % Treffer, Ø ${f1(x.tage)} Tage, gegenüber Halten ${x.vorsprung > 0 ? '+' : ''}${f1(x.vorsprung)} Pkt.` : `${(+l * 100).toLocaleString('de-DE')} %: keine Trades`; }).join(' · ');
      o += `-- Fibonacci-Rücksetzer (nach +20 % auf ein 6-Monats-Hoch: Einstieg bei Drehung an der Stufe, Ziel altes Hoch, Stopp unter dem Tief, max. 60 Tage, 0,1 % Kosten je Seite). Vergleich: echte Fibonacci-Stufen gegen beliebige andere --\n`;
      [['sp', 'S&P 500'], ['nq', 'Nasdaq 100'], ['aktien', 'Einzelaktien der Liste']].forEach(([k, nm]) => { const A = Fi[k]; if (!A) return; o += `${nm}${A.von ? ' ab ' + A.von : ''}${A.n ? ' (' + A.n + ' Aktien)' : ''} – Fibonacci: ${row(A.fib)}\n  Gegenprobe: ${row(A.ctl)}\n`; });
      if (Fi.err) o += `Fibonacci: ${Fi.err}\n`; }
    const Q = X.qual; if (Q && !Q.err) { const QN = {qual: 'Qualität (wenig Schulden, Umsatzwachstum, Gewinnspanne)', qualval: 'Qualität + günstig im Branchenvergleich (KGV ÷ Branchen-Median)', val: 'nur günstig im Branchenvergleich', div: 'Dividende: höchste Rendite mit Ausschüttung ≤ 70 % des Gewinns und Schulden ≤ 90 %', alle: 'Vergleich: alle Aktien mit Gewinn, gleich gewichtet', allw: 'Vergleich: All-World-ETF'};
      o += `-- Qualitäts-Filter (US-Aktien mit SEC-Zahlen, ${Q.n} Aktien, ab ${Q.von}; monatlich die 10 besten, gleich gewichtet, 0,1 % Kosten). ACHTUNG Überlebens-Verzerrung: nur heutige Firmen in der Liste --\n` + Object.keys(QN).filter(k => Q[k]).map(k => `${QN[k]}: ${pf(Q[k].cagr)} p.a. (Rückg. ${f1(Q[k].dd)} %${Q[k].h1 != null ? `, 1. Hälfte ${pf(Q[k].h1)}, 2. Hälfte ${pf(Q[k].h2)}` : ''})${Q[k].jetzt && k !== 'alle' ? ' · jetzt: ' + Q[k].jetzt.join(', ') : ''}`).join('\n') + '\n'; }
    else if (Q && Q.err) o += `Qualitäts-Filter: ${Q.err}\n`;
    const Pe = X.pead; if (Pe && !Pe.err) { const bl = (B, lbl) => B.map((b, i) => `${lbl} ${i + 1}: ${b.n} Berichte, Reaktion ${f1(b.reak)} %, danach 60 Tage ${b.nach60 > 0 ? '+' : ''}${f1(b.nach60)} % gegenüber All-World (${b.pos} % besser)`).join(' · ');
      o += `-- Quartalszahlen (${Pe.n} Berichte; Überraschung = Gewinn je Aktie gegenüber Vorjahresquartal ÷ übliche Schwankung, ohne Analystenschätzungen; Stichtag SEC-Einreichung) --\nnach Überraschung (1 = schlechteste, 5 = beste): ${bl(Pe.sue, 'Gruppe')}\nnach Kursreaktion (−2 bis +1 Tag): ${bl(Pe.reak, 'Gruppe')}\n`; }
    else if (Pe && Pe.err) o += `Quartalszahlen: ${Pe.err}\n`;
    const Ea = X.earn; if (Ea && !Ea.err) { const sg = v => (v > 0 ? '+' : '') + f1(v);
      o += `-- v89: QUARTALSZAHLEN KURZFRISTIG (echte Meldetage aus der SEC-Pflichtmeldung 8-K „Ergebnisse“, ${Ea.n} Meldungen, ${Ea.aktien} US-Aktien, ${Ea.von} bis ${Ea.bis}; Teilung ${Ea.mitte}) --\n`;
      o += `Bewegung am Tag der Reaktion: Ø ${f1(Ea.bewegung.abs_c0)} % (Kurslücke zur Eröffnung Ø ${f1(Ea.bewegung.abs_gap)} %) – an normalen Tagen Ø ${f1(Ea.bewegung.normal)} %\n`;
      o += `Kurssprung handeln (Einstieg zur Eröffnung, 0,15 % Kosten je Seite; „mit“ = in Richtung des Sprungs, „gegen“ = auf Schließen der Lücke). Je Größe: Ø Ergebnis je Trade · Treffer · 1. | 2. Hälfte\n`;
      Object.keys(Ea.sprung || {}).forEach(nm => { const x = Ea.sprung[nm]; o += `Lücke ${nm} (${x.n}, davon ${x.auf} nach oben): ` + ['bis Schluss', '1 Tag', '5 Tage'].filter(l => x[l]).map(l => `${l}: mit ${sg(x[l].mit)} % / gegen ${sg(x[l].gegen)} %, Treffer mit ${x[l].treffer} %, Hälften mit ${sg(x[l].h1)} | ${sg(x[l].h2)} %`).join(' · ') + '\n'; });
      o += `Gute gegen schlechte Zahlen (gegen Vorjahresquartal): Anteil im Plus und Ø Kurs am Reaktionstag · nach 5 · nach 20 Tagen\n` + Object.keys(Ea.gut_schlecht || {}).map(nm => { const g = Ea.gut_schlecht[nm]; return `${nm} (${g.n}): ${g.hoch0} % / ${sg(g.c0)} % · ${g.hoch5} % / ${sg(g.c5)} % · ${g.hoch20} % / ${sg(g.c20)} %`; }).join('\n') + '\n';
      const M = Ea.muster; if (M) o += `Je Aktie: ${M.aktien} Aktien mit genug Meldungen. In der 1. Hälfte auffällig (5-Tage-Bewegung klar in eine Richtung): ${M.auffaellig_h1}, davon in der 2. Hälfte gleiche Richtung: ${M.gleich_h2} (reiner Zufall wäre etwa die Hälfte)\n`;
      (Ea.je_aktie || []).forEach(r => { o += `${r.k} (${r.n} Meldungen): Reaktionstag Ø ${sg(r.c0)} %, ${r.hoch} % im Plus, Ø Ausschlag ${f1(r.abs)} % (normal ${f1(r.norm)} %) · 5 Tage: 1. Hälfte ${sg(r.h1)} % | 2. Hälfte ${sg(r.h2)} % (Stärke ${f1(r.t1)})\n`; }); }
    else if (Ea && Ea.err) o += `Quartalszahlen kurzfristig: ${Ea.err}\n`; }
  { const G = (D.live || {}).g || {}, z = v => (v > 0 ? '+' : '') + (Math.round(v * 100) / 100).toLocaleString('de-DE'), NM = {allw: 'All-World', holdsp: 'S&P 500', holdnq: 'Nasdaq 100'};   // v92
    o += `\n== LIVE-MITSCHRIFT ALLER STRATEGIEN (v92, ab ${dstr(LV0())}, ohne Rückblick, ohne Handeln) ==\nJede Strategie startet am Stichtag neu mit 10.000 € nach unveränderten Regeln; abgeschlossene Tage werden nie mehr geändert. Ergebnis seit Start · Unterschied zu Halten im selben Zeitraum (Prozentpunkte)\n`;
    const line = (nm, x) => `${nm}: ` + (x ? `${z(x.r)} % (${dstr(x.s)}–${dstr(x.d)})` + (Object.keys(x.h).length ? ' · ' + Object.keys(x.h).map(m => `gegen ${NM[m] || 'Halten'} ${z(x.r - x.h[m])}`).join(' · ') : '') : 'noch kein Stand') + '\n';
    const sec = (t, g, ord) => { o += `-- ${t} --\n`; ord.forEach(k => { o += line(PS[k] || k, (G[g] || {})[k]); }); };
    const AR = D.arch || [], LTK = (D.ltrank || PORDER).filter(k => !MESS.includes(k));
    sec('Langfristig, nach Steuern (oben die Messlatten)', 'lt', [...MESS, 'cash', ...LTK.filter(k => !AR.includes(k))]); sec('Archiv: Einzelaktien-Strategien', 'lt', LTK.filter(k => AR.includes(k))); sec('Altersvorsorgedepot, ohne Steuer', 'av', [...MESS, ...(D.avdrank || [])]);
    o += '-- Trading-Tests, ohne Steuer --\n'; const TX = tradeX(); [...TX.M, ...TX.R].forEach(r => { o += r.k.startsWith('x:') ? `${r.nm}: gestrichen, keine Mitschrift\n` : line(r.nm, lvOf('tr', r.k)); }); }
  { const X = D.paper || {}, sg = v => v == null ? '–' : (v > 0 ? '+' : '') + (Math.round(v * 100) / 100).toLocaleString('de-DE') + ' %';   // v90
    o += '\n== PAPIERDEPOT: KURSSPRUNG NACH QUARTALSZAHLEN (v90, live ohne Rückblick) ==\n';
    if (X.s) { o += `Start ${X.start} · ${X.akt} US-Aktien, davon ${X.melde} mit Meldetagen · Kurslücke zur Eröffnung über 10 % (ab 60 % gilt wie im Rückblick als Datenfehler), Einstieg zum Eröffnungskurs, raus zum Schluss des 5. Handelstags · 10.000 € Start, 1.000 € je Fall, 0,15 % je Seite, Rest Tagesgeld · Stand nach Steuer, ohne Wechselkurs und Leihgebühr\n`;
      Object.values(X.s).forEach(s => { const r = (s.net / 1e4 - 1) * 100, a = (s.allw / 1e4 - 1) * 100; o += `${s.nm}: Fälle bisher ${s.zu + s.offen} (${s.zu} abgeschlossen, ${s.offen} offen${s.skip ? `, ${s.skip} ohne freies Geld` : ''}) · Treffer ${s.treffer == null ? '–' : s.treffer + ' %'} · Ø Ergebnis je Fall ${sg(s.avg)} · Stand ${sg(r)} gegen All-World ${sg(a)} seit Start (Unterschied ${(Math.round((r - a) * 100) / 100).toLocaleString('de-DE')} Punkte) · Rückgang ${f1(s.mdd)} %\n`; });
      (X.cases || []).forEach(c => { o += `${c.t} ${c.k}: Sprung ${sg(c.gap)}, ${c.s > 0 ? 'long' : 'short'} ab ${c.o} USD → ${sg(c.r)}${c.x ? ` (raus ${c.x})` : ' (offen)'}\n`; }); if (!(X.cases || []).length) o += 'Noch kein Fall seit dem Start.\n'; }
    else o += `${X.err ? 'Fehler: ' + X.err : 'noch nicht gestartet'}\n`; }
  { const R = D.rob || {}; if (R.v) { const e = x => Number(x).toLocaleString('de-DE') + ' €', g = x => x ? `${f1(x.cagr)} % (Rückg. ${f1(x.dd)} %)` : '–';
      const nm = k => k === 'hS' ? 'S&P 500 halten' : k[0] === 'L' ? `${k.slice(1)} Mon., Monatsende` : `10 Mon., am ${k.slice(1)}.`;
      o += `\n== GEGENPROBE DREI STUFEN (v72, ohne Steuer wie im Altersvorsorgedepot) ==\nLinienlänge 1–12 Monate (1 = über dem Vorschluss) und Stichtag statt Monatsende. Einmalanlage p.a.: gesamt ${(R.per.all||[]).join('–')} | 1. Hälfte | 2. Hälfte · Sparplan 150 €/Monat, 20 J., ${R.n} Zeiträume: Median / schlechtester Fall / wie oft besser als S&P\n`
        + Object.keys(R.v).map(k => { const x = R.v[k]; return `${nm(k)}: ${g(x.all)} | ${g(x.h1)} | ${g(x.h2)} · ${x.sp ? `${e(x.sp.median)} / ${e(x.sp.schlecht)}${x.sp.besser != null ? ` / ${x.sp.besser} %` : ''}` : '–'}`; }).join('\n') + '\n'; }
    else if (R.err) o += `\n== GEGENPROBE DREI STUFEN (v72) ==\n${R.err}\n`; }
  { const S = D.sav || {}; if (S.v) { const N = {hS: 'S&P 500 halten (für Welt-ETF)', hQ: 'Nasdaq 100 halten', halb: 'halb/halb halten', mS: 'Monatsregel S&P', s3: 'Drei Stufen', zeit: 'Nasdaq-Anteil nach Zeit'}, e = x => Number(x).toLocaleString('de-DE') + ' €';
      o += `\n== SPARPLAN-TEST ALTERSVORSORGEDEPOT (v70, ohne Steuer, 150 €/Monat, 20 Jahre) ==\n${S.n} Zeiträume, Start ${S.von}–${S.bis}, eingezahlt je ${e(S.eingezahlt)}. Endwert: Mittel / Median / schlechtester 10 % / schlechtester Fall · wie oft besser als S&P halten\n`
        + Object.keys(N).filter(k => S.v[k]).map(k => { const x = S.v[k]; return `${N[k]}: ${e(x.mittel)} / ${e(x.median)} / ${e(x.p10)} / ${e(x.schlecht)}${x.besser != null ? ` · in ${x.besser} % der Fälle besser` : ''}`; }).join('\n') + '\n'; }
    else if (S.err) o += `\n== SPARPLAN-TEST (v70) ==\n${S.err}\n`; }
  { const G = D.stg || {}; if (G.per) { const N = {hS: 'S&P 500 halten (für Welt-ETF)', hQ: 'Nasdaq 100 halten', mS: 'Monatsregel S&P 500', mQ: 'Monatsregel Nasdaq 100', s3: 'DREI STUFEN: Nasdaq → S&P → Tagesgeld', s3x: 'DREI STUFEN mit 2× Nasdaq'};
      const P = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte', p00: 'ab 2000'}, st = x => `${f1(x.cagr)} %`;
      o += `\n== DREI-STUFEN-TEST (v68, nur Auswertung) ==\nMonatsende, je 10-Monats-Linie: Nasdaq darüber → Nasdaq, sonst S&P darüber → S&P, sonst Tagesgeld. S&P mit Dividenden, Nasdaq ohne. 2× Nasdaq inkl. Finanzierung + 1 % Kosten. 0,1 % je Wechsel. „nach Steuer“ wie v67 (10.000 € Start).\n`
        + Object.keys(P).filter(k => G.per[k]).map(k => { const X = G.per[k]; return `-- ${P[k]} (${X.from}–${X.to}) --\n` + Object.keys(N).filter(v => X[v]).map(v => `${N[v]}: vor Steuer ${st(X[v].vor)} p.a., nach Steuer ${st(X[v].nach)} p.a., Rückgang ${f1(X[v].vor.dd)} %, ${f1(X[v].vor.swy)} Wechsel/J.`).join('\n'); }).join('\n')
        + (G.jetzt ? `\nStand jetzt: Nasdaq ${G.jetzt.nasdaq_ueber ? 'über' : 'unter'} seiner 10-Monats-Linie, S&P ${G.jetzt.sp_ueber ? 'über' : 'unter'} seiner.` : '') + '\n'; }
    else if (G.err) o += `\n== DREI-STUFEN-TEST (v68) ==\n${G.err}\n`;
    const M = G.mix || {}; if (M.per) { const N = {hS: 'S&P 500 halten', halb: 'halb Nasdaq / halb S&P halten', s3: 'Drei Stufen (wie v68, ab hier gleicher Zeitraum)', zeit: 'Nasdaq-Anteil nach ZEIT (12 Mon. 100 %, dann −25 Pkt./Jahr)'};
      const P = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte', p00: 'ab 2000'}, st = x => `${f1(x.cagr)} %`;
      o += `-- v69: Nasdaq-Anteil schrittweise abbauen + Wochenkerzen (S&P unter Linie → alles Tagesgeld; Umschichtung ab 10 Punkten Änderung; Steuer wie v67) --\n`
        + Object.keys(P).filter(k => M.per[k]).map(k => { const X = M.per[k]; return `${P[k]} (${X.from}–${X.to}):\n` + Object.keys(N).filter(v => X[v]).map(v => `   ${N[v]}: vor Steuer ${st(X[v].vor)}, nach Steuer ${st(X[v].nach)}, Rückgang ${f1(X[v].vor.dd)} %, ${f1(X[v].vor.swy)} Orders/J.`).join('\n'); }).join('\n')
        + (M.jetzt ? `\nStand jetzt: ${M.jetzt.inv ? 'investiert' : 'Tagesgeld'} · Nasdaq-Anteil nach Zeit ${M.jetzt.zeit} %, nach Teuerung ${M.jetzt.teuer} % (Abstand zum 5-J.-Schnitt ${M.jetzt.z ?? '–'} Std.-Abw.)` : '') + '\n'; }
    else if (M.err) o += `Nasdaq-Anteil-Test: Fehler ${M.err}\n`; }
  { const B = D.bot || {}; if (B.per) { const N = {hold: 'S&P 500 halten', base: 'Basis: raus/rein am Monatsende (10-Monats-Linie)', E50: 'früher rein: Kurs über 50-Tage-Linie', EHL: 'früher rein: 50-Tage-Linie + höheres Tief', EVX: 'früher rein: Angstbarometer VIX fällt nach Ausschlag', EBT: 'früher rein: Breitenschub der Branchen-ETFs', EB49: 'v66: früher rein: Breitenschub über 49 Branchen (ab 1926)'};
      const P = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte', p90: 'ab 1991 (mit VIX)', p00: 'ab 1999 (mit Breitenschub)'};
      o += `\n== BODEN-TEST (v65, früherer Wiedereinstieg, nur Auswertung) ==\nS&P 500 täglich, ${B.src}. Ausstieg für alle gleich: Monatsende unter der 10-Monats-Linie. Früher Einstieg: wer zuerst kommt, Signal oder Basis; fällt der Kurs danach unter das Tief der Ausstiegsphase, sofort wieder raus. 0,1 % je Wechsel, Tagesgeld mit 3-Monats-Zins, ohne Steuern.\n`
        + Object.keys(P).filter(k => B.per[k]).map(k => { const X = B.per[k]; return `-- ${P[k]} (${X.from}–${X.to}) --\n` + Object.keys(N).filter(v => X[v]).map(v => `${N[v]}: ${f1(X[v].cagr)} % p.a., Rückgang ${f1(X[v].dd)} %${v !== 'hold' ? ', ' + f1(X[v].swy) + ' Wechsel/J.' : ''}`).join('\n'); }).join('\n') + '\n'; }
      if (B.bears) { const K = {base: 'Monatsregel', E50: '50-Tage', EB49: 'Breitenschub 49', EBT: 'Breitenschub ETFs'};
        const cell = x => !x ? '–' : !x.raus ? 'nicht ausgestiegen' : `raus ${x.raus} (−${x.raus_v_hoch} % v. Hoch), rein ${x.rein || 'noch nicht'}${x.rein ? ` (+${x.rein_ueber_tief} % über Tief, ${x.tage_nach_tief} Tage nach Tief)` : ''}${x.fehlstarts ? `, ${x.fehlstarts} Fehlstart(s)` : ''}`;
        o += `\n-- v66: Jeder Bärenmarkt einzeln (S&P 500, mindestens −20 %) --\n` + B.bears.map(b => `${b.hoch} → Tief ${b.tief}: −${b.minus} % in ${b.monate} Mon., erholt ${b.erholt || 'noch nicht'}\n` + Object.keys(K).filter(k => b[k]).map(k => `   ${K[k]}: ${cell(b[k])}`).join('\n')).join('\n') + '\n'; }
      if (B.thrusts) o += `-- v66: Alle Breitenschübe (49 Branchen, ab 1926): ${B.thrusts.length} --\n` + B.thrusts.map(t => `${t.tag}: S&P danach ${t.nach_3m > 0 ? '+' : ''}${f1(t.nach_3m)} % in 3 Mon., ${t.nach_12m == null ? '–' : (t.nach_12m > 0 ? '+' : '') + f1(t.nach_12m) + ' %'} in 12 Mon.`).join('\n') + '\n';
      if (B.bear_err) o += `Bärenmarkt-Liste: Fehler ${B.bear_err}\n`;
      if (B.tax) { const PN = {all: 'gesamt', h1: '1. Hälfte', h2: '2. Hälfte', p00: 'ab 1999'}, KN = {hold: 'Halten', base: 'Monatsregel', E50: '50-Tage', EB49: 'Breitenschub'};
        o += `-- v67: NACH STEUER (Welt-ETF thesaurierend, Teilfreistellung 30 %, 1.000 € Freibetrag/Jahr, Verlustverrechnung, Zinsen voll steuerpflichtig, am Ende alles verkauft; ohne Vorabpauschale) --\n`
          + Object.keys(PN).filter(k => B.tax[k]).map(k => PN[k] + ': ' + Object.keys(B.tax[k]).map(st => `${Number(st).toLocaleString('de-DE')} € Start → ` + Object.keys(KN).filter(x => B.tax[k][st][x]).map(x => `${KN[x]} ${f1(B.tax[k][st][x].cagr)} %`).join(', ')).join(' | ')).join('\n') + '\n'; }
      if (B.tax_err) o += `Steuer-Rechnung: Fehler ${B.tax_err}\n`;
    if (!B.per && B.err) o += `\n== BODEN-TEST (v65) ==\n${B.err}\n`; }
  { const MO = D.mom || {}; if (MO.h1 || MO.h2) { const st = x => x ? `${f1(x.cagr)} % p.a., Rückgang ${f1(x.dd)} %${x.opy != null ? `, ${f1(x.opy)} Orders/J.` : ''}` : '–';
      const N = {hold: 'US-Gesamtmarkt halten', m12: `${MO.n12} Branchen, Top 3, monatlich`, m12q: `${MO.n12} Branchen, Top 3, vierteljährlich`, m12a: `${MO.n12} Branchen, Top 3, nur wenn besser als Tagesgeld`, m49: `${MO.n49} Branchen, Top 5, monatlich`, m49a: `${MO.n49} Branchen, Top 5, nur wenn besser als Tagesgeld`, re1: 'v64: Top 3, Tagesgeld-Filter, Wiedereinstieg schon nach 1 guten Monat', re3: 'v64: Top 3, Tagesgeld-Filter, Wiedereinstieg nach 3 guten Monaten', re6: 'v64: Top 3, Tagesgeld-Filter, Wiedereinstieg nach 6 guten Monaten', l1: 'v62: Rückblick 1 Monat', l3: 'v62: Rückblick 3 Monate (ohne letzten)', l6: 'v62: Rückblick 6 Monate (ohne letzten)', l9: 'v62: Rückblick 9 Monate (ohne letzten)', rv12: `v62: UMKEHR ${MO.n12} Branchen – 3 größte Verlierer der letzten 5 Jahre (ohne letztes Jahr), monatlich`, rv12y: `v62: UMKEHR ${MO.n12} Branchen – dasselbe, nur einmal im Jahr`, rv49: `v62: UMKEHR ${MO.n49} Branchen – 5 größte Verlierer`};
      const P = {h1: '1. Hälfte', h2: '2. Hälfte', p00: 'seit 2000'};
      N.holdn = 'v76: US-Gesamtmarkt halten – OHNE Steuer (Altersvorsorgedepot)'; N.m12n = `v76: ${MO.n12} Branchen, Top 3, monatlich – OHNE Steuer`; N.m12an = `v76: ${MO.n12} Branchen, Top 3, nur wenn besser als Tagesgeld – OHNE Steuer`;
      o += `\n== MOMENTUM-TEST (v61, Kenneth-French-Daten inkl. verschwundener Firmen, nur Auswertung) ==\nMonatsende: Branchen mit der besten Rendite der letzten 12 Monate ohne den letzten Monat kaufen, gleich gewichtet; nur ausscheidende Branchen werden verkauft. Wie mit Branchen-ETFs: 0,1 % + 1 € je Order, Steuer jährlich (Teilfreistellung 30 %, 1.000 € frei), am Ende alles verkauft und versteuert – Messlatte ebenso. US-Markt, Renditen mit Dividenden.\n`
        + Object.keys(P).filter(k => MO[k]).map(k => { const X = MO[k]; return `-- ${P[k]} (${X.from}–${X.to}) --\n` + Object.keys(N).filter(v => X[v]).map(v => `${N[v]}: ${st(X[v])}`).join('\n')
          + `\nEinzelaktien-Momentum (oberste 10 %, VOR Kosten und Steuern): ${st(X.stk)} gegen Markt ebenso ${st(X.mkt0)} · Vorsprung weg bei Kosten ab ${f1(X.stk && X.stk.be)} % pro Monat`
          + (X.lst ? `\nv62: Einzelaktien-Verlierer 3–5 Jahre (unterste 10 %, VOR Kosten und Steuern): ${st(X.lst)} · Vorsprung weg bei Kosten ab ${f1(X.lst.be)} % pro Monat` : ''); }).join('\n')
        + (() => { const E = MO.etf; if (!E) return MO.etf_err ? `\nEchte Branchen-ETFs: Fehler ${MO.etf_err}` : ''; const EN = {hold: 'SPY (S&P 500) halten', t3: 'Top 3, Rückblick 12 Monate', t3a: 'Top 3, nur wenn besser als Tagesgeld', t3r1: 'v64: dasselbe, Wiedereinstieg nach 1 gutem Monat', t3r3: 'v64: Wiedereinstieg nach 3 guten Monaten', t3r6: 'v64: Wiedereinstieg nach 6 guten Monaten', t2: 'Top 2, Rückblick 12 Monate', t3l6: 'Top 3, Rückblick 6 Monate', rv: 'UMKEHR: 3 größte Verlierer der letzten 5 Jahre'};
            return `\n-- v62: Gegenprobe mit ECHTEN US-Branchen-ETFs (SPDR, ${E.n} Stück, Kurse ab ${E.from} bis ${E.to}, gleiche Regeln, mit Steuer) --\n` + ['all', 'h1', 'h2'].filter(k => E[k]).map(k => `${k === 'all' ? 'gesamt' : k === 'h1' ? '1. Hälfte' : '2. Hälfte'} (${E[k].from}–${E[k].to}): ` + Object.keys(EN).filter(v => E[k][v]).map(v => `${EN[v]} ${st(E[k][v])}`).join(' | ')).join('\n'); })()
        + `\n10-Jahres-Zeiträume, in denen ${MO.n12} Branchen Top 3 (vor Steuern) den Markt schlug: ${MO.w10 ?? '–'} %\n`; } }
  { const PA = D.pa || {}; if (PA.aus) o += `\n== PRICE-ACTION-TEST: gestrichen (v76) ==\nIn allen Varianten weit hinter dem Halten (Tageskurse −31 bis +5 % p.a. gegen 9 bis 12 % beim Halten, Stundenkurse −88 bis −5 % p.a.; Stand Version 75). Wird nicht mehr berechnet – das spart Laufzeit.\n`;
    if (PA.d || PA.h) { const Y = d => new Date(d * 864e5).getFullYear(), M = d => new Date(d * 864e5).toLocaleDateString('de-DE', {month: '2-digit', year: 'numeric'});
      const st = x => x ? `${f1(x.cagr)} % p.a., Rückgang ${f1(x.dd)} %, ${x.n} Trades (${f1(x.py)}/J.), Treffer ${x.win ?? '–'} %, Ø Gewinn ${f1(x.avgw)} R / Ø Verlust ${f1(x.avgl)} R, Profit-Faktor ${f1(x.pf)}` : '–';
      const N = {T3: 'Ziel 3R', T4: 'Ziel 4R', TC: 'ohne Ziel (nur Stopp/Trendbruch)', T3s25: 'Ziel 3R, Stopp-Verluste +0,25 R', T3s50: 'Ziel 3R, Stopp-Verluste +0,5 R', T3x10: 'Ziel 3R, ohne die 10 % erfolgreichsten Aktien'};
      const blk = (T, l, fm) => T ? `-- ${l}: ${T.n} Aktien, ${fm(T.from)}–${fm(T.to)}, Teilung ${fm(T.mid)} --\nAll-World halten: 1. Hälfte ${T.hold.h1 ? f1(T.hold.h1.cagr) + ' % p.a. (Rückgang ' + f1(T.hold.h1.dd) + ' %)' : '–'} | 2. Hälfte ${T.hold.h2 ? f1(T.hold.h2.cagr) + ' % p.a. (Rückgang ' + f1(T.hold.h2.dd) + ' %)' : '–'}\n`
        + Object.keys(N).filter(k => T[k]).map(k => `${N[k]}: 1. Hälfte ${st(T[k].h1)} | 2. Hälfte ${st(T[k].h2)} | Steuer gesamt ${T[k].tax} €`).join('\n') + '\n' : `-- ${l}: keine Daten --\n`;
      o += `\n== PRICE-ACTION-TEST (v60, nur Auswertung) ==\nTrend = steigende Hochs und Tiefs (Umkehrpunkte 3 Kerzen), Kauf beim Rücksetzer in die Mitte einer Fair Value Gap, Stopp unter der mittleren Kerze, raus bei Ziel, Stopp oder Schluss unter dem letzten Tief. Ein Topf: 1 % Risiko je Trade, max. 10 Positionen, 1 € + 0,1 % je Order, Steuer jährlich, freies Geld mit Zins. Profit-Faktor in Euro.\n`
        + blk(PA.d, 'Tageskurse', Y) + blk(PA.h, 'Stundenkurse', M); } }
  o += '\nJe Aktie, neue Zone (Kauf Eintritt | Kauf Verlassen | Kauf Trend | Verkauf Eintritt | Verkauf Verlassen | Verkauf Trend): Signale, Ø gegen All-World nach 1 J. / 3 J. in %-Pkt.\n';
  const agg = L => { const a = (L || []).filter(e => e[2] != null), b = (L || []).filter(e => e[4] != null), m = (x, i) => x.length ? f1(x.reduce((s, e) => s + e[i], 0) / x.length) : '–'; return `${(L || []).length}× ${m(a, 2)}/${m(b, 4)}`; };
  A.filter(r => r.f && r.f.zt).forEach(r => { const z = r.f.zt; o += `${r.n} | ${r.sym} | ${agg(z.nb)} | ${agg(z.nbx)} | ${agg(z.nbt)} | ${agg(z.ns)} | ${agg(z.nsx)} | ${agg(z.nst)}\n`; });
  return o; }
function rep4(){ let o = `\n== DATEN & FEHLER ==\nWerte geladen: ${D.rows.length} · mit Bewertung: ${D.nval} · Laufzeit ${D.secs} s\nMesslatte: ${D.bmsrc} · Zins: ${D.rfsrc} · Inflation: ${D.inflsrc}\nWunschliste: ${(D.wish || []).join(' · ') || '–'}\n`;
  const bad = (D.log || []).filter(x => !/: ok \(|Strategie .*fertig/.test(x)); o += `\nProtokoll (ohne erfolgreiche Werte), ${bad.length} Zeilen:\n` + bad.join('\n') + '\n';
  const old = D.rows.filter(r => r.d < Math.floor(new Date(D.updated) / 864e5) - 6); if (old.length) o += '\nKurse älter als 6 Tage: ' + old.map(r => `${r.sym} (${dstr(r.d)})`).join(', ') + '\n';
  return o; }
// v87: alle Werte der Strategieseite (wie in den Tabellen, mit dem eingestellten Zeitraum, Startkapital und Sparplan) – zum Nachprüfen
function tabText(){ const f = v => v == null || !isFinite(v) ? '–' : (Math.round(v * 10) / 10).toLocaleString('de-DE'), e0 = v => v == null ? '–' : Math.round(v).toLocaleString('de-DE') + ' €';
  let o = `\n== STRATEGIESEITE: TABELLENWERTE (v87) – Zeitraum ab ${AST()}, Startkapital ${e0(CAP())}, Sparplan ${e0(SPR())}/Monat ==\n`;
  const blk = (t, X) => { o += `-- ${t} --\nPlatz | Strategie | Endwert | Rendite | Ø pro Jahr | größter Rückgang (Hoch → Tief) | Vorsprung | 5-J. vorn | Note\n`;
    X.M.forEach(r => o += `Messlatte | ${r.nm} | ${e0(r.end)} | ${f(r.ret)} % | ${f(r.pa)} % | ${f(r.mdd)} % (${ddTxt(r)}) | ${r.k === 'allw' ? '–' : f(r.diff) + ' Pkt.'} | – | –\n`);
    X.R.forEach(r => o += `${r.i + 1} | ${r.nm} | ${e0(r.end)} | ${f(r.ret)} % | ${f(r.pa)} % | ${f(r.mdd)} % (${ddTxt(r)}) | ${f(r.diff)} Pkt. | ${r.p5 == null ? '–' : Math.round(r.p5) + ' %'} | ${r.note ?? '–'}\n`); };
  try { blk('Langfristig investieren (nach Steuern)', rowsX('lt')); } catch (e) { o += `Langfrist: ${e}\n`; }
  try { blk('Altersvorsorgedepot (ohne Steuer, ohne Hebel)', rowsX('av')); } catch (e) { o += `Altersvorsorge: ${e}\n`; }
  try { const T = tradeX(); o += `-- Trading (ohne Steuern) --\nRegel | Ø pro Jahr | größter Rückgang (Hoch → Tief) | Trades/J. | Ergebnis | Kurve\n`; [...T.M, ...T.R].forEach(r => o += `${r.mess ? 'Messlatte: ' : ''}${r.nm} | ${f(r.ret)} % | ${r.dd == null ? '–' : '−' + f(r.dd) + ' %'} (${ddTxt(r)}) | ${f(r.py)} | ${r.mess ? '–' : r.ok ? 'bestanden' : 'durchgefallen'} | ${TRC(r.k) ? 'ja' : 'nein'}\n`); } catch (e) { o += `Trading: ${e}\n`; }
  try { const X = D.lstr; if (X && X.s) { o += `-- Langzeit-Check (vor Steuern, USA ab ${String(X.from).slice(0, 4)}, Nasdaq echt ab ${String(X.nq_from || '').slice(0, 4)}) --\nStrategie | Ø pro Jahr | größter Rückgang (Hoch → Tief) | 10-J.-Fenster vorn\n`;
      Object.keys(X.s).forEach(k => { const L = X.s[k], c = L.c.map(([y, m, v]) => [Math.round(Date.UTC(y, m - 1, 1) / 864e5), v]), mi = mddInfo(c); o += `${k === 'allw' ? 'S&P 500 halten' : k === 'holdnq' ? 'Nasdaq 100 halten' : PS[k] || k} | ${f(L.cagr)} % | ${f(mi.mdd)} % (${mY(mi.hi)} → ${mY(mi.lo)}) | ${L.w10 && L.w10[1] ? Math.round(L.w10[0] / L.w10[1] * 100) + ' %' : '–'}\n`; }); } } catch (e) { o += `Langzeit-Check: ${e}\n`; }
  try { const X = D.lstr; if (X && X.s) { const KN = [...new Set(Object.values(X.s).flatMap(L => Object.keys(L.kr || {})))]; if (KN.length) { o += `-- v89: Krisen einzeln (Langzeit-Check, vor Steuern): Ergebnis vom Markthoch bis zum Markttief / tiefster Stand in der Zeit · S&P-Daten, Nasdaq echt ab 1985 --\nStrategie | ${KN.join(' | ')}\n`;
      Object.keys(X.s).forEach(k => { const L = X.s[k]; o += `${k === 'allw' ? 'S&P 500 halten' : k === 'holdnq' ? 'Nasdaq 100 halten' : PS[k] || k} | ${KN.map(c => L.kr && L.kr[c] ? `${f(L.kr[c][0])} % / ${f(L.kr[c][1])} %` : '–').join(' | ')}\n`; }); } } } catch (e) { o += `Krisen: ${e}\n`; }
  return o; }
async function report(n){ let o = repHead(n);
  if (n === 1 || n === 5) o += rep1(); if (n === 2 || n === 5) o += await rep2(); if (n === 3 || n === 5) { try { await strLoad(); o += tabText(); } catch (e) { o += `\n(Tabellenwerte: ${e})\n`; } o += rep3(); } if (n === 4 || n === 5) o += rep4(); if (n === 5) o += ltText(true);
  const d = new Date(), p2 = x => String(x).padStart(2, '0'), name = `aktien-paket-${n}-${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}-${p2(d.getHours())}-${p2(d.getMinutes())}.txt`;
  const b = new Blob([o], {type: 'text/plain;charset=utf-8'}), a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 2000); }
function moreHtml(){ const edit = D.repo ? `https://github.com/${D.repo}/edit/main/wunsch.txt` : '', fails = (D.log || []).filter(x => !/: ok|fertig/.test(x)).slice(-20);
  return `${window.OPS_HTML ? OPS_HTML() : ''}<h2>Bericht für Claude</h2>${SHOT_BTN()}<div class="card">${PK.map(([n, t, d]) => `<div class="pk" data-pk="${n}"><span class="n">${n}</span><span><b>Paket ${n}: ${t}</b><small>${d}</small></span></div>`).join('')}<p class="note">Tippen speichert eine Textdatei. Schick mir das Paket, nach dem ich frage.</p></div>
    <h2>Meine Daten</h2><div class="card"><p class="note" style="margin-top:0">Deine Positionen liegen nur auf deinen Geräten – Handy und PC gleichen sie über den verschlüsselten Abgleich ab (gilt für alle drei Apps). Zusätzlich kannst du sie ab und zu als Datei sichern, z. B. in Google Drive – damit kommst du auch auf einem neuen Handy wieder an sie heran.</p>
      <div class="btnrow"><button class="chip on" data-bk="save">Sichern</button><button class="chip" data-bk="load">Wiederherstellen</button></div><p class="note">Dateien von Scalable und Trade Republic liest du jetzt im Reiter „Depot“ ganz unten ein.</p>
      <input type="file" id="fBk" accept=".json,application/json" hidden>
      <p class="note">Scalable: im Browser unter Transaktionen „Export CSV“. Die Datei wird nur hier im Browser gelesen. Bereits übernommene Trades werden beim nächsten Einlesen erkannt und nicht doppelt gezählt.</p></div>
    <h2>Wert fehlt?</h2><div class="card"><p class="note" style="margin:0">Trag die ISIN, WKN oder das Kürzel in die Datei <b>wunsch.txt</b> im Repo ein (eine Zeile je Wert). Ab dem nächsten Lauf steht er unter „Wunschliste“.${edit ? ` <a href="${edit}" target="_blank" rel="noopener">wunsch.txt bearbeiten ↗</a>` : ''}</p>${D.wish && D.wish.length ? `<p class="note">Letzter Lauf: ${D.wish.map(esc).join(' · ')}</p>` : ''}</div>
    <h2>So wird gerechnet</h2><div class="card note" style="margin-top:0">Kurse: Yahoo Finance (Ersatz Stooq), in Euro, dividendenbereinigt. Messlatte All-World: ${esc(D.bmsrc)} (verkettet). Bargeld/Tagesgeld: ${esc(D.rfsrc)}. Inflation: ${esc(D.inflsrc)}.<br>Steuer: Abgeltungsteuer ${String(D.tax.rate * 100).replace('.', ',')} %, Sparerpauschbetrag ${D.tax.free} €, Verlustvortrag, ETFs mit 30 % Teilfreistellung, offene Gewinne am Ende so gerechnet, als würde heute verkauft. Gebühr ${D.tax.fee * 100} % je Trade. Gold- und Rohstoff-ETCs vereinfacht wie Aktien besteuert. Signale zum Tagesschluss.<br>Keine Anlageberatung.</div>
    ${fails.length ? `<details class="card"><summary>Datenprobleme im letzten Lauf (${fails.length})</summary><p class="note">${fails.map(esc).join('<br>')}</p></details>` : ''}
    <footer>Aktien · Version __VER__</footer>`; }
// ---------- Detail: Strategie
async function openStrat(k){ await strLoad(); const ov = $('ov'), m = STR[k] && STR[k].max, cA = curveA(k), bA = curveA('allw'); if (!m || cA.length < 2) return; const s = {net: cA[cA.length - 1][1], s: cA[0][0], mdd: mddOf(cA), trades: m.trades || 0, y: m.y || 1}, B = bA.length ? {net: bA[bA.length - 1][1], mdd: mddOf(bA)} : null; clearCharts(); ov.classList.add('open'); document.body.style.overflow = 'hidden'; ov.dataset.k = 'st:' + k;
  const endF = 1, vs = B ? (s.net / B.net - 1) * 100 : null, ro = (m && m.roll) || [0, 0];
  const nm = x => (D.names && D.names[x]) || x;
  ov.innerHTML = `<div class="otop"><button class="ibtn" data-close="1">‹</button><div class="t"><b>${esc(PS[k])}</b><small>Depot-Strategie · Start 10.000 €</small></div></div><div class="wrap">
    <div class="card"><div class="big">${eur(s.net * endF)}</div><div class="sub">${k !== 'allw' ? `<b class="${cls(vs)}">${pc1(vs)}</b> <span class="mut">gegen All-World</span> · ` : ''}<span class="mut">seit ${dstr(s.s)}${real ? ' · nach Inflation' : ''}</span></div>
      <div class="chart" id="sc"></div><div class="tstrip" id="scs">${HINT()}</div><div class="legend"><span><i style="background:var(--acc)"></i>${esc(PS[k])}</span>${k !== 'allw' ? `<span><i style="background:${GREY}"></i>All-World</span>` : ''}<span><i style="background:${GREY};opacity:.5"></i>Tagesgeld</span></div>
      ${dateCtl()}<div class="ctl">${realSeg()}</div></div>
    <div class="grid"><div class="kv"><small>größter Rückgang</small><b>${pc(s.mdd)}</b></div><div class="kv"><small>All-World: größter Rückgang</small><b>${pc(B ? B.mdd : null)}</b></div>
      <div class="kv"><small>Trades pro Jahr</small><b>${(s.trades / Math.max(0.5, s.y)).toLocaleString('de-DE', {maximumFractionDigits: 1})}</b></div><div class="kv"><small>Jahresfenster vorn (seit ${m ? new Date(m.s * 864e5).getFullYear() : ''})</small><b>${ro[1] ? Math.round(ro[0] / ro[1] * 100) + ' %' : '–'}</b></div></div>
    ${balHtml(k)}
    <h2>So funktioniert sie</h2><div class="card note" style="font-size:14px;color:var(--txt)">${D.prules[k].map(esc).join('<br>')}</div>
    ${m && m.hold && Object.keys(m.hold).length ? `<h2>Aktuell im Depot</h2><div class="card">${Object.entries(m.hold).sort((a, b) => b[1] - a[1]).map(([x, w]) => `<div class="hold"><span>${esc(nm(x))}</span><b class="v">${Math.round(w * 100)} %</b><span class="bar"><em style="width:${Math.round(w * 100)}%"></em></span></div>`).join('')}<p class="note">Stand heute, aus dem Lauf über den ganzen Zeitraum.</p></div>` : ''}
    ${m && m.tl && m.tl.length ? `<h2>Letzte Trades</h2><div class="card tw"><table><tr><th>Datum</th><th>Wert</th><th></th><th class="v">Betrag</th><th class="v">Ergebnis</th></tr>${m.tl.slice().reverse().slice(0, 40).map(([d, x, b, a, px, r]) => `<tr><td>${dstr(d)}</td><td>${esc(nm(x))}</td><td class="${b ? 'up' : 'dn'}">${b ? 'Kauf' : 'Verkauf'}</td><td class="v">${eur(a)}</td><td class="v ${cls(r)}">${r == null ? '–' : pc(r)}</td></tr>`).join('')}</table></div>` : ''}
    <p class="note">Nach Steuern und Gebühren, Bargeld mit EZB-Zins. Keine Anlageberatung.</p></div>`;
  lineChart($('sc'), [{col: ACC(), nm: PS[k], d: cA}].concat(k !== 'allw' ? [{col: GREY, nm: 'All-World', d: bA, w: 1.5}] : []).concat([{col: GREY, nm: 'Tagesgeld', d: curveA('cash'), w: 1, dash: 1}]), {strip: $('scs')}); }
// ---------- Detail: einzelner Wert
const VPER = [['w1', '1W', 7], ['m1', '1M', 30], ['m6', '6M', 182], ['1', '1J', 365], ['5', '5J', 1826], ['max', 'Max', 99999]];
let vper = store('vper') || '1', vmode = store('vmode') || 'line', VAL = null; if (!VPER.some(x => x[0] === vper)) vper = '1';
// v34: Intervall – Abstand der Punkte bzw. Länge einer Kerze; „auto“ passt sich dem Zeitraum an (bis 1 Jahr Tag, darüber Woche)
// v73: kurze Kerzen (1 Min bis 4 Std) – gleiche Auswahl wie in der Krypto-App; nur Kurs, ohne Zonen und Signale
const VINTS = [['auto', 'Automatisch'], ['i1', '1 Min'], ['i5', '5 Min'], ['i15', '15 Min'], ['i30', '30 Min'], ['i60', '1 Std'], ['i240', '4 Std'], ['d', 'Tag'], ['w', 'Woche'], ['m', 'Monat']], VINT = () => store('vint') || 'auto', VINTL = Object.fromEntries(VINTS.slice(1));
const ICACHE = {}, ISRC = {i1: ['1m', 60], i5: ['5m', 300], i15: ['5m', 900], i30: ['5m', 1800], i60: ['1h', 3600], i240: ['1h', 14400]};
function iResample(rows, sec){ const out = []; let s0 = null, prev = null, cur = null, key = null;
  for (const r of rows) { if (prev == null || r[0] - prev > 3 * 3600) s0 = r[0]; prev = r[0]; const k = s0 + Math.floor((r[0] - s0) / sec) * sec;
    if (k !== key) { if (cur) out.push(cur); key = k; cur = [k, r[1], r[2], r[3], r[4], r[5] || 0]; } else { cur[2] = Math.max(cur[2], r[2]); cur[3] = Math.min(cur[3], r[3]); cur[4] = r[4]; cur[5] += r[5] || 0; } }
  if (cur) out.push(cur); return out; }
// v74: Archiv-Monat (5-Minuten-Kerzen) aus dem Zweig „kurse“ – einmal geladen, bleibt er auf dem Gerät (IndexedDB)
const ARC_DB = () => new Promise((ok, no) => { try { const r = indexedDB.open('kursarchiv', 1); r.onupgradeneeded = () => r.result.createObjectStore('m'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); } catch (e) { no(e); } });
async function arcMonth(sym, y, m){ const key = `a5m/${sym}/${y}/${sym}-${y}-${String(m).padStart(2, '0')}`; let db = null, txt = null;
  try { db = await ARC_DB(); txt = await new Promise(ok => { const q = db.transaction('m').objectStore('m').get(key); q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null); }); } catch (e) {}
  if (!txt) { const own = location.hostname.split('.')[0], repo = location.pathname.split('/').filter(Boolean)[0] || 'Aktien-Dashboard';
    try { const r = await fetch(`https://raw.githubusercontent.com/${own}/${repo}/kurse/${key}.csv.gz`); if (!r.ok) return null;   // fehlt (noch) – nicht merken, das Archiv wächst
      txt = await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text(); try { db && db.transaction('m', 'readwrite').objectStore('m').put(txt, key); } catch (e) {} } catch (e) { return null; } }
  return txt.trim().split('\n').slice(1).map(l => l.split(',').map(Number)).filter(a => a.length >= 6 && a[4] > 0); }
async function intraChart(el, id, iv, line){ const L = window.LightweightCharts; if (!L || !el) return; const src = ISRC[iv]; if (!src) return;
  el.innerHTML = '<p class="note" style="padding:24px 12px">Lade kurze Kerzen …</p>';
  if (!(id in ICACHE)) { try { const r = await fetch('data/i/' + id + '.json?v=' + encodeURIComponent(D.updated || '')); ICACHE[id] = r.ok ? await r.json() : null; } catch (e) { ICACHE[id] = null; } }
  if (!el.isConnected) return; const J = ICACHE[id], rows = J && J[src[0]];
  if (!rows || !rows.length) { el.innerHTML = '<p class="note" style="padding:24px 12px">Für diesen Wert gibt es noch keine kurzen Kerzen. Sie kommen mit dem nächsten Lauf – bei manchen Börsen liefert die kostenlose Quelle keine.</p>'; return; }
  const bars = src[1] === (src[0] === '1m' ? 60 : src[0] === '5m' ? 300 : 3600) ? rows : iResample(rows, src[1]), off = t => -new Date(t * 1000).getTimezoneOffset() * 60;
  el.innerHTML = ''; const cs = getComputedStyle(document.documentElement), up = cs.getPropertyValue('--up').trim(), dn = cs.getPropertyValue('--dn').trim(), o = chartOpts();
  const chh = L.createChart(el, Object.assign(o, {timeScale: Object.assign({}, o.timeScale || {}, {timeVisible: true, secondsVisible: false})})); charts.push(chh);
  const ser = line ? chh.addLineSeries({color: ACC(), lineWidth: 2, priceLineVisible: false}) : chh.addCandlestickSeries({upColor: up, downColor: dn, borderUpColor: up, borderDownColor: dn, wickUpColor: up, wickDownColor: dn, priceLineVisible: false});
  const toD = B => B.map(b => line ? {time: b[0] + off(b[0]), value: b[4]} : {time: b[0] + off(b[0]), open: b[1], high: b[2], low: b[3], close: b[4]});
  ser.setData(toD(bars));
  // v74: beim Zurückschieben ältere Monate aus dem Kursarchiv nachladen (US-Werte, 5-Minuten-Kerzen ab 2016), danach auf dem Gerät gespeichert
  const row = (D.rows || []).find(x => x.id === id), sym = row && row.sym;
  if (sym && !/[.^=]/.test(sym) && iv !== 'i1') { let base = rows.slice(), cur = bars, busy = false, done = false, ym = null, miss = 0;
    { const d = new Date(base[0][0] * 1000); ym = [d.getUTCFullYear(), d.getUTCMonth()]; }
    const more = async () => { if (busy || done || !el.isConnected) return; busy = true; tag.textContent = `${VINTL[iv]} · lädt ältere Kerzen …`;
      try { let got = null;
        while (!got && miss < 3) { ym = ym[1] === 0 ? [ym[0] - 1, 11] : [ym[0], ym[1] - 1]; if (ym[0] < 2016) { done = true; break; }
          got = await arcMonth(sym, ym[0], ym[1] + 1); if (!got) miss++; }
        if (!got) { done = true; tag.textContent = `${VINTL[iv]} · keine älteren Kerzen im Kursarchiv`; return; } miss = 0;
        const k = (J && J.k) || 1, t0 = base[0][0], add = got.filter(r => r[0] < t0).map(r => [r[0], r[1] * k, r[2] * k, r[3] * k, r[4] * k, r[5]]);
        const addR = src[0] === '1h' ? iResample(add, 3600) : add; if (!addR.length) { busy = false; return more(); }
        const ts = chh.timeScale(), lr = ts.getVisibleLogicalRange(); base = addR.concat(base); const nb = iResample(base, src[1]), shift = nb.length - cur.length; cur = nb; ser.setData(toD(cur));
        if (lr) ts.setVisibleLogicalRange({from: lr.from + shift, to: lr.to + shift});
        tag.textContent = `${VINTL[iv]} · nur Kurs · ab ${new Date(cur[0][0] * 1000).toLocaleDateString('de-DE', {month: '2-digit', year: 'numeric'})} (Archiv)`; }
      catch (e) { done = true; } finally { busy = false; } };
    chh.timeScale().subscribeVisibleLogicalRangeChange(r => { if (r && r.from < 15) more(); }); }
  try { chh.applyOptions({localization: {locale: 'de-DE', priceFormatter: v => eurAx(v)}}); const n = bars.length; chh.timeScale().setVisibleLogicalRange({from: Math.max(0, n - 120), to: n + 3}); } catch (e) {}
  const lt = new Date(rows[rows.length - 1][0] * 1000), tag = document.createElement('div'); tag.className = 'note'; tag.style.cssText = 'position:absolute;left:8px;top:4px;z-index:3;margin:0;font-size:11px;pointer-events:none';
  tag.textContent = `${VINTL[iv]} · nur Kurs · Stand ${lt.toLocaleString('de-DE', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'})}`; if (getComputedStyle(el).position === 'static') el.style.position = 'relative'; el.appendChild(tag); }
const vintEff = days => { const v = VINT(); return v !== 'auto' ? v : days <= 200 ? 'd' : days <= 1100 ? 'w' : 'm'; };   // v35: automatisch etwa 50–150 Kerzen bzw. Punkte im Bild
document.addEventListener('click', e => { const b = e.target.closest('[data-vint]'); if (!b) return; store('vint', b.dataset.vint); window.__VWO = null; reopen(); });
// v49: drei gestaffelte Kauf- und Verkaufs-Limits je Aktie, zum Einstellen als Limit-Order (z. B. bei Trade Republic)
// v53: Zonen-Test je Aktie – so hätten Kauf- und Verkaufszone früher getroffen (neue und alte Methode)
function ztHtml(r){ const z = (r.f || {}).zt; if (!z) return ''; const S = (L, i) => { const a = (L || []).filter(e => e[i] != null); return a.length ? a.reduce((s, e) => s + e[i], 0) / a.length : null; };
  const W = (L, i, buy) => { const a = (L || []).filter(e => e[i] != null); return a.length ? Math.round(a.filter(e => (e[i] > 0) === buy).length / a.length * 100) : null; };
  const pp = v => v == null ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toLocaleString('de-DE', {maximumFractionDigits: 0});
  const row = (k, l, buy) => { const L = z[k] || []; const x1 = S(L, 2), x3 = S(L, 4), w = W(L, 2, buy); return `<tr><td>${l}</td><td class="v">${L.length}</td><td class="v ${x1 == null ? '' : (x1 > 0) === buy ? 'up' : 'dn'}">${pp(x1)}</td><td class="v ${x3 == null ? '' : (x3 > 0) === buy ? 'up' : 'dn'}">${pp(x3)}</td><td class="v">${w == null ? '–' : w + ' %'}</td></tr>`; };
  return `<h2>Zonen-Test</h2><div class="card"><div class="tw"><table class="tbl" style="font-size:12.5px"><tr><th>Signal</th><th class="v">Anzahl</th><th class="v">1 J. gg. Welt</th><th class="v">3 J. gg. Welt</th><th class="v">Treffer</th></tr>
    ${row('nb', 'Kauf beim Eintritt', true)}${row('nbx', 'Kauf beim Verlassen', true)}${row('nbt', 'Kauf mit Trend', true)}${row('ns', 'Verkauf beim Eintritt', false)}${row('nsx', 'Verkauf beim Verlassen', false)}${row('nst', 'Verkauf mit Trend', false)}</table></div>
    <p class="note">So hätten die Zonen in der Vergangenheit getroffen – Zone jeweils so, wie sie an dem Tag berechnet war. Eintritt = Kurs läuft in die Zone · Verlassen = er verlässt sie wieder · Trend = er kreuzt danach die 200-Tage-Linie. „gg. Welt“ = Rendite danach minus All-World im selben Zeitraum, in %-Punkten. Treffer: Kauf schlug danach den All-World bzw. Aktie lief nach dem Verkaufssignal schlechter. Wenige Eintritte = wenig aussagekräftig.</p></div>`; }
function lim3Html(r){ const f = r.f || {}, B = f.lb || [], S = f.ls || []; if (!B.length && !S.length) return '';
  const k = 'lim_' + r.id; let old = null; try { old = JSON.parse(store(k) || 'null'); } catch (e) {}
  const cur = {b: B.map(x => x[0]), s: S.map(x => x[0]), d: new Date().toLocaleDateString('de-DE')}; if (!old) { store(k, JSON.stringify(cur)); old = cur; }
  let mv = 0; ['b', 's'].forEach(q => (cur[q] || []).forEach((v, i) => { const o = (old[q] || [])[i]; if (o > 0 && v > 0) mv = Math.max(mv, Math.abs(v / o - 1) * 100); }));
  const pf = v => v.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const row = (x, i, buy) => { const d = (x[0] / r.p - 1) * 100, hit = buy ? r.p <= x[0] : r.p >= x[0];
    return `<tr><td>${buy ? 'Kauf' : 'Verkauf'} ${i + 1}</td><td class="v"><b class="${buy ? 'up' : 'dn'}">${eur(x[0])}</b></td><td class="v">${hit ? '<b>erreicht</b>' : pc1(d)}</td><td class="v mut">${x[2] ? x[1] + ' von ' + x[2] + ' J.' : '–'}</td><td class="v"><button class="chip sm" data-limcp="${pf(x[0])}">Kopieren</button></td></tr>`; };
  const gtx = f.kuv ? '' : f.gok ? `Wachstum eingerechnet: Gewinn je Aktie zuletzt ${f.g3 >= 0 ? '+' : ''}${(f.g3 ?? 0).toLocaleString('de-DE')} % pro Jahr (3 Jahre); jüngere Jahre zählen stärker.${f.lo0 ? ' Nach der alten Methode (nur eigenes KGV) läge die Kaufzone bei ' + eur(f.lo0) + (f.hi0 ? ', teuer ab ' + eur(f.hi0) : '') + '.' : ''}` : '<span class="susp">Wachstum unsicher</span> Zone nach der bisherigen Methode (nur eigenes KGV der letzten 10 Jahre).';
  return `<h2>Limits zum Einstellen</h2><div class="card">${mv > 3 ? `<p class="note" style="margin:0 0 8px"><span class="warn" style="color:#fbbf24;font-weight:700">⚠ Limits verschoben:</span> seit ${esc(old.d || '')} um bis zu ${Math.round(mv)} % – eingestellte Orders anpassen. <button class="chip sm" data-limok="${esc(r.id)}">Angepasst</button></p>` : ''}
    <div class="tw"><table class="tbl" style="font-size:12.5px"><tr><th>Stufe</th><th class="v">Limit</th><th class="v">Abstand</th><th class="v">früher erreicht</th><th></th></tr>${B.map((x, i) => row(x, i, true)).join('')}${S.map((x, i) => row(x, i, false)).join('')}</table></div>
    <p class="note">Kauf 1 liegt an der Kaufzone, Kauf 2 und 3 tiefer darin – je tiefer der Kurs fällt, desto mehr Orders werden ausgeführt. Verkauf 1 liegt an der Verkaufszone, Verkauf 2 und 3 darüber – <b>Verkaufs-Limits vorerst nur zur Info</b>: im Zonen-Test liefen Aktien nach dem Eintritt in die Verkaufszone meist noch besser als der All-World. „Früher erreicht“ = in wie vielen der letzten Jahre der Kurs mindestens einmal so tief (bzw. hoch) im Verhältnis zur damaligen Zone stand. Die Limits wandern mit dem Gewinn – nach jedem Lauf neu berechnet. ${gtx} Keine Anlageberatung.</p></div>`; }
document.addEventListener('click', e => { const c = e.target.closest && e.target.closest('[data-limcp]'); if (c) { const v = c.dataset.limcp; try { const pr = navigator.clipboard && navigator.clipboard.writeText(v); if (pr && pr.catch) pr.catch(() => {}); } catch (x) {} c.textContent = 'Kopiert ✓'; setTimeout(() => { c.textContent = 'Kopieren'; }, 1500); return; }
  const o = e.target.closest && e.target.closest('[data-limok]'); if (o) { const r = D.rows.find(x => x.id === o.dataset.limok); if (r && r.f) { store('lim_' + r.id, JSON.stringify({b: (r.f.lb || []).map(x => x[0]), s: (r.f.ls || []).map(x => x[0]), d: new Date().toLocaleDateString('de-DE')})); const y = window.scrollY; try { reopen(); } catch (x) { render(); } window.scrollTo(0, y); } } });
function fundHtml(r){ const f = r.f; if (!f) return `<div class="card note">Für diesen Wert gibt es keine kostenlosen Bewertungszahlen${r.art === 'A' ? ' (z. B. ADRs, deren Gewinne in anderer Währung berichtet werden)' : ''}.</div>`;
  const pos = f.pct == null ? null : Math.max(0, Math.min(100, f.pct)), zone = f.lo && r.p <= f.lo, dear = f.hi && r.p >= f.hi, dist = f.lo ? (f.lo / r.p - 1) * 100 : null, cur = f.cur || '';
  const ok = v => v == null ? '<span class="mut">unbekannt</span>' : v ? '<b class="up">✓</b>' : '<b class="dn">✗</b>', big = v => v == null ? '–' : Math.abs(v) >= 1e9 ? (v / 1e9).toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' Mrd.' : Math.abs(v) >= 1e6 ? (v / 1e6).toLocaleString('de-DE', {maximumFractionDigits: 0}) + ' Mio.' : v.toLocaleString('de-DE');
  return `<h2>Bewertung</h2><div class="card"><div class="ctl"><b>${r.susp ? '<span class="pill" style="font-size:13px">Handel ausgesetzt</span>' : zone ? '<span class="pill z" style="font-size:13px">In der Kaufzone</span>' : dear ? '<span class="pill r" style="font-size:13px">Teuer</span>' : '<span class="pill" style="font-size:13px">Normal bewertet</span>'}</b><small class="mut">Quelle: ${esc(f.src)}${f.note ? ' · ' + esc(f.note) : ''}</small></div>
    ${r.susp ? `<p class="note" style="margin:10px 0 0"><span class="susp">ausgesetzt</span> Für diesen Wert kommt kein aktueller Kurs mehr${r.lastd ? ' (letzter vom ' + esc(r.lastd) + ')' : ''}. Kaufzone und Abstand beziehen sich auf den letzten Kurs vor der Aussetzung – kaufen oder verkaufen kannst du ihn gerade wahrscheinlich nicht.</p>` : ''}
    ${f.kuv ? '<p class="note" style="margin:10px 0 0"><span class="warn" style="color:#fbbf24;font-weight:700">⚠ Achtung, kein Gewinn:</span> Die Firma macht Verlust, ein KGV gibt es nicht. Bewertet wird deshalb nach dem Kurs-Umsatz-Verhältnis (KUV) – ungenauer, weil Umsatz noch kein Gewinn ist.</p>' : ''}
    <div class="grid" style="margin-top:12px"><div class="kv"><small>${f.kuv ? 'KUV heute' : 'KGV heute'}</small><b>${f.kuv ? (f.ps == null ? '–' : f.ps.toLocaleString('de-DE')) : f.pe == null ? (f.ni != null && f.ni <= 0 ? '<span class="mut" style="font-size:13px">Verlust – kein KGV</span>' : '–') : f.pe.toLocaleString('de-DE')}</b></div><div class="kv"><small>Kaufzone bis</small><b class="up">${f.lo ? eur(f.lo) : '–'}</b></div>
      <div class="kv"><small>Abstand zur Kaufzone</small><b class="${zone ? 'up' : ''}">${zone ? 'erreicht' : dist == null ? '–' : pc1(dist)}</b>${r.susp && dist != null ? `<small class="mut" style="display:block;margin-top:2px">vom letzten Kurs vor der Aussetzung${r.lastd ? ' (' + esc(r.lastd) + ')' : ''}</small>` : ''}</div><div class="kv"><small>Teuer ab</small><b class="dn">${f.hi ? eur(f.hi) : '–'}</b></div></div>${f.prov && (f.lo || f.hi) ? '<p class="note"><span class="susp">vorläufig</span> Kurze Historie: Die kostenlose Quelle liefert bei dieser Aktie erst gut 3 Jahre Gewinne. Die Zone ist deshalb wackliger und wird mit jedem Jahr genauer (die App speichert die Jahre mit).</p>' : ''}${!f.lo && !f.hi && f.wild ? '<p class="note">Keine Kauf-/Verkaufszone: Der Gewinn dieser Firma schwankt so stark, dass das KGV der Vergangenheit kein ehrlicher Maßstab ist (teuerste und günstigste Zeiten liegen mehr als Faktor 5 auseinander).</p>' : ''}${!f.lo && !f.hi && !f.wild ? '<p class="note">Keine Kauf-/Verkaufszone: Dafür braucht es mindestens 5 Jahre KGV-Historie (bei Aktien außerhalb der USA vorläufig gut 2½ Jahre) – die kostenlose Quelle liefert bei dieser Aktie weniger.</p>' : ''}
    ${pos != null ? `<div class="zbar"><i style="left:${pos}%"></i></div><div class="ctl note"><span>günstig</span><span>${f.kuv ? 'KUV' : 'KGV'} billiger als in ${100 - pos} % der letzten 10 Jahre</span><span>teuer</span></div>` : ''}
    ${f.kuv ? `<p class="note">Kaufzone = Kurs, bei dem das KUV (Kurs ÷ Umsatz je Aktie) so niedrig ist wie in den günstigsten 20 % der letzten 10 Jahre${f.pslo ? ' (KUV ' + f.pslo.toLocaleString('de-DE') + ')' : ''}; teuer = teuerste 20 %${f.pshi ? ' (KUV ' + f.pshi.toLocaleString('de-DE') + ')' : ''}. Ein bereinigter Gewinn steht in den kostenlosen Quellen nicht zur Verfügung.</p>` : ''}
    <p class="note"${f.kuv ? ' style="display:none"' : ''}>Kaufzone = Kurs, bei dem das KGV (Kurs ÷ Gewinn der letzten 12 Monate) so niedrig ist wie in den günstigsten 20 % der letzten 10 Jahre${f.pelo ? ' (KGV ' + f.pelo.toLocaleString('de-DE') + ')' : ''}; teuer = teuerste 20 %${f.pehi ? ' (KGV ' + f.pehi.toLocaleString('de-DE') + ')' : ''}. Die Zone wandert mit dem Gewinn: Sinkt der Gewinn, rutscht sie nach unten.</p>
    ${lim3Html(r)}
    ${ztHtml(r)}
    ${(() => { const T = (r.f || {}).tv; if (!T || !T.h) return ''; const N = (D.tv || {}).names || {}, ks = ['e', 'p', 'b', 't'].filter(k => T[k] && T[k][1] != null); if (!ks.length) return '';
      const b = ks.reduce((a, k) => T[k][1] > T[a][1] ? k : a, ks[0]), d = T[b][1] - (T.h[1] ?? 0), f = x => x == null ? '–' : x.toLocaleString('de-DE', {maximumFractionDigits: 1});
      return `<p class="note">Trend-Varianten bei dieser Aktie (jüngere Hälfte): beste ist „${esc(N[b] || b)}“ mit ${f(T[b][1])} % pro Jahr gegen Halten ${f(T.h[1])} % – ${d > 0 ? 'Vorsprung ' + f(d) : 'Rückstand ' + f(-d)} Prozentpunkte. Rückgang ${f(T[b][2])} % statt ${f(T.h[2])} %.</p>`; })()}
    ${f.ev ? `<div class="tw"><table><tr><th>Eintritt in …</th><th class="v">Anzahl</th><th class="v">Ø nach 1 J.</th><th class="v">davon im Plus</th><th class="v">Ø nach 3 J.</th></tr>${[['b', 'Kaufzone'], ['s', 'Verkaufszone']].map(([k, l]) => { const x = f.ev[k] || {}; return `<tr><td>${l}</td><td class="v">${x.n ?? 0}</td><td class="v ${cls(x.r1)}">${x.r1 == null ? '–' : pc1(x.r1)}</td><td class="v">${x.h1 == null ? '–' : x.h1 + ' %'}</td><td class="v ${cls(x.r3)}">${x.r3 == null ? '–' : pc1(x.r3)}</td></tr>`; }).join('')}</table></div><p class="note">Im Chart markiert (▲ Kaufzone, ▼ Verkaufszone) mit dem Kursergebnis ein Jahr später. Die ersten Monate einer Zone beruhen auf wenigen Vergleichswerten.</p>` : ''}</div>
    ${hurdHtml(f, r)}
    <h2>Qualitäts-Check</h2><div class="card"><div class="ql"><span>Gewinn der letzten 12 Monate positiv</span>${ok(f.ni == null ? null : f.ni > 0)}</div>
      <div class="ql"><span>Umsatz nicht geschrumpft${f.rg != null ? ` <small class="mut">(${pc1(f.rg)} zum Vorjahr)</small>` : ''}</span>${ok(f.rg == null ? null : f.rg >= -3)}</div>
      <div class="ql"><span>Schulden höchstens 90 % der Bilanz${f.de != null ? ` <small class="mut">(${f.de} %)</small>` : ''}</span>${ok(f.de == null ? null : f.de <= 90)}</div>
      <div class="ql"><span>Gewinn je Aktie (12 Monate)</span><b class="${f.eps == null ? '' : f.eps > 0 && !(f.hd && f.hd.eu === false) ? 'up' : 'dn'}">${f.eps == null ? '–' : f.eps.toLocaleString('de-DE', {maximumFractionDigits: 2}) + ' ' + esc(cur)}${f.eps > 0 && f.hd && f.hd.eu === false ? ' <small>gefallen</small>' : ''}</b></div><div class="ql"><span>Gewinn (12 Monate)</span><b class="${f.ni == null ? '' : f.ni > 0 ? 'up' : 'dn'}">${big(f.ni)} ${esc(cur)}</b></div>
      <p class="note">Gesamt: ${f.q == null ? 'unbekannt' : f.q ? '<b class="up">bestanden</b>' : '<b class="dn">nicht bestanden</b>'}. Banken und Versicherungen haben naturgemäß hohe Verbindlichkeiten.</p></div>` + kennHtml(f, cur, big); }
// v23: Kauf-Hürden – alle drei müssen erfüllt sein, sonst kein „Kaufen“; dazu der Rückblick alte gegen neue Regel
function hurdHtml(f, r){ const h = f.hd; if (!h) return ''; const ok2 = b => b ? '<b class="up">✓</b>' : '<b class="dn">✗</b>', n3 = +h.q + +h.g + +h.s;
  const evl = (L, lab) => L && L.length ? L.map(e => `<div class="ql"><span>${lab} ${dstr(e[0])} <small class="mut">bei ${eur(e[2])}</small></span><b class="${cls(e[3])}">${e[3] == null ? '<span class="mut">noch offen</span>' : pc1(e[3]) + ' <small class="mut">nach 1 J.</small>'}</b></div>`).join('') : `<p class="note" style="margin:4px 0">${lab}: in der Datenhistorie kein Signal.</p>`;
  const A = f.ev && f.ev.b, N = f.ev && f.ev.n;
  return `<h2>Kauf-Hürden</h2><div class="card"><div class="ctl"><b class="${n3 === 3 ? 'up' : ''}" style="font-size:18px">${n3 === 3 ? 'bestanden – 3 von 3' : n3 + ' von 3 – noch nicht kaufen'}</b></div>
    <div class="ql"><span>1. Qualität: Note mindestens 70 und Gewinn je Aktie nicht gefallen <small class="mut">(Note ${h.qs ?? '–'}, Gewinn ${h.eu ? 'stabil/steigend' : 'gefallen oder Verlust'})</small></span>${ok2(h.q)}</div>
    <div class="ql"><span>2. Günstig: in der Kaufzone und mind. 30 % unter dem fairen Wert <small class="mut">(fair ${h.fair ? eur(h.fair) : '–'}, kaufen unter ${h.bz ? eur(h.bz) : '–'})</small></span>${ok2(h.g)}</div>
    <div class="ql"><span>3. Stabilisiert: Kurs wieder über der 50-Tage-Linie <small class="mut">(${h.m50 ? eur(h.m50) : '–'})</small></span>${ok2(h.s)}</div>
    <p class="note">Fairer Wert = Gewinn je Aktie × das mittlere KGV der letzten 10 Jahre. Die Hürden sollen verhindern, zu früh in ein fallendes Messer zu greifen – den Tiefpunkt trifft keine Regel.</p>
    <h3 style="font-size:14px;margin:14px 0 4px">Rückblick dieser Aktie</h3>
    ${A || N ? `<div class="tw"><table><tr><th>Regel</th><th class="v">Signale</th><th class="v">Ø nach 1 J.</th><th class="v">davon im Plus</th><th class="v">Ø nach 3 J.</th></tr>${[[A, 'alt: Kaufzone'], [N, 'neu: 3 Hürden']].map(([x, l]) => { x = x || {}; return `<tr><td>${l}</td><td class="v">${x.n ?? 0}</td><td class="v ${cls(x.r1)}">${x.r1 == null ? '–' : pc1(x.r1)}</td><td class="v">${x.h1 == null ? '–' : x.h1 + ' %'}</td><td class="v ${cls(x.r3)}">${x.r3 == null ? '–' : pc1(x.r3)}</td></tr>`; }).join('')}</table></div>` : ''}
    ${evl(f.evb, 'alt:')}${evl(f.evn, 'neu:')}
    ${D.zbt && D.zbt.b && D.zbt.n ? `<p class="note"><b>Über alle Aktien:</b> alte Regel ${D.zbt.b.n} Signale, Ø ${pc1(D.zbt.b.r1)} nach 1 Jahr (${D.zbt.b.h1 ?? '–'} % im Plus) · neue Regel ${D.zbt.n.n} Signale, Ø ${pc1(D.zbt.n.r1)} (${D.zbt.n.h1 ?? '–'} % im Plus). Die Liste enthält vor allem heute große Firmen – das schönt beide Regeln etwas.</p>` : ''}
    <p class="note">Ehrlich: Das ist nur diese eine Aktie und beruht auf Gewinnen, wie sie heute in den Daten stehen. Qualitäts-Note gibt es nur für heute – im Rückblick prüft Hürde 1 nur, ob der Gewinn je Aktie nicht gefallen ist.</p></div>`; }
// v22: Fundamental-Kennzahlen und Qualitäts-Note
// v26: Profitabilität rückwirkend – „x von y Jahren profitabel“, aufklappbar mit Balken der Nettomarge je Geschäftsjahr
function histHtml(H){ if (!H || !H.length) return ''; const n = H.filter(x => x[2]).length, mx = Math.max(5, ...H.map(x => Math.abs(x[1] || 0)));
  return `<details class="phist"><summary><b class="${n === H.length ? 'up' : n < H.length / 2 ? 'dn' : ''}">${n} von ${H.length} Jahren profitabel</b> <small class="mut">(${H[0][0]}–${H[H.length - 1][0]}) · antippen für Jahre</small></summary>
    <div class="phb">${H.map(([y, nm, p]) => `<div class="phc" title="${y}: ${nm == null ? (p ? 'Gewinn' : 'Verlust') : nm.toLocaleString('de-DE') + ' %'}"><div class="phw"><i class="${p ? 'up' : 'dn'}" style="height:${nm == null ? 15 : Math.max(3, Math.min(50, Math.abs(nm) / mx * 50))}%;${p ? 'bottom:50%' : 'top:50%'}"></i></div><small>${nm == null ? (p ? '+' : '–') : Math.round(nm) + '%'}</small><small class="mut">${String(y).slice(2)}</small></div>`).join('')}</div>
    <p class="note" style="margin:4px 0 0">Balken = Nettomarge des Geschäftsjahres (Gewinn ÷ Umsatz). Grün = Gewinn, rot = Verlust.</p></details>`; }
function kennHtml(f, cur, big){ const m = f.m; if (!m) return ''; const P = f.qp || {}, q = f.qs;
  // v25: leere Felder mit Grund – damit klar ist, ob eine Zahl fehlt oder es sie bei dieser Firma nicht gibt
  const loss = (f.eps != null && f.eps <= 0) || (m.nm != null && m.nm < 0), noDiv = !(m.dy > 0), why = {eg3: loss ? 'Verlust – nicht berechenbar' : null, peg: loss ? 'Verlust' : m.eg3 != null && m.eg3 <= 0 ? 'kein Wachstum' : null,
    dy: noDiv ? 'keine Dividende' : null, po: noDiv ? 'keine Dividende' : loss ? 'Verlust' : null, pcf: m.fcf != null && m.fcf < 0 ? 'Cashflow negativ' : null, fcfy: m.fcf != null && m.fcf < 0 ? 'Cashflow negativ' : null};
  const R = k => `<span class="mut" style="font-weight:500;font-size:12.5px">${why[k] || 'nicht gemeldet'}</span>`;
  const kgv = f.pe > 0 ? f.pe : null, kuv = f.ps > 0 ? f.ps : f.pe > 0 && m.nm > 0 ? f.pe * m.nm / 100 : m.fcfy > 0 && m.fcfm > 0 ? m.fcfm / m.fcfy : null;
  const v = (x, u, d, k) => x == null ? R(k) : x.toLocaleString('de-DE', {maximumFractionDigits: d ?? 1}) + (u || ''), cl = (x, good, bad) => x == null ? '' : x >= good ? 'up' : x <= bad ? 'dn' : '';
  // v30: kleine Skala von Rot (schwach) bis Grün (stark) je Kennzahl – Maßstäbe wie in der Qualitäts-Note
  const SC = {'Bruttomarge': [m.gm, 10, 50], 'Operative Marge': [m.om, 0, 25], 'Nettomarge': [m.nm, 0, 20], 'Eigenkapitalrendite': [m.roe, 0, 25], 'Umsatz, 3 Jahre': [m.rg3, -5, 15], 'Gewinn je Aktie, 3 Jahre': [m.eg3, -5, 20],
    'Schulden ÷ Bilanzsumme': [m.la, 90, 30], 'Schulden ÷ Eigenkapital': [m.de, 3, 0.3], 'Zinsdeckung': [m.ic, 1, 15], 'Cashflow-Marge': [m.fcfm, 0, 20], 'Cashflow-Rendite': [m.fcfy, 0, 6], 'Kurs-Gewinn (KGV)': [kgv, 40, 10],
    'Kurs-Umsatz (KUV)': [kuv, 10, 1], 'Kurs-Buchwert (KBV)': [m.pb, 8, 1], 'Kurs-Cashflow (KCV)': [m.pcf, 35, 8], 'PEG': [m.peg, 3, 0.8], 'Aktienzahl zum Vorjahr': [m.bb, 3, -3]};
  const scb = l => { if (l === 'Ausschüttungsquote') { const v = m.dy > 0 ? m.po : null; if (v == null || !isFinite(v)) return '<i class="qsc"></i>'; const q = Math.max(0, Math.min(1, v / 120)); return `<i class="qsc qmid" title="30–60 % gilt als gesund, über 80 % riskant"><em style="left:${(q * 100).toFixed(0)}%"></em></i>`; }
    const z = SC[l]; if (!z) return ''; if (z[0] == null || !isFinite(z[0])) return '<i class="qsc"></i>';   /* v32: Zeilen ohne sinnvolle Skala (Dividende, freier Cashflow in €) bekommen gar keinen Balken */ const q = Math.max(0, Math.min(1, (z[0] - z[1]) / (z[2] - z[1]))); return `<i class="qsc" title="${Math.round(q * 100)} von 100"><em style="left:${(q * 100).toFixed(0)}%"></em></i>`; };
  const row = (l, x, info) => `<div class="ql"><span>${l}${info ? ` <small class="mut">${info}</small>` : ''}</span>${scb(l)}<b>${x}</b></div>`;
  const pil = (k, l) => `<div class="qpb"><span>${l}</span><i><em style="width:${P[k] == null ? 0 : P[k] * 4}%"></em></i><b>${P[k] == null ? '–' : P[k] + '/25'}</b></div>`;
  return `<h2>Qualitäts-Note</h2><div class="card"><div class="ctl"><span class="big ${q == null ? '' : q >= 65 ? 'up' : q < 40 ? 'dn' : ''}" style="font-size:30px">${q == null ? '–' : q}</span><small class="mut">von 100 · ${q == null ? 'zu wenig Zahlen' : q >= 75 ? 'Top-Qualität' : q >= 50 ? 'solide' : q >= 35 ? 'mittelmäßig' : 'schwach'}</small></div>
      ${pil('p', 'Profitabilität')}${pil('g', 'Wachstum')}${pil('h', 'Finanzielle Gesundheit')}${pil('c', 'Cashflow')}
      <p class="note">Kaufen zeigt die Einschätzung nur noch ab Note 50 – billig kann auch heißen, dass die Firma Probleme hat. Fehlende Zahlen zählen nicht, die Note wird aus den vorhandenen gerechnet.</p></div>
    <h2>Kennzahlen</h2><div class="card">
      <small class="mut">Profitabilität</small>${histHtml(m.hist)}${row('Bruttomarge', `<span class="${cl(m.gm, 40, 15)}">${v(m.gm, ' %')}</span>`)}${row('Operative Marge', `<span class="${cl(m.om, 15, 0)}">${v(m.om, ' %')}</span>`)}${row('Nettomarge', `<span class="${cl(m.nm, 10, 0)}">${v(m.nm, ' %')}</span>`)}${row('Eigenkapitalrendite', `<span class="${cl(m.roe, 15, 0)}">${v(m.roe, ' %')}</span>`)}
      <small class="mut" style="display:block;margin-top:10px">Wachstum (pro Jahr)</small>${row('Umsatz, 3 Jahre', `<span class="${cl(m.rg3, 5, 0)}">${v(m.rg3, ' %')}</span>`)}${row('Gewinn je Aktie, 3 Jahre', `<span class="${cl(m.eg3, 5, 0)}">${v(m.eg3, ' %', 1, 'eg3')}</span>`)}
      <small class="mut" style="display:block;margin-top:10px">Finanzielle Gesundheit</small>${row('Schulden ÷ Bilanzsumme', v(m.la, ' %', 0))}${row('Schulden ÷ Eigenkapital', v(m.de, '', 2))}${row('Zinsdeckung', m.ic == null ? R() : `<span class="${cl(m.ic, 8, 2)}">${v(m.ic, '×')}</span>`, 'operativer Gewinn ÷ Zinsen')}
      <small class="mut" style="display:block;margin-top:10px">Cashflow</small>${row('Freier Cashflow (12 M.)', m.fcf == null ? R() : `<span class="${m.fcf >= 0 ? 'up' : 'dn'}">${big(m.fcf)} ${esc(cur)}</span>`)}${row('Cashflow-Marge', v(m.fcfm, ' %'))}${row('Cashflow-Rendite', v(m.fcfy, ' %', 1, 'fcfy'), 'freier Cashflow ÷ Börsenwert')}
      <small class="mut" style="display:block;margin-top:10px">Bewertung</small>${row('Kurs-Gewinn (KGV)', kgv == null ? `<span class="mut" style="font-weight:500;font-size:12.5px">${loss ? 'Verlust' : 'nicht gemeldet'}</span>` : v(kgv, '', 1))}${row('Kurs-Umsatz (KUV)', v(kuv, '', 2))}${row('Kurs-Buchwert (KBV)', v(m.pb, '', 2))}${row('Kurs-Cashflow (KCV)', v(m.pcf, '', 1, 'pcf'))}${row('PEG', v(m.peg, '', 2, 'peg'), 'KGV ÷ Gewinnwachstum, unter 1,5 = fair')}
      <small class="mut" style="display:block;margin-top:10px">Für Aktionäre</small>${row('Dividendenrendite', v(m.dy > 0 ? m.dy : null, ' %', 2, 'dy'))}${row('Ausschüttungsquote', v(m.dy > 0 ? m.po : null, ' %', 0, 'po'))}${row('Aktienzahl zum Vorjahr', m.bb == null ? R() : `<span class="${m.bb < 0 ? 'up' : m.bb > 2 ? 'dn' : ''}">${pc1(m.bb)}</span>`, 'minus = Rückkäufe')}
      <p class="note">Quelle wie oben, letzte 12 Monate. „nicht gemeldet“ heißt: die kostenlose Quelle liefert die Zahl nicht. Bei Firmen außerhalb der USA fehlt öfter etwas.</p></div>`; }
let VCL = [];
// v30: Tipp (Handy) oder Klick (PC) auf einen K/V-Pfeil öffnet ein kleines Schild direkt daneben – immer ganz im Chart; Antippen des Schilds schließt es
function myTip(el, chh, ser){ if (!el || !chh || !chh.subscribeClick) return; const box = () => { let b = el.querySelector('.tbox'); if (!b) { b = document.createElement('div'); b.className = 'tbox'; b.hidden = true; b.onclick = e => { e.stopPropagation(); b.hidden = true; }; el.appendChild(b); } return b; };
  chh.subscribeClick(p => { const b = box(); if (!p || p.time == null || !p.point) { b.hidden = true; return; } const ts = chh.timeScale(), vr = ts.getVisibleRange && ts.getVisibleRange();
    const d = Math.round((typeof p.time === 'number' ? p.time : Date.UTC(p.time.year, p.time.month - 1, p.time.day) / 1000) / 86400), span = vr ? (vr.to - vr.from) / 86400 : 365, tol = Math.max(2, span / 45);
    const c = VCL.map(x => ({x, dist: d < x.t0 ? x.t0 - d : d > x.t1 ? d - x.t1 : 0})).filter(z => z.dist <= tol).sort((a, z) => a.dist - z.dist)[0]; if (!c) { b.hidden = true; return; } const k = c.x, sum = k.L.reduce((a, e) => a + Math.abs(e.n * e.p), 0);
    b.innerHTML = `<b class="${k.b ? 'up' : 'dn'}">${k.L.length > 1 ? k.L.length + ' ' : ''}${k.b ? (k.L.length > 1 ? 'Käufe' : 'Kauf') : (k.L.length > 1 ? 'Verkäufe' : 'Verkauf')}</b>` + k.L.slice(0, 8).map(e => `<div>${dde(e.d)} · ${INC ? eur(e.p) : `${Math.abs(e.n).toLocaleString('de-DE', {maximumFractionDigits: 4})} Stk zu ${eur(e.p)} = ${eur(Math.abs(e.n * e.p))}`}</div>`).join('') + (k.L.length > 8 ? `<div class="mut">… und ${k.L.length - 8} weitere</div>` : '') + (k.L.length > 1 && !INC ? `<div class="mut">zusammen ${eur(sum)}</div>` : '') + '<small class="mut">antippen zum Schließen</small>';
    b.hidden = false; const tm = (k.L.length > 1 ? Math.round((k.t0 + k.t1) / 2) : k.t0) * 86400, x = ts.timeToCoordinate(tm) ?? p.point.x, W = el.clientWidth - 70, Hh = el.clientHeight - 34, bw = b.offsetWidth, bh = b.offsetHeight;
    let y = p.point.y; try { const s0 = ser || chh._main; if (s0 && p.seriesData) { const v = p.seriesData.get(s0); const pv = v && (v.value ?? v.close); const yy = pv != null ? s0.priceToCoordinate(pv) : null; if (yy != null) y = yy; } } catch (e) {}
    let L = x + 16; if (L + bw > W) L = x - 16 - bw; L = Math.max(4, Math.min(W - bw, L)); let T = k.b ? y + 18 : y - 18 - bh; if (T < 4) T = y + 18; if (T + bh > Hh) T = y - 18 - bh; T = Math.max(4, Math.min(Hh - bh, T));
    b.style.left = L + 'px'; b.style.top = T + 'px'; }); }
async function openVal(id){ const r = D.rows.find(x => x.id === id); if (!r) return; const ov = $('ov'); ov.classList.add('open'); document.body.style.overflow = 'hidden'; ov.dataset.k = 'v:' + id;
  if (!VAL || VAL.id !== id) { ov.innerHTML = `<div class="otop"><button class="ibtn" data-close="1">‹</button><div class="t"><b>${esc(r.n)}</b><small>lädt …</small></div></div>`; const d = await (await fetch('data/' + id + '.json?v=' + encodeURIComponent(D.updated))).json(); await bmLoad(); VAL = Object.assign({id}, d); }
  clearCharts(); const t = VAL.t, c = VAL.c, n = t.length, days = VPER.find(x => x[0] === vper)[2], i0 = Math.max(0, t.findIndex(x => x >= t[n - 1] - days)), ch = (c[n - 1] / c[i0] - 1) * 100;
  const bm = new Map(BM.t.map((x, i) => [x, BM.c[i]])); let last = null; const ba = t.map(x => { if (bm.has(x)) last = bm.get(x); return last; }), bok = ba[i0] > 0, bch = bok ? (ba[n - 1] / ba[i0] - 1) * 100 : null;
  const ar = r.arch && r.arch[{w1: '1', m1: '1', m6: '1'}[vper] || vper], hasC = VAL.o && VAL.h && VAL.l, cand = hasC && vmode === 'candle', Z = (VAL.z || []);
  const VLG0 = (() => { try { return JSON.parse(store('vleg') || '{}'); } catch (e) { return {}; } })(), ie = vintEff(days);
  // v34: feste Leiste oben – links Zeitraum, rechts Intervall und Ansicht (alle Schalter untereinander, nichts zum Hin- und Herschieben)
  const vbarHtml = () => cbarHtml(`<span class="seg">${VPER.map(([k, l]) => `<button class="${vper === k ? 'on' : ''}" data-vper="${k}">${l}</button>`).join('')}</span>`,
    vwBtn('vint', VINT() === 'auto' ? VINTL[ie] : VINTL[VINT()], VINTS.map(([k, l]) => `<button class="vopt${VINT() === k ? ' on' : ''}" data-vint="${k}">${k === 'auto' ? `Automatisch <small class="mut">(jetzt ${VINTL[ie]})</small>` : l}</button>`).join('') + '<p class="note" style="margin:6px 8px">Abstand der Punkte bzw. Länge einer Kerze. Stundenkurse folgen.</p>')
    + vwBtn('vview', 'Ansicht', (hasC ? vwRow('Darstellung', `<span class="seg"><button data-vmode="line" class="${cand ? '' : 'on'}">Linie</button><button data-vmode="candle" class="${cand ? 'on' : ''}">Kerzen</button></span>`) : '')
      + (bok && !cand ? vwTog('data-vleg="bm"', VLG0.bm === 1, 'All-World zum Vergleich', 'wird beim Messen mitgemessen') : '') + vwTog('data-vopt="s"', VOPT().s, 'Vorschläge der Einschätzung') + vwRow('Beschriftung', `<span class="seg">${['wenig', 'viel', 'aus'].map(k => `<button data-vlbl="${k}" class="${VLBL() === k ? 'on' : ''}">${k}</button>`).join('')}</span>`) + (Z.length ? vwTog('data-vopt="z"', VOPT().z, 'Kauf- und Verkaufszone') : '')), 1);
  ov.innerHTML = `<div class="otop"><button class="ibtn" data-close="1">‹</button><div class="t"><b>${esc(r.n)}</b><small>${esc(r.sym)}${r.isin ? ' · ' + esc(r.isin) : ''}${r.wkn ? ' · WKN ' + esc(r.wkn) : ''}${r.sec && D.sectn[r.sec] ? ' · ' + esc(D.sectn[r.sec]) : ''}</small></div><button class="star${favs.has(r.id) ? ' on' : ''}" data-fav="${r.id}" style="font-size:24px">★</button></div><div class="wrap">
    ${vbarHtml()}
    <div class="card"><div class="big">${eur(c[n - 1])}</div><div class="sub"><b class="${cls(ch)}">${pc1(ch)}</b> <span class="mut">${esc(VPER.find(x => x[0] === vper)[1])}</span>${bch != null ? ` · <span class="mut">All-World ${pc1(bch)}</span>` : ''}</div>
      <div class="chart" id="vc" style="height:260px"></div><div class="tstrip" id="vcs">${HINT()}</div><div class="legend">${cand ? `<span>Kerzen (${VINTL[ie]})</span>` : `<span><i style="background:var(--acc)"></i>${esc(r.n)}</span>${bok ? `<span><button class="vdot${(() => { try { return JSON.parse(store('vleg') || '{}').bm === 1; } catch (e) { return false; } })() ? ' on' : ''}" data-vleg="bm" style="--c:${BMCOL}" aria-label="All-World ein/aus"></button>All-World (gleicher Start)</span>` : ''}`}${Z.length && VOPT().z ? '<span><i style="background:var(--up);opacity:.6"></i>Kaufzone</span><span><i style="background:var(--dn);opacity:.6"></i>Verkaufszone</span><span>▲▼ Eintritte (Ergebnis nach 1 Jahr)</span>' : ''}</div>
      <p class="note" style="margin:6px 0 0"><span style="color:#15803d">▲ Kauf</span> / <span style="color:#b91c1c">▼ Verkauf</span> = was du gemacht hast${VOPT().s ? ' · <span style="color:#86efac">▲ Kaufen?</span> / <span style="color:#fca5a5">▼ Verkaufen?</span> = Vorschlag der Einschätzung – antippen zum Bestätigen' : ''}.</p>
      ${VOPT().s && (VAL.ev || []).length ? `<div class="chips" style="margin-top:6px">${(VAL.ev || []).slice(-4).reverse().map((e, k) => `<button class="chip" data-sug="${(VAL.ev || []).length - 1 - k}" style="font-size:12px;padding:5px 10px;color:${e[1] === 'b' ? '#86efac' : '#fca5a5'}">${e[1] === 'b' ? 'Kaufen?' : 'Verkaufen?'} ${dstr(e[0])}</button>`).join('')}</div>` : ''}
</div>
    ${sigHtml(r)}${posHtml(r)}
    ${r.art === 'A' ? fundHtml(r) : ''}
    <div class="card note">${r.art === 'E' ? 'ETF – bei Scalable Capital und Trade Republic in der Regel auch als Sparplan. ' : r.art === 'G' ? 'ETC (Rohstoff) – läuft über Terminkontrakte bzw. hinterlegtes Metall; kann vom reinen Rohstoffpreis abweichen. ' : ''}Kurse in Euro, dividendenbereinigt. Ob der Wert bei deinem Broker handelbar ist, bitte dort prüfen.</div>
    ${ar ? `<details class="card"><summary>Archiv: einfache Regeln für diesen Wert (${esc(VPER.find(x => x[0] === ({w1: '1', m1: '1', m6: '1'}[vper] || vper))[1])}, gegen All-World)</summary><div class="tw"><table><tr><th>Regel</th><th class="v">aus 10.000 €</th><th class="v">gegen All-World</th></tr>${Object.entries(ar.st).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<tr><td>${esc(D.strats[k])}</td><td class="v">${eur(v * 10000)}</td><td class="v ${cls(ar.b ? (v / ar.b - 1) * 100 : null)}">${ar.b ? pc((v / ar.b - 1) * 100) : '–'}</td></tr>`).join('')}</table></div><p class="note">Diese Regeln für einzelne Werte sind in den Tests durchgefallen und bleiben nur zum Nachschauen. Start ${dstr(ar.s)}, nach Steuern.</p></details>` : ''}</div>`;
  try { const W = ov.querySelector('.wrap'); if (W && window.deskGroup) { W.classList.add('vwide'); deskGroup(W); } } catch (e) {}
  try { const cb = ov.querySelector('.cbar.stk'), ot = ov.querySelector('.otop'); if (cb && ot) cb.style.top = ot.offsetHeight + 'px'; } catch (e) {}   // v28: Aktienansicht am PC über die ganze Breite, Abschnitte in zwei Spalten
  const F = j => real ? cpiAt(t[i0]) / cpiAt(t[j]) : 1, el = $('vc'), L = window.LightweightCharts;
  // v33: der Zeitraum-Knopf legt nur den Startausschnitt fest – die ganze Historie ist geladen und lässt sich auf der Zeitleiste zurückschieben
  // v34: Intervall – je Woche bzw. Monat bleibt der letzte Kurs stehen
  const pk = d => ie === 'w' ? Math.floor((d + 3) / 7) : ie === 'm' ? (() => { const x = new Date(d * 864e5); return x.getUTCFullYear() * 12 + x.getUTCMonth(); })() : d;
  const KI = []; for (let k = 0; k < n; k++) { if (k === n - 1 || pk(t[k + 1]) !== pk(t[k])) KI.push(k); }
  const snapK = tm => { let b = KI.length ? t[KI[0]] * 86400 : tm; for (const k of KI) { if (t[k] * 86400 <= tm) b = t[k] * 86400; else { if (b < tm && t[k] * 86400 - tm < tm - b) b = t[k] * 86400; break; } } return b; };
  const main = KI.map(k => [t[k], c[k] * F(k)]), VLG = (() => { try { return JSON.parse(store('vleg') || '{}'); } catch (e) { return {}; } })(), showBM = bok && VLG.bm === 1;
  const vfit = chh => { try { chh.timeScale().setVisibleRange({from: t[i0] * 86400, to: t[n - 1] * 86400}); } catch (e) {} noNeg(chh); };
  // v41: ein Kurs ist nie negativ – Skala beginnt bei 0, keine Beschriftung unter null
  // v50: Preisachse – an den Limit-Linien steht hinter dem Preis kurz „K1“ … „V3“ (gleiche Zahl = Schild der Linie)
  const sfx = (chh, v) => { const L = chh._lbl || []; for (const x of L) if (Math.abs(x.p - v) <= Math.abs(v) * 1e-9 + 1e-12) return ' ' + x.t; return ''; };
  function noNeg(chh){ try { chh.applyOptions({localization: {locale: 'de-DE', priceFormatter: v => v < -1e-9 ? '' : eurAx(v) + sfx(chh, v)}});
    const m = chh._main; if (m) m.applyOptions({autoscaleInfoProvider: o => { const r = o(); if (r && r.priceRange) r.priceRange.minValue = Math.max(0, r.priceRange.minValue); return r; }}); } catch (e) {} }
  if (VINT()[0] === 'i' && el) intraChart(el, id, VINT(), !hasC || vmode !== 'candle');
  else if (!cand) { const chh = lineChart(el, [{col: ACC(), nm: r.n, d: main}].concat(showBM ? [{col: BMCOL, nm: 'All-World', w: 1.5, d: KI.map(k => [t[k], ba[k] > 0 ? ba[k] / ba[i0] * c[i0] * F(k) : null]).filter(z => z[1] != null)}] : []), {pre: zoneSeries, strip: $('vcs')});
    if (chh && chh._main) { const MM = evMarks(); chh._main.setMarkers(ie === 'd' ? MM : MM.map(m => Object.assign(m, {time: snapK(m.time)})).sort((a, b) => a.time - b.time)); } vfit(chh); myTip(el, chh); sugClick(chh); }
  else if (L && el) { const cs = getComputedStyle(document.documentElement), up = cs.getPropertyValue('--up').trim(), dn = cs.getPropertyValue('--dn').trim();
    const chh = L.createChart(el, chartOpts());
    zoneSeries(chh);
    const cs2 = chh.addCandlestickSeries({upColor: up, downColor: dn, borderUpColor: up, borderDownColor: dn, wickUpColor: up, wickDownColor: dn, priceLineVisible: false});
    let rows = []; for (let j = 0; j < n; j++) { const f = F(j); rows.push({time: t[j] * 86400, open: VAL.o[j] * f, high: VAL.h[j] * f, low: VAL.l[j] * f, close: c[j] * f}); }
    if (ie !== 'd') { const wk = []; let cur = null; for (const x of rows) { const w = pk(x.time / 86400); if (!cur || cur.w !== w) { if (cur) wk.push(cur.k); cur = {w, k: Object.assign({}, x)}; } else { cur.k.high = Math.max(cur.k.high, x.high); cur.k.low = Math.min(cur.k.low, x.low); cur.k.close = x.close; } } if (cur) wk.push(cur.k); rows = wk; }
    cs2.setData(rows); cs2.setMarkers(evMarks().map(m => { let tt = rows[0].time; for (const x of rows) { if (x.time <= m.time) tt = x.time; else break; } return Object.assign(m, {time: tt}); })); chh.timeScale().fitContent(); vfit(chh); charts.push(chh); chh._main = cs2; attachPStrip(el, chh, [{_s: cs2}]); { const OHd = rows.map(x => [Math.round(x.time / 86400), x.open, x.high, x.low, x.close]);   // v35: Kerzen – Infozeile mit Schluss, Eröffnung, Hoch, Tief
      attachMeasure(el, chh, main, cs2, '', false, [{nm: r.n, col: ACC(), d: OHd.map(k => [k[0], k[4]])}], {ohlc: OHd, span: d => ie === 'w' ? 7 : ie === 'm' ? (() => { const x = new Date(d * 864e5); return Math.round(Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + 1, 1) / 864e5 - d); })() : 1}); } attachStrip($('vcs'), chh); sugClick(chh); myTip(el, chh); }
  function evMarks(){ const cs = getComputedStyle(document.documentElement), up = cs.getPropertyValue('--up').trim(), dn = cs.getPropertyValue('--dn').trim();
    const snap = d => { let lo = 0, hi = n - 1; if (d <= t[0]) return t[0]; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (t[m] <= d) lo = m; else hi = m - 1; } return t[lo]; };
    const M = (VOPT().s ? (VAL.ev || []) : []).filter(e => e[0] >= t[0]).map(([d, k, p, r1]) => ({time: snap(d) * 86400, position: k === 'b' ? 'belowBar' : 'aboveBar', shape: k === 'b' ? 'arrowUp' : 'arrowDown', color: k === 'b' ? '#86efac' : '#fca5a5', text: (k === 'b' ? 'Kaufen?' : 'Verkaufen?') + (r1 == null ? '' : ' ' + pc1(r1))}));
    // v41: liegen Vorschläge dicht beieinander, bekommt nur der erste je Abschnitt einen Text – sonst überlappen die Beschriftungen (Apple, Max)
    if (VLBL() === 'aus') M.forEach(m => { m.text = ''; });
    else if (VLBL() === 'wenig') {   // v45: Abstand in Bildpunkten – Text-Breite gegen die Breite des Charts, damit sich auch bei „Max“ nichts überlappt
      const W = Math.max(200, ((document.querySelector('#vc') || {}).clientWidth || innerWidth) - 70), sec = Math.max(1, (t[n - 1] - t[i0]) * 86400) / W, tw = m => 7 * (m.text || '').length + 14, last = {};
      M.slice().sort((a, b) => a.time - b.time).forEach(m => { const side = m.position, L = last[side]; if (L && (m.time - L.time) / sec < (tw(L) + tw(m)) / 2) m.text = ''; else last[side] = m; }); }
    // v29: deine Käufe/Verkäufe immer sichtbar – kurz „K“/„V“; dicht beieinander (z. B. Sparplan) wird zu „3 K“ zusammengefasst. Details beim Drüberfahren/Antippen
    const gap = Math.max(3, Math.round((t[n - 1] - t[i0]) / 60)), CL = [];
    txList(r).E.filter(e => e.d && Math.floor(Date.parse(e.d + 'T12:00:00Z') / 864e5) >= t[0]).map(e => ({d: Math.floor(Date.parse(e.d + 'T12:00:00Z') / 864e5), b: e.n > 0, e})).sort((x, y) => x.d - y.d)
      .forEach(x => { const c = CL[CL.length - 1]; if (c && c.b === x.b && x.d - c.d1 <= gap) { c.d1 = x.d; c.L.push(x.e); } else CL.push({d0: x.d, d1: x.d, b: x.b, L: [x.e]}); });
    VCL = CL.map(c => Object.assign(c, {t0: snap(c.d0), t1: snap(c.d1)}));
    CL.forEach(c => { const tm = snap(c.L.length > 1 ? Math.round((c.d0 + c.d1) / 2) : c.d0) * 86400, col = c.b ? '#22c55e' : '#f43f5e';
      M.push({time: tm, position: 'inBar', shape: 'circle', color: col, size: 1.2});
      M.push({time: tm, position: c.b ? 'belowBar' : 'aboveBar', shape: c.b ? 'arrowUp' : 'arrowDown', color: col, size: 2, text: VLBL() === 'aus' ? '' : (c.L.length > 1 ? c.L.length + ' ' : '') + (c.b ? 'K' : 'V')}); });
    return M.sort((a, b) => a.time - b.time); }
  function sugClick(chh){ if (!chh) return; chh.subscribeClick(p => { if (!p || p.time == null) return; const d = Math.round(p.time / 86400), wk = ie === 'm' ? 20 : ie === 'w' ? 8 : 4;
      const ev = (VAL.ev || []).filter(e => Math.abs(e[0] - d) <= wk).sort((a, b) => Math.abs(a[0] - d) - Math.abs(b[0] - d))[0]; if (ev) sugDialog(r, ev); }); }
  function zoneSeries(chh){ if (!Z.length || !VOPT().z) return; const cs = getComputedStyle(document.documentElement), up = cs.getPropertyValue('--up').trim(), dn = cs.getPropertyValue('--dn').trim(), fz = d => real ? cpiAt(t[i0]) / cpiAt(Math.min(d, t[n - 1])) : 1;
    const a = chh.addAreaSeries({lineColor: up + 'aa', topColor: up + '26', bottomColor: up + '00', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, autoscaleInfoProvider: () => null});
    a.setData(Z.map(z => ({time: z[0] * 86400, value: z[1] * fz(z[0])})));
    const h = chh.addAreaSeries({autoscaleInfoProvider: () => null, lineColor: dn + 'aa', topColor: dn + '00', bottomColor: dn + '22', invertFilledArea: true, lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false});
    h.setData(Z.map(z => ({time: z[0] * 86400, value: z[2] * fz(z[0])})));
    // v49: je drei gestaffelte Kauf- und Verkaufs-Limits (nach heutiger Zone) als gestrichelte Linien
    // v50: Schilder kurz („K1“ … „V3“) auf der Preisachse hinter dem Preis statt im Chart; Linien immer, „Beschriftung aus“ blendet nur die Schilder aus
    try { const ff = r.f || {}, ft = fz(t[n - 1]), nt = VLBL() === 'aus', LB = [];
      (ff.lb || []).forEach((x, i) => { a.createPriceLine({price: x[0] * ft, color: up, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: ''}); LB.push({s: a, p: x[0] * ft, t: 'K' + (i + 1), c: up}); });
      (ff.ls || []).forEach((x, i) => { h.createPriceLine({price: x[0] * ft, color: dn, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: ''}); LB.push({s: h, p: x[0] * ft, t: 'V' + (i + 1), c: dn}); });
      chh._lbl = nt ? [] : LB; try { chh.applyOptions({localization: {locale: 'de-DE', priceFormatter: v => v < -1e-9 ? '' : eurAx(v) + sfx(chh, v)}}); } catch (e) {} } catch (e) {} }
}
// ---------- Ampel und eigene Tranchen
const SIGT = {kaufen: ['Kaufen', 'z'], halten: ['Halten', ''], verkaufen: ['Verkaufen', 'r']};
// v25: ein einheitliches Schild für Kaufen / Halten / Verkaufen – überall gleich (Übersicht, Favoriten, Depot, Wert-Ansicht)
const sgBadge = (a, big) => { const x = {kaufen: ['Kaufen', 'up'], halten: ['Halten', ''], verkaufen: ['Verkaufen', 'dn']}[a]; return x ? `<span class="sgb ${x[1]}${big ? ' lg' : ''}">${x[0]}</span>` : ''; };
const sigPill = a => sgBadge(a, 1) || '<span class="sgb">–</span>';
// v26: Vorschlagspfeile und Kauf-/Verkaufszonen im Chart ein-/ausschaltbar (standardmäßig aus)
const VOPT = () => { try { return Object.assign({s: 0, z: 0}, JSON.parse(store('vopt') || '{}')); } catch (e) { return {s: 0, z: 0}; } };
// v43: Beschriftung im Chart – wenig (dicht liegende Vorschläge ohne Text) · viel (alle) · aus – wie bei Bitcoin
function VLBL(){ return store('vlbl') || 'wenig'; }
document.addEventListener('click', e => { const b = e.target.closest('[data-vlbl]'); if (!b) return; store('vlbl', b.dataset.vlbl); if (location.hash.startsWith('#v:')) { const y = $('ov').scrollTop; openVal(decodeURIComponent(location.hash.slice(3))).then(() => { $('ov').scrollTop = y; }); } });
document.addEventListener('click', e => { const b = e.target.closest('[data-vopt]'); if (!b) return; const o = VOPT(); o[b.dataset.vopt] = o[b.dataset.vopt] ? 0 : 1; store('vopt', JSON.stringify(o)); if (location.hash.startsWith('#v:')) { const y = $('ov').scrollTop; openVal(decodeURIComponent(location.hash.slice(3))).then(() => { $('ov').scrollTop = y; }); } });
function sigHtml(r){ const g = r.sig; if (!g) return ''; return `<h2>Einschätzung</h2><div class="card"><div class="ctl">${sigPill(g.a)}<small class="mut">${r.art === 'A' ? 'Bewertung + Qualität + Trend' : 'Trend-Regel'}</small></div><ul class="why">${g.w.map(x => `<li>${esc(x)}</li>`).join('')}</ul><p class="note">Regelbasiert aus den Daten dieser Seite, keine Anlageberatung.</p></div>`; }
let POSA = {}; try { POSA = JSON.parse(store('pos') || '{}') || {}; } catch (e) { POSA = {}; }
const posSave = () => store('pos', JSON.stringify(POSA));
const dde = s => new Date(s + 'T12:00:00').toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'});
const spF = (r, d) => { let f = 1; if (!r || !r.sp || !d) return f; const k = Math.floor(Date.parse(d + 'T12:00:00Z') / 864e5); for (const [day, x] of r.sp) if (day > k) f *= x; return f; };
function posCalc(r){ const L = (POSA[r.id] || []).map((e, i) => [e, i]).sort((a, b) => (a[0].d || '9999').localeCompare(b[0].d || '9999') || a[1] - b[1]);
  const tq = r.art === 'E' ? (r.tf || 0.7) : 1, sg = r.sig ? r.sig.a : 'halten';
  const T = L.map(([e0, i], k) => { const f = spF(r, e0.d), e = f !== 1 ? Object.assign({}, e0, {n: e0.n * f, p: e0.p / f}) : e0, cost = e.p * e.n, val = r.p * e.n, g = val - cost, tax = g > 0 ? g * tq * 0.26375 : 0;
    let tip = sg === 'verkaufen' ? (k === 0 ? 'verkaufen – wird zuerst verkauft' : 'verkaufen') : sg === 'kaufen' ? 'halten · Nachkauf möglich' : 'halten';
    if (g < 0 && sg === 'verkaufen') tip += ' (Verlust mindert die Steuer)'; if (k === 0 && sg !== 'verkaufen' && L.length > 1) tip += ' · bei Verkauf zuerst dran';
    return {e, i, k, cost, val, g, tax, tip}; });
  const S = T.reduce((a, x) => ({n: a.n + x.e.n, c: a.c + x.cost, v: a.v + x.val, t: a.t + x.tax}), {n: 0, c: 0, v: 0, t: 0}); return {T, S}; }
const planOf = id => { const L = POSA[id] || []; const t = L.find(x => x.plan); return t ? t.plan : ''; };
// v30: Sparrate und Rhythmus – von Hand eingetragen oder aus deinen bisherigen Käufen geschätzt (kleine Saveback-Käufe zählen nicht mit)
const FRQ = [['w', 'wöchentlich', 7], ['2w', 'alle 2 Wochen', 14], ['m', 'monatlich', 30], ['q', 'vierteljährlich', 91]];
function spRate(id){ const L = (POSA[id] || []).filter(t => t.d && t.n > 0).sort((a, b) => a.d.localeCompare(b.d)), man = (L.find(t => t.spr) || {}).spr, last = L.length ? L[L.length - 1].d : null;
  if (man && man.a > 0) return {a: +man.a, f: man.f || 'm', last, man: true}; if (L.length < 2) return null;
  const A = L.map(t => t.n * t.p).sort((a, b) => a - b), med = A[A.length >> 1], big = L.filter(t => t.n * t.p >= med * 0.5), ds = [...new Set(big.map(t => t.d))].map(d => Date.parse(d) / 864e5);
  const gaps = ds.slice(1).map((d, i) => d - ds[i]).sort((a, b) => a - b), g = gaps.length ? gaps[gaps.length >> 1] : 30, am = big.map(t => t.n * t.p).sort((a, b) => a - b);
  return {a: Math.round(am[am.length >> 1]), f: g <= 10 ? 'w' : g <= 21 ? '2w' : g <= 50 ? 'm' : 'q', last, man: false}; }
const frqL = f => (FRQ.find(x => x[0] === f) || FRQ[2])[1];
const planBadge = id => { const v = planOf(id); if (v !== 'sp' && v !== 'spsb') return ''; const r = spRate(id); return `<span class="plb">${v === 'sp' ? 'Sparplan' : 'Sparplan + Saveback'}</span>${r ? `<small class="spr">${INC ? '' : (r.man ? '' : 'ca. ') + Math.round(r.a).toLocaleString('de-DE') + ' € '}${frqL(r.f)}</small>` : ''}`; };
// v29: Schild in „Meine Position“ von Hand setzen: kein Sparplan · Sparplan · Sparplan + Saveback
document.addEventListener('click', e => { const b = e.target.closest('[data-plan]'); if (!b) return; const id = b.dataset.pid, v = b.dataset.plan; (POSA[id] || []).forEach(t => t.plan = v || 'x'); posSave(); render(); });
function planCtl(id){ const v = planOf(id), r = (v === 'sp' || v === 'spsb') ? spRate(id) : null, man = (POSA[id] || []).find(t => t.spr);
  return `<div class="planrow"><small class="mut">Sparplan</small><span class="pseg">${[['x', 'nein'], ['sp', 'Sparplan'], ['spsb', 'Sparplan + Saveback']].map(([k, l]) => `<button data-plan="${k}" data-pid="${id}" class="${(v || 'x') === k ? 'on' : ''}">${l}</button>`).join('')}</span></div>
    ${r ? `<div class="planrow"><small class="mut">Sparrate</small><span class="suf" style="max-width:130px"><input class="inp" id="sprA" type="number" inputmode="decimal" min="0" step="any" value="${man ? man.spr.a : ''}" placeholder="${r.man ? '' : r.a}"><em>€</em></span>
      <span class="pseg">${FRQ.map(([k, l]) => `<button data-sprf="${k}" data-pid="${id}" class="${r.f === k ? 'on' : ''}">${l}</button>`).join('')}</span></div>
      <p class="note" style="margin:6px 0 0">${r.man ? 'Von dir eingetragen' : 'Geschätzt aus deinen bisherigen Käufen'}: ${INC ? '' : Math.round(r.a).toLocaleString('de-DE') + ' € '}${frqL(r.f)}${r.last ? ', zuletzt am ' + dde(r.last) : ''}.${r.man ? '' : ' Stimmt es nicht? Trag die Rate oben ein.'}</p>` : ''}`; }
// Sparrate speichern (an allen Teilkäufen dieser Position, damit sie beim Abgleich mitkommt)
document.addEventListener('change', e => { if (e.target.id !== 'sprA') return; const id = (document.querySelector('[data-sprf]') || {}).dataset?.pid; if (!id) return; const a = parseFloat(String(e.target.value).replace(',', '.')), f = (spRate(id) || {}).f || 'm';
  (POSA[id] || []).forEach(t => { if (a > 0) t.spr = {a, f}; else delete t.spr; }); posSave(); render(); });
document.addEventListener('click', e => { const b = e.target.closest('[data-sprf]'); if (!b) return; const id = b.dataset.pid, r = spRate(id) || {a: 0}; (POSA[id] || []).forEach(t => t.spr = {a: r.a, f: b.dataset.sprf}); posSave(); render(); });
// v30: „Meine Regeln“ aus der Finanzen-App (Grenze je Einzelaktie und je Sektor, gerechnet vom Vermögen ohne Notreserve)
function limHtml(r, have){ let L = null; try { L = JSON.parse(localStorage.getItem('hub_lim') || 'null'); } catch (e) {} if (!L || !(L.B > 0) || r.art !== 'A') return '';
  const o = []; if (L.stk > 0) { const mx = L.B * L.stk / 100, room = mx - have; o.push(have > mx ? `<span class="dn">Über deiner Grenze:</span> ${INC ? '' : eur(have) + ' = '}${(have / L.B * 100).toLocaleString('de-DE', {maximumFractionDigits: 1})} % – Regel: höchstens ${L.stk} %${INC ? '' : ' (' + eur(mx) + ')'}.` : `Regel Einzelaktie höchstens ${L.stk} %${INC ? '' : ' = ' + eur(mx)}. ${have > 0 ? 'Du hast ' + (have / L.B * 100).toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' %. ' : ''}${INC ? '' : `Kaufen kannst du noch bis <b>${eur(room)}</b>.`}`); }
  if (L.sec > 0 && r.sec && L.secv) { const sv = L.secv[r.sec] || 0, mx = L.B * L.sec / 100, nm = (D.sectn && D.sectn[r.sec]) || r.sec; o.push(`Sektor ${esc(nm)}: ${(sv / L.B * 100).toLocaleString('de-DE', {maximumFractionDigits: 1})} % von höchstens ${L.sec} %${sv > mx ? ' – <span class="dn">über der Grenze</span>' : INC ? '' : ', noch ' + eur(mx - sv) + ' Platz'}.`); }
  return o.length ? `<div class="limh">${o.map(x => `<div>${x}</div>`).join('')}<small class="mut">Meine Regeln aus der Finanzen-App · Stand ${esc(L.at || '')}</small></div>` : ''; }
function posHtml(r){ const {T, S} = posCalc(r), g = S.v - S.c;
  return `<h2>Meine Position</h2><div class="card">${limHtml(r, S.v)}${T.length ? `<div class="grid"><div class="kv"><small>Positionswert</small><b>${eurP(S.v)}</b></div><div class="kv"><small>Gewinn</small><b class="${cls(g)}">${eurP(g)} <small>${pc1(S.c ? g / S.c * 100 : null)}</small></b></div>
      <div class="kv"><small>Ø Kaufkurs · Stück</small><b>${eurP(S.c / S.n)} · ${S.n.toLocaleString('de-DE')}</b></div><div class="kv"><small>Steuer bei Verkauf ca.</small><b>${eurP(S.t)}</b></div></div>${r.art === 'E' || planOf(r.id) ? planCtl(r.id) : ''}
    <div class="tw" style="margin-top:10px"><table><tr><th>#</th><th>Kauf</th><th class="v">Stück</th><th class="v">Gewinn</th><th class="v">Steuer</th><th>Einschätzung</th><th></th></tr>${T.map(x => `<tr><td>${x.k + 1}</td><td>${eurP(x.e.p)}<br><small class="mut">${x.e.d ? dde(x.e.d) : 'ohne Datum'}</small></td><td class="v">${x.e.n.toLocaleString('de-DE')}</td><td class="v ${cls(x.g)}">${eurP(x.g)}<br><small>${pc1(x.g / x.cost * 100)}</small></td><td class="v">${eurP(x.tax)}</td><td style="white-space:normal;min-width:120px" class="${/verkaufen/.test(x.tip) ? 'dn' : ''}">${esc(x.tip)}</td><td style="white-space:nowrap"><button class="chip" data-pedit="${x.i}" style="padding:4px 8px" aria-label="bearbeiten">✎</button><button class="chip" data-pdel="${x.i}" style="padding:4px 9px">×</button></td></tr>`).join('')}</table></div>
    <p class="note">Reihenfolge nach Kaufdatum: zuerst gekauft = zuerst verkauft (so rechnet auch das Finanzamt). Steuer grob mit 26,375 %${r.art === 'E' ? ' auf 70 % des Gewinns (Teilfreistellung)' : ''}, ohne Pauschbetrag und Verlusttöpfe.</p>` : '<p class="note" style="margin-top:0">Trag deine Käufe ein – Ausführungspreis und Stückzahl, das Datum ist freiwillig. Gespeichert wird nur auf diesem Gerät.</p>'}
    <div class="pform"><label>Kaufkurs<span class="suf"><input id="pP" type="number" inputmode="decimal" step="any" min="0"><em>€</em></span></label><label>Anzahl<span class="suf"><input id="pN" type="number" inputmode="decimal" step="any" min="0"><em>Stück</em></span></label>
      <label>Kaufdatum <small class="mut">(freiwillig)</small><input id="pD" type="date" max="${new Date().toISOString().slice(0, 10)}"></label><input type="hidden" id="pE" value="">
      <button class="chip on" data-padd="${r.id}" id="pBtn">+ Tranche</button></div></div>` + txHtml(r); }
// ---------- Depot-Reiter: Positionen + Verlauf aus deinen Käufen/Verkäufen, verglichen mit All-World (gleiche Ein- und Auszahlungen)
let TX = {}; try { TX = JSON.parse(store('tx') || '{}') || {}; } catch (e) { TX = {}; }
const txSave = () => store('tx', JSON.stringify(TX));
const dnum = s => Math.floor(Date.parse(s + 'T12:00:00Z') / 864e5);
function depotEvents(){ const ev = {}; let undated = 0, oldImp = false;
  const RW = id => D.rows.find(r => r.id === id); for (const [id, L] of Object.entries(TX)) for (const x of L) { const f = x[1] > 0 ? spF(RW(id), x[0]) : spF(RW(id), x[0]); (ev[id] = ev[id] || []).push([dnum(x[0]), x[1] * f, x[2] / f]); }
  for (const [id, L] of Object.entries(POSA)) for (const t of L || []) { if (t.ref && TX[id]) continue; if (t.ref) oldImp = true; if (!t.d) { undated++; continue; } const f = spF(RW(id), t.d); (ev[id] = ev[id] || []).push([dnum(t.d), t.n * f, t.p / f]); }
  Object.values(ev).forEach(L => L.sort((a, b) => a[0] - b[0])); return {ev, undated, oldImp}; }

// Depot als Tabelle: Name, Stück, Ø Kaufkurs, Wert, Gewinn, %, Einschätzung – Spaltenkopf antippen = sortieren
let ASORT = (() => { try { return JSON.parse(store('dsort') || 'null') || {k: 'v', d: -1}; } catch (e) { return {k: 'v', d: -1}; } })();
const ACOLS = [['n', 'Aktie / ETF'], ['q', 'Stück'], ['a', 'Ø Kauf'], ['v', 'Positionswert'], ['g', 'Gewinn'], ['gp', 'Gewinn %'], ['t', 'Steuer bei Verkauf'], ['ga', 'Gewinn nach Verkauf'], ['k', 'Anzahl Käufe']];
const ini = s => { const w = String(s || '?').replace(/[^A-Za-zÄÖÜäöü0-9 ]/g, '').split(' ').filter(Boolean); return ((w[0] || '?')[0] + (w[1] ? w[1][0] : (w[0] || '')[1] || '')).toUpperCase(); };
const hueOf = s => { let h = 0; for (const ch of String(s)) h = (h * 31 + ch.charCodeAt(0)) % 360; return h; };
function depTab(L){ const val = (x, k) => k === 'n' ? x.r.n : k === 'k' ? x.k || 0 : k === 't' ? x.tx || 0 : k === 'ga' ? x.g - (x.tx || 0) : k === 'q' ? x.n : k === 'a' ? (x.n ? x.c / x.n : 0) : k === 'v' ? x.v : k === 'g' ? x.g : (x.c ? x.g / x.c : 0);
  const R = L.slice().sort((a, b) => { const A = val(a, ASORT.k), B = val(b, ASORT.k); return (typeof A === 'string' ? A.localeCompare(B) : A - B) * ASORT.d; });
  return `<div class="tw"><table class="atab"><thead><tr>${ACOLS.map(([k, l]) => `<th data-as="${k}" class="c-${k}${ASORT.k === k ? ' on' : ''}">${l}${ASORT.k === k ? (ASORT.d > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('')}</tr></thead><tbody>
    ${R.map(x => { const gp = x.c ? x.g / x.c * 100 : null; return `<tr data-id="${x.r.id}"${x.r.susp ? ' class="suspr"' : ''}><td class="c-n"><span class="acn"><span class="alg" style="background:hsl(${hueOf(x.r.n)} 45% 22%);color:hsl(${hueOf(x.r.n)} 80% 75%)">${esc(ini(x.r.n))}${logoImg(x.r, 'alg-i')}</span><span><b>${esc(x.r.n)}</b>${planBadge(x.r.id)}<small>${esc(x.r.sym)}${x.r.susp ? ` <span class="susp" title="Letzter Kurs vom ${esc(x.r.lastd || '')}">Handel ausgesetzt</span>` : x.r.sig ? ' ' + sgBadge(x.r.sig.a) : ''}</small></span></span></td>
      <td class="c-q">${INC ? '••' : x.n.toLocaleString('de-DE', {maximumFractionDigits: 4})}</td><td class="c-a">${eurP(x.n ? x.c / x.n : null)}</td><td class="c-v"><b>${eurP(x.v)}</b></td><td class="c-g ${cls(x.g)}">${eurP(x.g)}<small class="mgp">${pc1(gp)}</small></td><td class="c-gp ${cls(x.g)}">${pc1(gp)}</td><td class="c-t">${x.tx > 0.5 ? eurP(x.tx) : '<small class="mut">–</small>'}</td><td class="c-ga ${cls(x.g - (x.tx || 0))}">${eurP(x.g - (x.tx || 0))}</td><td class="c-k">${x.k || 0}</td></tr>`; }).join('')}</tbody></table></div>`; }
document.addEventListener('click', e => { const h = e.target.closest('[data-as]'); if (!h) return; e.stopPropagation(); const k = h.dataset.as; ASORT = ASORT.k === k ? {k, d: -ASORT.d} : {k, d: k === 'n' ? 1 : -1}; store('dsort', JSON.stringify(ASORT)); render(); }, true);
// v27: Anbieter-Symbol von der eigenen Website des Anbieters (DuckDuckGo-Symboldienst, Google als Ersatz) – sonst der Anfangsbuchstabe
const PVDOM = {Scalable: 'de.scalable.capital', 'Trade Republic': 'traderepublic.com', Bitvavo: 'bitvavo.com', Bitget: 'bitget.com'};
const pvIco = p => PVDOM[p] ? `<img class="apli" src="https://icons.duckduckgo.com/ip3/${PVDOM[p]}.ico" data-alt="https://www.google.com/s2/favicons?domain=${PVDOM[p]}&sz=64" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="if(this.dataset.alt){this.src=this.dataset.alt;this.removeAttribute('data-alt')}else this.remove()">` : '';
const APV = t => t.pv || 'Scalable', APVC = {Scalable: '#3ddc84', 'Trade Republic': '#f2f2f2', Bitvavo: '#3d7bff', Bitget: '#19c7d6', Andere: '#a78bfa'}, apvCol = p => APVC[p] || '#a78bfa';
let DEPNOW = null;
function realAll(){ const R = {}; for (const id of Object.keys(TX)) { const r = D.rows.find(x => x.id === id); if (!r) continue; const pvs = [...new Set((TX[id] || []).map(x => x[3] || 'Scalable'))];
    if (pvs.length < 2) { R[pvs[0] || 'Scalable'] = (R[pvs[0] || 'Scalable'] || 0) + txList(r).real; continue; }
    for (const pv of pvs) { const keep = TX[id]; TX[id] = keep.filter(x => (x[3] || 'Scalable') === pv); try { R[pv] = (R[pv] || 0) + txList(r).real; } finally { TX[id] = keep; } } } return R; }

// v71: Altersvorsorgedepot – Drei Stufen (Regel aus dem Sparplan-Test v70)
const AVD_ETF = {nq: ['Nasdaq-100-ETF', 'z. B. iShares Nasdaq 100 (IE00B53SZB19)'], w: ['Welt-ETF', 'z. B. Vanguard FTSE All-World (IE00BK5BQT80)'], cash: ['Geldmarkt-ETF', 'z. B. Xtrackers EUR Overnight Rate Swap (LU0290358497)']};
// v78: eigenes Altersvorsorgedepot – die App rechnet es selbst: Sparrate je Monat in den ETF der Regel, beim Stufenwechsel alles umschichten (steuerfrei),
//   Grundzulage 50 % auf die ersten 360 € und 25 % bis 1.800 € Eigenbeitrag im Jahr (+ 300 € je Kind ab 300 € Eigenbeitrag), gutgeschrieben im März des Folgejahres (angenommen).
const avdGet = (k, d) => { try { const v = localStorage.getItem('ak_avd_' + k); return v == null ? d : v; } catch (e) { return d; } };
const avdExtra = () => { try { return JSON.parse(localStorage.getItem('ak_avd_extra') || '[]'); } catch (e) { return []; } };
function avdZul(p, kids){ if (p < 120) return 0; return Math.min(p, 360) * 0.5 + Math.max(0, Math.min(p, 1800) - 360) * 0.25 + (p >= 300 ? kids * 300 : 0); }
// v83: Altersvorsorge – wählbar sind die Top 5 der Altersvorsorge-Rangliste (gleiche Namen wie dort), Haltung und Wechsel kommen aus der Rechnung ohne Steuer
const AVC = {'SXRV.DE': '#60a5fa', ALLW: '#34d399', cash: '#94a3b8', 'SXR8.DE': '#a78bfa', 'EXS1.DE': '#f59e0b', 'EXSA.DE': '#f472b6', 'IS3N.DE': '#fb923c', '4GLD.DE': '#eab308'}, AVPAL = ['#22d3ee', '#f87171', '#c084fc', '#4ade80', '#fbbf24', '#e879f9', '#2dd4bf'];
const avCol = (k, i) => AVC[k] || AVPAL[(i || 0) % AVPAL.length];
const avNm = k => k === 'cash' ? 'Geldmarkt-ETF' : k === 'ALLW' ? 'All-World-ETF' : k === 'SXRV.DE' ? 'Nasdaq-100-ETF' : k === 'SXR8.DE' ? 'S&P-500-ETF' : ((D.rows || []).find(r => r.sym === k) || {}).n || k;
const avWtxt = w => { const E = Object.entries(w || {}).filter(([, v]) => v >= 0.02).sort((a, b) => b[1] - a[1]), inv = E.reduce((a, [, v]) => a + v, 0); return E.length ? E.map(([k, v]) => `${Math.round(v * 100)} % ${avNm(k)}`).join(' · ') + (inv < 0.97 ? ` · ${Math.round((1 - inv) * 100)} % Geldmarkt` : '') : '100 % Geldmarkt-ETF'; };
function avdOpts(){ const G = D.avg || {}, sel = localStorage.getItem('ak_avd_strat') || 'drei', K = Object.keys(G).filter(k => G[k].rk && G[k].rk <= 5).sort((a, b) => G[a].rk - G[b].rk); if (G[sel] && !K.includes(sel)) K.push(sel); return K; }
function avdSel(){ const G = D.avg || {}, k = localStorage.getItem('ak_avd_strat') || 'drei'; if (G[k]) return k; const K = avdOpts(); return K.includes('drei') ? 'drei' : K[0] || 'drei'; }
function avdMine(A, rate, EV){ const px = A.px || {}, st = avdGet('start', '2027-01'), kids = +avdGet('kids', 0) || 0, X = avdExtra(), eur = x => Math.round(x).toLocaleString('de-DE') + ' €';
  const PM = {}; Object.keys(px).forEach(k => { PM[k === 'nq' ? 'SXRV.DE' : k === 'w' ? 'ALLW' : k] = new Map(px[k]); }); const anyK = Object.keys(px)[0]; if (!anyK) return '';
  const [sy, sm] = st.split('-').map(Number), sd = Date.UTC(sy, sm - 1, 1) / 864e5, today = Math.floor(Date.now() / 864e5);
  if (today < sd) return `<div class="note" style="margin-top:10px"><b>Mein Altersvorsorgedepot:</b> startet ${new Date(sd * 864e5).toLocaleDateString('de-DE', {month: 'long', year: 'numeric'})}. Ab dann rechnet die App hier jeden Monat mit: ${rate.toLocaleString('de-DE')} € in die ETFs der gewählten Strategie, dazu die Zulage (bei 1.800 € im Jahr 540 €).</div>`;
  const days = px[anyK].map(x => x[0]).filter(d => d >= sd), H = (EV || []).map(([d, w]) => [Date.parse(d + 'T00:00:00Z') / 864e5, w]);
  const wAt = d => { let w = null; for (const [x, y] of H) if (x < d) w = y; return w || (H.length ? H[H.length - 1][1] : {}); }, rf = (A.rf || 2) / 100;
  let u = {}, cash = 0, paid = 0, zul = 0, py = {}, last = null, lastM = null, wk = null; const log = [];
  const pxOf = (k, d) => (PM[k] && PM[k].get(d)) || 0, val = d => cash + Object.keys(u).reduce((a, k) => a + u[k] * pxOf(k, d), 0);
  const put = (x, d, w) => { let used = 0; Object.entries(w).forEach(([k, f]) => { const p = pxOf(k, d); if (p > 0 && f > 0) { u[k] = (u[k] || 0) + x * f * 0.999 / p; used += f; } }); cash += x * Math.max(0, 1 - used); };
  for (const d of days) { if (last != null) cash *= Math.pow(1 + rf, (d - last) / 365);
    const dt = new Date(d * 864e5), mon = dt.getUTCFullYear() * 12 + dt.getUTCMonth(), w = wAt(d), key = JSON.stringify(w);
    if (wk != null && key !== wk) { const v = val(d); u = {}; cash = 0; put(v, d, w); log.push([d, 'umgeschichtet → ' + avWtxt(w)]); } wk = key;
    if (mon !== lastM) { lastM = mon; const y = dt.getUTCFullYear(); put(rate, d, w); paid += rate; py[y] = (py[y] || 0) + rate;
      if (dt.getUTCMonth() === 2 && py[y - 1] && !py['z' + (y - 1)]) { const z = avdZul(py[y - 1], kids); py['z' + (y - 1)] = 1; if (z > 0) { put(z, d, w); zul += z; log.push([d, `Zulage für ${y - 1}: ${eur(z)}`]); } } }
    for (const [xd, xa] of X) { const xdd = Date.parse(xd + 'T00:00:00Z') / 864e5; if (xdd <= d && xdd > (last ?? -1e9)) { put(xa, d, w); paid += xa; const y = new Date(xdd * 864e5).getUTCFullYear(); py[y] = (py[y] || 0) + xa; log.push([d, `Sonderzahlung ${eur(xa)}`]); } }
    last = d; }
  const v = last != null ? val(last) : 0, yN = new Date().getFullYear(), exp = avdZul(py[yN] || 0, kids) + (py[yN - 1] && !py['z' + (yN - 1)] ? avdZul(py[yN - 1], kids) : 0), g = v - paid - zul;
  return `<div style="margin-top:12px"><b>Mein Altersvorsorgedepot</b> <small class="mut">(von der App gerechnet, Stand ${last != null ? new Date(last * 864e5).toLocaleDateString('de-DE') : '–'})</small>
    <div class="mrow"><span>Wert jetzt</span><b>${eur(v)}</b></div><div class="mrow"><span>selbst eingezahlt</span><span>${eur(paid)}</span></div><div class="mrow"><span>Zulagen gutgeschrieben</span><span>${eur(zul)}</span></div>
    <div class="mrow"><span>Zulage erwartet (noch nicht gebucht)</span><span>${eur(exp)}</span></div><div class="mrow"><span>Kursgewinn</span><b class="${g >= 0 ? 'pos' : 'neg'}">${eur(g)}</b></div>
    ${log.length ? `<small class="mut">Zuletzt: ${log.slice(-3).reverse().map(x => new Date(x[0] * 864e5).toLocaleDateString('de-DE') + ' ' + x[1]).join(' · ')}</small>` : ''}
    <p class="note">Gerechnet mit den Schlusskursen der ETFs (Geldmarkt mit dem aktuellen Zins), Zulage angenommen im März des Folgejahres. Weicht dein echtes Depot ab, trage Sonderzahlungen unter „Regel und Einstellungen“ ein.</p></div>`; }
let avYearsOpen = false;
function avdTable(hist){ if (!hist || !hist.length) return ''; const by = {}, seen = []; hist.forEach(([d, k]) => { const y = +d.slice(0, 4), m = +d.slice(5, 7); (by[y] = by[y] || {})[m] = k; if (!seen.includes(k)) seen.push(k); });
  const yrs = Object.keys(by).map(Number).sort((a, b) => b - a), recent = yrs.slice(0, 3), old = yrs.slice(3), MN = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'], ci = {}; seen.filter(k => k !== 'cash').forEach((k, i) => ci[k] = i);
  const row = y => `<tr><td style="padding-right:8px"><b>${y}</b></td>${MN.map((_, m) => { const k = by[y][m + 1]; return `<td style="padding:2px"><span title="${k ? avNm(k) : ''}" style="display:block;height:16px;min-width:14px;border-radius:3px;background:${k ? avCol(k, ci[k]) : 'transparent'};${k ? '' : 'border:1px dashed var(--line)'}"></span></td>`; }).join('')}</tr>`;
  return `<div class="tw" style="margin-top:10px"><table style="border-collapse:separate;width:100%"><thead><tr><th></th>${MN.map(m => `<th style="text-align:center;font-weight:500" class="mut">${m}</th>`).join('')}</tr></thead><tbody>${recent.map(row).join('')}${avYearsOpen ? old.map(row).join('') : ''}</tbody></table></div>
    ${old.length ? `<button class="more" data-avyears="1">${avYearsOpen ? '▴ ältere Jahre zuklappen' : `▾ ältere Jahre (${old[old.length - 1]}–${old[0]})`}</button>` : ''}
    <div class="legend" style="margin-top:6px">${seen.map(k => `<span><i style="background:${avCol(k, ci[k])}"></i>${esc(avNm(k))}</span>`).join('')}</div>
    <small class="mut">Stand jeweils am Monatsende (größter Anteil), gerechnet seit ${hist[0][0].slice(0, 4)} mit den ETF-Kursen der App.</small>`; }
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-avyears]'); if (!b) return; avYearsOpen = !avYearsOpen; if (tab === 'dep') { const y_ = window.scrollY; render(); window.scrollTo(0, y_); } });
document.addEventListener('change', e => { const r = e.target.closest && e.target.closest('[data-avds]'); if (!r || !r.checked) return; try { localStorage.setItem('ak_avd_strat', r.value); } catch (x) {}
  if (tab === 'dep') { const y_ = window.scrollY; render(); window.scrollTo(0, y_); } try { if (window.OPS_AVDSYNC) { const m = $('avdmsg'); if (m) m.textContent = 'speichert …'; window.OPS_AVDSYNC().then(ok => { const m = $('avdmsg'); if (m) m.textContent = ok ? 'Gespeichert ✓ – Benachrichtigungen folgen ab dem nächsten Lauf dieser Strategie.' : 'Auf diesem Gerät gespeichert. Damit auch die Benachrichtigungen umstellen, einmal unter „Mehr“ mit GitHub verbinden und die Strategie erneut wählen.'; }); } } catch (x) {} });
function avdDep(sk){ const R = D.lstr && D.lstr.dep && D.lstr.dep[sk]; if (!R) return `<p class="note">Den Einzahl-Vergleich gibt es für Drei Stufen, Zwei Stufen und die Kredit-Regel (lange Daten ab 1929). Für diese Strategie fehlen die langen Daten.</p>`;
  const N = {plan: '150 € jeden Monat (Sparplan)', jan: '1.800 € auf einmal im Januar', gm: 'sammeln, einzahlen wenn die Regel auf Geldmarkt steht', staffel: 'mehr einzahlen, je tiefer der Markt unter dem Hoch'}, f = x => x == null ? '–' : x.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + '×';
  return ['10', '20'].filter(L => R[L]).map(L => `<div style="margin-top:8px"><b>${L} Jahre</b> <small class="mut">(${R[L].plan.n} Zeiträume, je ein Start pro Jahr)</small><div class="tw"><table><tr><th>Einzahlen</th><th class="v">Vielfaches (Median)</th><th class="v">schlechtester Fall</th><th class="v">besser als Sparplan</th></tr>${Object.keys(N).filter(v => R[L][v]).map(v => `<tr><td style="white-space:normal">${N[v]}</td><td class="v">${f(R[L][v].med)}</td><td class="v">${f(R[L][v].min)}</td><td class="v">${R[L][v].besser == null ? '–' : R[L][v].besser + ' %'}</td></tr>`).join('')}</table></div></div>`).join('')
    + `<p class="note">Jede Variante zahlt jedes Jahr genau 1.800 € ein (volle Zulage) – was bis Dezember noch fehlt, geht im Dezember hinein. Geld, das noch wartet, liegt auf dem Tagesgeld. Vielfaches = Endwert ÷ eingezahlt, ohne Zulage, vor Steuern, S&P vor 1985 als Ersatz für den Nasdaq.</p>`; }
function avdCard(){ const A0 = D.avd || {}; if (!A0.stage && !D.avg) return ''; const G = D.avg || {}, sk = avdSel(), Gx = G[sk], alt = (A0.alt || {})[sk];
  const rate = +(localStorage.getItem('ak_avd_rate') || 150), dd = s => s ? new Date(s + 'T12:00:00').toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'}) : '–';
  const sg = x => (x > 0 ? '+' : '') + String(x).replace('.', ',') + ' %', W = Gx ? Gx.hold : {}, top = Object.keys(W).sort((a, b) => W[b] - W[a])[0], col = top ? avCol(top, 0) : AVC.cash;
  const lineRow = (nm, o) => o ? `<div style="margin-top:8px"><div>${nm}</div><span><b class="${o.pct > 0 ? 'pos' : 'neg'}">${sg(o.pct)}</b> <small class="mut">zur 10-Monats-Linie (Monatsende)${o.live != null ? ` · jetzt ${sg(o.live)}, vorläufig` : ''}</small></span></div>` : '';
  const AV = (() => { try { return rowsAV(); } catch (e) { return []; } })(), opts = avdOpts(), nmOf = k => (G[k] && G[k].n) || PS[k] || k;
  const fl = (lab, inner) => `<div style="display:grid;grid-template-columns:170px auto;align-items:center;gap:10px;margin:6px 0"><span>${lab}</span><span style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">${inner}</span></div>`;
  const inp = 'background:var(--card2,#1f2430);color:var(--fg,#e5e7eb);border:1px solid var(--line);border-radius:10px;padding:6px 10px;color-scheme:dark';
  return `<h2>Altersvorsorge</h2><div class="card">
    <details class="avsel" style="margin-bottom:10px"><summary>Strategie: <b>${esc(nmOf(sk))}</b> <small class="mut">– antippen zum Ändern</small></summary>
      ${opts.map(k => { const i = AV.findIndex(r => r.k === k); return `<label style="display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid var(--line);cursor:pointer"><input type="radio" name="avds" data-avds value="${k}"${k === sk ? ' checked' : ''} style="margin-top:3px"><span><b>${esc(nmOf(k))}</b><br><small class="mut">${i >= 0 ? `Platz ${i + 1} der Altersvorsorge-Rangliste · Note ${Math.round(AV[i].sc * 100)} · ${pp(AV[i].ret)} seit ${dstr(AV[i].s)}` : 'nicht mehr unter den Top 5'}</small></span></label>`; }).join('')}
      <p class="note">Zur Wahl stehen die Top 5 der Rangliste „Altersvorsorgedepot“ (Reiter Strategien). Nach dieser Strategie richten sich Haltung, Umschicht-Benachrichtigung und die Rechnung „Mein Altersvorsorgedepot“.</p><small class="mut" id="avdmsg"></small></details>
    <div style="display:flex;align-items:center;gap:12px"><span style="flex:none;width:14px;height:14px;border-radius:50%;background:${col}"></span><div><div class="big" style="font-size:20px">${esc(avWtxt(W))}</div><small class="mut">so seit ${dd(Gx ? Gx.since : A0.since)}</small></div></div>
    <p class="note">Sparplan diesen Monat: <b>${rate.toLocaleString('de-DE')} €</b> → ${esc(avWtxt(W))}. Der ganze Bestand gehört ebenfalls so verteilt. Geprüft wird bei jedem Lauf; ändert sich die Haltung, kommt eine Benachrichtigung.</p>
    ${sk === 'drei' ? lineRow('S&P 500 (entscheidet: drin oder Geldmarkt)', A0.sp) + lineRow('Nasdaq 100 (entscheidet: Nasdaq oder Welt)', A0.nq) : ''}
    ${alt && alt.sp200 && alt.sp200.pct != null ? `<div style="margin-top:8px"><div>S&P 500 zur 200-Tage-Linie (rein über +3 %, raus unter −3 %)</div><b class="${alt.sp200.pct > 0 ? 'pos' : 'neg'}">${sg(alt.sp200.pct)}</b></div>` : ''}
    ${sk === 'zweik' && alt && alt.kred ? `<div style="margin-top:8px"><div>Kreditaufschlag (BAA − AAA, 2 Monate verzögert)</div><b class="${alt.kred.stress ? 'neg' : 'pos'}">${String(alt.kred.jetzt).replace('.', ',')} Punkte</b> <small class="mut">Warnung ab ${alt.kred.grenze == null ? '–' : String(alt.kred.grenze).replace('.', ',')} · ${alt.kred.stress ? 'warnt' : 'unauffällig'}</small></div>` : ''}
    ${Gx ? avdTable(Gx.hist) : ''}
    <details style="margin-top:10px"><summary>Einzahlen: Sparplan oder anders?</summary>${avdDep(sk)}</details>
    <details style="margin-top:8px"><summary>Regel und Einstellungen</summary><p class="note">${esc((D.prules[sk] || []).join(' '))} Im Altersvorsorgedepot ist Umschichten steuerfrei. ETF-Vorschläge: vor dem Kauf prüfen, ob der Anbieter sie im Altersvorsorgedepot führt (Risikoklasse höchstens 5).</p>
      ${fl('Sparrate je Monat', `<input type="number" min="0" step="10" value="${rate}" data-avdrate style="width:100px;${inp}"> €`)}
      ${fl('Start des Sparplans', `<input type="month" value="${avdGet('start', '2027-01')}" data-avdset="start" style="width:160px;${inp}">`)}
      ${fl('Kinder mit Kinderzulage', `<input type="number" min="0" step="1" value="${+avdGet('kids', 0)}" data-avdset="kids" style="width:100px;${inp}">`)}
      ${fl('Sonderzahlung', `<input type="date" data-avdxd style="width:160px;${inp}"><input type="number" min="0" step="10" placeholder="Betrag" data-avdxa style="width:100px;${inp}"> € <button class="btn" data-avdxadd style="${inp};cursor:pointer">hinzufügen</button>`)}
      ${avdExtra().map((x, i) => `<div class="mrow"><span>${new Date(x[0] + 'T12:00:00').toLocaleDateString('de-DE')} · ${x[1].toLocaleString('de-DE')} €</span><button class="btn" data-avdxdel="${i}">löschen</button></div>`).join('')}</details>
    ${avdMine(A0, rate, Gx ? Gx.ev : [])}
  </div>`; }
document.addEventListener('change', e => { const a = e.target.closest && e.target.closest('[data-avdset]'); if (a) { try { localStorage.setItem('ak_avd_' + a.dataset.avdset, a.value); } catch (x) {} if (tab === 'dep') { const y_ = window.scrollY; render(); window.scrollTo(0, y_); } } });
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-avdxadd],[data-avdxdel]'); if (!b) return; const X = avdExtra();
  if (b.dataset.avdxdel != null) { if (!sure('Diese Sonderzahlung löschen?')) return; X.splice(+b.dataset.avdxdel, 1); }
  else { const d = (document.querySelector('[data-avdxd]') || {}).value, a = +((document.querySelector('[data-avdxa]') || {}).value || 0); if (!d || !(a > 0)) return; X.push([d, a]); X.sort((p, q) => p[0] < q[0] ? -1 : 1); }
  try { localStorage.setItem('ak_avd_extra', JSON.stringify(X)); } catch (x) {} if (tab === 'dep') { const y_ = window.scrollY; render(); window.scrollTo(0, y_); } });
document.addEventListener('change', e => { const i = e.target.closest && e.target.closest('[data-avdrate]'); if (!i) return; try { localStorage.setItem('ak_avd_rate', String(Math.max(0, +i.value || 0))); } catch (x) {} if (tab === 'dep') { const y_ = window.scrollY; render(); window.scrollTo(0, y_); } });
// v78: Eckert-Alarm – Depot-Aktien, die 25 % unter ihrem Jahreshoch liegen (nur auf dem Handy abgeglichen, nichts verlässt das Gerät)
function eckCard(ids){ const J = (D.eck && D.eck.jetzt) || []; if (!J.length) return ''; const by = {}; ids.forEach(id => { const r = D.rows.find(x => x.id === id); if (r) by[r.sym] = r; });
  const L = J.filter(x => by[x[0]]).sort((a, b) => a[1] - b[1]); if (!L.length) return ''; const dd = d => new Date(d * 864e5).toLocaleDateString('de-DE');
  return `<h2>Eckert-Alarm</h2><div class="card">${L.map(x => `<div class="mrow"><span>🔔 <b>${esc(by[x[0]].n)}</b><small class="mut"> seit ${dd(x[2])}${x[3] ? '' : ' · Markt war im Abschwung'}</small></span><b class="${cls(-1)}">${String(x[1]).replace('.', ',')} %</b></div>`).join('')}
    <p class="note">Liegt 25 % oder mehr unter dem 52-Wochen-Hoch. Fiel das bei normalem Markt, ist das ein Grund genauer hinzusehen: schlechte Nachrichten zur Firma? Dann halten, verkleinern oder verkaufen – deine Entscheidung. ${(() => { try { const x = D.eck.ev['25'].norm['252']; return `Im Test liefen ${x.schlechter} % solcher Aktien in den 12 Monaten danach schlechter als der Markt, einige erholten sich aber stark.`; } catch (e) { return ''; } })()}</p></div>`; }
function depotHtml(){ const ids = Object.keys(POSA).filter(k => POSA[k] && POSA[k].length && D.rows.find(r => r.id === k)), {undated, oldImp} = depotEvents();
  if (!ids.length) return `<h2>Depot</h2><div class="card"><p class="note" style="margin-top:0">Noch keine Positionen. Trag Käufe bei einem Wert unter „Meine Position“ ein oder lies unter „Mehr → Meine Daten“ deine Scalable-Datei ein.</p></div>` + soldHtml() + avdCard() + impCard();
  let C = 0, V = 0; const P = {}, RA = realAll();
  ids.forEach(id => { const r = D.rows.find(x => x.id === id), all = POSA[id], pvs = [...new Set(all.map(APV))];
    pvs.forEach(pv => { POSA[id] = all.filter(t => APV(t) === pv); let o; try { o = posCalc(r); } finally { POSA[id] = all; } const {S, T} = o, tx = S.t;
      C += S.c; V += S.v; const g = P[pv] = P[pv] || {L: [], c: 0, v: 0, t: 0}; g.c += S.c; g.v += S.v; g.t += tx || 0; g.L.push({r, S, v: S.v, c: S.c, g: S.v - S.c, n: S.n, k: T.length, tx}); }); });
  DEPNOW = {V, C}; const RT = Object.values(RA).reduce((a, x) => a + x, 0), GT = V - C + RT, order = ['Scalable', 'Trade Republic'].filter(p => P[p]).concat(Object.keys(P).filter(p => !['Scalable', 'Trade Republic'].includes(p)));
  const multi = order.length > 1, VIS = advis();
  const TT = Object.values(P).reduce((a, g) => a + (g.t || 0), 0), head = (lbl, v, g, base, sz) => `<div class="dvl"><div><small class="mut">${lbl}</small><div class="${sz}">${eurP(v)}</div></div><div><small class="mut">${RT ? 'Gesamtgewinn inkl. Verkäufe' : 'Gewinn'}</small><div class="${sz} ${cls(g)}">${eurP(g)} · ${pc1(base ? g / base * 100 : null)}</div></div>${TT > 0.5 ? `<div><small class="mut">Steuer bei Verkauf ca.</small><div class="${sz}" style="font-size:18px">${eurP(TT)}</div></div>` : ''}</div>`;
  return `<h2>Depot</h2><div class="card">${head('Gesamtdepotwert', V, GT, C, 'big')}
      ${RT ? `<p class="note" style="margin:4px 0 0">Gewinn inkl. ${eurP(RT)} realisiert aus Verkäufen.</p>` : ''}
      ${multi ? `<div class="dleg" style="margin-top:8px">${order.map(p => `<span><button class="vdot${VIS['p:' + p] !== 0 ? ' on' : ''}" data-advis="p:${esc(p)}" style="--c:${apvCol(p)}"></button>${esc(p)}</span>`).join('')}</div>` : ''}
      ${cbarHtml(`<span class="seg" id="dpseg">${DPERS.map(([k, l]) => `<button data-dper="${k}" class="${DPER() === k ? 'on' : ''}">${l}</button>`).join('')}</span>`, `<span class="seg" id="dmseg"><button data-dm="eur" class="${DM() === 'eur' ? 'on' : ''}">€</button><button data-dm="pct" class="${DM() === 'pct' ? 'on' : ''}">%</button></span>`)}
      <div class="chart" id="dc" style="height:240px"></div><div class="tstrip" id="dcs">${HINT()}</div><div class="dleg" id="dleg"><span class="mut">Verlauf wird berechnet …</span></div><div id="dsum"></div>
      ${undated ? `<p class="note">${undated} Kauf/Käufe ohne Datum fehlen im Verlauf – Datum beim Wert nachtragen.</p>` : ''}
      ${oldImp ? `<p class="note">Deine Scalable-Käufe sind noch ohne Verkäufe gespeichert. Für einen genauen Verlauf: unter „Mehr → Meine Daten“ auf „Einlesen zurücksetzen“ tippen und die Datei noch einmal einlesen.</p>` : ''}</div>
    <input class="search" id="dq" type="search" placeholder="In deinem Depot suchen: Name, ISIN oder Kürzel" autocomplete="off" style="margin:14px 0 0">
    ${order.map(p => { const g = P[p], rl = RA[p] || 0; return `<div class="card apv" style="padding:12px"><div class="aph"><b><span class="apl" style="background:${apvCol(p)}">${esc(p[0])}${pvIco(p)}</span>${esc(p)}</b><span class="dhv"><span><small class="mut">Depotwert</small><b>${eurP(g.v)}</b></span><span><small class="mut">Aktuell investiert</small><b>${eurP(g.c)}</b></span><span><small class="mut">Gewinn</small><b class="${cls(g.v - g.c + rl)}">${eurP(g.v - g.c + rl)} · ${pc1(g.c ? (g.v - g.c + rl) / g.c * 100 : null)}</b></span><span><small class="mut">Steuer ca.</small><b>${eurP(g.t || 0)}</b></span></span></div>
      ${depTab(g.L)}${closedHtml(p)}</div>`; }).join('')}
    ${Object.keys(RA).filter(p => !P[p]).map(p => `<div class="card apv" style="padding:12px"><div class="aph"><b><span class="apl" style="background:${apvCol(p)}">${esc(p[0])}${pvIco(p)}</span>${esc(p)}</b><span class="dhv"><span><small class="mut">Gewinn aus Verkäufen</small><b class="${cls(RA[p])}">${eurP(RA[p])}</b></span></span></div>${closedHtml(p)}</div>`).join('')}<p class="note">Ein Tipp auf eine Zeile öffnet den Wert mit „Meine Transaktionen“. Gewinn oben inkl. Verkäufe; in der Tabelle der Gewinn der noch gehaltenen Stücke. Ohne Dividenden. Kurse in Euro, Stand ${new Date(D.updated).toLocaleString('de-DE', {dateStyle: 'short', timeStyle: 'short'})}.</p>${avdCard()}<div id="drisk"></div>${impCard()}`; }
// v27: „Datei einlesen“ – in allen drei Apps ganz unten (hier: Depot). Die App erkennt Scalable oder Trade Republic selbst.
function impCard(){ return `<h2>Datei einlesen</h2><div class="card"><p class="note" style="margin-top:0">Export von <b>Scalable</b> (Transaktionen als CSV) oder <b>Trade Republic</b> (Profil → Kontoauszüge → Transaktionsexport). Die App erkennt den Anbieter selbst, schon übernommene Buchungen werden übersprungen. Die Datei bleibt auf deinem Gerät – danach aus Downloads und Mails löschen.</p>
    <div class="btnrow"><button class="chip on" data-bk="csv">Datei einlesen</button>${store('imp') && store('imp') !== '[]' ? '<button class="chip" data-imp="reset">Einlesen zurücksetzen</button>' : ''}</div><input type="file" id="fCsv" accept=".csv,text/csv,text/plain" hidden><div id="impBox"></div></div>`; }
// v28: Suche im Depot – blendet in allen Anbieter-Tabellen die Zeilen aus, die nicht passen
document.addEventListener('input', e => { if (e.target.id !== 'dq') return; const v = e.target.value.trim().toLowerCase();
  document.querySelectorAll('.apv tr[data-id], .apv .row[data-id]').forEach(tr => { const r = D.rows.find(x => x.id === tr.dataset.id); tr.style.display = !v || (r && [r.n, r.isin, r.wkn, r.sym].some(x => String(x || '').toLowerCase().includes(v))) ? '' : 'none'; }); });
function advis(){ try { return JSON.parse(store('advis') || '{}') || {}; } catch (e) { return {}; } }
document.addEventListener('click', e => { const b = e.target.closest('[data-advis]'); if (!b) return; const v = advis(), k = b.dataset.advis; v[k] = v[k] === 0 ? 1 : 0; store('advis', JSON.stringify(v)); render(); });   // v28: Seite neu zeichnen statt einen zweiten Chart anzuhängen (Fehler: Anbieter-Linie ein/aus verdoppelte den Chart)
const DM = () => INC ? 'pct' : (store('dm') || 'eur');
document.addEventListener('click', e => { const b = e.target.closest('[data-dm]'); if (!b) return; if (INC && b.dataset.dm === 'eur') { alertBox('Im Inkognito-Modus nur Prozent'); return; } store('dm', b.dataset.dm); render(); });
const BMID = () => ['IUSQ_DE', 'VWCE_DE', 'EUNL_DE'].find(id => D.rows.some(r => r.id === id));
const pxCache = {};
async function pxOf(id){ if (pxCache[id]) return pxCache[id]; try { const j = await (await fetch('data/' + id + '.json')).json(); pxCache[id] = j; return j; } catch (e) { return null; } }
function ffill(j, start, N){ const o = new Float64Array(N).fill(NaN); if (!j) return o; let k = 0, last = NaN; for (let d = 0; d < N; d++) { while (k < j.t.length && j.t[k] <= start + d) { const v = j.c[k]; if (v != null && isFinite(v) && v > 0) last = v; k++; }   /* v29: Lücken/Nullen im Kursverlauf überspringen */ o[d] = last; } return o; }
// v31: Zeitraum für den Depot-Chart (wie bei den anderen Charts)
const DPERS = [['1w', '1W', 8], ['1m', '1M', 31], ['6m', '6M', 183], ['1j', '1J', 366], ['5j', '5J', 1827], ['max', 'Max', 0]], DPER = () => store('dper') || 'max';
function dperApply(ch){ if (!ch) return; const p = DPERS.find(x => x[0] === DPER()); if (!p || !p[2]) return; const end = Math.floor(Date.now() / 864e5); try { ch.timeScale().setVisibleRange({from: (end - p[2]) * 86400, to: end * 86400}); } catch (e) {} }
document.addEventListener('click', e => { const b = e.target.closest('[data-dper]'); if (!b) return; store('dper', b.dataset.dper); render(); });
// v88: Risiko-Check fürs Depot – nur auf diesem Gerät gerechnet (Positionen verlassen das Gerät nicht)
async function riskCard(){ const el = $('drisk'); if (!el) return; const ids = Object.keys(POSA).filter(k => POSA[k] && POSA[k].length && D.rows.find(r => r.id === k)); if (!ids.length) { el.innerHTML = ''; return; }
  const H = ids.map(id => { const r = D.rows.find(x => x.id === id); let v = 0; try { v = posCalc(r).S.v; } catch (e) {} return {id, r, v}; }).filter(h => h.v > 0); const V = H.reduce((a, h) => a + h.v, 0); if (!(V > 0)) { el.innerHTML = ''; return; }
  H.forEach(h => h.w = h.v / V); H.sort((a, b) => b.w - a.w);
  const etf = r => r.art !== 'A', grp = f => { const o = {}; H.forEach(h => { const k = f(h.r); o[k] = (o[k] || 0) + h.w; }); return Object.entries(o).sort((a, b) => b[1] - a[1]); };
  const SN_ = D.sectn || {}, sec = grp(r => etf(r) ? 'ETFs / Fonds' : (SN_[r.sec] || (D.sectn && D.sectn[r.sec]) || 'unbekannt')), cty = grp(r => etf(r) ? 'ETFs / Fonds' : ({US: 'USA', DE: 'Deutschland', NL: 'Niederlande', FR: 'Frankreich', GB: 'Großbritannien', CH: 'Schweiz', JP: 'Japan', CN: 'China', KY: 'China/HK (Kaiman)', HK: 'Hongkong', DK: 'Dänemark', IE: 'Irland', CA: 'Kanada', TW: 'Taiwan', KR: 'Korea', SE: 'Schweden', ES: 'Spanien', IT: 'Italien', BE: 'Belgien', FI: 'Finnland', NO: 'Norwegen', AU: 'Australien'}[(r.isin || '').slice(0, 2)] || (r.isin || '??').slice(0, 2))), cur = grp(r => r.cur || '?');
  const bar = (L, n = 6) => `<div class="rkb">${L.slice(0, n).map(([k, w]) => `<div><span>${esc(k)}</span><i style="width:${Math.max(2, w * 100)}%"></i><b>${(w * 100).toLocaleString('de-DE', {maximumFractionDigits: 0})} %</b></div>`).join('')}${L.length > n ? `<div><span class="mut">übrige ${L.length - n}</span><i style="width:${Math.max(2, L.slice(n).reduce((a, x) => a + x[1], 0) * 100)}%"></i><b>${(L.slice(n).reduce((a, x) => a + x[1], 0) * 100).toLocaleString('de-DE', {maximumFractionDigits: 0})} %</b></div>` : ''}</div>`;
  el.innerHTML = `<h2>Risiko-Check</h2><div class="card"><p class="note" style="margin-top:0">Wird berechnet …</p></div>`;
  const bid = BMID(), J = await Promise.all([bid ? pxOf(bid) : null, ...H.map(h => pxOf(h.id))]); if (tab !== 'dep' || !$('drisk')) return;
  const end = Math.floor(Date.now() / 864e5), N = 260, st = end - 400, ret = j => { const a = ffill(j, st, 401), r = []; for (let d = 1; d < 401; d++) r.push(a[d] > 0 && a[d - 1] > 0 && a[d] !== a[d - 1] ? Math.log(a[d] / a[d - 1]) : NaN); return r; };
  const RB = J[0] ? ret(J[0]) : null, RH = J.slice(1).map(j => j ? ret(j) : null), okd = RB ? RB.map((x, d) => isFinite(x) && H.every((h, i) => !RH[i] || isFinite(RH[i][d]))) : null;
  const corr = (a, b) => { let n = 0, sa = 0, sb = 0, saa = 0, sbb = 0, sab = 0; for (let d = 0; d < a.length; d++) { if (!okd[d] || !isFinite(a[d]) || !isFinite(b[d])) continue; n++; sa += a[d]; sb += b[d]; saa += a[d] * a[d]; sbb += b[d] * b[d]; sab += a[d] * b[d]; } if (n < 60) return null; const ca = saa / n - (sa / n) ** 2, cb = sbb / n - (sb / n) ** 2; return ca > 0 && cb > 0 ? (sab / n - sa / n * sb / n) / Math.sqrt(ca * cb) : null; };
  let beta = null, vol = null, mc = null, pairs = [];
  if (RB && okd && okd.filter(Boolean).length > 100) { const pr = RB.map((_, d) => H.reduce((a, h, i) => a + h.w * (RH[i] && isFinite(RH[i][d]) ? RH[i][d] : 0), 0)); let n = 0, sp = 0, sb = 0, spp = 0, sbb = 0, spb = 0;
    for (let d = 0; d < pr.length; d++) { if (!okd[d]) continue; n++; sp += pr[d]; sb += RB[d]; spp += pr[d] ** 2; sbb += RB[d] ** 2; spb += pr[d] * RB[d]; }
    const vb = sbb / n - (sb / n) ** 2; beta = vb > 0 ? (spb / n - sp / n * sb / n) / vb : null; vol = Math.sqrt(Math.max(0, spp / n - (sp / n) ** 2) * 252) * 100;
    let sw = 0, sc = 0; for (let i = 0; i < H.length; i++) for (let k = i + 1; k < H.length; k++) { if (!RH[i] || !RH[k]) continue; const c = corr(RH[i], RH[k]); if (c == null) continue; const w = H[i].w * H[k].w; sw += w; sc += w * c; pairs.push([c, H[i].r.n, H[k].r.n]); }
    mc = sw > 0 ? sc / sw : null; pairs.sort((a, b) => b[0] - a[0]); }
  // echte Krisen mit den heutigen Gewichten (soweit Kurse da sind)
  const crisis = (a, b) => { let sw = 0, sr = 0; H.forEach((h, i) => { const j = J[i + 1]; if (!j || !j.t || j.t[0] > a) return; const x = ffill(j, a, b - a + 1); let pk = 0, dd = 0; for (const v of x) { if (!(v > 0)) continue; pk = Math.max(pk, v); dd = Math.min(dd, v / pk - 1); } sw += h.w; sr += h.w * dd; }); return sw > 0.5 ? {dd: sr / sw * 100, cov: sw * 100} : null; };
  const dn = s_ => Math.floor(Date.parse(s_) / 864e5), C20 = crisis(dn('2020-02-19'), dn('2020-03-23')), C22 = crisis(dn('2022-01-03'), dn('2022-10-12'));
  const L = D.lstr && D.lstr.s && D.lstr.s.allw, ddIn = (a, b) => { if (!L || !L.c) return null; let pk = 0, dd = 0; L.c.forEach(([y, m, v]) => { const k = y * 12 + m; if (k < a || k > b) return; pk = Math.max(pk, v); dd = Math.min(dd, v / pk - 1); }); return dd * 100; }, D08 = ddIn(2007 * 12 + 10, 2009 * 12 + 3), D00 = ddIn(2000 * 12 + 3, 2002 * 12 + 10);
  const top = H[0], top3 = H.slice(0, 3).reduce((a, h) => a + h.w, 0), P1 = x => x == null ? '–' : (Math.round(x * 10) / 10).toLocaleString('de-DE');
  const warn = []; if (top.w > 0.2) warn.push(`Größte Position <b>${esc(top.r.n)}</b> ist ${P1(top.w * 100)} % des Depots.`); if (sec[0] && sec[0][0] !== 'ETFs / Fonds' && sec[0][1] > 0.35) warn.push(`${P1(sec[0][1] * 100)} % in einer Branche (${esc(sec[0][0])}).`); if (mc != null && mc > 0.6) warn.push(`Die Positionen laufen stark gemeinsam (Ø Gleichlauf ${P1(mc)}) – sie streuen das Risiko wenig.`);
  el.innerHTML = `<h2>Risiko-Check</h2><div class="card">
    ${warn.length ? `<div class="note" style="margin-top:0;color:var(--warn,#f59e0b)">${warn.join('<br>')}</div>` : '<p class="note" style="margin-top:0">Keine auffällige Häufung.</p>'}
    <div class="rkg"><div><small class="mut">Schwankung pro Jahr</small><b>${vol == null ? '–' : P1(vol) + ' %'}</b></div><div><small class="mut">Beta zum Welt-ETF</small><b>${P1(beta)}</b></div><div><small class="mut">Ø Gleichlauf der Positionen</small><b>${P1(mc)}</b></div><div><small class="mut">Top 3 Positionen</small><b>${P1(top3 * 100)} %</b></div></div>
    <div class="rkc"><div><small class="mut">Branchen</small>${bar(sec)}</div><div><small class="mut">Länder (Firmensitz)</small>${bar(cty)}</div><div><small class="mut">Handelswährung</small>${bar(cur)}</div></div>
    <p style="margin:10px 0 4px"><b>Stresstest</b> <small class="mut">– wie tief dein heutiges Depot gefallen wäre</small></p>
    <div class="rkg">${C20 ? `<div><small class="mut">Corona-Crash 2020 (echt)</small><b class="${cls(-1)}">${P1(C20.dd)} %</b></div>` : ''}${C22 ? `<div><small class="mut">Zinsschock 2022 (echt)</small><b class="${cls(-1)}">${P1(C22.dd)} %</b></div>` : ''}${beta != null && D08 != null ? `<div><small class="mut">Finanzkrise 2008 (geschätzt)</small><b class="${cls(-1)}">${P1(Math.max(-100, beta * D08))} %</b></div>` : ''}${beta != null && D00 != null ? `<div><small class="mut">Dotcom 2000–02 (geschätzt)</small><b class="${cls(-1)}">${P1(Math.max(-100, beta * D00))} %</b></div>` : ''}</div>
    ${pairs.length ? `<p class="note">Am stärksten gleichlaufend: ${pairs.slice(0, 3).map(p => `${esc(p[1])} & ${esc(p[2])} (${P1(p[0])})`).join(' · ')}</p>` : ''}
    <p class="note">„Echt“ = Tiefstand je Position mit den heutigen Gewichten (nur Positionen, die damals schon Kurse hatten${C20 ? `, 2020: ${P1(C20.cov)} % des Depots` : ''}). „Geschätzt“ = Beta × Rückgang des S&P 500 (Monatswerte) – grob. Gleichlauf 1 = laufen immer gleich, 0 = unabhängig. Alles aus den Kursen der letzten 12 Monate, nur auf diesem Gerät gerechnet. Zinsempfindlichkeit zeigt am ehesten der Zinsschock 2022.</p></div>`; }
async function depotChart(){ const el = $('dc'); if (!el) return; const {ev} = depotEvents(), ids = Object.keys(ev).filter(id => ev[id].length); if (!ids.length) { $('dleg').innerHTML = '<span class="mut">Für den Verlauf brauchen die Käufe ein Datum.</span>'; return; }
  const end = Math.floor(Date.now() / 864e5), start = Math.min(...ids.map(id => ev[id][0][0])), N = end - start + 1; if (N < 2) return;
  const bid = BMID(), [bj, ...J] = await Promise.all([pxOf(bid), ...ids.map(pxOf)]); if (tab !== 'dep' || !$('dc')) return;
  const val = new Float64Array(N), inv = new Float64Array(N), etf = new Float64Array(N), hold = new Float64Array(N), bp = ffill(bj, start, N); let etfSh = 0, cashD = 0, newIn = 0;
  const flows = [], PH = {}, pvId = id => APV((POSA[id] || [])[0] || {}); ids.forEach((id, i) => { const px = ffill(J[i], start, N); let q = 0, k = 0, lp = NaN; const L = ev[id], pv = pvId(id), ph = PH[pv] = PH[pv] || {h: new Float64Array(N), f: []}, rp = (D.rows.find(r => r.id === id) || {}).p;
    for (let d = 0; d < N; d++) { while (k < L.length && L[k][0] <= start + d) { const [, n, p] = L[k]; const n2 = n < 0 ? -Math.min(q, -n) : n; q = Math.max(0, q + n2); flows.push([d, n2 * p]); ph.f.push([d, n2 * p]); k++; } if (k > 0 && L[k - 1][2] > 0) lp = L[k - 1][2];
      // v29: fehlt der Tageskurs (z. B. bei Sparplan-ETFs von Trade Republic), zählt der letzte Kaufkurs und am Ende der aktuelle Kurs – nie 0 €
      const pr = px[d] > 0 ? px[d] : d === N - 1 && rp > 0 ? rp : lp > 0 ? lp : rp > 0 ? rp : 0; hold[d] += q * pr; ph.h[d] += q * pr; } });
  const PVL = Object.keys(PH); PVL.forEach(pv => { const o = PH[pv]; o.f.sort((a, b) => a[0] - b[0] || a[1] - b[1]); let c = 0, j = 0, ni = 0; o.v = new Float64Array(N); o.i = new Float64Array(N); o.d0 = o.f.length ? o.f[0][0] : N;
    for (let d = 0; d < N; d++) { while (j < o.f.length && o.f[j][0] === d) { const a = o.f[j][1]; if (a < 0) c += -a; else { const fc = Math.min(c, a); c -= fc; ni += a - fc; } j++; } o.v[d] = o.h[d] + c; o.i[d] = ni; } });   // v30: je Anbieter eigenes eingesetztes Geld   // v24: Linie je Anbieter inkl. Realisiertem
  flows.sort((a, b) => a[0] - b[0] || a[1] - b[1]); let f = 0;
  for (let d = 0; d < N; d++) { while (f < flows.length && flows[f][0] === d) { const amt = flows[f][1], b = bp[d] > 0 ? bp[d] : NaN;
      if (amt < 0) cashD += -amt; else { const fc = Math.min(cashD, amt), nm = amt - fc; cashD -= fc; newIn += nm; if (b > 0) etfSh += nm / b; } f++; }
    val[d] = hold[d] + cashD; inv[d] = newIn; etf[d] = bp[d] > 0 ? etfSh * bp[d] : (d ? etf[d - 1] : 0); }
  const toS = a => Array.from(a, (v, d) => [start + d, Math.round(v * 100) / 100]);
  // v30: Anbieter-Linie in % gegen das Geld, das du bei diesem Anbieter eingesetzt hast (vorher: gegen das ganze Depot – dadurch lag Trade Republic bei fast −100 %)
  const pSP = o => { const r = []; for (let d = o.d0; d < N; d++) if (o.i[d] > 0) r.push([start + d, Math.round((o.v[d] / o.i[d] - 1) * 1000) / 10]); return r; };
  const cs = getComputedStyle(document.documentElement), A = cs.getPropertyValue('--acc').trim(), G = BMCOL, Y = '#8a93a8', VS = dvis();   // v33: All-World Gold, Eingesetzt grau gestrichelt – wie bei Krypto
  const nm = (D.rows.find(r => r.id === bid) || {}).n || 'All-World', v1 = val[N - 1], e1 = etf[N - 1], i1 = inv[N - 1], c1 = cashD;
  if (DM() === 'pct') { const pS = a => { const o = []; for (let d = 0; d < N; d++) if (inv[d] > 0) o.push([start + d, Math.round((a[d] / inv[d] - 1) * 1000) / 10]); return o; };
    const AV = advis(), L = [VS.d && {col: A, nm: 'Gesamtdepotwert', d: pS(val), w: 2.2}, VS.e && {col: G, nm: 'All-World', d: pS(etf), w: 1.6}].concat(PVL.length > 1 ? PVL.filter(p => AV['p:' + p] !== 0).map(p => ({col: apvCol(p), nm: p, d: pSP(PH[p]), w: 1.5})) : []).filter(Boolean); if (L.length) dperApply(lineChart(el, L, {strip: $('dcs'), fmt: v => v.toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' %', unit: '%'})); }
  else { const AV = advis(), L = [VS.d && {col: A, nm: 'Gesamtdepotwert', d: toS(val), w: 2.2}, VS.e && {col: G, nm: 'All-World', d: toS(etf), w: 1.6}, VS.i && {col: Y, nm: 'Eingesetzt', d: toS(inv), w: 1.3, dash: 1}].concat(PVL.length > 1 ? PVL.filter(p => AV['p:' + p] !== 0).map(p => ({col: apvCol(p), nm: p, d: toS(PH[p].v).slice(PH[p].d0), w: 1.5})) : []).filter(Boolean); if (L.length) dperApply(lineChart(el, L, {strip: $('dcs'), hideAx: INC, priv: INC})); }
  const it = (k, c, t) => `<span><button class="vdot${VS[k] ? ' on' : ''}" data-dvis="${k}" style="--c:${c}" aria-label="Linie ein/aus"></button>${t}</span>`;
  $('dleg').innerHTML = it('d', A, 'Gesamtdepotwert') + it('e', G, 'Gleiches Geld in ' + esc(nm)) + (DM() === 'pct' ? '' : it('i', Y, 'Eingesetzt (neues Geld)'));
  const vor = v1 - e1 >= 0;
  const hv = DEPNOW ? DEPNOW.V : v1 - c1, hc = DEPNOW ? DEPNOW.C : i1;   // v25: Depotwert = nur was deine Aktien gerade wert sind; Rendite gegen das aktuell investierte Geld
  $('dsum').innerHTML = `<div class="grid dfields"><div class="kv"><small>Depotwert</small><b>${eurP(hv)}</b></div><div class="kv"><small>Aktuell investiert</small><b>${eurP(hc)}</b></div>
    <div class="kv wide"><small>Offene Positionen (Gewinn auf das jetzt investierte Geld)</small><b class="${cls(hv - hc)}">${eurP(hv - hc)} · ${pc1(hc ? (hv / hc - 1) * 100 : null)}</b></div>
    <div class="kv"><small>Stattdessen All-World</small><b>${eurP(e1)}</b></div><div class="kv"><small>${vor ? 'Vorsprung' : 'Rückstand'} zu All-World</small><b class="${vor ? 'up' : 'dn'}">${eurP(Math.abs(v1 - e1))} · ${pc1(e1 ? (v1 / e1 - 1) * 100 : null)}</b></div></div>
    <p class="note">Jeder Kauf mit neuem Geld fließt am selben Tag auch in den ETF. Aktiensplits sind eingerechnet, ohne Dividenden.</p>`; }
const dvis = () => Object.assign({d: 1, e: 1, i: 1}, (() => { try { return JSON.parse(store('dvis') || '{}'); } catch (e) { return {}; } })());
document.addEventListener('click', e => { const b = e.target.closest('[data-dvis]'); if (!b) return; const v = dvis(); v[b.dataset.dvis] = v[b.dataset.dvis] ? 0 : 1; store('dvis', JSON.stringify(v)); render(); });
const isoD = d => new Date(d * 864e5).toISOString().slice(0, 10);
// ---------- Meine Transaktionen (auch verkaufte Werte), Gewinn je Verkauf nach „zuerst gekauft, zuerst verkauft“
function txList(r){ const id = r.id, E = [];
  (TX[id] || []).forEach(x => E.push({d: x[0], n: x[1], p: x[2], src: x[3] === 'm' ? 'bestätigt' : 'Scalable'}));
  (POSA[id] || []).forEach(t => { if (t.ref && TX[id]) return; E.push({d: t.d || '', n: t.n, p: t.p, src: t.sug ? 'bestätigt' : 'eigene Eingabe', keep: true}); });
  E.sort((a, b) => (a.d || '').localeCompare(b.d || '') || b.n - a.n); const lots = []; let real = 0, cost = 0;
  E.forEach(e => { const f = spF(r, e.d), u = e.n * f, pu = e.p / f; if (u > 0) { lots.push({u, pu, e}); cost += u * pu; e.amt = e.n * e.p; }
    else { let need = -u, c = 0; while (need > 1e-9 && lots.length) { const l = lots[0], q = Math.min(l.u, need); c += q * l.pu; l.u -= q; need -= q; if (l.u <= 1e-9) lots.shift(); } e.amt = -e.n * e.p; e.g = e.amt - c; e.gp = c ? e.g / c * 100 : null; real += e.g; } });
  E.forEach(e => { if (e.n > 0) e.sold = true; }); lots.forEach(l => { if (l.u > 1e-9 && r.p > 0) { l.e.sold = false; l.e.gc = (l.e.gc || 0) + l.u * (r.p - l.pu); l.e.cc = (l.e.cc || 0) + l.u * l.pu; } });
  return {E, real, held: lots.reduce((a, l) => a + l.u, 0), cost}; }
function txHtml(r){ const {E, real} = txList(r); if (!E.length) return '';
  return `<details class="card"${E.length <= 6 ? ' open' : ''}><summary><b>Meine Transaktionen (${E.length})</b>${E.some(e => e.g != null) ? ` · realisiert <span class="${cls(real)}">${eurP(real)}</span>` : ''}</summary>
    <div class="tw" style="margin-top:8px"><table><tr><th>Datum</th><th>Art</th><th class="v">Stück</th><th class="v">Kurs</th><th class="v">Betrag</th><th class="v">Gewinn</th></tr>
    ${E.slice().reverse().map(e => `<tr><td>${e.d ? dde(e.d) : '–'}<br><small class="mut">${esc(e.src)}</small></td><td><b class="${e.n > 0 ? 'up' : 'dn'}">${e.n > 0 ? 'Kauf' : 'Verkauf'}</b></td><td class="v">${INC ? '••' : Math.abs(e.n).toLocaleString('de-DE', {maximumFractionDigits: 4})}</td><td class="v">${eur(e.p)}</td><td class="v">${eurP(e.amt)}</td><td class="v">${e.g != null ? `<span class="${cls(e.g)}">${eurP(e.g)}<br><small>${pc1(e.gp)}</small></span>` : e.gc != null ? `<span class="${cls(e.gc)}">${eurP(e.gc)}<br><small>${pc1(e.cc ? e.gc / e.cc * 100 : null)} · offen</small></span>` : e.n > 0 && e.sold ? '<small class="mut">verkauft</small>' : ''}</td></tr>`).join('')}</table></div>
    <p class="note">Bei Käufen steht der heutige Gewinn des noch gehaltenen Teils („offen“), bei Verkäufen der realisierte Gewinn – nach „zuerst gekauft, zuerst verkauft“, vor Steuern und ohne Gebühren. Aktiensplits sind eingerechnet.</p></details>`; }
// v27: „Geschlossene Trades“ je Anbieter (alle Verkäufe mit Ergebnis), aufklappbar unter dem Anbieter-Block
function closedHtml(pv){ const L = []; for (const id of Object.keys(TX)) { const r = D.rows.find(x => x.id === id); if (!r) continue; const keep = TX[id], mine = keep.filter(x => (x[3] || 'Scalable') === pv); if (!mine.some(x => x[1] < 0)) continue;
    TX[id] = mine; let x; try { x = txList(r); } finally { TX[id] = keep; } x.E.filter(e => e.g != null).forEach(e => L.push({r, e})); }
  if (!L.length) return `<details class="sold apc"><summary class="ctl"><b>Geschlossene Trades</b><small class="mut">noch keine</small></summary><p class="note" style="margin:4px 0 0">Bei diesem Anbieter gibt es noch keine Verkäufe.</p></details>`; L.sort((a, b) => String(b.e.d).localeCompare(String(a.e.d))); const G = L.reduce((a, x) => a + x.e.g, 0);
  return `<details class="sold apc"><summary class="ctl"><b>Geschlossene Trades</b><small class="mut">${L.length} Verkäufe · Ergebnis <b class="${cls(G)}">${eurP(G)}</b></small></summary>
    ${L.map(({r, e}) => `<div class="row" data-id="${r.id}" style="grid-template-columns:1fr auto"><div class="nm"><b>${logoImg(r)}${esc(r.n)}</b><small>${dde(e.d)} · ${Math.abs(e.n).toLocaleString('de-DE', {maximumFractionDigits: 4})} Stk zu ${eur(e.p)}</small></div><div class="rt"><b class="${cls(e.g)}">${eurP(e.g)}</b><small class="${cls(e.g)}">${pc1(e.gp)}</small></div></div>`).join('')}</details>`; }
function soldHtml(){ const out = []; for (const id of Object.keys(TX)) { const r = D.rows.find(x => x.id === id); if (!r) continue; const x = txList(r); if (x.held > 1e-6) continue; const sells = x.E.filter(e => e.g != null); if (!sells.length) continue;
    const c = sells.reduce((a, e) => a + (e.amt - e.g), 0); out.push({r, g: x.real, c, d: sells[sells.length - 1].d}); }
  if (!out.length) return ''; out.sort((a, b) => b.d.localeCompare(a.d)); const G = out.reduce((a, x) => a + x.g, 0);
  return `<details class="card sold" style="padding:12px"><summary class="ctl"><b>Verkauft</b><small class="mut">${out.length} Werte komplett verkauft · Ergebnis <b class="${cls(G)}">${eurP(G)}</b></small></summary>
    ${out.map(x => `<div class="row" data-id="${x.r.id}" style="grid-template-columns:1fr auto"><div class="nm"><b>${esc(x.r.n)}</b><small>zuletzt verkauft ${dde(x.d)}</small></div><div class="rt"><b class="${cls(x.g)}">${eurP(x.g)}</b><small class="${cls(x.g)}">${pc1(x.c ? x.g / x.c * 100 : null)}</small></div></div>`).join('')}</details>`; }
// Vorschlag (heller Pfeil) bestätigen: echter Ausführungspreis und Stückzahl → dunkler Pfeil + Tranche
function sugDialog(r, ev){ const k = ev[1] === 'b' ? 'buy' : 'sell', box = document.createElement('div'); box.className = 'sugd';
  box.innerHTML = `<div class="sugc card"><b>${k === 'buy' ? 'Kauf' : 'Verkauf'} bestätigen</b><p class="note" style="margin:4px 0 10px">Vorschlag vom ${dstr(ev[0])} bei etwa ${eur(ev[2])}. Trag ein, was du wirklich ausgeführt hast.</p>
    <div class="pform"><label>Ausführungspreis<span class="suf"><input id="sgP" type="number" inputmode="decimal" step="any" value="${(+ev[2]).toFixed(2)}"><em>€</em></span></label><label>Stückzahl<span class="suf"><input id="sgN" type="number" inputmode="decimal" step="any"><em>Stk</em></span></label>
    <label>Datum<input id="sgD" type="date" value="${isoD(ev[0])}" max="${new Date().toISOString().slice(0, 10)}"></label></div>
    <div class="btnrow"><button class="chip on" id="sgOk">Bestätigen</button><button class="chip" id="sgNo">Abbrechen</button></div></div>`;
  document.body.append(box); box.querySelector('#sgNo').onclick = () => box.remove(); box.onclick = e => { if (e.target === box) box.remove(); };
  box.querySelector('#sgOk').onclick = () => { const p = +$('sgP').value, n = +$('sgN').value, d = $('sgD').value; if (!(p > 0 && n > 0 && d)) { alertBox('Bitte Preis und Stückzahl eintragen'); return; }
    if (k === 'buy') { (POSA[r.id] = POSA[r.id] || []).push({p, n, d, sug: isoD(ev[0])}); }
    else { (TX[r.id] = TX[r.id] || []).push([d, -n, p, 'm']); let need = n * spF(r, d); const L = (POSA[r.id] || []).sort((a, b) => (a.d || '').localeCompare(b.d || ''));
      for (const t of L) { if (need <= 1e-9) break; const f = spF(r, t.d), q = Math.min(t.n * f, need); t.n = +(t.n - q / f).toFixed(8); need -= q; } POSA[r.id] = L.filter(t => t.n > 1e-9); if (!POSA[r.id].length) delete POSA[r.id]; txSave(); }
    posSave(); box.remove(); alertBox(k === 'buy' ? 'Kauf gespeichert' : 'Verkauf gespeichert'); reopen(); }; }
function homeDepLine(){ const ids = Object.keys(POSA).filter(k => POSA[k] && POSA[k].length && D.rows.find(r => r.id === k)); if (!ids.length) return `<h2>Mein Depot</h2><div class="card note">Noch keine Positionen – unter „Depot“ oder bei einem Wert eintragen.</div>`;
  let C = 0, V = 0; ids.forEach(id => { const r = D.rows.find(x => x.id === id), {S} = posCalc(r); C += S.c; V += S.v; });
  return `<h2>Mein Depot</h2><div class="card" data-tab="dep" style="cursor:pointer"><div class="ctl" style="align-items:baseline"><span class="big" style="font-size:26px">${eurP(V)}</span><b class="${cls(V - C)}">${eurP(V - C)} · ${pc1(C ? (V / C - 1) * 100 : null)}</b></div><small class="mut">${ids.length} Positionen · Details unter „Depot“ ›</small></div>`; }
function homePos(){ const ids = Object.keys(POSA).filter(k => POSA[k] && POSA[k].length && D.rows.find(r => r.id === k)); if (!ids.length) return '';
  let C = 0, V = 0; const rows = ids.map(id => { const r = D.rows.find(x => x.id === id), {S} = posCalc(r); C += S.c; V += S.v; const g = S.v - S.c;
    return `<div class="row" data-id="${id}" style="grid-template-columns:auto 1fr auto"><span>${sgBadge(r.sig && r.sig.a)}</span><div class="nm"><b>${esc(r.n)}</b><small>${S.n.toLocaleString('de-DE')} Stück · Ø ${eurP(S.c / S.n)}</small></div><div class="rt"><b>${eurP(S.v)}</b><small class="${cls(g)}">${eurP(g)} ${pc1(S.c ? g / S.c * 100 : null)}</small></div></div>`; }).join('');
  return `<h2>Mein Depot</h2><div class="card" style="padding:12px"><div class="ctl"><span class="big" style="font-size:26px">${eurP(V)}</span><b class="${cls(V - C)}">${eurP(V - C)} · ${pc1(C ? (V / C - 1) * 100 : null)}</b></div>${rows}</div>`; }
document.addEventListener('click', e => { const a = e.target.closest('[data-padd]'); if (a) { const id = a.dataset.padd, p = +($('pP') || {}).value, n = +($('pN') || {}).value, d = ($('pD') || {}).value;
    if (!(p > 0 && n > 0)) { alertBox('Bitte Kaufkurs und Stückzahl eintragen.'); return; }
    if (d && d > new Date().toISOString().slice(0, 10)) { alertBox('Das Kaufdatum liegt in der Zukunft.'); return; }
    const t = {p, n}; if (d) t.d = d; const ed = ($('pE') || {}).value; POSA[id] = POSA[id] || [];
    if (ed !== '' && POSA[id][+ed]) { t.ref = POSA[id][+ed].ref; POSA[id][+ed] = t; } else POSA[id].push(t); posSave(); reopen(); return; }
  const ed = e.target.closest('[data-pedit]'); if (ed) { const id = ($('ov').dataset.k || '').slice(2), t = (POSA[id] || [])[+ed.dataset.pedit]; if (!t) return;
    $('pP').value = t.p; $('pN').value = t.n; $('pD').value = t.d || ''; $('pE').value = ed.dataset.pedit; $('pBtn').textContent = '✓ Änderung speichern'; $('pP').focus(); $('pP').scrollIntoView({block: 'center', behavior: 'smooth'}); return; }
  const d = e.target.closest('[data-pdel]'); if (d) { if (!sure('Diese Position wirklich löschen?')) return; const id = ($('ov').dataset.k || '').slice(2); (POSA[id] || []).splice(+d.dataset.pdel, 1); if (POSA[id] && !POSA[id].length) delete POSA[id]; posSave(); reopen(); } }, true);
document.addEventListener('click', e => { const b = e.target.closest('[data-sug]'); if (!b || !VAL) return; const r = D.rows.find(x => x.id === VAL.id), ev = (VAL.ev || [])[+b.dataset.sug]; if (r && ev) sugDialog(r, ev); });
function alertBox(m){ const x = document.createElement('div'); x.className = 'toast'; const err = /nicht|fehl|kein|ungültig|abgebrochen|error|falsch|abgelehnt|⚠|bitte/i.test(m);
  // v29/v20: Fehlermeldungen bleiben stehen, bis du sie mit dem Kreuz schließt; normale Hinweise verschwinden nach gut 2 Sekunden
  if (err) { x.classList.add('terr'); x.innerHTML = '<span></span><button aria-label="Schließen">×</button>'; x.firstChild.textContent = m; x.lastChild.onclick = () => x.remove(); document.querySelectorAll('.toast.terr').forEach(o => o.remove()); }
  else { x.textContent = m; setTimeout(() => x.remove(), 2200); } document.body.append(x); }

// ---------- Sichern / Wiederherstellen (Aktien + Krypto-Positionen, gleiche Adresse) und Scalable-Import
// v42: Kürzel für „Depotwert oder Favorit in der Kaufzone“ – gehen nur als Prüfsumme ins Repo (ohne Stückzahl und Beträge)
window.OPS_DEP = () => { try { return D.rows.filter(r => favs.has(r.id) || POSA[r.sym] || POSA[r.id]).map(r => r.sym).filter(Boolean); } catch (e) { return []; } };
window.OPS_HOLD = () => { try { return D.rows.filter(r => { try { return (POSA[r.id] || []).length && posCalc(r).S.n > 1e-9; } catch (e) { return false; } }).map(r => r.sym).filter(Boolean); } catch (e) { return []; } };   // v49: nur, was du gerade besitzt
const KEYS = ['ak_pos', 'ak_imp', 'ak_tx', 'ak_inc', 'ak_favs', 'pos', 'ksig', 'kimp'];
function backupSave(){ const o = {app: 'Aktien Score', v: D.v, at: new Date().toISOString(), data: {}}; KEYS.forEach(k => { const v = localStorage.getItem(k); if (v != null) o.data[k] = v; });
  const b = new Blob([JSON.stringify(o, null, 1)], {type: 'application/json'}), a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `depot-sicherung-${new Date().toISOString().slice(0, 10)}.json`; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 2000); alertBox('Sicherung gespeichert'); }
function backupLoad(file){ const fr = new FileReader(); fr.onload = () => { try { const o = JSON.parse(fr.result); if (!o.data) throw 0; if (!sure('Sicherung wirklich einspielen? Depot, Käufe und Favoriten auf diesem Gerät werden durch die Sicherung ersetzt.')) return; Object.entries(o.data).forEach(([k, v]) => { if (KEYS.includes(k)) localStorage.setItem(k, v); });
    POSA = JSON.parse(localStorage.getItem('ak_pos') || '{}'); TX = JSON.parse(localStorage.getItem('ak_tx') || '{}'); favs = new Set(JSON.parse(localStorage.getItem('ak_favs') || '[]')); alertBox('Wiederhergestellt (Stand ' + new Date(o.at).toLocaleDateString('de-DE') + ')'); render(); } catch (e) { alertBox('Datei nicht erkannt'); } }; fr.readAsText(file); }
const numDE = x => { let s = String(x ?? '').trim().replace(/[€\s]/g, ''); if (!s) return NaN; if (/,\d{1,6}$/.test(s) || (s.includes(',') && !s.includes('.'))) s = s.replace(/\./g, '').replace(',', '.'); else s = s.replace(/,/g, ''); return parseFloat(s); };
function parseCSV(txt){ txt = txt.replace(/^﻿/, ''); const first = txt.split(/\r?\n/)[0], del = (first.match(/;/g) || []).length >= (first.match(/,/g) || []).length ? ';' : ',';
  const rows = []; let cur = [], f = '', q = false;
  for (let i = 0; i < txt.length; i++) { const c = txt[i]; if (q) { if (c === '"') { if (txt[i + 1] === '"') { f += '"'; i++; } else q = false; } else f += c; }
    else if (c === '"') q = true; else if (c === del) { cur.push(f); f = ''; } else if (c === '\n' || c === '\r') { if (c === '\r' && txt[i + 1] === '\n') i++; cur.push(f); f = ''; if (cur.some(x => x.trim())) rows.push(cur); cur = []; } else f += c; }
  if (f || cur.length) { cur.push(f); if (cur.some(x => x.trim())) rows.push(cur); } return rows; }
// v25: Trade-Republic-Transaktionsexport (Profil → Kontoauszüge → Transaktionsexport). Gelesen werden nur Wertpapier-Käufe/-Verkäufe; Gegenpartei, IBAN und Verwendungszweck werden ignoriert.
function trRows(R, H){ const ix = n => H.indexOf(n), c = {d: ix('date'), dt: ix('datetime'), cls: ix('asset_class'), nm: ix('name'), isin: ix('symbol'), sh: ix('shares'), px: ix('price'), amt: ix('amount'), id: ix('transaction_id'), ty: ix('type'), cat: ix('category')};
  const out = []; let crypto = 0; R.slice(1).forEach((r, i) => { const isin = String(r[c.isin] || '').trim().toUpperCase(); if (!/^[A-Z]{2}[A-Z0-9]{9}\d$/.test(isin)) { if (/crypto|krypto/i.test(String(r[c.cls] || ''))) crypto++; return; }
    const sh = numDE(r[c.sh]), amt = c.amt >= 0 ? numDE(r[c.amt]) : NaN; let n = Math.abs(sh), p = Math.abs(numDE(r[c.px])); if (!(n > 0)) return; if (!(p > 0) && Math.abs(amt) > 0) p = Math.abs(amt) / n; if (!(p > 0)) return;
    const tt = (String(r[c.ty] || '') + ' ' + String(r[c.cat] || '')).toLowerCase(); if (/divid|interest|zins|tax|steuer/.test(tt) && !/buy|sell|kauf|savings|sparplan|trade|order/.test(tt)) return;
    const buy = isFinite(amt) && amt !== 0 ? amt < 0 : sh > 0, d = String(r[c.d >= 0 ? c.d : c.dt] || '').trim().slice(0, 10);
    const plan = /saveback/.test(tt) ? 'sb' : /savings|sparplan|saving_plan/.test(tt) ? 'sp' : '';
    out.push({d, isin, n, p, buy, plan, ref: 'tr:' + (c.id >= 0 && r[c.id] ? String(r[c.id]).trim() : `${d}|${isin}|${n}|${p}|${i}`), name: c.nm >= 0 ? String(r[c.nm] || '') : '', crypto: /crypto|krypto/i.test(String(r[c.cls] || '')), pv: 'Trade Republic'}); });
  return {rows: out.sort((a, b) => a.d.localeCompare(b.d)), cols: H, tr: true, crypto}; }
function scalableRows(txt){ const R = parseCSV(txt); if (R.length < 2) return {err: 'leer', cols: []}; const H = R[0].map(h => h.trim().toLowerCase());
  if (H.includes('transaction_id') && H.includes('asset_class') && H.includes('symbol')) return trRows(R, H);
  const col = (...names) => { let i = H.findIndex(h => names.includes(h)); if (i < 0) i = H.findIndex(h => names.some(n => n.length > 2 && h.includes(n))); return i; };
  const c = {date: col('date', 'datum'), time: col('time', 'zeit'), status: col('status'), ref: col('reference', 'referenz', 'id'), desc: col('description', 'beschreibung', 'name'), type: col('type', 'typ', 'art'),
    isin: col('isin'), sh: col('shares', 'stück', 'anzahl', 'quantity', 'menge'), px: col('price', 'kurs', 'preis'), amt: col('amount', 'betrag'), fee: col('fee', 'gebühr'), assetType: col('assettype', 'asset type')};
  if (c.isin < 0 || c.sh < 0 || c.date < 0) return {err: 'Spalten nicht erkannt', cols: H};
  const out = [], INC = []; c.tax = col('tax', 'steuer'); R.slice(1).forEach((r, i) => { const ty = String(r[c.type] ?? '').toLowerCase(), st = c.status >= 0 ? String(r[c.status] ?? '').toLowerCase() : 'executed';
    if (st && !/execut|ausgef|settled|abgerechnet|done/.test(st)) return;
    // v55: Dividenden, Ausschüttungen und Zinsen merken – für den Freibetrag im Reiter „Steuern“ (Finanzen)
    if (/divid|distribution|aussch|interest|zins/.test(ty) && !/buy|sell|kauf/.test(ty)) { let d = String(r[c.date] || '').trim(); const m = d.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/); if (m) d = `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`; d = d.slice(0, 10);
      const a = c.amt >= 0 ? numDE(r[c.amt]) : NaN, tx = c.tax >= 0 ? Math.abs(numDE(r[c.tax]) || 0) : 0; if (isFinite(a) && a !== 0 && /^\d{4}-\d{2}-\d{2}$/.test(d)) INC.push([(c.ref >= 0 && r[c.ref]) ? String(r[c.ref]).trim() : `${d}|${ty}|${a}|${i}`, d, /interest|zins/.test(ty) ? 'z' : 'd', Math.round((a + (a > 0 ? tx : 0)) * 100) / 100]); return; }
    const buy = /buy|kauf|savings|sparplan/.test(ty) && !/verkauf|sell/.test(ty), sell = /sell|verkauf/.test(ty); if (!buy && !sell) return;
    const isin = String(r[c.isin] || '').trim().toUpperCase(); if (!/^[A-Z]{2}[A-Z0-9]{9}\d$/.test(isin)) return;
    let n = Math.abs(numDE(r[c.sh])), p = c.px >= 0 ? Math.abs(numDE(r[c.px])) : NaN; const amt = c.amt >= 0 ? Math.abs(numDE(r[c.amt])) : NaN; if (!(p > 0) && amt > 0 && n > 0) p = amt / n; if (!(n > 0 && p > 0)) return;
    let d = String(r[c.date] || '').trim(); const m = d.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/); if (m) d = `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`; d = d.slice(0, 10);
    const ref = (c.ref >= 0 && r[c.ref]) ? String(r[c.ref]).trim() : `${d}|${isin}|${n}|${p}|${i}`;
    out.push({d, isin, n, p, buy, ref, name: c.desc >= 0 ? String(r[c.desc] || '') : '', crypto: c.assetType >= 0 && /crypto|krypto/.test(String(r[c.assetType]).toLowerCase())}); });
  if (INC.length) { try { const M = JSON.parse(localStorage.getItem('ak_inc') || '{}') || {}; INC.forEach(([k, d, ty, a]) => { M[k] = [d, ty, a, 'Scalable']; }); localStorage.setItem('ak_inc', JSON.stringify(M)); } catch (e) {} }
  return {rows: out.sort((a, b) => a.d.localeCompare(b.d)), cols: H, inc: INC.length}; }
let IMP = null, MISS = [], CIMP = [];
const KETP = {GB00BLD4ZL17: 'BTC', GB00BLD4ZM24: 'ETH', GB00BLD4ZN31: 'XRP', GB00BNRRB013: 'POL', GB00BNRRF659: 'ADA', GB00BNRRF105: 'ALGO', GB00BNRRFY34: 'SOL', GB00BNRRFW10: 'DOT',
  GB00BLD4ZP54: 'LTC', GB00BMWB4910: 'LINK', GB00BNRRF980: 'ATOM', GB00BMWB4803: 'XTZ', GB00BNRRG624: 'UNI', CH0454664001: 'BTC', CH0454664027: 'ETH', CH1135202088: 'AVAX', CH1360612134: 'INJ', CH1396343266: 'RENDER',
  CH1135202096: 'UNI', CH1162108893: 'NEAR', CH1431521033: 'DOGE', CH0496454155: 'BNB', CH1199067674: 'BTC', CH1209763130: 'ETH', CH1360612159: 'SUI', CH1297762812: 'TON', CH1396389921: 'ONDO'};
function importPreview(txt){ const box = $('impBox'), res = scalableRows(txt); if (res.err || !res.rows.length) { box.innerHTML = `<p class="note"><b>Datei nicht erkannt.</b> Gefundene Spalten (ohne deine Zahlen): ${esc(res.cols.join(' · ') || '–')}. Schick mir diese Spaltennamen, dann passe ich das Einlesen an.</p>`; return; }
  // v29: Sparplan / Saveback aus der Trade-Republic-Datei erkennen und an der Position vermerken (nur das Schild, keine Beträge)
  if (res.tr) { let ch = 0; const F = {}; res.rows.forEach(x => { if (x.plan) (F[x.isin] = F[x.isin] || new Set()).add(x.plan); });
    Object.entries(F).forEach(([isin, S]) => { const r = D.rows.find(z => z.isin === isin), L = r && POSA[r.id]; if (!L || !L.length) return; const v = S.has('sb') ? 'spsb' : 'sp'; if (L.some(t => t.plan === 'x')) return; if (L[0].plan !== v) { L.forEach(t => t.plan = v); ch++; } });
    window.TRPL = F; if (ch) posSave(); }
  const done = new Set(JSON.parse(store('imp') || '[]')), byIsin = {}; let skip = 0;
  res.rows.forEach(x => { if (done.has(x.ref)) { skip++; return; } (byIsin[x.isin] = byIsin[x.isin] || []).push(x); });
  const G = Object.entries(byIsin).map(([isin, L]) => { const r = D.rows.find(z => z.isin === isin); return {isin, r, L, nm: r ? r.n : (L[0].name || isin), buys: L.filter(x => x.buy).length, sells: L.filter(x => !x.buy).length, crypto: L.some(x => x.crypto) || !!KETP[isin], coin: KETP[isin]}; });
  IMP = G.filter(g => g.r && !g.crypto); CIMP = res.tr ? [] : G.filter(g => g.coin); MISS = G.filter(g => !g.r && !g.crypto).map(g => g.isin);
  box.innerHTML = `<h3 style="font-size:15px;margin:14px 0 6px">Vorschau${res.tr ? ' – Trade Republic' : ' – Scalable'}</h3>${res.tr && res.crypto ? `<p class="note">${res.crypto} Krypto-Buchungen von Trade Republic werden nicht übernommen.</p>` : ''}${skip ? `<p class="note">${skip} Trades waren schon übernommen und werden übersprungen.</p>` : ''}<div class="tw"><table class="imp"><tr><th>Wert</th><th class="v">Käufe</th><th class="v">Verkäufe</th><th></th></tr>${G.map(g => `<tr><td style="white-space:normal">${esc(g.nm)}<br><small class="mut">${g.isin}</small></td><td class="v">${g.buys}</td><td class="v">${g.sells}</td><td>${g.coin ? `<small class="up">✓ Krypto-Depot (${g.coin}, Scalable)</small>` : g.crypto ? '<small class="mut">Krypto – auf der Krypto-Seite eintragen</small>' : g.r ? '<small class="up">✓</small>' : '<small class="dn">nicht in der Liste – über wunsch.txt ergänzen</small>'}</td></tr>`).join('') || '<tr><td colspan="4">Keine neuen Trades.</td></tr>'}</table></div>
    ${IMP.length + CIMP.length ? `<div class="btnrow"><button class="chip on" data-imp="ok">${IMP.length + CIMP.length} Werte übernehmen</button><button class="chip" data-imp="no">Abbrechen</button></div>` : ''}
    ${MISS.length ? `<div class="card" style="margin:12px 0 0;padding:12px"><b>${MISS.length} Werte fehlen noch</b><p class="note">Tipp auf den Knopf – die ISINs werden kopiert. Dann im Repo die Datei <b>wunsch.txt</b> öffnen, ans Ende einfügen und speichern. Nach dem nächsten Lauf dieselbe Datei noch einmal einlesen – nur die fehlenden kommen dazu.</p>
      <div class="btnrow"><button class="chip on" data-imp="miss">ISINs kopieren</button>${D.repo ? `<a class="chip" href="https://github.com/${D.repo}/edit/main/wunsch.txt" target="_blank" rel="noopener">wunsch.txt öffnen</a>` : ''}</div><textarea id="missTxt" readonly style="width:100%;height:70px;margin-top:8px;font:12px ui-monospace,monospace;background:var(--card2);color:var(--txt);border:1px solid var(--line);border-radius:10px;padding:8px">${MISS.join('\n')}</textarea></div>` : ''}`; }
function importApply(){ if (!IMP) return; const done = new Set(JSON.parse(store('imp') || '[]'));
  if (CIMP.length) { let KP = {}; try { KP = JSON.parse(localStorage.getItem('pos') || '{}') || {}; } catch (e) {}
    CIMP.forEach(g => { const sym = g.coin; g.L.forEach(x => { if (done.has(x.ref)) return; const L = KP[sym] = KP[sym] || [];
      if (x.buy) L.push({ty: 'etp', pv: 'Scalable', cc: 'EUR', d: x.d, a: +(x.n * x.p).toFixed(2), etpN: x.n, isin: g.isin, ref: x.ref, needP: 1});
      else { let need = x.n; L.filter(t => t.isin === g.isin && t.etpN > 0).sort((a, b) => (a.d || '').localeCompare(b.d || '')).forEach(t => { if (need <= 1e-9) return; const q = Math.min(t.etpN, need); t.a = +(t.a * (t.etpN - q) / t.etpN).toFixed(2); t.etpN = +(t.etpN - q).toFixed(8); need -= q; });
        KP[sym] = L.filter(t => !(t.isin && t.etpN <= 1e-9)); }
      done.add(x.ref); }); if (KP[sym] && !KP[sym].length) delete KP[sym]; });
    localStorage.setItem('pos', JSON.stringify(KP)); }
  IMP.forEach(g => { POSA[g.r.id] = POSA[g.r.id] || []; const F = (window.TRPL || {})[g.isin], pl = F ? (F.has('sb') ? 'spsb' : 'sp') : ''; g.L.forEach(x => { const L = POSA[g.r.id] = POSA[g.r.id] || []; if (x.buy) L.push(Object.assign({p: +x.p.toFixed(4), n: x.n, d: x.d, ref: x.ref}, x.pv ? {pv: x.pv} : {}, pl ? {plan: pl} : {}));
      else { let need = x.n; const fs = spF(g.r, x.d); L.sort((a, b) => (a.d || '9999').localeCompare(b.d || '9999'));
        for (const t of L) { if (need <= 1e-9) break; const k = t.d ? spF(g.r, t.d) / fs : 1, have = t.n * k, q = Math.min(have, need); t.n = +(t.n - q / k).toFixed(8); need -= q; } POSA[g.r.id] = L.filter(t => t.n > 1e-9); }
      (TX[g.r.id] = TX[g.r.id] || []).push([x.d, x.buy ? x.n : -x.n, +x.p.toFixed(4)].concat(x.pv ? [x.pv] : []));
      done.add(x.ref); }); if (!POSA[g.r.id].length) delete POSA[g.r.id]; });
  posSave(); txSave(); store('imp', JSON.stringify([...done])); IMP = null; $('impBox').innerHTML = '<p class="note up">Übernommen. Deine Positionen stehen im Reiter „Depot“.</p>'; alertBox('Trades übernommen'); }
document.addEventListener('click', e => { const b = e.target.closest('[data-bk]'); if (b) { const k = b.dataset.bk; if (k === 'save') backupSave(); else if (k === 'load') $('fBk').click(); else $('fCsv').click(); return; }
  const im = e.target.closest('[data-imp]'); if (im) { const k = im.dataset.imp;
    if (k === 'ok') importApply();
    else if (k === 'miss') { const t = MISS.join('\n'); (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(() => alertBox(MISS.length + ' ISINs kopiert'), () => { const x = $('missTxt'); x.select(); document.execCommand('copy'); alertBox('Kopiert'); }); }
    else if (k === 'reset') { if (!sure('Alles Eingelesene wirklich zurücksetzen? Die eingelesenen Käufe und Verkäufe werden gelöscht.')) return;
      for (const id of Object.keys(POSA)) { POSA[id] = (POSA[id] || []).filter(t => !t.ref); if (!POSA[id].length) delete POSA[id]; } TX = {}; posSave(); txSave(); store('imp', '[]');
      try { const KP = JSON.parse(localStorage.getItem('pos') || '{}') || {}; for (const k of Object.keys(KP)) { KP[k] = (KP[k] || []).filter(t => !(t.ref && t.isin)); if (!KP[k].length) delete KP[k]; } localStorage.setItem('pos', JSON.stringify(KP)); } catch (e) {} im.textContent = 'Zurückgesetzt'; alertBox('Eingelesene Käufe entfernt – jetzt die Datei neu einlesen'); }
    else { IMP = null; $('impBox').innerHTML = ''; } } });
document.addEventListener('change', e => { if (e.target.id === 'fBk' && e.target.files[0]) { backupLoad(e.target.files[0]); e.target.value = ''; }
  if (e.target.id === 'fCsv' && e.target.files[0]) { const fr = new FileReader(); fr.onload = () => importPreview(String(fr.result)); fr.readAsText(e.target.files[0], 'utf-8'); e.target.value = ''; } });
function reopen(){ const k = $('ov').dataset.k || ''; if (k.startsWith('st:')) openStrat(k.slice(3)); else if (k.startsWith('v:')) openVal(k.slice(2)); }
function closeOv(){ $('ov').classList.remove('open'); $('ov').dataset.k = ''; document.body.style.overflow = ''; render(); }
// ---------- Bedienung
document.addEventListener('click', e => { const w = e.target.closest && e.target.closest('[data-sw]'); if (!w) return; e.stopPropagation(); e.preventDefault();
  const R = rowsA(); if (!shownS) shownS = new Set(R.slice(0, 5).map(r => r.k)); const k = w.dataset.sw; shownS.has(k) ? shownS.delete(k) : shownS.add(k); store('shown', JSON.stringify([...shownS])); render(); }, true);
document.addEventListener('click', e => { const g = s => e.target.closest(s);
  let b;
  if ((b = g('[data-fav]'))) { e.stopPropagation(); const k = b.dataset.fav; favs.has(k) ? favs.delete(k) : favs.add(k); store('favs', JSON.stringify([...favs])); b.classList.toggle('on', favs.has(k)); if (!$('ov').classList.contains('open')) render(); return; }
  if ((b = g('[data-close]'))) { history.length > 1 && location.hash ? history.back() : closeOv(); return; }
  if ((b = g('[data-tab]'))) { tab = b.dataset.tab; tileSel = null; if ($('ov').classList.contains('open')) closeOv(); else render(); window.scrollTo(0, 0); return; }
  if ((b = g('[data-per]'))) { per = b.dataset.per; store('per2', per); if ($('ov').classList.contains('open')) reopen(); else render(); return; }
  if ((b = g('[data-real]'))) { real = b.dataset.real === '1'; store('real', real ? '1' : '0'); if ($('ov').classList.contains('open')) reopen(); else render(); return; }
  if ((b = g('[data-vper]'))) { vper = b.dataset.vper; store('vper', vper); reopen(); return; }
  if ((b = g('[data-hid]'))) { const k = b.dataset.hid; hidden.has(k) ? hidden.delete(k) : hidden.add(k); store('hid', JSON.stringify([...hidden])); render(); return; }
  if ((b = g('[data-more]'))) { if (b.dataset.more === '2') moreAV = !moreAV; else if (b.dataset.more === '3') moreTR = !moreTR; else moreOpen = !moreOpen; render(); return; }
  if ((b = g('[data-vmode]'))) { vmode = b.dataset.vmode; store('vmode', vmode); reopen(); return; }
  if ((b = g('[data-lt]'))) { ltSel = b.dataset.lt; store('lt', ltSel); renderLT(); return; }
  if ((b = g('[data-pk]'))) { report(+b.dataset.pk); return; }
  if ((b = g('[data-tile]'))) { tileSel = b.dataset.tile || null; tab = tileSel ? 'mkt' : 'home'; render(); window.scrollTo(0, 0); return; }
  if ((b = g('[data-st]'))) { location.hash = 'st:' + b.dataset.st; return; }
  if ((b = g('.row[data-id], tr[data-id], .mcard[data-id]'))) { location.hash = 'v:' + b.dataset.id; return; } });
window.addEventListener('hashchange', () => { const h = decodeURIComponent(location.hash.slice(1)); if (h.startsWith('st:')) openStrat(h.slice(3)); else if (h.startsWith('v:')) openVal(h.slice(2)); else if ($('ov').classList.contains('open')) closeOv(); });
render(); strLoad().then(() => { if (tab === 'home') render(); }); if (location.hash.length > 1) window.dispatchEvent(new HashChangeEvent('hashchange'));
</script><!--APPBAR-->
<style>
/* Bereichs-Wechsler oben rechts – auf allen drei Seiten an derselben Stelle */
.appsw{position:fixed;top:calc(12px + env(safe-area-inset-top));right:12px;z-index:90;display:flex;gap:4px;padding:4px;border-radius:15px;background:rgba(18,20,26,.88);border:1px solid rgba(255,255,255,.08);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);box-shadow:0 6px 20px rgba(0,0,0,.35)}
.appsw a{width:36px;height:34px;border-radius:11px;display:grid;place-items:center;color:var(--c);opacity:.6;transition:opacity .15s,background .15s}
.appsw a svg{width:19px;height:19px}.appsw a:hover{opacity:1}
.appsw .incg{width:36px;height:34px;border-radius:11px;display:grid;place-items:center;border:0;background:none;color:#9aa3af;cursor:pointer;margin-right:2px;border-right:1px solid rgba(255,255,255,.08);border-radius:11px 0 0 11px}.appsw .incg svg{width:19px;height:19px}
.appsw .incg.on{color:#fbbf24;background:rgba(251,191,36,.14)}html.incog .appsw .incg svg path{stroke-dasharray:2 3}
.appsw a.on{opacity:1;background:color-mix(in srgb,var(--c) 22%,transparent);box-shadow:inset 0 0 0 1.5px color-mix(in srgb,var(--c) 70%,transparent)}
#lockov{position:fixed;inset:0;z-index:9999;background:#0b0c0f;display:grid;place-items:center;font-family:Inter,-apple-system,Roboto,sans-serif;color:#f3f4f6}
#lockov .lkb{display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center}#lockov .lki{width:64px;height:64px;border-radius:20px;background:rgba(52,211,153,.14);color:#34d399;display:grid;place-items:center}#lockov .lki svg{width:30px;height:30px}
#lockov b{font-size:20px}#lockov p{margin:0;color:#8b919c;font-size:14px}#lockov button{margin-top:10px;border:0;border-radius:14px;background:#34d399;color:#05130c;font-weight:750;font-size:15px;padding:12px 26px;cursor:pointer}#lockov small{color:#fbbf24;min-height:16px}
.navswipe{transition:transform .15s ease,opacity .15s ease}
/* v15/v23/v95: Am PC sitzt der Bereichs-Wechsler oben in der linken Menüspalte, das Auge unten – nichts liegt mehr über dem Inhalt */
@media (min-width:1000px){
  .appsw{position:fixed!important;top:66px!important;left:14px!important;right:auto!important;width:204px;justify-content:space-between;padding:4px!important;background:var(--card2,#1c1f26)!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important;box-shadow:none!important;z-index:40!important}
  .appsw a{flex:1}
  header .brand small,header .brand .ver,.navbrand .hver{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:150px}
  .appsw .incg{position:fixed!important;left:14px;bottom:16px;width:auto!important;height:38px;padding:0 14px!important;border-radius:12px!important;border:1px solid var(--line)!important;background:var(--card2,#1c1f26)!important;gap:8px;display:flex;align-items:center}
  .appsw .incg::after{content:'Beträge ausblenden';font-size:13px;font-weight:600;color:var(--mut,#8b919c)}
  html.incog .appsw .incg::after{content:'Beträge einblenden'}
}
/* Messen überall gleich: senkrecht durchgehend, waagerecht nur bis zur Preisskala, Punkt auf der ersten sichtbaren Linie */
.mk{position:absolute;inset:0;pointer-events:none;z-index:3}.mk i{position:absolute;display:block}.mkv{top:0;width:0;border-left:1px dashed #8b919c;opacity:.8}.mkh{height:0;border-top:1px dashed;opacity:.9}.mkd{width:7px;height:7px;border-radius:50%;margin:-3.5px 0 0 -3.5px;box-shadow:0 0 0 2px #0b0c0f}
.vdot{width:14px;height:14px;border-radius:50%;border:2px solid var(--c);background:transparent;padding:0;margin-right:6px;vertical-align:-2px;cursor:pointer;flex:none}.vdot.on{background:var(--c)}
/* v12: Am Handy nur noch das Auge ganz oben rechts – gewechselt wird per Wischen über die Menüleiste */
html,body{overflow-x:hidden;max-width:100%}html{touch-action:pan-x pan-y;-webkit-text-size-adjust:100%}
@media (max-width:999px){
  .appsw{top:calc(4px + env(safe-area-inset-top));right:4px;padding:0;gap:0;background:none!important;border:0!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important;box-shadow:none!important}
  .appsw a{display:none!important}
  .appsw .incg{width:32px;height:32px;margin:0;border-right:0!important;border-radius:50%!important;background:rgba(18,20,26,.72);opacity:.85}
  .appsw .incg svg{width:17px;height:17px}
}
/* Banking-Ansicht am PC (Finanzen und Aktien): Menü links, Inhalt breit in Spalten */
@media (min-width:1000px){
  html:is([data-app=ak],[data-app=hub]) nav#nav{top:0!important;bottom:0!important;right:auto!important;width:232px;flex-direction:column;justify-content:flex-start;align-items:stretch;gap:4px;padding:128px 14px 70px!important;border-top:0!important;border-right:1px solid var(--line);background:var(--card)!important}
  html:is([data-app=ak],[data-app=hub]) nav#nav button{flex:none!important;flex-direction:row;justify-content:flex-start;gap:12px;font-size:14px!important;padding:11px 14px!important;border-radius:12px;width:100%}
  html:is([data-app=ak],[data-app=hub]) nav#nav button svg{width:20px;height:20px}
  html:is([data-app=ak],[data-app=hub]) nav#nav button.on{background:var(--acc2);color:var(--acc)}
  html:is([data-app=ak],[data-app=hub]) header{position:fixed!important;top:0;left:0;width:232px;z-index:12;background:transparent!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important}
  html:is([data-app=ak],[data-app=hub]) header .hrow{max-width:none!important;margin:0!important;padding:20px 18px!important}
  html[data-app=ak] header{z-index:35!important;pointer-events:none}html[data-app=ak] header .hrow *{pointer-events:auto}   /* v85: Logo, „Aktien“ und Version lagen am PC unter dem Menü */
  html:is([data-app=ak],[data-app=hub]) body>.wrap{max-width:none!important;margin:0 0 0 232px!important;padding:56px 40px 60px!important}
  .dgrid{display:grid;grid-template-columns:1fr 1fr;gap:0 26px;align-items:start}
  .dblk{min-width:0}.dblk.wide{grid-column:1/-1}.dblk>h2:first-child{margin-top:20px}
  html:is([data-app=ak],[data-app=hub]) .ov{left:232px!important}
  html[data-app=hub] .chart,html:is([data-app=ak],[data-app=hub]) .chart{min-height:300px}
}
</style>
<div class="appsw" id="appsw" role="navigation" aria-label="Bereich wechseln">
 <button type="button" class="incg" id="incg" title="Inkognito: nur Prozente zeigen" aria-label="Inkognito"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg></button>
 <a data-app="hub" href="/" title="Finanzen" style="--c:#34d399"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h13a1 1 0 0 1 1 1v3"/><path d="M3 7v11a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-9a1 1 0 0 0-1-1H5a2 2 0 0 1-2-2z"/><circle cx="16.5" cy="14.5" r="1.3"/></svg></a>
 <a data-app="ak" href="/Aktien-Dashboard/" title="Aktien" style="--c:#60a5fa"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></svg></a>
 <a data-app="kr" href="/Krypto-Dashboard/" title="Krypto" style="--c:#f7931a"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 8h4a2 2 0 0 1 0 4h-4zm0 4h4.5a2 2 0 0 1 0 4H9.5zM9.5 6.5v11M12 6.5V8M12 16v1.5"/></svg></a>
</div>
<script>
/* Wechsel Finanzen · Aktien · Krypto: Symbole oben rechts, oder über die Menüleiste wischen (im Kreis) */
(function(){ try {
  const ORD = ['hub', 'ak', 'kr'];
  const me = document.documentElement.dataset.app || 'hub', P = JSON.parse(localStorage.getItem('hub_paths') || '{}');
  if (me !== 'hub') { const here = location.pathname.replace(/[^/]*$/, ''); if (P[me] !== here) { P[me] = here; localStorage.setItem('hub_paths', JSON.stringify(P)); } }
  const href = k => k === 'hub' ? '/' : (P[k] || (k === 'ak' ? '/Aktien-Dashboard/' : '/Krypto-Dashboard/'));
  document.querySelectorAll('#appsw a').forEach(a => { const k = a.dataset.app; a.href = href(k); if (k === me) a.classList.add('on'); });
  const ib = document.getElementById('incg'), inc = (() => { try { return sessionStorage.getItem('incog') === '1'; } catch (e) { return false; } })();
  if (inc) { ib.classList.add('on'); document.documentElement.classList.add('incog'); ib.title = 'Inkognito an – tippen zum Ausschalten'; }
  ib.onclick = () => { try { sessionStorage.setItem('incog', inc ? '0' : '1'); } catch (e) {} location.reload(); };
  const nav = document.querySelector(document.documentElement.dataset.nav || '#nav'); if (!nav) return;
  const go = d => { const k = ORD[(ORD.indexOf(me) + d + 3) % 3]; nav.style.transform = `translateX(${-d * 30}%)`; nav.style.opacity = '0'; setTimeout(() => { location.replace(href(k)); }, 140); };   // v62/130/45: App-Wechsel ohne Verlaufsschritt – Zurück wechselt nie die App
  let x0 = null, y0 = 0, dx = 0, sw = false;
  nav.addEventListener('touchstart', e => { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; dx = 0; sw = false; nav.classList.remove('navswipe'); }, {passive: true});
  nav.addEventListener('touchmove', e => { if (x0 == null) return; dx = e.touches[0].clientX - x0; const dy = e.touches[0].clientY - y0; if (sw || (Math.abs(dx) > 12 && Math.abs(dx) > Math.abs(dy) * 1.4)) { sw = true; nav.style.transform = `translateX(${dx * .35}px)`; nav.style.opacity = String(Math.max(.4, 1 - Math.abs(dx) / 400)); } }, {passive: true});
  nav.addEventListener('touchend', () => { if (x0 == null) return; x0 = null; nav.classList.add('navswipe'); if (sw && Math.abs(dx) > 55) go(dx < 0 ? 1 : -1); else { nav.style.transform = ''; nav.style.opacity = ''; } });
  nav.addEventListener('click', e => { if (sw) { e.preventDefault(); e.stopPropagation(); sw = false; } }, true);
  document.addEventListener('click', e => { const a = e.target.closest && e.target.closest('#appsw a'); if (!a || e.defaultPrevented) return; e.preventDefault(); if (!a.classList.contains('on')) location.replace(a.href); });
  addEventListener('pageshow', () => { nav.style.transform = ''; nav.style.opacity = ''; });
} catch (e) {} })();
/* Banking-Ansicht am PC: Abschnitte (Überschrift + Karten) nebeneinander */
window.deskGroup = function(el){ try { if (!el) return; el.classList.remove('dgrid'); if (!matchMedia('(min-width:1000px)').matches) return; const kids = [...el.children].filter(k => !k.classList.contains('dblk')); if (kids.length < 2) return;
  const groups = []; let g = null; kids.forEach(k => { if (k.tagName === 'H2' || !g) { g = []; groups.push(g); } g.push(k); });
  if (groups.length < 2) return; el.classList.add('dgrid');
  groups.forEach((g, i) => { const s = document.createElement('section'); s.className = 'dblk'; const big = g.some(x => x.matches && (x.matches('.chart,table,.tw') || x.querySelector('.chart,table,.tw,[id$="c"]')));
    if ((i === 0 && g[0].tagName !== 'H2') || big || g.length > 3) s.classList.add('wide'); el.insertBefore(s, g[0]); g.forEach(x => s.appendChild(x)); }); } catch (e) {} };
(function(){ const mq = matchMedia('(min-width:1000px)'); let was = mq.matches; mq.addEventListener && mq.addEventListener('change', () => { if (mq.matches !== was) location.reload(); }); })();
/* Sperre + Verschlüsselung: Konten, Positionen, Käufe und Zugangsdaten liegen im Gerät nur als verschlüsselter Tresor.
   Der Schlüssel entsteht aus deinem Passkey (Fingerabdruck / Handy-PIN, PRF). Nach dem Entsperren liegt eine Arbeitskopie nur in dieser Sitzung. */
(function(){
  const LS = localStorage, SS = sessionStorage, RAW = window.__LSraw || {g: (k) => LS.getItem(k), s: (k, v) => LS.setItem(k, v), r: (k) => LS.removeItem(k), isV: () => false};
  const b64 = u => { u = new Uint8Array(u); let s = ''; for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]); return btoa(s); }, ub = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const rnd = n => crypto.getRandomValues(new Uint8Array(n));
  const LC = () => { try { return JSON.parse(RAW.g('lock_cfg') || 'null'); } catch (e) { return null; } };
  const keyFrom = raw => crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt', 'decrypt']);
  const sessKeys = () => { const o = {}; for (let i = 0; i < SS.length; i++) { const k = SS.key(i); if (k && k.startsWith('d:')) o[k.slice(2)] = SS.getItem(k); } return o; };
  let sealT = null, sealing = Promise.resolve();
  async function sealNow(){ const k = SS.getItem('seck'); if (!k) return; const iv = rnd(12), ct = await crypto.subtle.encrypt({name: 'AES-GCM', iv}, await keyFrom(ub(k)), new TextEncoder().encode(JSON.stringify(sessKeys())));
    RAW.s('vault', JSON.stringify({v: 2, iv: b64(iv), ct: b64(ct)})); SS.removeItem('vdirty'); }
  window.__vseal = () => { clearTimeout(sealT); sealT = setTimeout(() => { sealing = sealing.then(sealNow).catch(() => {}); }, 250); };
  async function prfGet(signal){ const c = LC(); const a = await navigator.credentials.get({signal, publicKey: {challenge: rnd(32), allowCredentials: [{type: 'public-key', id: ub(c.id), transports: ['internal', 'hybrid']}], userVerification: 'required', timeout: 60000, extensions: {prf: {eval: {first: ub(c.salt)}}}}});
    const ex = a.getClientExtensionResults ? a.getClientExtensionResults() : {}; return ex.prf && ex.prf.results && ex.prf.results.first ? new Uint8Array(ex.prf.results.first) : null; }
  function takePlain(){ let n = 0; for (let i = LS.length - 1; i >= 0; i--) { const k = LS.key(i); if (k && RAW.isV(k)) { const v = RAW.g(k); if (v != null) { SS.setItem('d:' + k, v); n++; } RAW.r(k); } } return n; }
  window.HubLock = {
    get: k => { try { return JSON.parse(LS.getItem(k) || 'null'); } catch (e) { return null; } },
    set: async (k, val) => { if (val == null) LS.removeItem(k); else LS.setItem(k, JSON.stringify(val)); },
    cfg: LC, locked: () => !!LC() && SS.getItem('unl') !== '1', ready: () => !window.__VON || SS.getItem('unl') === '1', enc: () => !!window.__VON,
    async setup(){ if (!window.PublicKeyCredential || !navigator.credentials) throw new Error('Dieser Browser kann keinen Passkey anlegen.');
      const salt = rnd(32), cr = await navigator.credentials.create({publicKey: {challenge: rnd(32), rp: {name: 'Finanzen'}, user: {id: rnd(16), name: 'Finanzen', displayName: 'Finanzen'},
        pubKeyCredParams: [{type: 'public-key', alg: -7}, {type: 'public-key', alg: -257}], authenticatorSelection: {authenticatorAttachment: 'platform', userVerification: 'required', residentKey: 'preferred'}, timeout: 60000, extensions: {prf: {eval: {first: salt}}}}});
      const ex = cr.getClientExtensionResults ? cr.getClientExtensionResults() : {}; let out = ex.prf && ex.prf.results && ex.prf.results.first ? new Uint8Array(ex.prf.results.first) : null;
      RAW.s('lock_cfg', JSON.stringify({id: b64(cr.rawId), salt: b64(salt), prf: true}));
      if (!out) { try { out = await prfGet(); } catch (e) {} }
      if (!out) { RAW.r('lock_cfg'); throw new Error('Dein Handy kann die Daten nicht mit dem Fingerabdruck verschlüsseln – Sperre nicht eingeschaltet. Dann bräuchten wir ein eigenes Passwort.'); }
      SS.setItem('seck', b64(out)); takePlain(); RAW.r('vault'); await sealNow(); SS.setItem('unl', '1'); location.reload(); },
    async unlock(signal){ const c = LC(); if (!c) return;
      if (RAW.g('vault')) { const out = await prfGet(signal); if (!out) throw new Error('Fingerabdruck ok, aber der Tresor ließ sich nicht öffnen.');
        const v = JSON.parse(RAW.g('vault')), pt = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name: 'AES-GCM', iv: ub(v.iv)}, await keyFrom(out), ub(v.ct))));
        SS.setItem('seck', b64(out)); Object.entries(pt).forEach(([k, x]) => SS.setItem('d:' + k, typeof x === 'string' ? x : JSON.stringify(x)));
        const moved = takePlain(); if (moved || !v.v) await sealNow(); SS.setItem('unl', '1'); location.reload(); return; }
      await navigator.credentials.get({signal, publicKey: {challenge: rnd(32), allowCredentials: [{type: 'public-key', id: ub(c.id), transports: ['internal', 'hybrid']}], userVerification: 'required', timeout: 60000}});
      SS.setItem('unl', '1'); dispatchEvent(new Event('hubunlock')); },
    async off(){ if (window.__VON && SS.getItem('unl') !== '1') throw new Error('Erst entsperren.');
      const o = sessKeys(); Object.entries(o).forEach(([k, v]) => RAW.s(k, v)); ['vault', 'lock_cfg'].forEach(k => RAW.r(k));
      Object.keys(o).forEach(k => SS.removeItem('d:' + k)); ['seck', 'vdirty'].forEach(k => SS.removeItem(k)); location.reload(); }};
  if (window.__VON && SS.getItem('unl') === '1' && SS.getItem('vdirty')) window.__vseal();
  addEventListener('pagehide', () => { if (SS.getItem('vdirty')) sealNow(); });
  if (!HubLock.locked()) { document.documentElement.classList.remove('locked'); return; }
  const ov = document.createElement('div'); ov.id = 'lockov';
  ov.innerHTML = `<div class="lkb"><div class="lki"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg></div><b>Gesperrt</b><p>Mit Fingerabdruck oder Handy-PIN entsperren</p><button id="lkgo">Entsperren</button><small id="lkmsg"></small></div>`;
  document.body.appendChild(ov); document.documentElement.classList.add('locked');
  let ac = null; const go = async () => { try { if (ac) ac.abort(); ac = new AbortController(); await HubLock.unlock(ac.signal); if (!window.__VON) { ov.remove(); document.documentElement.classList.remove('locked'); } } catch (e) { document.getElementById('lkmsg').textContent = e && e.name === 'AbortError' ? '' : e && e.name === 'NotAllowedError' ? 'Abgebrochen – nochmal antippen.' : (e.message || 'Hat nicht geklappt.'); } };
  document.getElementById('lkgo').onclick = go; setTimeout(go, 250);
})();
/* Abgleich Handy ↔ PC: verschlüsselt (AES-GCM, Schlüssel aus deinem Passwort) in einem geheimen GitHub-Gist */
(function(){
  const SK = ['ak_pos', 'ak_imp', 'ak_tx', 'ak_favs', 'pos', 'ksig', 'kimp', 'hub_acc', 'hub_set', 'hub_hist'], FN = 'vermoegen-sync.json', API = 'https://api.github.com', LS = localStorage;
  const h = s => { s = s == null ? '∅' : s; let x = 5381, y = 52711; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); x = Math.imul(x, 33) ^ c; y = Math.imul(y, 31) ^ c; } return (x >>> 0).toString(36) + (y >>> 0).toString(36) + s.length; };
  const cfg = () => { try { return JSON.parse(LS.getItem('sync_cfg') || 'null'); } catch (e) { return null; } };
  const st = (m, ok) => { LS.setItem('sync_st', JSON.stringify({m, ok, at: Date.now()})); dispatchEvent(new CustomEvent('hubsync', {detail: {m, ok}})); };
  const b64 = u => { u = new Uint8Array(u); let s = ''; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192)); return btoa(s); };
  const ub = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  let KEY = null, KS = '';
  async function key(pw, salt){ if (KEY && KS === pw + '|' + salt) return KEY; const m = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveKey']);
    KEY = await crypto.subtle.deriveKey({name: 'PBKDF2', salt: ub(salt), iterations: 250000, hash: 'SHA-256'}, m, {name: 'AES-GCM', length: 256}, false, ['encrypt', 'decrypt']); KS = pw + '|' + salt; return KEY; }
  async function enc(pw, salt, obj){ const iv = crypto.getRandomValues(new Uint8Array(12)), ct = await crypto.subtle.encrypt({name: 'AES-GCM', iv}, await key(pw, salt), new TextEncoder().encode(JSON.stringify(obj)));
    return JSON.stringify({v: 1, app: 'Mein Vermögen (verschlüsselt)', salt, iv: b64(iv), ct: b64(ct)}); }
  async function dec(pw, txt){ const o = JSON.parse(txt), pt = await crypto.subtle.decrypt({name: 'AES-GCM', iv: ub(o.iv)}, await key(pw, o.salt), ub(o.ct)); return {salt: o.salt, data: JSON.parse(new TextDecoder().decode(pt))}; }
  async function gh(c, path, opt){ const r = await fetch(API + path, Object.assign({cache: 'no-store'}, opt || {}, {headers: {Authorization: 'Bearer ' + c.t, Accept: 'application/vnd.github+json', 'Content-Type': 'application/json'}}));
    if (r.status === 401) throw new Error('GitHub-Schlüssel ungültig oder abgelaufen'); if (r.status === 404) { const e = new Error('nicht gefunden'); e.nf = 1; throw e; }
    if (r.status === 403) throw new Error('GitHub-Schlüssel hat keine Gist-Berechtigung'); if (!r.ok) throw new Error('GitHub antwortet nicht (' + r.status + ')'); return r.json(); }
  let busy = false;
  async function sync(o){ o = o || {}; const c = cfg(); if (!c || busy) return {ok: false}; if (navigator.onLine === false) { st('Offline – Abgleich folgt', false); return {ok: false}; } busy = true;
    try {
      let g = null;
      if (c.id) { try { g = await gh(c, '/gists/' + c.id); } catch (e) { if (!e.nf) throw e; c.id = null; } }
      if (!c.id) { const L = await gh(c, '/gists?per_page=100'), f = L.find(x => x.files && x.files[FN]); if (f) { c.id = f.id; g = await gh(c, '/gists/' + f.id); } }
      let base = null; try { base = JSON.parse(LS.getItem('sync_base') || 'null'); } catch (e) {}
      const first = !base, loc = {}; SK.forEach(k => loc[k] = LS.getItem(k));
      let R = null, salt;
      if (g) { const f = g.files[FN]; let txt = f.content; if (f.truncated) txt = await (await fetch(f.raw_url, {cache: 'no-store'})).text();
        try { const d = await dec(c.p, txt); R = (d.data && d.data.data) || {}; salt = d.salt; } catch (e) { throw new Error('Passwort passt nicht zu den gespeicherten Daten'); } }
      else salt = b64(crypto.getRandomValues(new Uint8Array(16)));
      const M = {}, applied = [];
      SK.forEach(k => { const l = loc[k], r = R ? (R[k] == null ? null : R[k]) : null;
        if (!R) M[k] = l; else if (first) M[k] = r != null ? r : l; else if (h(l) !== base[k]) M[k] = l; else if (h(r) !== base[k]) M[k] = r; else M[k] = l;
        if (M[k] !== l) applied.push(k); });
      applied.forEach(k => { if (M[k] == null) LS.removeItem(k); else LS.setItem(k, M[k]); });
      const push = !R || SK.some(k => (M[k] == null ? null : M[k]) !== (R[k] == null ? null : R[k]));
      if (push) { const content = await enc(c.p, salt, {at: new Date().toISOString(), data: M});
        if (c.id) await gh(c, '/gists/' + c.id, {method: 'PATCH', body: JSON.stringify({files: {[FN]: {content}}})});
        else { const n = await gh(c, '/gists', {method: 'POST', body: JSON.stringify({description: 'Mein Vermögen – verschlüsselter Abgleich (nur mit deinem Passwort lesbar)', public: false, files: {[FN]: {content}}})}); c.id = n.id; } }
      const nb = {}; SK.forEach(k => nb[k] = h(M[k])); LS.setItem('sync_base', JSON.stringify(nb)); await HubLock.set('sync_cfg', c);
      st(applied.length ? 'Neuer Stand vom anderen Gerät übernommen' : push ? 'Änderungen gespeichert' : 'Alles aktuell', true);
      if (applied.length && !o.noReload) { const t = +sessionStorage.getItem('sync_rl') || 0; if (Date.now() - t > 15000) { sessionStorage.setItem('sync_rl', Date.now()); location.reload(); } }
      return {ok: true, applied};
    } catch (e) { st(e.message || 'Abgleich fehlgeschlagen', false); return {ok: false, err: e.message}; } finally { busy = false; } }
  const dirty = () => { let b = null; try { b = JSON.parse(LS.getItem('sync_base') || 'null'); } catch (e) {} return !b || SK.some(k => h(LS.getItem(k)) !== b[k]); };
  window.HubSync = {
    on: () => !!cfg(), status: () => { try { return JSON.parse(LS.getItem('sync_st') || 'null'); } catch (e) { return null; } }, now: () => sync(),
    connect: async (t, p) => { await HubLock.set('sync_cfg', {t: t.trim(), p}); LS.removeItem('sync_base'); KEY = null; const r = await sync({noReload: true}); if (!r.ok) { await HubLock.set('sync_cfg', null); LS.removeItem('sync_base'); } return r; },
    off: () => { HubLock.set('sync_cfg', null); ['sync_base', 'sync_st'].forEach(k => LS.removeItem(k)); KEY = null; st('Abgleich ausgeschaltet', true); }};
  let started = false; const start = () => { if (started || !cfg()) return; started = true; setTimeout(() => sync(), 300); setInterval(() => { if (cfg() && dirty()) sync(); }, 15000);
    document.addEventListener('visibilitychange', () => { if (!cfg()) return; if (document.visibilityState === 'visible') sync(); else if (dirty()) sync(); }); };
  start(); addEventListener('hubunlock', start);
})();
</script>
<!--/APPBAR-->
</body></html>
'''

if __name__ == "__main__":
    main()
