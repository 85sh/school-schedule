import re, sys, json, hashlib, datetime, urllib.request, urllib.parse, tempfile, pathlib
import pdfplumber
from parse_schedule import parse_full, parse_day

PAGE = "https://xn--85-6kc3bfr2e.xn--80acgfbsl1azdqr.xn--p1ai/?section_id=13"
DRIVE_IDS = ["1Rya5qBCaUk17zlCbTgR2R05qRqstZq7E"]
MONTHS = dict(zip("января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(), range(1, 13)))
OUT = pathlib.Path("schedule.json")

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()

def norm(ls):
    ls = [list(l) for l in ls if not (l[0] in (0, 9) and not l[2])]
    while ls and not ls[-1][2]:
        ls.pop()
    return ls

def candidates():
    groups, ids = [], []
    try:
        html = get(PAGE).decode("utf-8", "replace")
        for h in re.findall(r'href="([^"]+)"', html):
            if re.search(r"\.pdf$|/file/download\?id=\d+", h, re.I):
                groups.append([urllib.parse.urljoin(PAGE, h.replace("&amp;", "&"))])
        ids = re.findall(r"drive\.google\.com/file/d/([\w-]{20,})", html)
    except Exception as e:
        print("страница сайта недоступна:", e)
    for i in dict.fromkeys(DRIVE_IDS + ids):
        groups.append(["https://drive.google.com/uc?export=download&id=" + i,
                       "https://drive.usercontent.google.com/download?id=" + i + "&export=download&confirm=t"])
    return groups

def fetch_pdf(group):
    for u in group:
        try:
            data = get(u)
        except Exception as e:
            print("  ошибка:", u, e)
            continue
        if data[:4] == b"%PDF":
            print("  скачан:", u)
            return data
    print("  не удалось получить PDF:", group[0])
    return None

def main(files):
    if not files:
        files, seen = [], set()
        tmp = pathlib.Path(tempfile.mkdtemp())
        for i, g in enumerate(candidates()):
            data = fetch_pdf(g)
            if not data or hashlib.md5(data).hexdigest() in seen:
                continue
            seen.add(hashlib.md5(data).hexdigest())
            p = tmp / (str(i) + ".pdf")
            p.write_bytes(data)
            files.append(str(p))
    print("Найдено PDF:", len(files))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    classes, changes = old.get("classes"), {}
    today = datetime.date.today()
    for f in files:
        with pdfplumber.open(f) as pdf:
            text = pdf.pages[0].extract_text() or ""
        if re.search(r"5а\s*\(", text) and "Пн" in text:
            o = parse_full(f)
            print("  полное расписание, классов:", len(o))
            if len(o) >= 20:
                classes = {n: {"cab": v["cab"], "d": {d: norm([[k] + r[k] for k in sorted(r)]) for d, r in v["d"].items()}} for n, v in o.items()}
        else:
            m = re.search(r"Расписание на \S+,?\s+(\d{1,2})\s+([а-я]+)", text)
            if not m or m.group(2) not in MONTHS:
                print("  пропущен (не расписание):", text[:40].replace("\n", " "))
                continue
            d = datetime.date(today.year, MONTHS[m.group(2)], int(m.group(1)))
            _, o = parse_day(f)
            print("  замены на", d.isoformat(), "классов:", len(o))
            if classes:
                changes[d.isoformat()] = {n: norm(v["l"]) for n, v in o.items() if n in classes}
    if not classes:
        sys.exit("Полное расписание не найдено, schedule.json не изменён")
    merged = dict(old.get("changes", {}))
    merged.update(changes)
    limit = (today - datetime.timedelta(days=1)).isoformat()
    keep = {k: v for k, v in merged.items() if k >= limit}
    new = {"updated": old.get("updated", "Расписание на 2026–2027 учебный год"), "classes": classes, "changes": keep}
    if new != old:
        OUT.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        print("schedule.json обновлён")
    else:
        print("без изменений")

main(sys.argv[1:])
