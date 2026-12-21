# Every Course for a Cause

The website for Cody Nelson's trip to play every golf club on New Zealand's
South Island, raising money for BetterMan.

It's a plain static site. No framework and nothing to install apart from
Python 3, which is only needed to rebuild the pages.

## Updating after a round

1. Open `data/clubs.json` and find the club.
2. Fill in what you have:

   ```json
   "played": "2027-01-14",
   "score": 82,
   "kiwis": 4.5,
   "video": "https://www.youtube.com/watch?v=...",
   "note": "Lost the match on the last. Great pie."
   ```

   `played` is the date as YYYY-MM-DD. The rest can stay `null`.
3. Run `python build.py`.
4. Commit and push.

The build rewrites the home page, the five district pages, the page for each
club, the sitemap and the map data, so the totals, the scorecard and the pins
all stay in step. The club's own page picks up the date, score, rating, note
and video.

### Photos

    python add_photo.py wyndham IMG_1234.HEIC IMG_1235.jpg --alt "The 9th green at sunset"

This needs Pillow and pillow-heif: `pip install pillow pillow-heif`. Each photo is
turned upright and shrunk to 1600 px, with a 640 px thumbnail. It's stripped of GPS
and camera data and saved in `assets/photos/<club-id>/`. It's then listed under the
club's `"photos"` in `data/clubs.json`. Run `python build.py` after.

Photos show as a grid on the club page and across the top of the club's card on the
map. The first photo is also the picture shown when someone shares the club page.

## Adding or removing a club

Add or delete its line in `data/clubs.json` and rebuild. Every count on the
site comes from that file. `district` has to be one of Tasman, Canterbury,
Aorangi, Otago or Southland, and `area` is the heading the club sits under on
its district page. `id` becomes the club's web address, so don't change one
after the site is live. `address` and `website` are optional.

If a club's hole count is unknown, leave `holes` as `null` and the site says
it's still to be confirmed.

## Changing the words

Page copy lives in `templates/`. District blurbs and the FAQ are near the top
of `build.py`. A few of the district blurbs name particular clubs, so reread
them if the club list changes. Don't edit `index.html` or the district folders
directly, the next build will overwrite them.

## Where things come from

- Club list, addresses and websites: Golf New Zealand's club directory (clubs
  with their own course). Dead links and Facebook pages were left out.
- Pin positions and street map tiles: OpenStreetMap contributors (ODbL). Satellite imagery: Esri World Imagery.
- Coastline: Natural Earth (public domain).
- Map library: Leaflet (BSD 2-Clause), in `assets/vendor/leaflet`.
- Fonts: Besley and National Park, both under the SIL Open Font License. The licence
  files are in `assets/fonts`.

## Going live

The pages point their canonical URL at `https://everycourseforacause.com/`.
While the site is on a `github.io` address it marks itself `noindex`, so the
preview doesn't end up in Google ahead of the real domain.

## Chapter settings

`data/chapter.json` holds what changes from one chapter to the next: the place and dates, the charity
(name, link, description), the match amount, the helpline line and the social links.

Its `fundraiser` block drives the giving panel near the top of the home page:

- `page`: the Givealittle page link. Adds the Donate button.
- `widget`: the `src` of Givealittle's embed (Share → Embed on the page). Shows their live total.
- `raised`, `goal`, `donors`, `as_of`: the numbers for the site's own progress bars (under the hero
  buttons, in the yellow band and in the cause section). You don't type these in:
  `.github/workflows/givealittle.yml` runs `fetch_total.py` every 15 minutes, copies them from the
  Givealittle page, and rebuilds the site when they change. Run it by hand from the repository's
  Actions tab ("Givealittle total", Run workflow) if you want the site to catch up straight away.

Run `python build.py` after changing it.

## Trip desk (`/admin/`)

A sign-in page for updating the site from a phone: mark a course as played, add the score, Kiwi rating,
film link and story, and keep the fundraising numbers current.

- It edits `data/clubs.json` and `data/chapter.json` in this repository. Each save is one commit.
- `.github/workflows/rebuild.yml` then runs `build.py` and commits the rebuilt pages, so the live site
  follows a minute or two later.
- The access key is a GitHub fine-grained personal access token limited to this repository, with
  "Contents: read and write". It is stored only in the browser of the person who signs in.
- `admin/config.js` names the repository and branch.
- Run locally (`python -m http.server`), the key `demo` opens the desk in practice mode: nothing is saved.
