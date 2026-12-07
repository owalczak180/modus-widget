import re, html, pathlib, requests, datetime, zoneinfo

# adres strony + skład grupy (zabezpieczenie przed zapisaniem innej grupy)
PAGES = {
    "main": ("https://modussuperseries.com/results.php",
             {"Mitchell Lawrie", "Aidan O'Hara", "Arthur Allston",
              "Lewis Cook", "Zachary Meeks", "Jenson Walker"}),
}

# data -> nazwa pliku z meczami tego dnia
DAYS = {"2026-12-07": "dzien1", "2026-12-08": "dzien2", "2026-12-09": "dzien3"}

COUNTRIES = {
    "Mitchell Lawrie": "gb-sct", "Aidan O'Hara": "ie", "Arthur Allston": "gb-eng",
    "Lewis Cook": "gb-eng", "Zachary Meeks": "us", "Jenson Walker": "gb-eng",
}
FIX = {"Aidan O Hara": "Aidan O'Hara"}
SPECIAL = {
    "gb-eng": "https://emoji.discourse-cdn.com/twitter/england.png?v=12",
    "gb-sct": "https://emoji.discourse-cdn.com/twitter/scotland.png?v=12",
    "gb-wls": "https://emoji.discourse-cdn.com/twitter/wales.png?v=12",
}
JUNK = r"\s+(Rising Stars|Champion|TBA|Group|Series|Double Trouble|Seniors Showdown|Women's Week|International Pairs).*$"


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


def get_text(url):
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ModusWidget/1.0)"}, timeout=20)
    r.raise_for_status()
    h = re.sub(r"<(head|script|style)\b.*?</\1>", " ", r.text, flags=re.S | re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()


def parse(text):
    table, matches = [], []
    i = text.find("Table ")
    if i != -1:
        for m in re.finditer(r"(\d+) ([^\d]+?) (\d+) (\d+) (\d+) (-?\d+) ([\d.]+) (\d+)", text[i + 6:]):
            table.append(dict(pos=m[1], name=clean(m[2]), played=m[3], diff=m[6], avg=m[7], pts=m[8]))
    known = {r["name"] for r in table}
    for m in re.finditer(r"Match \d+ (\d+) ([^\d]+?) (\d+) ([^\d]+?)(?= (?:Match|LIVE|\d)|$)", text):
        n1, n2 = clean(m[2]), clean(m[4])
        if known and (n1 not in known or n2 not in known):
            continue
        matches.append(dict(s1=int(m[1]), n1=n1, s2=int(m[3]), n2=n2))
    return table, matches


def render_table(table):
    o = '<figure class="wp-block-table"><table><thead><tr><th>Poz.</th><th>Drużyna</th><th>Mecze</th><th>Bilans</th><th>Punkty</th></tr></thead><tbody>'
    for r in table:
        diff = f"+{r['diff']}" if int(r["diff"]) > 0 else r["diff"]
        avg = r["avg"].replace(".", ",")
        o += (f'<tr><td>{r["pos"]}</td><td>{flag(r["name"])}{html.escape(r["name"])} ({avg})</td>'
              f'<td>{r["played"]}</td><td>{diff}</td><td>{r["pts"]}</td></tr>')
    return o + "</tbody></table></figure>"


def render_matches(matches, table):
    avg = {r["name"]: r["avg"].replace(".", ",") for r in table}
    o = ""
    for m in matches:
        n1, n2 = html.escape(m["n1"]), html.escape(m["n2"])
        if m["s1"] > m["s2"]:
            n1 = f"<strong>{n1}</strong>"
        elif m["s2"] > m["s1"]:
            n2 = f"<strong>{n2}</strong>"
        a1 = f" ({avg[m['n1']]})" if m["n1"] in avg else ""
        a2 = f" ({avg[m['n2']]})" if m["n2"] in avg else ""
        o += f'<p>{flag(m["n1"])}{n1}{a1} <strong>{m["s1"]}:{m["s2"]}</strong> {flag(m["n2"])}{n2}{a2}</p>\n'
    return o


out = pathlib.Path("data")
out.mkdir(exist_ok=True)
today = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Warsaw")).strftime("%Y-%m-%d")
strip = lambda s: re.sub(r"\s*\([\d,]+\)", "", s)

for key, (url, must_have) in PAGES.items():
    table, matches = parse(get_text(url))
    if not table and not matches:
        print(f"{key}: nic nie sparsowano, zostawiam stare dane")
        continue
    if must_have and {r["name"] for r in table} != must_have:
        print(f"{key}: strona pokazuje inną grupę, zostawiam stare dane")
        continue

    (out / f"{key}_tabela.html").write_text(render_table(table), encoding="utf-8")

    day = DAYS.get(today)
    if day and matches:
        new = render_matches(matches, table)
        others = [strip(p.read_text(encoding="utf-8"))
                  for p in out.glob("dzien*_mecze.html") if p.name != f"{day}_mecze.html"]
        if strip(new) in others:
            print(f"{day}: strona pokazuje jeszcze wyniki z poprzedniego dnia, pomijam")
        else:
            (out / f"{day}_mecze.html").write_text(new, encoding="utf-8")import re, html, pathlib, requests
import datetime, zoneinfo

PAGES = {"main": "https://modussuperseries.com/results.php"}   # klucz -> adres
DAYS = {"2026-12-07": "dzien1", "2026-12-08": "dzien2", "2026-12-09": "dzien3"}
COUNTRIES = {
    "Mitchell Lawrie": "gb-sct", "Aidan O'Hara": "ie", "Arthur Allston": "gb-eng",
    "Lewis Cook": "gb-eng", "Zachary Meeks": "us", "Jenson Walker": "gb-eng",
}
FIX = {"Aidan O Hara": "Aidan O'Hara"}
SPECIAL = {
    "gb-eng": "https://emoji.discourse-cdn.com/twitter/england.png?v=12",
    "gb-sct": "https://emoji.discourse-cdn.com/twitter/scotland.png?v=12",
    "gb-wls": "https://emoji.discourse-cdn.com/twitter/wales.png?v=12",
}

def fix(n): return FIX.get(n, n)

def flag(name):
    c = COUNTRIES.get(name)
    if not c: return ""
    if c in SPECIAL: src = SPECIAL[c]
    else:
        a, b = (0x1F1E6 + ord(ch) - 97 for ch in c)
        src = f"https://s.w.org/images/core/emoji/15.0.3/svg/{a:x}-{b:x}.svg"
    return f'<img class="emoji" draggable="false" src="{src}" alt="" style="width:15px"> '

def get_text(url):
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ModusWidget/1.0)"}, timeout=20)
    r.raise_for_status()
    h = re.sub(r"<(head|script|style)\b.*?</\1>", " ", r.text, flags=re.S | re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()

JUNK = r"\s+(Rising Stars|Champion|TBA|Group|Series|Double Trouble|Seniors Showdown|Women's Week|International Pairs).*$"

def clean(n):
    return fix(re.sub(JUNK, "", n.strip()))

def parse(text):
    table, matches = [], []
    i = text.find("Table ")
    if i != -1:
        for m in re.finditer(r"(\d+) ([^\d]+?) (\d+) (\d+) (\d+) (-?\d+) ([\d.]+) (\d+)", text[i + 6:]):
            table.append(dict(pos=m[1], name=clean(m[2]), played=m[3], diff=m[6], avg=m[7], pts=m[8]))
    known = {r["name"] for r in table}
    for m in re.finditer(r"Match \d+ (\d+) ([^\d]+?) (\d+) ([^\d]+?)(?= (?:Match|LIVE|\d)|$)", text):
        n1, n2 = clean(m[2]), clean(m[4])
        if known and (n1 not in known or n2 not in known):
            continue
        matches.append(dict(s1=int(m[1]), n1=n1, s2=int(m[3]), n2=n2))
    return table, matches
def render_table(table):
    o = '<figure class="wp-block-table"><table><thead><tr><th>Poz.</th><th>Drużyna</th><th>Mecze</th><th>Bilans</th><th>Punkty</th></tr></thead><tbody>'
    for r in table:
        diff = f"+{r['diff']}" if int(r["diff"]) > 0 else r["diff"]
        avg = r["avg"].replace(".", ",")
        o += (f'<tr><td>{r["pos"]}</td><td>{flag(r["name"])}{html.escape(r["name"])} ({avg})</td>'
              f'<td>{r["played"]}</td><td>{diff}</td><td>{r["pts"]}</td></tr>')
    return o + "</tbody></table></figure>"

def render_matches(matches, table):
    avg = {r["name"]: r["avg"].replace(".", ",") for r in table}
    o = ""
    for m in matches:
        n1, n2 = html.escape(m["n1"]), html.escape(m["n2"])
        if m["s1"] > m["s2"]: n1 = f"<strong>{n1}</strong>"
        elif m["s2"] > m["s1"]: n2 = f"<strong>{n2}</strong>"
        a1 = f" ({avg[m['n1']]})" if m["n1"] in avg else ""
        a2 = f" ({avg[m['n2']]})" if m["n2"] in avg else ""
        o += f'<p>{flag(m["n1"])}{n1}{a1} <strong>{m["s1"]}:{m["s2"]}</strong> {flag(m["n2"])}{n2}{a2}</p>\n'
    return o

out = pathlib.Path("data"); out.mkdir(exist_ok=True)
today = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Warsaw")).strftime("%Y-%m-%d")
strip = lambda s: re.sub(r"\s*\([\d,]+\)", "", s)

for key, (url, must_have) in PAGES.items():
    table, matches = parse(get_text(url))
    if not table and not matches:
        print(f"{key}: nic nie sparsowano, zostawiam stare dane"); continue
    if must_have and {r["name"] for r in table} != must_have:
        print(f"{key}: strona pokazuje inną grupę, zostawiam stare dane"); continue

    (out / f"{key}_tabela.html").write_text(render_table(table), encoding="utf-8")

    day = DAYS.get(today)
    if day and matches:
        new = render_matches(matches, table)
        others = [strip(p.read_text(encoding="utf-8"))
                  for p in out.glob("dzien*_mecze.html") if p.name != f"{day}_mecze.html"]
        if strip(new) in others:
            print(f"{day}: strona pokazuje jeszcze wyniki z poprzedniego dnia, pomijam")
        else:
            (out / f"{day}_mecze.html").write_text(new, encoding="utf-8")
