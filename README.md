# plottwist

Static site. No build step: every page is plain HTML that loads its own data files.

```
index.html                     homepage (list of projects)
cross-references/index.html    Every Cross Reference explorer
cross-references/kjv.json      KJV 1769 text, one string per verse (public domain)
cross-references/meta.json     books, chapters, precomputed stats
cross-references/refs.txt      344,202 links, base64 of four packed arrays:
cross-references/tsk/N.json     Treasury of Scripture Knowledge phrase groups, one file per book (0 = Genesis)
                               from (uint16) · to (uint16) · votes (int16) · range length (uint8)
nearest-city/index.html        The Nearest Big City map
nearest-city/cities.json       9,062 cities of 50,000+, rows of [name, country code, lat, lon, population], largest first
long-game/index.html          The Long Game: World Championship match lengths, 1886-2026
long-game/data.json           50 matches: moves per game, results, dates; per-move think time (s) for 2021-2026
long-game/process.py          rebuilds data.json from the source PGNs (see its docstring)
nearest-city/countries-50m.json  Natural Earth land and borders (TopoJSON, from world-atlas)
```

## Put it online
1. Create a GitHub repo and upload this folder's contents.
2. On vercel.com (or Netlify / Cloudflare Pages), import the repo. Framework: "Other". No build command, output directory is the root.
3. Add your domain in the host's Domains settings and point the DNS records they show you at it.

To preview locally: `python3 -m http.server` in this folder, then open http://localhost:8000.

## Adding a project
Make a new folder (e.g. `/la-parking/`) with its own index.html and data, then add one `<li>` to the list in the homepage.

## Credits
"Why they connect" phrases: Treasury of Scripture Knowledge via CrossReferences.org (CC BY 4.0).
Cross references: OpenBible.info (CC BY 4.0), inspired by Chris Harrison and Christoph Römhild's 2007 visualization. Keep the credit line on the page.
City populations: GeoNames (CC BY 4.0), via the all-the-cities package. Map: Natural Earth (public domain), via world-atlas.
World Championship games: Lichess World Championship studies and broadcasts (CC0), compiled in github.com/michael1241/wcc_analysis; 2026 move text from ChessDepth (github.com/Sourabhjoshi1/Chess-Depth). The page also pulls finished 2026 games live from the Lichess broadcast API.
