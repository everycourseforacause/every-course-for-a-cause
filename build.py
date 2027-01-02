#!/usr/bin/env python3
"""Rebuild the site from data/clubs.json.

    python build.py

Everything that shows a number (totals, the scorecard, district pages, club
pages, the map pins) is generated here, so after a round the only file to
edit by hand is data/clubs.json. See README.md.
"""
import datetime
import html
import json
import math
import pathlib
import re
import urllib.parse

ROOT = pathlib.Path(__file__).parent
SITE = "https://everycourseforacause.com/"
BRAND = "Every Course for a Cause"
# Everything that changes with the chapter (place, dates, charity, fundraiser, socials) is in one file.
# changes whenever the scripts, styles or data do, so browsers never run a stale copy
import hashlib
VER = hashlib.sha1(b"".join((ROOT / f).read_bytes() for f in ("assets/js/site.js", "assets/css/site.css", "data/clubs.json", "data/chapter.json"))).hexdigest()[:8]
CHAPTER = json.loads((ROOT / "data" / "chapter.json").read_text(encoding="utf-8"))
INSTAGRAM = CHAPTER["social"]["instagram"]
INSTAGRAM_DM = CHAPTER["social"]["instagram_dm"]
EMAIL = CHAPTER["social"].get("email") or ""
YOUTUBE = CHAPTER["social"]["youtube"]
CHARITY = CHAPTER["charity"]["name"]
GIVE_PAGE = CHAPTER["fundraiser"].get("page") or ""
BETTERMAN = CHAPTER["charity"]["url"]
MATCH_RULE = ('Whoever loses makes a donation to {charity} in the winner’s name. Beat me and I give {amount} in yours. If I win, give whatever you’re comfortable with. There’s no obligation.'
              .format(amount=CHAPTER["match"]["amount"], charity=CHARITY))


def give_pct(f):
    """How full the bar is: a sliver as soon as anything is given, so the first donations show."""
    pct = 100 * f["raised"] / f["goal"]
    return round(min(100, max(1.5, pct) if f["raised"] else 0), 1)


def donors_text(f):
    n = f.get("donors") or 0
    return f'{n:,} donor{"" if n == 1 else "s"}'


def hero_give():
    """The live total under the hero buttons, copied from Givealittle by fetch_total.py (GitHub runs it roughly every 15 to 45 minutes)."""
    f = CHAPTER["fundraiser"]
    if f.get("raised") is None or not f.get("goal"):
        return ""
    pct = give_pct(f)
    who = f'{donors_text(f)} · ' if f.get("donors") else ""
    href = html.escape(f.get("page") or "#cause")
    return (f'<a class="hero2-give" href="{href}" rel="noopener">'
            f'<span class="give-nums"><span><b>${f["raised"]:,.0f}</b> donated</span>'
            f'<span><b>${f["goal"]:,.0f}</b> goal</span></span>'
            f'<span class="meter" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{round(pct)}" '
            f'aria-label="Raised so far for {CHARITY}"><span style="width:{pct}%"></span></span>'
            f'<span class="give-note">{who}updated about every half hour from Givealittle</span></a>')


def fundraiser_html():
    """The giving panel: the live Givealittle widget if there is one, a total and bar if not, a holding note until then."""
    f = CHAPTER["fundraiser"]
    out = []
    if f.get("raised") is not None and f.get("goal"):
        pct = give_pct(f)
        donors = f' <span class="fine">from {donors_text(f)}</span>' if f.get("donors") else ""
        out.append(f'<p class="raised"><b>${f["raised"]:,.0f}</b> raised of ${f["goal"]:,.0f}{donors}</p>'
                   f'<div class="meter" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct}" '
                   f'aria-label="Fundraising progress"><span style="width:{pct}%"></span></div>')
    if f.get("widget"):
        out.append(f'<iframe class="give-widget" src="{html.escape(f["widget"])}" title="{CHARITY} fundraiser on Givealittle" loading="lazy"></iframe>')
    if f.get("page"):
        out.append(f'<p><a class="btn btn-flag" href="{html.escape(f["page"])}" rel="noopener">Donate on Givealittle</a></p>'
                   f'<p class="fine">Donations go straight to {CHARITY} through Givealittle.</p>')
    else:
        out.append(f'<p class="raised"><b>Fundraiser opening soon</b></p>'
                   f'<div class="meter" aria-hidden="true"><span style="width:0"></span></div>'
                   f'<p>The Givealittle page, with a live total, goes here as soon as it’s set up. Until then you can give to {CHARITY} directly.</p>'
                   f'<p><a class="btn btn-light" href="{BETTERMAN}" rel="noopener">Give at {BETTERMAN.split("//")[-1].replace("www.", "").strip("/")}</a></p>')
    return "".join(out)

def raised_short():
    """The few words that sit in the band under the hero."""
    f = CHAPTER["fundraiser"]
    if f.get("raised") is not None:
        return f'${f["raised"]:,.0f}'
    return "Live on Givealittle" if f.get("page") or f.get("widget") else "Opening soon"

# Each district: what people actually call the area (for titles and headings),
# a one-liner for the home page, and two hand-written paragraphs for its own page.
# {a[...]} / {A[...]} are club counts for an area, in words; {n9}/{N9} nine-hole clubs.
DISTRICTS = [
    dict(slug="tasman", name="Tasman",
         title="Nelson, Marlborough & West Coast Golf Courses (Tasman)",
         h1="Golf courses in Nelson, Marlborough and the West Coast",
         where="Nelson, Golden Bay, Marlborough, Kaikōura and the West Coast",
         desc="All {n} golf clubs in Nelson, Tasman, Golden Bay, Marlborough, Kaikōura and the West Coast, "
              "listed by area with towns and hole counts.",
         lead="The Tasman golf district is the widest on the card. It takes in Nelson, Golden Bay and "
              "Marlborough, reaches down the east coast as far as Kaikōura, then runs the length of the "
              "West Coast through Westport, Greymouth and Hokitika to Whataroa.",
         more="{A[Nelson and Tasman]} of the clubs sit around Nelson and Tasman Bay and {a[Marlborough]} are "
              "in Marlborough, including Nopera Bay out in Kenepuru Sound. The West Coast has {a[West Coast]}, strung along more than 300 kilometres of "
              "road from Karamea down to Whataroa. Reefton is one of only three 12-hole courses on the card."),
    dict(slug="canterbury", name="Canterbury",
         title="Christchurch & Canterbury Golf Courses: All {n} Clubs",
         h1="Golf courses in Christchurch and Canterbury",
         where="Christchurch, North Canterbury, Selwyn and Banks Peninsula",
         desc="All {n} golf clubs in Christchurch, North Canterbury, Selwyn and Banks Peninsula, listed by "
              "area with towns and hole counts.",
         lead="The Canterbury golf district is Christchurch and the country around it: the city courses, "
              "the plains clubs out west towards the gorge, north to Hanmer Springs and Cheviot, and over "
              "the hill to Akaroa on Banks Peninsula.",
         more="{A[Christchurch]} of the {n} are in Christchurch itself, from Hagley in the middle of the city "
              "out to Waimairi Beach on the coast. Cheviot has 12 holes, and only one other club on the card "
              "(Reefton, on the West Coast) can say the same."),
    dict(slug="aorangi", name="Aorangi",
         title="Timaru, Ashburton & Mackenzie Golf Courses (Aorangi)",
         h1="Golf courses in South Canterbury, Mid Canterbury and the Mackenzie",
         where="Ashburton, Timaru, Geraldine, Tekapo, Twizel and Waimate",
         desc="All {n} golf clubs in Mid Canterbury, South Canterbury and the Mackenzie Country, from "
              "Ashburton and Timaru to Tekapo and Twizel.",
         lead="The Aorangi golf district covers Mid and South Canterbury and the Mackenzie Country. "
              "Ashburton and Methven sit at the top, Timaru and Geraldine in the middle, then it climbs "
              "inland to Fairlie, Tekapo and Twizel and finishes at Waimate.",
         more="It’s the smallest district on the card. Timaru has three clubs of its own (Timaru, Gleniti "
              "and Highfield), and Lake Tekapo has two nine-hole courses, Mackenzie and The Cairns."),
    dict(slug="otago", name="Otago",
         title="Otago Golf Courses: Dunedin, Queenstown & Central Otago",
         h1="Golf courses in Otago",
         where="Dunedin, Queenstown, Wānaka, Central Otago, Oamaru and the Catlins",
         desc="All {n} golf clubs in Otago: Dunedin, Queenstown and Wānaka, Central Otago, Oamaru and the "
              "Waitaki, and South Otago, listed by area.",
         lead="Otago has more golf clubs than any other South Island district. It covers Dunedin and the "
              "coast, Central Otago, Queenstown and Wānaka, Oamaru and the Waitaki Valley, and runs south "
              "through the Clutha to Ōwaka in the Catlins.",
         more="{A[Dunedin and the coast]} are in and around Dunedin and {a[Queenstown Lakes]} are in the "
              "Queenstown Lakes, where Millbrook alone has 36 holes. {N9} of the {n} are nine-hole courses."),
    dict(slug="southland", name="Southland",
         title="Southland Golf Courses: Invercargill, Gore & Te Anau",
         h1="Golf courses in Southland",
         where="Invercargill, Bluff, Gore, Winton, Te Anau and Stewart Island",
         desc="All {n} golf clubs in Southland, from Invercargill and Bluff to Gore, Te Anau and Stewart "
              "Island, listed by area with hole counts.",
         lead="The Southland golf district runs from Invercargill and Bluff up to Gore, Lumsden and Te Anau, "
              "with a string of country clubs in between. It also includes Ringa Ringa Heights, a six-hole "
              "course on Stewart Island, so one round on this trip needs a ferry.",
         more="{N9} of the {n} are nine-hole courses. {A[Invercargill and Bluff]} are in Invercargill and "
              "Bluff, and the rest are spread through the farming towns: Gore, Winton, Riverton, Tuatapere "
              "and up to Te Anau."),
]

# How each area reads in a sentence: "golf courses in Marlborough", "on the West Coast".
AREAS = {
    "Nelson and Tasman": "in Nelson and Tasman",
    "Golden Bay": "in Golden Bay",
    "Marlborough": "in Marlborough",
    "Kaikōura": "in Kaikōura",
    "West Coast": "on the West Coast",
    "Christchurch": "in Christchurch",
    "North Canterbury": "in North Canterbury",
    "Selwyn and the plains": "in Selwyn and on the plains",
    "Banks Peninsula": "on Banks Peninsula",
    "Mid Canterbury": "in Mid Canterbury",
    "South Canterbury": "in South Canterbury",
    "Mackenzie Country": "in the Mackenzie Country",
    "Dunedin and the coast": "in Dunedin and along the coast",
    "Queenstown Lakes": "around Queenstown and Wānaka",
    "Central Otago": "in Central Otago",
    "North Otago and the Waitaki": "in North Otago and the Waitaki",
    "South Otago and the Clutha": "in South Otago and the Clutha",
    "Invercargill and Bluff": "in Invercargill and Bluff",
    "Eastern Southland": "in Eastern Southland",
    "Central and Western Southland": "in Central and Western Southland",
    "Northern Southland and Fiordland": "in Northern Southland and Fiordland",
    "Stewart Island": "on Stewart Island",
}

# Town names for the zoomed-in maps, so a crop of the island still says where it is.
# Each is placed by hand in open water or empty country beside the town: (name, lat, lng, anchor).
PLACES = [
    ("Nelson", -41.19, 173.30, "middle"), ("Blenheim", -41.52, 174.13, "start"),
    ("Kaikōura", -42.42, 173.77, "start"), ("Tākaka", -40.78, 172.86, "start"),
    ("Westport", -41.74, 171.52, "end"), ("Greymouth", -42.45, 171.13, "end"),
    ("Hokitika", -42.72, 170.88, "end"), ("Hanmer Springs", -42.44, 172.83, "middle"),
    ("Christchurch", -43.53, 172.85, "start"), ("Akaroa", -43.91, 173.04, "start"),
    ("Ashburton", -43.89, 171.65, "end"), ("Timaru", -44.40, 171.35, "start"),
    ("Lake Tekapo", -43.92, 170.48, "middle"), ("Twizel", -44.35, 170.10, "middle"),
    ("Oamaru", -45.11, 170.87, "end"), ("Dunedin", -45.91, 170.80, "start"),
    ("Wānaka", -44.70, 169.03, "end"), ("Queenstown", -45.20, 168.60, "start"),
    ("Alexandra", -45.33, 169.38, "middle"), ("Balclutha", -46.24, 169.63, "end"),
    ("Gore", -46.10, 169.04, "start"), ("Invercargill", -46.45, 168.19, "end"),
    ("Te Anau", -45.41, 167.63, "end"),
]

# Answers may contain links; they are stripped for the structured data.
FAQ = [
    ("How many golf courses are there on the South Island?",
     "Golf New Zealand’s club directory lists {total} golf clubs with a course of their own across its "
     "five South Island districts: Tasman, Canterbury, Aorangi, Otago and Southland. {eighteen} have 18 "
     "holes and {nine} have nine. {odd} That directory is the list I’m playing from, so if your club "
     "is missing, tell me and I’ll add it."),
    ("When does the trip start?",
     "27 December 2026, flying into Christchurch. The aim is to have every South Island club played by the end "
     "of June 2027. The rough route, district by district, is further up this page."),
    ("How do the matches work?",
     "A round against a local golfer at their home club. " + MATCH_RULE),
    ("Can I donate as well?",
     (f'Yes please. The fundraiser is live on <a href="{html.escape(GIVE_PAGE)}" rel="noopener">Givealittle</a>, '
      "and every dollar goes to BetterMan. The Donate button at the top of this page takes you straight there, "
      "and you don’t need to play me first."
      if GIVE_PAGE else
      "Yes please. The Givealittle page and a live total go in the cause section at the top of this "
      "site as soon as the page is set up. Until then you can give to BetterMan directly at "
      f'<a href="{BETTERMAN}" rel="noopener">betterman.org.nz</a>.')),
    ("How do I get a match?",
     'Fill in the <a href="#match">match card</a> and email it to me, or send it on Instagram to '
     "@everycourseforacause, with your home club, your handicap and when you’re free."),
    ("When will you be at my club?",
     f'Follow <a href="{INSTAGRAM}" rel="noopener">@everycourseforacause</a> on Instagram for where I’m heading '
     "next. Each club on the map changes to played after the round."),
    ("Where can I get help if I’m struggling?",
     'In New Zealand you can free call or text <a href="tel:1737">1737</a> at any time to talk with a '
     'trained counsellor. In the United States, call or text <a href="tel:988">988</a> any time to reach the Suicide &amp; Crisis Lifeline. '
     f'In an emergency, call 111 in New Zealand or 911 in the US. <a href="{BETTERMAN}" rel="noopener">BetterMan’s website</a> '
     "also has a Get Help page."),
]

KIWI = ('<svg class="kiwi" viewBox="0 0 34 24" aria-hidden="true"><g fill="none" stroke="currentColor" '
        'stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"><path d="M3 12.5C3 7.5 7.5 4 13 4c4.2 0 '
        '7.3 1.9 8.6 4.6.5-.9 1.6-1.6 2.9-1.6 1.9 0 3.3 1.4 3.3 3.1 0 .5-.1.9-.3 1.3L32.5 19l-6.4-5.2c-.5.2-1 '
        '.3-1.6.3-.9 0-1.7-.3-2.3-.8C21.3 17.2 17.6 20 13 20 7.5 20 3 17 3 12.5Z"/><path d="M11 20v3M15.5 19.8V23"/></g></svg>')

# ---- map projection (plain equirectangular, squeezed for latitude 44 south) ----
LON0, LAT0 = 166.3, -40.35
KX = math.cos(math.radians(43.9))
SCALE = 94.77
MAP_W, MAP_H = 560, 664


def xy(lat, lng):
    return round((lng - LON0) * KX * SCALE, 1), round((LAT0 - lat) * SCALE, 1)


def km_between(a, b):
    """Straight-line distance between two clubs."""
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def esc(s):
    return html.escape(str(s), quote=True)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", fold(s)).strip("-")


def fold(s):
    """Lower-case and strip macrons so a search for 'wanaka' finds Wānaka."""
    return s.translate(str.maketrans("āēīōūĀĒĪŌŪ", "aeiouaeiou")).lower()


def words(n):
    small = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
             "fifteen sixteen seventeen eighteen nineteen").split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    if n < 20:
        return small[n]
    if n < 100:
        return tens[n // 10 - 2] + ("-" + small[n % 10] if n % 10 else "")
    return str(n)


class Counts(dict):
    """{a[Area name]} in a blurb gives that area's club count in words."""

    def __init__(self, data, cap=False):
        super().__init__(data)
        self.cap = cap

    def __getitem__(self, key):
        w = words(super().__getitem__(key))
        return w.capitalize() if self.cap else w


def by_name(c):
    return c["name"].replace("The ", "")


def short(c):
    """'Wanaka Golf Club' -> 'Wanaka' for running text."""
    return re.sub(r"\s+(High Country )?((Resort &|Resort|District|Country) )?"
                  r"(Golf Club|Golf Course|Country Club|Golf Park|Golf Centre)$", "", c["name"])


def holes_text(h):
    return f"{h} holes" if h else "holes to be confirmed"


def course_phrase(h):
    if not h:
        return "a golf club"
    if h < 10:
        return f"{'an' if h == 8 else 'a'} {words(h)}-hole golf course"
    return f"{'an' if h in (11, 18) else 'a'} {h}-hole golf course"


def at(c):
    """'in Wānaka', but 'on Stewart Island'."""
    special = {"Stewart Island": "on Stewart Island", "Kenepuru Sound": "on Kenepuru Sound",
               "Otago Peninsula, Dunedin": "on the Otago Peninsula, Dunedin",
               "Crown Terrace, Queenstown": "on the Crown Terrace, near Queenstown",
               "McLeans Island, Christchurch": "at McLeans Island, Christchurch",
               "Charteris Bay": "at Charteris Bay", "Birdlings Flat": "at Birdlings Flat",
               "Mount Nessing": "at Mount Nessing", "Golden Downs": "at Golden Downs"}
    return special.get(c["town"], "in " + c["town"])


def join_and(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def directions(c):
    query = urllib.parse.quote_plus(f'{c["name"]}, {c["town"]}, New Zealand')
    place = f'&amp;query_place_id={c["place"]}' if c.get("place") else ""
    return "https://www.google.com/maps/search/?api=1&amp;query=" + query + place


def match_text(c):
    """The match at this club, if there was one: ("Beat Sam", "Sam gave $50 to BetterMan")."""
    m = c.get("match")
    if not m or not m.get("with"):
        return None, None
    who = m["with"]
    result = {"won": f"Beat {who}", "lost": f"Lost to {who}"}.get(m.get("result"), f"All square with {who}")
    gift = None
    if m.get("gift"):
        amount = f'${m["gift"]:,g}'
        gift = {"me": f"I gave {amount} to {CHARITY}", "both": f"We each gave {amount} to {CHARITY}"}.get(
            m.get("by"), f"{who} gave {amount} to {CHARITY}")
    return result, gift


def google_place(c):
    """The club's listing on Google Maps, by its place ID."""
    query = urllib.parse.quote_plus(f'{c["name"]}, {c["town"]}, New Zealand')
    return f'https://www.google.com/maps/search/?api=1&amp;query={query}&amp;query_place_id={c["place"]}'


def kiwi_row(n=0, root=""):
    """Five kiwis: n of them filled, a half allowed."""
    full, half = int(n), 1 if n % 1 else 0
    kinds = ["full"] * full + ["half"] * half + ["empty"] * (5 - full - half)
    imgs = "".join(f'<img src="{root}assets/img/kiwi-{k}.png" alt="" width="33" height="30" loading="lazy">' for k in kinds)
    label = f"{n:g} out of 5 kiwis" if n else "Not yet rated"
    return f'<span class="kiwis" role="img" aria-label="{label}">{imgs}</span>'


def nice_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def coast_path():
    rings = json.loads((ROOT / "data" / "coast.json").read_text(encoding="utf-8"))
    parts = []
    for ring in rings:
        pts = [xy(lat, lng) for lng, lat in ring]
        parts.append("M" + "L".join(f"{x:g} {y:g}" for x, y in pts) + "Z")
    return "".join(parts)


COAST = coast_path()


def frame(clubs, pad=0.16, min_w=120, aspect=MAP_W / MAP_H):
    """A viewBox that fits these clubs, kept to the shape of the full map."""
    pts = [xy(c["lat"], c["lng"]) for c in clubs]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    w = max(x1 - x0, min_w) * (1 + 2 * pad)
    h = max(y1 - y0, min_w / aspect) * (1 + 2 * pad)
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return round(cx - w / 2, 1), round(cy - h / 2, 1), round(w, 1), round(h, 1)


def island_svg(clubs, cls="island", label="", view=None, show=None, dim=None, on=None, href=None,
               px=450, dot=3.4, titles=True, places=False, photo=None):
    """The dot map.

    view   viewBox to crop to (default: the whole island)
    show   which clubs get a normal dot (default: all)
    dim    clubs drawn faintly for context
    on     id of one club to highlight
    href   function club -> link, to make each dot a real link
    px     roughly how wide the map is drawn on screen, so dots come out the same size
    places name the main towns that fall inside the view
    photo  path to the satellite picture, to fill the land with it
    """
    vx, vy, vw, vh = view or (0, 0, MAP_W, MAP_H)
    r = round(dot * vw / px, 2)
    out = []
    if places:
        size = round(11.5 * vw / px, 2)
        for name, lat, lng, anchor in PLACES:
            x, y = xy(lat, lng)
            half = len(name) * size * 0.3
            left = x - (2 * half if anchor == "end" else half if anchor == "middle" else 0)
            if vx + size < left and left + 2 * half < vx + vw - size and vy + 2 * size < y < vy + vh - size:
                out.append(f'<text class="place" x="{x:g}" y="{y + size * 0.35:g}" font-size="{size:g}" '
                           f'text-anchor="{anchor}">{esc(name)}</text>')
    for c in (dim or []):
        x, y = xy(c["lat"], c["lng"])
        if vx - r <= x <= vx + vw + r and vy - r <= y <= vy + vh + r:
            out.append(f'<circle class="dot dim" cx="{x:g}" cy="{y:g}" r="{r:g}"/>')
    for c in (clubs if show is None else show):
        x, y = xy(c["lat"], c["lng"])
        state = "done" if c["played"] else "todo"
        if c["id"] == on:
            state += " on"
        title = f'<title>{esc(c["name"])}, {esc(c["town"])}</title>' if titles else ""
        circle = f'<circle class="dot {state}" data-id="{c["id"]}" cx="{x:g}" cy="{y:g}" r="{r:g}">{title}</circle>'
        if not titles:
            circle = f'<circle class="dot {state}" cx="{x:g}" cy="{y:g}" r="{r:g}"/>'
        if href and c["id"] != on:
            circle = f'<a href="{href(c)}" aria-label="{esc(c["name"])}">{circle}</a>'
        out.append(circle)
    crop = " crop" if view else ""
    role = "group" if href else "img"   # a map of links is a group of links, not one picture
    return (
        f'<svg class="{cls}{crop}" viewBox="{vx:g} {vy:g} {vw:g} {vh:g}" role="{role}" aria-label="{esc(label)}">'
        + (f'<image href="{photo}" width="{MAP_W:g}" height="{MAP_H:g}" preserveAspectRatio="none"/>' if photo
           else f'<path class="land" d="{COAST}"/>')
        + f'{"".join(out)}</svg>'
    )


def photo_src(p, small=False):
    """A club photo's path from the site root (add_photo.py makes both sizes)."""
    club = p["file"].rsplit("-", 1)[0]
    return f'assets/photos/{club}/{p["file"]}{"-sm" if small else ""}.jpg'


def gallery(c, root):
    """The photos on a club page: thumbnails that open the full-size picture."""
    if not c.get("photos"):
        return ""
    figs = "".join(
        f'<a href="{root}{photo_src(p)}"><img src="{root}{photo_src(p, small=True)}" alt="{esc(p["alt"])}" '
        f'width="{p["w"]}" height="{p["h"]}" loading="{"eager" if i == 0 else "lazy"}"></a>'
        for i, p in enumerate(c["photos"]))
    return f'<div class="gallery{" one" if len(c["photos"]) == 1 else ""}">{figs}</div>'


def render(template, /, **ctx):
    text = (ROOT / "templates" / template).read_text(encoding="utf-8")

    def sub(m):
        key = m.group(1)
        if key not in ctx:
            raise KeyError(f"{template}: no value for {{{{{key}}}}}")
        return str(ctx[key])

    return re.sub(r"\{\{(\w+)\}\}", sub, text)


def head_tags(canonical, jsonld):
    return (
        f'<link rel="canonical" href="{canonical}">\n'
        f'<meta property="og:url" content="{canonical}">\n'
        f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>'
    )


def crumbs_ld(*pairs):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": name, "item": url} for i, (name, url) in enumerate(pairs)]}


def course_ld(c):
    item = {"@type": "GolfCourse", "name": c["name"],
            "address": {"@type": "PostalAddress", "addressLocality": c["town"], "addressCountry": "NZ"},
            "geo": {"@type": "GeoCoordinates", "latitude": c["lat"], "longitude": c["lng"]}}
    if c.get("address"):
        item["address"]["streetAddress"] = c["address"]
    if c.get("website"):
        item["sameAs"] = c["website"]
    return item


CHANGED = set()   # pages whose content differs from the last build, for the sitemap's lastmod


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Asset version stamps change every page on a CSS or JS edit; that isn't new content.
    plain = lambda s: re.sub(r"\?v=[0-9a-f]+", "", s)
    if not path.exists() or plain(path.read_text(encoding="utf-8")) != plain(text):
        CHANGED.add(path.resolve())
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------- the roads between courses ----------
# On the map the route line follows the roads for every drive, even a short hop across town.
# Each drive is asked of the OSRM route planner, the
# free one on OpenStreetMap data, once, then kept in data/roads.json so later builds don't ask again.
ROADS_FILE = ROOT / "data" / "roads.json"
OSRM = "https://router.project-osrm.org/route/v1/driving/"


def thin(points, metres=60):
    """Drop the points a line can lose without moving more than about `metres` (Douglas-Peucker)."""
    if len(points) < 3:
        return points
    lat0 = math.radians(points[0][0])
    xy = [(p[1] * 111320 * math.cos(lat0), p[0] * 110540) for p in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = xy[i], xy[j]
        dx, dy = x2 - x1, y2 - y1
        span = math.hypot(dx, dy) or 1e-9
        far, at = 0, None
        for k in range(i + 1, j):
            x, y = xy[k]
            d = abs(dy * (x - x1) - dx * (y - y1)) / span
            if d > far:
                far, at = d, k
        if at is not None and far > metres:
            keep[at] = True
            stack += [(i, at), (at, j)]
    return [p for p, k in zip(points, keep) if k]


def fetch_road(a, b):
    """The driving route from a to b as [[lat, lng], ...], or None if it can't be had right now."""
    import time
    import urllib.request
    url = f"{OSRM}{a['lng']},{a['lat']};{b['lng']},{b['lat']}?overview=full&geometries=geojson"
    req = urllib.request.Request(url, headers={"User-Agent": "every-course-for-a-cause-site-build"})
    try:
        time.sleep(1)   # the free planner asks for no more than one request a second
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
        line = [[round(y, 5), round(x, 5)] for x, y in data["routes"][0]["geometry"]["coordinates"]]
    except Exception as e:   # no network, or the planner is busy: draw this drive straight for now
        print(f"note: couldn't get the road from {a['name']} to {b['name']} ({e}); drawing it straight")
        return None
    return thin(line)


def road_legs(done):
    """For each played course after the first, the road from the course before it (inner points only)."""
    roads = json.loads(ROADS_FILE.read_text(encoding="utf-8")) if ROADS_FILE.exists() else {}
    legs, changed = {}, False
    for a, b in zip(done, done[1:]):
        key = f"{a['id']}>{b['id']}"
        if key not in roads:
            line = fetch_road(a, b)
            if line is None:
                continue
            roads[key] = line
            changed = True
        # the map gets a lighter copy: a long drive is seen zoomed out, so 150 m from the road is
        # plenty; a hop across town is seen up close, so it keeps more of its corners
        near = max(15, min(150, km_between(a, b) * 20))
        legs[b["id"]] = [[round(y, 5), round(x, 5)] for y, x in thin(roads[key], near)[1:-1]]
    if changed:
        write(ROADS_FILE, json.dumps(roads, separators=(",", ":"), sort_keys=True) + "\n")
    return legs


def main():
    clubs = json.loads((ROOT / "data" / "clubs.json").read_text(encoding="utf-8"))
    clubs_az = sorted(clubs, key=by_name)
    total = len(clubs)
    played = sum(1 for c in clubs if c["played"])
    # Course numbers 1 to 151 in the order they were played: by date, then an optional "order"
    # for two clubs on the same day, then their place in clubs.json.
    done = sorted((c for c in clubs if c["played"]),
                  key=lambda c: (c["played"], c.get("order") or 0, clubs.index(c)))
    number = {c["id"]: i + 1 for i, c in enumerate(done)}
    roads = road_legs(done)
    nine = sum(1 for c in clubs if c["holes"] == 9)
    eighteen = sum(1 for c in clubs if c["holes"] == 18)
    unknown = sum(1 for c in clubs if not c["holes"])
    today = datetime.date.today()
    slug_of = {d["name"]: d["slug"] for d in DISTRICTS}
    for c in clubs:
        assert c["district"] in slug_of, f'{c["name"]}: unknown district {c["district"]}'
        c["url"] = f'{slug_of[c["district"]]}/{c["id"]}/'
    per = {}
    for d in DISTRICTS:
        mine = [c for c in clubs if c["district"] == d["name"]]
        per[d["name"]] = (len(mine), sum(1 for c in mine if c["played"]))

    common = dict(
        total=total, played=played, nine=nine, eighteen=eighteen, year=today.year,
        instagram=INSTAGRAM, instagram_dm=INSTAGRAM_DM, youtube=YOUTUBE, betterman=BETTERMAN, email=EMAIL,
        ver=VER, charity=CHARITY, charity_about=CHAPTER["charity"]["about"], chapter=CHAPTER["chapter"],
        place=CHAPTER["place"], starts=CHAPTER["starts"], helpline=CHAPTER["helpline"],
        match_rule=MATCH_RULE, fundraiser=fundraiser_html(), hero_give=hero_give(),
        # the hero's donate button: the Givealittle page once there is one, the cause section until then
        donate_url=html.escape(CHAPTER["fundraiser"].get("page") or "#cause"),
        site=SITE, districts_n=len(DISTRICTS), kiwi=kiwi_row(4.5),
        # the picture shown when a page is shared; a club page with photos swaps in its first one
        og_image=SITE + "assets/img/og.png", og_w=1200, og_h=630,
        og_alt="Every Course for a Cause: a dot map of every golf club on New Zealand’s South Island",
    )
    pages = [SITE]

    # the data the map script reads
    slim = [
        dict(id=c["id"], n=c["name"], t=c["town"], d=c["district"], h=c["holes"], u=c["url"],
             ll=[c["lat"], c["lng"]], p=c["played"], s=c["score"], k=c["kiwis"], g=c["place"], v=c["video"], note=c["note"],
             ig=c.get("instagram"), tt=c.get("tiktok"), m=" · ".join(x for x in match_text(c) if x) or None,
             ph=photo_src(c["photos"][0], small=True) if c.get("photos") else None,
             o=number.get(c["id"]), r=roads.get(c["id"]))
        for c in clubs_az
    ]
    write(ROOT / "assets" / "js" / "clubs.js",
          "window.CLUBS=" + json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + ";\n"
          # when Cody is in each district, for the match card's dates
          + "window.ROUTE=" + json.dumps([dict(d=leg["district"], f=leg["from"], t=leg["to"])
                                          for leg in CHAPTER.get("route", []) if leg.get("district")],
                                         ensure_ascii=False, separators=(",", ":")) + ";\n")

    # ---------- home page ----------
    # Before the first round there is nothing to count, so the card shows what's ahead
    # and the "played" figures only appear once there is one.
    started = played > 0
    heads = ["District", "Golf clubs", "18 holes", "9 holes"] + (["Played"] if started else [])
    card = []
    for d in DISTRICTS:
        mine = [c for c in clubs if c["district"] == d["name"]]
        nums = [len(mine), sum(1 for c in mine if c["holes"] == 18), sum(1 for c in mine if c["holes"] == 9)]
        if started:
            nums.append(per[d["name"]][1])
        card.append(
            f'<tr role="row"><th scope="row" role="rowheader"><a href="{d["slug"]}/">{d["name"]}</a></th>'
            + "".join(f'<td role="cell">{v}</td>' for v in nums) + '</tr>'
        )
    nums = [total, eighteen, nine] + ([played] if started else [])
    card.append('<tr role="row" class="sum"><th scope="row" role="rowheader">Total</th>'
                + "".join(f'<td role="cell">{v}</td>' for v in nums) + '</tr>')
    if started:
        tally = (f'<span class="tally"><b>{played}</b> <span>of {total}</span></span>'
                 '<span class="tally-note">golf clubs played so far</span>')
    else:
        tally = (f'<span class="tally ahead"><b>{total}</b> <span>to play</span></span>'
                 '<span class="tally-note">First tee: 27 December 2026</span>')

    club_items = []
    for c in clubs_az:
        state = "done" if c["played"] else "todo"
        find = " ".join([c["name"], c["town"], c["district"], c["area"]])
        club_items.append(
            f'<li data-id="{c["id"]}" data-district="{c["district"].lower()}" data-state="{state}" '
            f'data-find="{esc(fold(find))}"><a href="{c["url"]}">'
            + (f'<span class="pin done num" title="Course {number[c["id"]]} of the trip">{number[c["id"]]}</span>'
               if c["played"] else '<span class="pin todo" aria-hidden="true"></span>')
            + f'<span class="club-name">{esc(c["name"])}</span>'
            f'<span class="club-meta">{esc(c["town"])} · {c["district"]} · {holes_text(c["holes"])}</span>'
            f'</a></li>'
        )

    district_rows = []
    for d in DISTRICTS:
        n, p = per[d["name"]]
        mine = [c for c in clubs if c["district"] == d["name"]]
        thumb = island_svg(clubs, cls="island thumb", show=mine, px=64, dot=2.2, titles=False,
                           label=f'Where the {d["name"]} golf clubs are on the South Island')
        district_rows.append(
            f'<li><a href="{d["slug"]}/">{thumb}'
            f'<span class="d-name">{d["name"]}</span>'
            f'<span class="d-where">{d["where"]}</span>'
            f'<span class="d-num"><b>{n}</b> clubs</span>'
            + (f'<span class="d-num"><b>{p}</b> played</span>' if started else
               f'<span class="d-num"><b>{sum(1 for c in mine if c["holes"] == 18)}</b> with 18 holes</span>') +
            f'<span class="more">See the courses</span></a></li>'
        )

    # the rough route: one row per leg of the trip, from data/chapter.json
    def day_month(iso, year=False):
        d = datetime.date.fromisoformat(iso)
        return f"{d.day} {d:%b}" + (f" {d.year}" if year else "")

    route = CHAPTER.get("route") or []
    planned = {}
    for leg in route:
        if not leg.get("break"):
            planned[leg["district"]] = planned.get(leg["district"], 0) + leg.get("courses", 0)
    for d in DISTRICTS:
        if planned.get(d["name"], 0) != per[d["name"]][0]:
            print(f'note: the route plans {planned.get(d["name"], 0)} courses in {d["name"]}, '
                  f'which has {per[d["name"]][0]} clubs')
    route_rows = []
    for i, leg in enumerate(route):
        when = (f'<span class="r-when"><time datetime="{leg["from"]}">{day_month(leg["from"])}</time>'
                f' – <time datetime="{leg["to"]}">{day_month(leg["to"])}</time></span>')
        span = f'data-from="{leg["from"]}" data-to="{leg["to"]}"'
        if leg.get("break"):
            route_rows.append(f'<li class="r-break" {span}><div class="r-row">{when}'
                              f'<span class="r-name">Home break</span>'
                              f'<span class="r-note">{esc(leg.get("note", ""))}</span></div></li>')
            continue
        d = next(x for x in DISTRICTS if x["name"] == leg["district"])
        mine = [c for c in clubs if c["district"] == d["name"]]
        thumb = island_svg(clubs, cls="island thumb", show=mine, px=64, dot=2.2, titles=False,
                           label=f'Where the {d["name"]} golf clubs are on the South Island')
        weeks = (datetime.date.fromisoformat(leg["to"]) - datetime.date.fromisoformat(leg["from"])).days + 1
        weeks = max(1, round(weeks / 7))
        route_rows.append(
            f'<li {span}><a class="r-row" href="{d["slug"]}/">{when}{thumb}'
            f'<span class="r-name">{d["name"]}<span class="r-now">Here now</span></span>'
            f'<span class="r-note">{esc(leg.get("note", ""))}</span>'
            f'<span class="d-num"><b>{leg.get("courses", 0)}</b> courses</span>'
            f'<span class="d-num"><b>{weeks}</b> week{"s" if weeks > 1 else ""}</span>'
            f'</a></li>'
        )
    route_span = (f'{day_month(route[0]["from"], True)} to {day_month(route[-1]["to"], True)}'
                  if route else "")

    # the clubs that are neither nine holes nor 18, for the FAQ
    sizes = {}
    for c in clubs_az:
        if c["holes"] and c["holes"] not in (9, 18):
            sizes.setdefault(c["holes"], []).append(short(c))
    odd = [f'{esc(join_and(names))} {"has" if len(names) == 1 else "have"} {h if h > 9 else words(h)}'
           for h, names in sorted(sizes.items(), reverse=True)]
    odd_text = "The odd ones out: " + join_and(odd) + "." if odd else ""
    if unknown:
        odd_text += f" {words(unknown).capitalize()} more are still to be confirmed."
    faq_ctx = dict(total=total, nine=nine, eighteen=eighteen, odd=odd_text.strip())
    faq = [(q, a.format(**faq_ctx)) for q, a in FAQ]
    faq_html = "".join(f"<div><dt>{esc(q)}</dt><dd>{a}</dd></div>" for q, a in faq)
    desc = (f"Cody Nelson is playing all {total} South Island golf clubs from December 2026 "
            "for BetterMan and men’s mental health. Find your club and play a match.")
    assert len(desc) <= 155, len(desc)
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": SITE + "#site", "url": SITE, "name": BRAND,
             "description": desc, "inLanguage": "en-NZ", "publisher": {"@id": SITE + "#cody"}},
            {"@type": "Person", "@id": SITE + "#cody", "name": "Cody Nelson", "url": SITE,
             "description": "Golfer playing every golf course in the world for charity, starting with "
                            "New Zealand’s South Island in December 2026.",
             "sameAs": [INSTAGRAM, YOUTUBE]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}}
                for q, a in faq]},
        ],
    }
    north = max(clubs, key=lambda c: c["lat"])
    south = min(clubs, key=lambda c: c["lat"])
    home = render(
        "home.html", **common,
        island=island_svg(clubs, cls="island sat", photo="assets/img/south-island.jpg", label=f"Satellite view of New Zealand’s South Island with a dot for each of the {total} "
                                       f"golf clubs. {played} played so far."),
        scorecard="".join(card), tally=tally, played_n=played, raised_short=raised_short(), played_pct=round(100 * played / total, 1),
        card_head="".join(f'<th scope="col" role="columnheader">{h}</th>' for h in heads),
        card_rows=len(heads), card_title="The card so far" if started else "The card",
        club_items="".join(club_items),
        district_options="".join(f'<option value="{d["slug"]}">{d["name"]} ({per[d["name"]][0]})</option>' for d in DISTRICTS),
        district_rows="".join(district_rows), route_rows="".join(route_rows), route_span=route_span,
        faq=faq_html,
        north=f'<a href="{north["url"]}">{esc(short(north))}</a>', north_town=esc(north["town"].split(", ")[-1]),
        south=f'<a href="{south["url"]}">{esc(short(south))}</a>', south_town=esc(south["town"]),
    )
    write(ROOT / "index.html", render(
        "base.html", **common, root="", home="./",
        title=f"{BRAND} | {total} South Island Golf Clubs",
        description=desc, og_title=f"{BRAND}: all {total} South Island golf clubs, one trip",
        head=head_tags(SITE, ld), content=home,
        scripts=f'<script src="assets/js/clubs.js?v={VER}" defer></script><script src="assets/js/site.js?v={VER}" defer></script>',
    ))

    # ---------- district pages ----------
    for i, d in enumerate(DISTRICTS):
        slug, name = d["slug"], d["name"]
        mine = sorted((c for c in clubs if c["district"] == name), key=by_name)
        others = [c for c in clubs if c["district"] != name]
        n, p = per[name]
        n9 = sum(1 for c in mine if c["holes"] == 9)
        n18 = sum(1 for c in mine if c["holes"] == 18)
        unsure = sum(1 for c in mine if not c["holes"])
        other = n - n9 - n18 - unsure
        stats = [("Clubs", n)] + ([("Played", p)] if started else []) + [("18 holes", n18), ("9 holes", n9)]
        if other:
            stats.append(("Other", other))
        if unsure:
            stats.append(("To confirm", unsure))

        area_n = {}
        for c in mine:
            area_n[c["area"]] = area_n.get(c["area"], 0) + 1
        areas = sorted(area_n, key=lambda a: -area_n[a])
        ctx = dict(n=n, n9=words(n9), N9=words(n9).capitalize(), a=Counts(area_n), A=Counts(area_n, cap=True))
        blocks, jumps = [], []
        for area in areas:
            rows = []
            for c in (c for c in mine if c["area"] == area):
                if c["played"]:
                    status = (f'<span class="pin done num" title="Course {number[c["id"]]} of the trip">'
                              f'{number[c["id"]]}</span>Played {nice_date(c["played"])}')
                else:
                    status = '<span class="pin todo" aria-hidden="true"></span>Still to play'
                rows.append(
                    f'<tr><th scope="row"><a href="{c["id"]}/">{esc(c["name"])}</a></th>'
                    f'<td data-label="Town">{esc(c["town"])}</td>'
                    f'<td data-label="Holes">{c["holes"] or "–"}</td>'
                    f'<td data-label="Status">{status}</td>'
                    f'<td><a href="{directions(c)}" rel="noopener" aria-label="Directions to {esc(c["name"])}">Directions</a></td></tr>'
                )
            k = area_n[area]
            aid = slugify(area)
            jumps.append(f'<li><a href="#{aid}">{area} <span>{k}</span></a></li>')
            blocks.append(
                f'<h3 id="{aid}">Golf courses {AREAS[area]} <span>{k} {"club" if k == 1 else "clubs"}</span></h3>'
                f'<table class="clubs"><thead><tr><th scope="col">Club</th><th scope="col">Town</th>'
                f'<th scope="col">Holes</th><th scope="col">Status</th><th scope="col"><span class="sr">Directions</span></th></tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table>'
            )

        url = SITE + slug + "/"
        pages.append(url)
        title = d["title"].format(n=n)
        desc_d = d["desc"].format(n=n)
        assert len(title) <= 60, (title, len(title))
        assert len(desc_d) <= 155, (name, len(desc_d))
        ld_d = {
            "@context": "https://schema.org",
            "@graph": [
                crumbs_ld((BRAND, SITE), (f"{name} golf courses", url)),
                {"@type": "ItemList", "name": d["h1"], "numberOfItems": n,
                 "itemListElement": [
                     {"@type": "ListItem", "position": k + 1, "url": SITE + c["url"], "name": c["name"]}
                     for k, c in enumerate(mine)]},
            ],
        }
        prev_d, next_d = DISTRICTS[i - 1], DISTRICTS[(i + 1) % len(DISTRICTS)]
        page = render(
            "district.html", **common, name=name, slug=slug, n=n, h1=d["h1"],
            lead=d["lead"], more=d["more"].format(**ctx), blocks="".join(blocks), jumps="".join(jumps),
            holes_note=(" A dash in the holes column means the count hasn’t been confirmed yet."
                        if any(not c["holes"] for c in mine) else ""),
            stats="".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in stats),
            island=island_svg(clubs, view=frame(mine, pad=0.1), show=mine, dim=others, px=430, places=True,
                              href=lambda c: c["id"] + "/",
                              label=f"Map of the {n} golf clubs in the {name} district"),
            prev_slug=prev_d["slug"], prev_name=prev_d["name"], next_slug=next_d["slug"], next_name=next_d["name"],
        )
        write(ROOT / slug / "index.html", render(
            "base.html", **common, root="../", home="../",
            title=esc(title), description=desc_d, og_title=esc(d["h1"]),
            head=head_tags(url, ld_d), content=page,
            scripts=f'<script src="../assets/js/clubs.js?v={VER}" defer></script><script src="../assets/js/site.js?v={VER}" defer></script>',
        ))

        # ---------- a page for every club ----------
        for j, c in enumerate(mine):
            # Neighbours: the other clubs in the same area first, since those are the ones a
            # local would call nearby. Tiny areas are topped up with whatever is closest.
            by_km = sorted((o for o in clubs if o is not c), key=lambda o: km_between(c, o))
            near = [o for o in by_km if o["area"] == c["area"]][:6]
            same_area = len(near) >= 3
            if not same_area:
                near = sorted(near + [o for o in by_km if o not in near][:4 - len(near)],
                              key=lambda o: km_between(c, o))
            near_title = (f'Other golf courses {AREAS[c["area"]]}' if same_area
                          else f'The closest golf courses to {esc(short(c))}')
            near_html = "".join(
                f'<li><a href="../../{o["url"]}">{esc(o["name"])}</a><span>{esc(o["town"])}</span>'
                f'<span>{max(1, round(km_between(c, o)))} km</span></li>' for o in near
            )
            facts = [("Town", esc(c["town"])), ("Area", f'<a href="../#{slugify(c["area"])}">{c["area"]}</a>'),
                     ("District", f'<a href="../">{name}</a>'), ("Holes", c["holes"] or "To be confirmed")]
            if c.get("address"):
                facts.append(("Address", esc(c["address"])))
            if c.get("website"):
                host = urllib.parse.urlparse(c["website"]).netloc.removeprefix("www.")
                facts.append(("Website", f'<a href="{esc(c["website"])}" rel="noopener">{esc(host)}</a>'))
            if c.get("place"):
                # the club's own Google listing: its reviews and photos, and where mine goes after the round
                facts.append(("Google Maps", f'<a href="{google_place(c)}" rel="noopener">Reviews and photos</a>'))
            if c["played"]:
                facts.append(("Played", nice_date(c["played"])))
                if c["score"]:
                    facts.append(("Score", c["score"]))
                result, gift = match_text(c)
                if result:
                    facts.append(("Match", esc(result)))
                if gift:
                    facts.append(("Donated", esc(gift)))
                rating = (kiwi_row(c["kiwis"], "../../") + f' {c["kiwis"]:g} out of 5') if c["kiwis"] else "To come"
                facts.append(("Kiwi rating", rating))
                story = (f'<h2>Played {nice_date(c["played"])}</h2><p class="fine">One of the {total} South Island '
                         f'golf clubs I’m playing between December 2026 and June 2027 to raise money for <a href="{BETTERMAN}" rel="noopener">'
                         f'BetterMan</a> and men’s mental health.</p>')
                story += f'<p>{esc(c["note"])}</p>' if c["note"] else "<p>The write-up is on its way.</p>"
                films = [(c.get("video"), "Watch on YouTube", "btn btn-flag"), (c.get("instagram"), "Instagram", "btn"),
                         (c.get("tiktok"), "TikTok", "btn")]
                films = "".join(f'<a class="{cls}" href="{esc(url)}" rel="noopener">{label}</a>' for url, label, cls in films if url)
                if films:
                    story += f'<p class="actions">{films}</p>'
            else:
                facts.append(("Kiwi rating", kiwi_row(0, "../../") + " Not yet rated"))
                story = (f'<h2>Still to play</h2><p>I’m Cody Nelson, and between December 2026 and June 2027 I’m playing every golf club on '
                         f'the South Island to raise money for <a href="{BETTERMAN}" rel="noopener">BetterMan</a> and '
                         f'men’s mental health. I haven’t played {esc(short(c))} yet. After the round, the story, '
                         f'the score, the Kiwi rating and the film go on this page.</p>'
                         f'<p>If this is your home club, I’d like a match. {MATCH_RULE}</p>'
                         f'<p class="actions"><a class="btn btn-flag" href="../../#match={c["id"]}">Play me here</a>'
                         f'<a class="btn" href="{directions(c)}" rel="noopener">Directions</a>'
                         f'<a class="btn" href="../../#club={c["id"]}">See it on the course map</a></p>')

            story += gallery(c, "../../")
            c_url = SITE + c["url"]
            pages.append(c_url)
            town_last = c["town"].split(", ")[-1]
            c_title = f'{c["name"]}, {town_last} | {BRAND}'
            if len(c_title) > 60:
                c_title = f'{c["name"]} | {BRAND}'
            if len(c_title) > 60:
                c_title = f'{c["name"]}, {town_last}'
            tail = (f'one of {total} South Island golf clubs Cody Nelson is playing from December 2026 to raise money '
                    f'for BetterMan.')
            if c["played"]:
                tail = (f'played {nice_date(c["played"])} on Cody Nelson’s trip round all {total} South Island '
                        f'golf clubs for BetterMan.')
            c_desc = f'{c["name"]} is {course_phrase(c["holes"])} {at(c)}, {tail}'
            if len(c_desc) > 155 or not c["holes"]:
                c_desc = f'{c["name"]}, {c["town"]}: {tail}'
            if len(c_desc) > 155:
                c_desc = f'{c["name"]}: {tail}'
            assert len(c_desc) <= 155, (c["name"], len(c_desc))

            # the sentence under the heading
            k = area_n[c["area"]]
            where = "there" if c["town"].endswith(c["area"]) else AREAS[c["area"]]
            lead = f'{esc(c["name"])} is '
            if c["holes"]:
                lead += f'{course_phrase(c["holes"])} {esc(at(c))}'
                if k == 1:
                    lead += f'. It’s the only club on the island, and part of the {name} golf district.'
                else:
                    lead += f', one of {words(k)} clubs {where}. It’s in the {name} golf district.'
            else:
                lead += f'{esc(at(c))}, one of {words(k)} clubs {where}. It’s in the {name} golf district.'
            ld_c = {"@context": "https://schema.org", "@graph": [
                crumbs_ld((BRAND, SITE), (f"{name} golf courses", url), (c["name"], c_url)),
                dict(course_ld(c), url=c.get("website") or c_url, mainEntityOfPage=c_url,
                     **({"image": [SITE + photo_src(p) for p in c["photos"]]} if c.get("photos") else {}))]}
            x, y = xy(c["lat"], c["lng"])
            view = (round(x - 75, 1), round(y - 89, 1), 150, 178)
            page_c = render(
                "club.html", **common, name=esc(c["name"]), short=esc(short(c)), club_id=c["id"], district=name, slug=slug,
                area=c["area"], n=n,
                lead=lead, story=story, near_title=near_title,
                facts="".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts),
                island=island_svg(clubs, view=view, on=c["id"], px=380, dot=4.2, places=True,
                                  show=[o for o in clubs if view[0] <= xy(o["lat"], o["lng"])[0] <= view[0] + view[2]
                                        and view[1] <= xy(o["lat"], o["lng"])[1] <= view[1] + view[3]],
                                  href=lambda o: "../../" + o["url"],
                                  label=f'Map showing {c["name"]} and the golf clubs around it'),
                near=near_html,
                prev_url=mine[j - 1]["id"], prev_name=esc(mine[j - 1]["name"]),
                next_url=mine[(j + 1) % n]["id"], next_name=esc(mine[(j + 1) % n]["name"]),
            )
            share = {}
            if c.get("photos"):
                p = c["photos"][0]
                share = dict(og_image=SITE + photo_src(p), og_w=p["w"], og_h=p["h"], og_alt=esc(p["alt"]))
            write(ROOT / slug / c["id"] / "index.html", render(
                "base.html", **dict(common, **share), root="../../", home="../../",
                title=esc(c_title), description=esc(c_desc),
                og_title=esc(f'{c["name"]}: one of {total} South Island golf clubs'),
                head=head_tags(c_url, ld_c), content=page_c,
                scripts=f'<script src="../../assets/js/clubs.js?v={VER}" defer></script><script src="../../assets/js/site.js?v={VER}" defer></script>',
            ))

    # ---------- 404 and sitemap ----------
    # The 404 page can be served from any depth, so it sets its own base: the domain root in
    # production, the repository folder while the site is previewed on github.io.
    base = ("<script>document.write('<base href=\"'+(/\\.github\\.io$/.test(location.hostname)?'/'+"
            "location.pathname.split('/')[1]+'/':'/')+'\">')</script>")
    write(ROOT / "404.html", render(
        "base.html", **common, root="", home="./",
        title=f"Out of bounds | {BRAND}",
        description="That page isn’t on the card.", og_title="Out of bounds",
        head='<meta name="robots" content="noindex">\n' + base,
        scripts=f'<script src="assets/js/site.js?v={VER}" defer></script>',
        content=('<section class="lost wrap"><p class="label">404 · Out of bounds</p>'
                 '<h1>That one’s gone over the fence.</h1>'
                 '<p class="lead">The page you were after isn’t here. Take a drop and head back to the first tee.</p>'
                 '<p class="actions"><a class="btn btn-flag" href="./">Back to the home page</a></p></section>'),
    ))
    # lastmod: keep each page's date from the last sitemap unless the page itself changed.
    sm = ROOT / "sitemap.xml"
    old = dict(re.findall(r"<loc>(.*?)</loc><lastmod>(.*?)</lastmod>",
                          sm.read_text(encoding="utf-8"))) if sm.exists() else {}
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=13))).date().isoformat()
    def lastmod(u):
        f = (ROOT / u[len(SITE):] / "index.html").resolve()
        return today if f in CHANGED or u not in old else old[u]
    write(sm,
          '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{u}</loc><lastmod>{lastmod(u)}</lastmod></url>\n" for u in pages)
          + "</urlset>\n")
    print(f"built {len(pages)} pages: {played} of {total} played")


if __name__ == "__main__":
    main()
