import datetime as dt
import json
import os
import re
import time
from pathlib import Path

root = Path("records")
root.mkdir(exist_ok=True)
errors = set()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def finish():
    for problem in sorted(errors):
        print(problem)
    if errors:
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("exceptions=" + str(len(errors)) + " exceptions. " +
                  " | ".join(sorted(errors))[:3500], file=out)
    print(len(list(root.glob("*.json"))), "records")


def retry(fn):
    for i in range(3):
        try:
            return fn()
        except Exception:
            if i == 2:
                raise
            time.sleep(3 * 2**i)


from collections import defaultdict
from urllib.request import Request, urlopen
from urllib.parse import quote

today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
existing = {p.stem: json.loads(p.read_text()) for p in root.glob("*.json")}
fields = {
    "billIntroducedDate": "Introduced in ",
    "referredToCommitteeDate": "Referred to committee",
    "reportPresentedDate": "Committee report presented",
    "billPassedInLSDate": "Passed by Lok Sabha",
    "billPassedInRSDate": "Passed by Rajya Sabha",
    "billAssentedDate": "Presidential assent",
}
terminal = {"Withdrawn", "Lapsed", "Rejected", "Negatived", "Enacted"}


def day(value):
    s = value.strip().split()[0]
    date = dt.datetime.strptime(s, "%d/%m/%Y").date() if "/" in s else dt.date.fromisoformat(s)
    if date > today:
        raise ValueError("future date")
    return date.isoformat()


def norm(title):
    return re.sub("[^a-z0-9]", "", title.lower().removeprefix("the ").replace("&", "and"))


def collect(code, house):
    # Keep following earlier introductions as long as they are unresolved.
    floor = min([max(2026, today.year - 1)] + [int(r["date"][:4]) for r in existing.values()
                                if r.get("house") == house and r["status"] not in terminal])
    source = f"https://sansad.in/{code}/legislation/bills"
    for page in range(1, 101):
        url = ("https://sansad.in/api_rs/legislation/getBills?"+
               ("loksabha=&sessionNo=" if code == "ls" else "mpCode=")+
               "&billName=&house="+quote(house)+"&ministryName=&billType=Government&billCategory="
               "&billStatus=&introductionDateFrom=&introductionDateTo=&passedInLsDateFrom="
               f"&passedInLsDateTo=&passedInRsDateFrom=&passedInRsDateTo=&page={page}"
               "&size=100&locale=en&sortOn=billIntroducedDate&sortBy=desc")

        def fetch():
            req = Request(url, headers={"User-Agent":"Mozilla/5.0", "Referer":source, "Accept":"application/json"})
            with urlopen(req, timeout=30) as response:
                data = json.load(response)
            meta = data["_metadata"]
            if not data["records"] or int(meta["currentPageNumber"]) != page:
                raise ValueError("empty or incorrect page")
            return data["records"], int(meta["totalPages"])

        rows, last = retry(fetch)
        print(code, page, len(rows), rows[0].get("billIntroducedDate"), rows[-1].get("billIntroducedDate"))
        for row in rows:
            if int(row["billYear"]) >= floor:
                yield row, source, house
        if page >= last or all(int(row["billYear"]) < floor for row in rows):
            return
        time.sleep(1)
    raise RuntimeError("Incomplete pagination")


def parse(row, source, house):
    number = str(row["billNumber"] or "").strip().upper()
    year = int(row["billYear"])
    title = " ".join(row["billName"].split())
    if (not re.fullmatch("[A-Z0-9.-]+", number) or row["billIntroducedInHouse"] != house
            or "bill" not in title.lower() or str(year) not in title or row["billType"] != "Government"):
        raise ValueError("identity")
    dates = {k:day(row[k]) for k in fields if row.get(k)}
    intro = dates["billIntroducedDate"]
    if int(intro[:4]) != year or min(dates.values()) != intro:
        raise ValueError("introduction")
    passed = [dates[k] for k in dates if "Passed" in k]
    assent = dates.get("billAssentedDate")
    label = (row.get("status") or "").strip().title()
    status = "Introduced"
    if "referredToCommitteeDate" in dates:
        status = "In committee"
    if "reportPresentedDate" in dates:
        status = "Committee report presented"
    if passed:
        status = "Passed by both Houses" if len(passed)==2 else next(fields[k] for k in dates if "Passed" in k)
    if assent:
        if len(passed)!=2 or assent != max(dates.values()) or label in terminal - {"Enacted"}:
            raise ValueError("assent conflict")
        status = "Enacted"
    elif label in terminal - {"Enacted"}:
        status = label
    elif label in ("Enacted","Assented") or (label == "Passed" and not passed):
        raise ValueError("missing dates")
    history = [{"event":fields[k]+(house if k=="billIntroducedDate" else ""), "date":d, "source":source}
               for k,d in sorted(dates.items(), key=lambda item:item[1])]
    docs = {k:v.replace(" ","%20") for k,v in row.items() if k.endswith("File")
            and isinstance(v,str) and v.startswith("https://sansad.in/getFile/")}
    return dict(title=title, date=intro, house=house, number=number, jurisdiction="Central",
                ministry=row.get("ministryName"), status=status, history=history, source=source,
                statusDate=max(dates.values()), documents=docs, registerStatus="Assented" if assent and label in ("Passed","Assented") else label,
                actNumber=str(row.get("actNo") or "").strip(), actYear=row.get("actYear"))


def identity(r):
    return (r["house"], r["date"][:4], r["number"])


groups = defaultdict(list)
blocked = set()
for code, house in [("ls","Lok Sabha"), ("rs","Rajya Sabha")]:
    for row, source, origin in collect(code,house):
        try:
            r = parse(row,source,origin)
            groups[identity(r)].append(r)
        except (ValueError, TypeError, AttributeError, KeyError) as exc:
            key = (house,str(row.get("billYear")),str(row.get("billNumber")).strip().upper())
            blocked.add(key)
            errors.add("Unclear " + re.sub("[^a-zA-Z0-9 .-]", "", " ".join(key))[:65])
            print("Held", key, exc, row.get("billName"))
if not groups and any(v["status"] not in terminal and "house" in v for v in existing.values()):
    raise RuntimeError("No usable bills for unresolved records")

legacy = {"constitution-amendment-132-2026":"158","delimitation-second-2026":"159",
          "union-territories-laws-second-2026":"160"}
for key, candidates in groups.items():
    r = candidates[0]
    # Multiple register rows may attach different documents to identical events.
    for other in candidates[1:]:
        for field in set(r) - {"documents"}:
            if other[field] != r[field]:
                print("Difference",key,field,r[field],other[field])
        for field, value in other["documents"].items():
            if field not in r["documents"]:
                r["documents"][field] = value
            elif r["documents"][field] != value:
                print("Document variants",key,field)
    title = norm(r["title"])
    matches = [s for s,v in existing.items() if v["jurisdiction"]=="Central" and norm(v["title"]) == title or
               ("house" in v and identity(v)==key) or
               (s in legacy and key==("Lok Sabha","2026",legacy[s]))]
    slug = matches[0] if matches else "-".join(key).lower().replace(" ","-")
    old = existing.get(slug,{})
    previous = {e["event"].split(" and Gazette")[0]:e["date"] for e in old.get("history",[]) if not e["event"].endswith("(observed)")}
    # Agenda dates precede introduction and do not identify the bill number.
    agenda = old.get("agenda") is True and old.get("status") == "Listed for introduction"
    previous.pop("Listed in the winter session agenda", None)
    current = {e["event"]:e["date"] for e in r["history"]}
    if (key in blocked or len(matches)>1 or any(any(v[f]!=r[f] for f in r if f!="documents") for v in candidates)
        or any(k!=key and norm(v[0]["title"])==title for k,v in groups.items())
        or old and (norm(old["title"])!=title or (old["date"]>r["date"] if agenda else old["date"]!=r["date"])
                    or "house" in old and identity(old)!=key
                    or slug in legacy and key!=("Lok Sabha","2026",legacy[slug])
                    or old["status"] in terminal and old["status"]!=r["status"]
                    or old.get("actNumber") and old["actNumber"]!=r["actNumber"]
                    or not previous.items() <= current.items())):
        errors.add("Conflict " + slug)
        continue
    if not old and int(key[1]) < 2026:
        continue
    history = old.get("history",[]) + [e for e in r["history"] if e["event"] not in previous]
    if r["status"] in terminal - {"Enacted"}:
        observed = old.get("observed",today.isoformat())
        r.update(observed=observed,statusDate=observed)
        if not old.get("observed"):
            history.append(dict(event=r["status"]+" (observed)",date=observed,source=r["source"]))
    obj = {**old, **r, "slug":slug, "title":old.get("title",r["title"]),
           "history":sorted(history,key=lambda e:e["date"])}
    obj.pop("agenda",None)
    if obj != old:
        save(root / (slug+".json"),obj)
for s,v in existing.items():
    if v["status"] not in terminal and "house" in v and identity(v) not in groups:
        errors.add("Missing "+s)

def kerala():
    import html
    from urllib.parse import urljoin, urlparse
    source = "https://www.niyamasabha.org/codes/bills_pub.htm"
    def fetch():
        with urlopen(Request(source,headers={"User-Agent":"Mozilla/5.0"}),timeout=25) as f:
            return f.read().decode("utf8","replace")
    page = retry(fetch)
    def clean(s):
        return " ".join(html.unescape(re.sub("<[^>]*>", "", s)).split())
    if not re.search(r"16\s*th\s*KLA",clean(page),re.I):
        raise ValueError("Kerala Assembly changed")
    rows = defaultdict(list)
    for section in re.split(r"<tr\b[^>]*>",page,flags=re.I):
        cells = [clean(x) for x in re.findall(r"<td\b[^>]*>(.*?)</td>",section,re.I|re.S)]
        if not cells or not cells[0].isdigit():
            continue
        n = cells[0]
        links = [(clean(t),urljoin(source,u.strip()).replace(" ","%20")) for u,t in
                 re.findall(r"""<a\b[^>]*?href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",section,re.I|re.S)
                 if "bill" in clean(t).lower()]
        dates = re.findall(r"\b\d{2}-\d{2}-\d{4}\b",clean(section))
        if not links or not dates:
            errors.add("Cannot match Kerala 16 bill "+n)
            print(n,cells[:1],clean(section)[:100])
            continue
        name,pdf = links[0]
        date = dt.datetime.strptime(dates[0],"%d-%m-%Y").date()
        if (str(date.year) not in name or date > today or len(links)!=1 or
            urlparse(pdf).hostname not in ("www.niyamasabha.org","niyamasabha.org") or
            urlparse(pdf).scheme!="https"):
            errors.add("Unclear Kerala 16 bill "+n)
            print(n,name,pdf)
            continue
        slug = "kerala-16-"+n
        rows[slug].append(dict(slug=slug,number=n,title=name,date=date.isoformat(),
            jurisdiction="Kerala",assembly=16,status="Published",pdf=pdf,source=source,
            history=[dict(event="Published by Kerala Legislature",date=date.isoformat(),source=source)]))
    if not rows:
        raise ValueError("Empty Kerala register")
    for slug,record in existing.items():
        if record.get("assembly")==16 and slug not in rows:
            errors.add("Missing "+slug)
    for slug,items in rows.items():
        if any(i!=items[0] for i in items) or existing.get(slug,items[0])!=items[0]:
            errors.add("Conflict "+slug)
        elif slug not in existing:
            save(root/(slug+".json"),items[0])

try:
    kerala()
except Exception as exc:
    print("Kerala register unavailable",repr(exc))
    errors.add("Kerala register failure")

def delhi():
    import html
    url = "https://delhiassembly.delhi.gov.in/dlas-govt-bills"
    def fetch():
        with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=25) as f:
            return f.read().decode("utf8")
    page = retry(fetch)
    tracked = {(v["number"],v["date"][:4]):v for v in existing.values()
               if v["jurisdiction"]=="Delhi" and v.get("number")}
    seen = set()
    staged = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>",page,re.I|re.S):
        cells = [" ".join(html.unescape(re.sub("<[^>]*>","",x)).split())
                 for x in re.findall(r"<td\b[^>]*>(.*?)</td>",row,re.I|re.S)]
        if len(cells)<7 or not re.fullmatch(r"\d+/\d{4}",cells[1]):
            continue
        number,year = cells[1].split("/")
        key = number,year
        old = tracked.get(key,{})
        slug = old.get("slug",f"delhi-assembly-{year}-{number}")
        title = cells[2]
        try:
            dates = [dt.datetime.strptime(x[:10],"%d-%m-%Y").date().isoformat() if x.strip("- ") else None
                     for x in cells[4:7]]
            intro,passed,assent = dates
            if not intro or intro<"2026-12-18" and not old:
                continue
            seen.add(key)
            dated = [d for d in dates if d]
            if (dated!=sorted(dated) or dated[-1]>today.isoformat() or intro[:4]!=year
                or assent and not passed or "bill" not in title.lower() or year not in title
                or norm(old.get("title",title))!=norm(title)
                or any(k!=key and norm(v["title"])==norm(title) for k,v in tracked.items())
                or not old and slug in existing):
                raise ValueError("inconsistent identity or dates")
            history = [dict(event=e,date=d,source=url) for e,d in zip(
                ["Introduced in Delhi Legislative Assembly","Passed by Delhi Legislative Assembly","Assent recorded"],dates) if d]
            if any(e not in history for e in old.get("history",[])):
                raise ValueError("prior evidence changed")
            obj = dict(old,slug=slug,jurisdiction="Delhi",number=number,date=intro,
                       title=old.get("title",title),statusDate=dated[-1],source=url,history=history,
                       summary=old.get("summary","Delhi government bill from the "+cells[3]+" department."),
                       status="Enacted" if assent else "Passed by Assembly" if passed else "Introduced")
            if slug in staged and staged[slug]!=obj:
                raise ValueError("duplicate rows")
            staged[slug]=obj
        except ValueError as exc:
            print(slug,exc,cells[:7])
            errors.add("Conflict "+slug)
    if not seen:
        raise ValueError("No recent Delhi entries")
    for key,record in tracked.items():
        if key not in seen and record["status"]!="Enacted":
            errors.add("Missing "+record["slug"])
    for slug,obj in staged.items():
        if "Conflict "+slug not in errors and existing.get(slug)!=obj:
            save(root/(slug+".json"),obj)
    print("Delhi register matched",len(seen))

try:
    delhi()
except Exception as exc:
    print("Delhi register unavailable",repr(exc))
    errors.add("Delhi register failure")

finish()
