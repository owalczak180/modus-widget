import re, html, json, time, pathlib, datetime, requests

BASE = "https://modussuperseries.com/"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ModusWidget/1.0)"}
WEEK = "series_id=32&week_id=209"

# klucz -> adres, nazwa zakładki na stronie, a dla grup data meczu -> nazwa pliku dnia
PAGES = {
    "main": {
        "url": BASE + f"results.php?{WEEK}&group=Group+A",
        "group": "Group A",
        "days": {"2026-12-07": "dzien1", "2026-12-08": "dzien2", "2026-12-09": "dzien3"},
    },
    "grupaB": {
        "url": BASE + f"results.php?{WEEK}&group=Group+B",
        "group": "Group B",
        "days": {"2026-12-10": "grupaB_dzien1", "2026-12-11": "grupaB_dzien2"},
    },
    "grupaC": {
        "url": BASE + f"results.php?{WEEK}&group=Group+C",
        "group": "Group C",
        "days": {"2026-12-10": "grupaC_dzien1", "2026-12-11": "grupaC_dzien2"},
    },
    "final": {
        "url": BASE + f"results.php?{WEEK}&group=Final",
        "group": "Final",
        "final": True,
    },
}

# kody krajów: gb-eng, gb-sct, gb-wls, ie, us, pl, nl, de itd. Puste = bez flagi
COUNTRIES = {
    "Mitchell Lawrie": "gb-sct", "Aidan O'Hara": "ie", "Arthur Allston": "gb-eng",
    "Lewis Cook": "gb-eng", "Zachary Meeks": "us", "Jenson Walker": "gb-eng",
    "Ryan Branley": "gb-eng", "Sam Jackson": "gb-eng", "Ben Townley": "gb-eng",
    "Thomas Banks": "gb-eng", "Harrison Leigh": "gb-eng", "Connor Hopkins": "gb-wls",
}
FIX = {"Aidan O Hara": "Aidan O'Hara"}
SPECIAL = {
    "gb-eng": "https://emoji.discourse-cdn.com/twitter/england.png?v=12",
    "gb-sct": "https://emoji.discourse-cdn.com/twitter/scotland.png?v=12",
    "gb-wls": "https://emoji.discourse-cdn.com/twitter/wales.png?v=12",
}
JUNK = r"\s+(Rising Stars|Champion|TBA|Group|Series|Double Trouble|Seniors Showdown|Women's Week|International Pairs|Final).*$"


def fix(n):
    return FIX.get(n, n)


def clean(n):
    return fix(re.sub(JUNK, "", n.strip()))


def flag(name):
    c = COUNTRIES.get(name)
    if not c:
        return ""
    if c in SPECIAL:
        src = SPECIAL[c]
    else:
        a, b = (0x1F1E6 + ord(ch) - 97 for ch in c)
        src = f"https://s.w.org/images/core/emoji/15.0.3/svg/{a:x}-{b:x}.svg"
    return f'<img class="emoji" draggable="false" src="{src}" alt="" style="width:15px"> '


def get_raw(url):
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.text


def to_text(raw):
    h = re.sub(r"<(head|script|style)\b.*?</\1>", " ", raw, flags=re.S | re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()


def page_group(raw):
    m = re.search(r'class="active"\s*type="button"\s*onclick="changeGroup\(\'([^\']+)\'\)"', raw)
    if m:
        return m[1]
    m = re.search(r'class="table-year">\s*([^<]+?)\s*</p>', raw)
    return m[1] if m else None


def parse_rows(seg):
    rows = []
    for m in re.finditer(r"(\d+) ([^\d]+?) (\d+) (\d+) (\d+) (-?\d+) ([\d.]+) (\d+)", seg):
        rows.append(dict(pos=m[1], name=clean(m[2]), played=m[3], diff=m[6], avg=m[7], pts=m[8]))
    return rows


def parse_table(text):
    i = text.find("Table ")
    return parse_rows(text[i + 6:]) if i != -1 else []


def parse_final_tables(text):
    i1, i2 = text.find("Group 1 Table"), text.find("Group 2 Table")
    seg1 = ""
    if i1 != -1:
        seg1 = text[i1 + 13:i2] if i2 > i1 else text[i1 + 13:]
    seg2 = text[i2 + 13:] if i2 != -1 else ""
    return parse_rows(seg1), parse_rows(seg2)


def parse_cards(raw):
    cards = []
    blocks = re.findall(r"<article\b.*?</article>", raw, flags=re.S | re.I)
    for idx, block in enumerate(blocks):
        mid = re.search(r"match_id=(\d+)", block)
        lab = re.search(r'class="match-label">\s*(.*?)\s*</div>', block, flags=re.S)
        sc = re.findall(r'class="score">\s*(\d+)\s*</span>\s*<span>\s*([^<]+?)\s*</span>', block)
        if mid and len(sc) == 2:
            label = re.sub(r"\s+", " ", html.unescape(lab[1])).strip() if lab else ""
            cards.append(dict(
                id=mid[1], idx=idx, label=label,
                s1=int(sc[0][0]), r1=html.unescape(sc[0][1]).strip(),
                s2=int(sc[1][0]), r2=html.unescape(sc[1][1]).strip(),
            ))
    return cards


def stage_of(label):
    l = label.lower()
    if l.startswith("g1"):
        return "g1"
    if l.startswith("g2"):
        return "g2"
    if "semi" in l:
        return "sf"
    if "final" in l:
        return "f"
    return None


def get_stats(mid, r1, r2):
    text = to_text(get_raw(BASE + f"match-db-stats.php?match_id={mid}"))
    num = r"(\d+(?:\s*\.\s*\d+)?)"
    m = re.search(num + r"\s+Average\s+" + num, text)
    d = re.search(r"(\d{2} [A-Za-z]{3} \d{4})\s*/\s*\d{2}:\d{2}", text)
    if not m or not d:
        raise ValueError("brak średnich lub daty na stronie meczu")
    a1, a2 = re.sub(r"\s+", "", m[1]), re.sub(r"\s+", "", m[2])
    i1, i2 = text.find(r1), text.find(r2)
    if 0 <= i2 < i1:
        a1, a2 = a2, a1
    date = datetime.datetime.strptime(d[1], "%d %b %Y").strftime("%Y-%m-%d")
    return a1, a2, date


def render_table(table):
    o = '<figure class="wp-block-table"><table><thead><tr><th>Poz.</th><th>Zawodnik</th><th>Mecze</th><th>Bilans</th><th>Punkty</th></tr></thead><tbody>'
    for r in table:
        diff = f"+{r['diff']}" if int(r["diff"]) > 0 else r["diff"]
        avg = r["avg"].replace(".", ",")
        o += (f'<tr><td>{r["pos"]}</td><td>{flag(r["name"])}{html.escape(r["name"])} ({avg})</td>'
              f'<td>{r["played"]}</td><td>{diff}</td><td>{r["pts"]}</td></tr>')
    return o + "</tbody></table></figure>"


def fmt_avg(a):
    try:
        return f" ({float(a):.2f}".replace(".", ",") + ")" if float(a) > 0 else ""
    except (TypeError, ValueError):
        return ""


def render_matches(cards):
    o = ""
    for c in sorted(cards, key=lambda x: x["idx"]):
        n1, n2 = fix(c["r1"]), fix(c["r2"])
        e1, e2 = html.escape(n1), html.escape(n2)
        if c["s1"] > c["s2"]:
            e1 = f"<strong>{e1}</strong>"
        elif c["s2"] > c["s1"]:
            e2 = f"<strong>{e2}</strong>"
        o += (f'<p>{flag(n1)}{e1}{fmt_avg(c["a1"])} <strong>{c["s1"]}:{c["s2"]}</strong> '
              f'{flag(n2)}{e2}{fmt_avg(c["a2"])}</p>\n')
    return o


out = pathlib.Path("data")
out.mkdir(exist_ok=True)
cache_file = out / "avg_cache.json"
cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}

for key, cfg in PAGES.items():
    try:
        raw = get_raw(cfg["url"])
    except Exception as ex:
        print(f"{key}: nie udało się pobrać strony ({ex})")
        continue

    grp = page_group(raw)
    if grp != cfg["group"]:
        print(f"{key}: strona pokazuje '{grp}' zamiast '{cfg['group']}', zostawiam stare dane")
        continue

    text = to_text(raw)
    if cfg.get("final"):
        t1, t2 = parse_final_tables(text)
        if t1:
            (out / "final_g1_tabela.html").write_text(render_table(t1), encoding="utf-8")
        if t2:
            (out / "final_g2_tabela.html").write_text(render_table(t2), encoding="utf-8")
    else:
        table = parse_table(text)
        if table:
            (out / f"{key}_tabela.html").write_text(render_table(table), encoding="utf-8")

    cards = parse_cards(raw)
    if not cards:
        print(f"{key}: brak rozegranych meczów")
        continue

    all_ok = True
    for c in cards:
        score = f"{c['s1']}:{c['s2']}"
        e = cache.get(c["id"])
        if not e or e.get("score") != score:
            try:
                a1, a2, date = get_stats(c["id"], c["r1"], c["r2"])
                e = {"score": score, "a1": a1, "a2": a2, "date": date}
                if float(a1) > 0 and float(a2) > 0:
                    cache[c["id"]] = e
                time.sleep(0.3)
            except Exception as ex:
                print(f"{key}: mecz {c['id']}: nie udało się pobrać statystyk ({ex})")
                all_ok = False
                break
        c.update(a1=e["a1"], a2=e["a2"], date=e["date"])

    if not all_ok:
        print(f"{key}: nie nadpisuję plików meczów")
        continue

    if cfg.get("final"):
        stages = {}
        for c in cards:
            st = stage_of(c["label"])
            if st:
                stages.setdefault(st, []).append(c)
            else:
                print(f"{key}: mecz {c['id']} ma nierozpoznaną etykietę '{c['label']}'")
        for st, items in stages.items():
            (out / f"final_{st}_mecze.html").write_text(render_matches(items), encoding="utf-8")
    else:
        by_day = {}
        for c in cards:
            day = cfg["days"].get(c["date"])
            if day:
                by_day.setdefault(day, []).append(c)
            else:
                print(f"{key}: mecz {c['id']} z datą {c['date']} nie ma przypisanego dnia w PAGES")
        for day, items in by_day.items():
            (out / f"{day}_mecze.html").write_text(render_matches(items), encoding="utf-8")

cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
