#!/usr/bin/env python3
"""Copy the fundraiser's total, goal and donor count from its Givealittle page into data/chapter.json.

    python fetch_total.py

.github/workflows/givealittle.yml runs this every 15 minutes and rebuilds the site when the numbers
change. Givealittle doesn't let other websites read its pages from the browser, so the site can't
ask for the total itself; this copies it in instead.

If Givealittle can't be reached, or its page has changed shape, nothing is written and the site
keeps the last numbers it had.
"""
import datetime
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).parent
PATH = ROOT / "data" / "chapter.json"
MONEY = r"\$([\d,]+(?:\.\d+)?)"


def money(s):
    v = float(s.replace(",", ""))
    return int(v) if v.is_integer() else v


def main():
    chapter = json.loads(PATH.read_text(encoding="utf-8"))
    f = chapter["fundraiser"]
    if not f.get("page"):
        print("no Givealittle page in data/chapter.json")
        return
    req = urllib.request.Request(f["page"], headers={"User-Agent": "Mozilla/5.0 (compatible; site-total-check)"})
    try:
        page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        print(f"couldn't read Givealittle, leaving the numbers as they were: {e}")
        return

    # e.g. <span class="text-3xl text-orange-500 font-bold">$25</span> of $15,000 goal
    m = re.search(r">\s*" + MONEY + r"\s*</span>\s*(?:of\s*" + MONEY + r"\s*goal)?", page)
    if not m:
        print("couldn't find the total on the Givealittle page, leaving the numbers as they were")
        return
    raised = money(m[1])
    goal = money(m[2]) if m[2] else f.get("goal")
    # e.g. Given by <span class="font-bold">1</span> generous donor
    d = re.search(r"by\s*<span[^>]*>\s*([\d,]+)\s*</span>\s*generous", page)
    donors = int(d[1].replace(",", "")) if d else f.get("donors")

    if (raised, goal, donors) == (f.get("raised"), f.get("goal"), f.get("donors")):
        print(f"no change: ${raised:,} of ${goal or 0:,}, {donors} donors")
        return
    f.update(raised=raised, goal=goal, donors=donors, as_of=datetime.date.today().isoformat())
    PATH.write_text(json.dumps(chapter, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"updated: ${raised:,} of ${goal or 0:,}, {donors} donors")


if __name__ == "__main__":
    main()
