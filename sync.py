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
    floor = min([today.year] + [int(r["date"][:4]) for r in existing.values()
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
                statusDate=max(dates.values()), documents=docs, registerStatus=label,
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
if not groups:
    raise RuntimeError("No usable bills")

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
    matches = [s for s,v in existing.items() if norm(v["title"]) == title or
               ("house" in v and identity(v)==key) or
               (s in legacy and key==("Lok Sabha","2026",legacy[s]))]
    slug = matches[0] if matches else "-".join(key).lower().replace(" ","-")
    old = existing.get(slug,{})
    previous = {e["event"].split(" and Gazette")[0]:e["date"] for e in old.get("history",[]) if not e["event"].endswith("(observed)")}
    current = {e["event"]:e["date"] for e in r["history"]}
    if (key in blocked or len(matches)>1 or any(any(v[f]!=r[f] for f in r if f!="documents") for v in candidates)
        or any(k!=key and norm(v[0]["title"])==title for k,v in groups.items())
        or old and (norm(old["title"])!=title or old["date"]!=r["date"]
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
    if obj != old:
        save(root / (slug+".json"),obj)
for s,v in existing.items():
    if v["status"] not in terminal and "house" in v and identity(v) not in groups:
        errors.add("Missing "+s)
finish()
