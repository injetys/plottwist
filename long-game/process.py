"""Build data.json for /long-game/ from World Championship PGNs.

Sources (cloned into ../dl):
  wcc_analysis/analysed_pgns  - Lichess World Championship studies 1886-2026 (via github.com/michael1241/wcc_analysis)
  Chess-Depth/downloads       - 2026 games 1-5 move text (no clocks)
Run: python3 -I process.py <dl dir> <out json>
"""
import json, re, sys, glob, os, statistics as st

DL, OUT = sys.argv[1], sys.argv[2]
STUDIES = os.path.join(DL, "wcc_analysis/analysed_pgns")

def split_games(text):
    games, cur = [], []
    for line in text.splitlines():
        if line.startswith("[Event ") and cur and any(not l.startswith("[") and l.strip() for l in cur):
            games.append("\n".join(cur)); cur = []
        cur.append(line)
    if cur: games.append("\n".join(cur))
    return games

def parse(game):
    headers = dict(re.findall(r'^\[(\w+) "(.*)"\]$', game, re.M))
    body = "\n".join(l for l in game.splitlines() if not l.startswith("["))
    sans, clocks = [], []
    depth, i, n = 0, 0, len(body)
    while i < n:
        c = body[i]
        if c == "{":
            j = body.index("}", i)
            if depth == 0:
                m = re.search(r"\[%clk (\d+):(\d+):(\d+(?:\.\d+)?)\]", body[i:j])
                if m and sans:
                    clocks.append((len(sans), int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])))
            i = j + 1; continue
        if c == ";":
            j = body.find("\n", i); i = n if j < 0 else j; continue
        if c == "(":
            depth += 1; i += 1; continue
        if c == ")":
            depth -= 1; i += 1; continue
        if c.isspace():
            i += 1; continue
        j = i
        while j < n and not body[j].isspace() and body[j] not in "{}();":
            j += 1
        tok = body[i:j]; i = j
        if depth: continue
        tok = re.sub(r"^\d+\.+", "", tok)
        if not tok or tok.startswith("$") or tok in ("1-0", "0-1", "1/2-1/2", "*"):
            continue
        sans.append(tok)
    clk = [None] * len(sans)
    for idx, t in clocks:
        clk[idx - 1] = t
    return headers, sans, clk

# ---------- think time from clocks ----------
def bonus(tc, move):
    """Seconds added to a player's clock when they complete move number `move`."""
    if tc == "2021":  # 120'/40, +60'/20, +15', +30s from move 61
        return (3600 if move == 40 else 0) + (900 if move == 60 else 0) + (30 if move >= 61 else 0)
    # 2024/2026: 120'/40, +30', +30s from move 41
    return (1800 if move == 40 else 0) + (30 if move >= 41 else 0)

def thinks(clk, tc):
    """Seconds spent on each ply. Trailing plies without a clock are dropped; an interior
    gap is filled by splitting the next known reading for that side evenly across the gap."""
    while clk and clk[-1] is None:
        clk = clk[:-1]
    if not clk or sum(c is None for c in clk) > 6:
        return None
    prev = [7200.0, 7200.0]
    pending = [[], []]
    out = [0] * len(clk)
    for p, t in enumerate(clk):
        side, move = p % 2, p // 2 + 1
        prev[side] += bonus(tc, move)
        if t is None:
            pending[side].append(p); continue
        plies = pending[side] + [p]
        th = max(0.0, prev[side] - t)
        for q in plies:
            out[q] = round(th / len(plies))
        pending[side] = []
        prev[side] = t
    return out

# ---------- match list ----------
def winner_of(results):
    return None

matches = []
skip = ("1948", "2007")  # tournaments, not matches
for path in sorted(glob.glob(os.path.join(STUDIES, "*.pgn"))):
    year = os.path.basename(path)[14:18]
    if year in skip:
        continue
    games = [parse(g) for g in split_games(open(path, encoding="utf-8").read())]
    # split by Event (1910 has two matches in one study); drop tiebreak/playoff events and resets
    groups = {}
    order = []
    for h, sans, clk in games:
        ev = h.get("Event", "")
        if re.search(r"tie-?break|playoff|rapid|blitz", ev, re.I):
            continue
        if ev not in groups:
            groups[ev] = []; order.append(ev)
        groups[ev].append((h, sans, clk))
    if year == "2026":
        allg = [g for ev in order for g in groups[ev]]
        groups, order = {"all": allg}, ["all"]
    for k, ev in enumerate(order):
        gs = [g for g in groups[ev] if g[2] is not None]
        label = year if len(order) == 1 else f"{year}{'ab'[k]}"
        matches.append({"year": int(year), "id": label, "event": ev, "games": gs, "file": path})

def short(name):
    name = name.split(",")[0].strip()
    fix = {"Nepomniachtchi": "Nepo", "Gukesh D": "Gukesh", "Ding": "Ding", "Kortschnoj": "Korchnoi",
           "Janowsky": "Janowski", "Botwinnik": "Botvinnik"}
    return fix.get(name, name)

# 2026: lichess study only covers games 1-3 (with clocks). Fill 4-5 from Chess-Depth, final clocks from lichess round API.
m26 = next(m for m in matches if m["year"] == 2026)
played = [g for g in m26["games"] if g[0].get("Result") != "*"]
cd = sorted(glob.glob(os.path.join(DL, "Chess-Depth/downloads/wcc-2026-game-*.pgn")),
            key=lambda p: int(re.search(r"game-(\d+)", p)[1]))
for p in cd:
    gno = int(re.search(r"game-(\d+)", p)[1])
    if gno > len(played):
        h, sans, clk = parse(open(p, encoding="utf-8").read())
        played.append((h, sans, [None] * len(sans)))
m26["games"] = played
# final clocks (seconds) from lichess broadcast round API, games 4 and 5: [white, black]
FINAL_CLOCKS_2026 = {4: (391, 1097), 5: (1816, 1409)}

def duration_from_final(nplies, final, tc):
    wm, bm = (nplies + 1) // 2, nplies // 2
    used = 0
    for side, moves in ((0, wm), (1, bm)):
        added = sum(bonus(tc, mv) for mv in range(1, moves + 1))
        used += 7200 + added - final[side]
    return used

out_matches, clocked = [], []
for m in matches:
    gs = [g for g in m["games"] if len(g[1]) >= 2]   # drop forfeits (1972 g2, 2006 g5)
    forfeits = len(m["games"]) - len(gs)
    if not gs:
        continue
    lens = [ (len(s) + 1) // 2 for _, s, _ in gs ]
    res = [h.get("Result") for h, _, _ in gs]
    names = set()
    for h, _, _ in gs:
        names.add(short(h.get("White", ""))); names.add(short(h.get("Black", "")))
    w0 = short(gs[0][0].get("White", "")); b0 = short(gs[0][0].get("Black", ""))
    rec = {
        "id": m["id"], "year": m["year"], "players": [w0, b0],
        "len": lens, "res": ["1" if r == "1-0" else "0" if r == "0-1" else "=" for r in res],
        "white": [short(h.get("White", "")) for h, _, _ in gs],
    }
    if forfeits:
        rec["forfeits"] = forfeits
    d = [h.get("Date", "") for h, _, _ in gs]
    if all(re.match(r"\d{4}\.\d\d\.\d\d$", x) for x in d) and m["year"] != 2026:
        rec["dates"] = [d[0].replace(".", "-"), d[-1].replace(".", "-")]
    out_matches.append(rec)

    if m["year"] in (2021, 2023, 2024, 2026):
        tc = "2021" if m["year"] in (2021, 2023) else "2024"
        cg = []
        for gi, (h, sans, clk) in enumerate(gs, 1):
            th = thinks(clk, tc) if any(c is not None for c in clk) else None
            if th:
                cg.append({"g": gi, "t": th, "s": sum(th)})
            elif m["year"] == 2026 and gi in FINAL_CLOCKS_2026:
                cg.append({"g": gi, "t": None, "s": duration_from_final(len(sans), FINAL_CLOCKS_2026[gi], tc)})
        clocked.append({"id": m["id"], "tc": tc, "games": cg})

data = {"matches": out_matches, "clocked": clocked,
        "live": {"tour": "qfkdt8mn", "tc": "2024", "asOf": "2026-11-30"}}
json.dump(data, open(OUT, "w"), separators=(",", ":"))
print(len(out_matches), "matches;", os.path.getsize(OUT), "bytes")
for c in clocked:
    print(c["id"], [(g["g"], round(g["s"] / 3600, 2), None if g["t"] is None else len(g["t"])) for g in c["games"]])
for r in out_matches[-6:]:
    print(r["id"], r["players"], r["len"], "".join(r["res"]), r.get("dates"))
