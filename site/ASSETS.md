# Assets

## Kickoff

The collection has nine interactive posters. The illustrations, lettering treatments, football and grain are original to Whole Table. The local HTML fragments in `src/art` contain the artwork and controls. Each has a matching stylesheet in `public/art` and a static AVIF for the collection. Keep the gallery numbers when editing the selection. Scarf colours follow alphabetical division order and have no statistical meaning.

The main pages reuse the illustrations without the poster controls. `public/art/motion.css` ties each opening to its own scroll timeline. Keep it external because the current build minifier combines `animation-timeline` with the animation shorthand, which breaks playback in Chromium. Short screens and browsers without timeline support get a still illustration. The printed pages omit it. In Switch play each of the ten letters has seven path shapes at each aspect ratio. Keep the contours of a letter together when editing its paths. The outlines were simplified to the points that show, within 0.2 units on a 1,600 unit wide canvas. The denser versions are in Git before `perf/faster-loading`.

Spin doctor uses the rings and ball from `orbit.html`. The hook of the question mark is in `Layout.astro` so it only appears in the opening. Down the tunnel uses the net layer from `rush.html` for the pitch. The goal celebration stays in the gallery, as does Away days. The strips in the comparison picker and the cup route are the same division scarves as on the home page.

The two expansion concepts on Away days reuse the original knit scene with a different centre scarf (`knit7` for Belgium's Pro League and `knit8` for Türkiye's Süper Lig). They are separate from the division scarves used in the rankings.

The display type and letter outlines use [Barlow Condensed Black](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) ([licence](public/fonts/barlowcondensed.txt)). The text and navigation use [DM Sans](https://github.com/google/fonts/tree/main/ofl/dmsans) Regular and Bold ([licence](public/fonts/dmsans.txt)). Both are served locally under the SIL Open Font License 1.1.

## Club World

The lettering on `public/art/club-world.svg` uses [Archivo](https://github.com/google/fonts/tree/main/ofl/archivo) ([licence](public/fonts/archivo.txt)). The club pages use a local variable subset for headings and names. `ClubOrbit.astro` prints one name per division on the ring. Keep `public/art/club-orbit.css` external for the same reason as `motion.css`. Its starting layout shows the globe, both links and a shortcut to the index without scroll timelines.

The Archivo subset includes printable Basic Latin, Latin-1 and Latin Extended-A. To update it, use the upright `Archivo[wdth,wght].ttf` from the linked source. From `site/`, run `pyftsubset 'Archivo[wdth,wght].ttf' --unicodes=U+0020-007E,U+00A0-017F --layout-features='*' --flavor=woff2 --output-file=public/fonts/archivo.woff2`, adding any characters needed for new club names. `optimize.py` only rebuilds fonts kept in `originals/`.

`src/shirts.json` maps club IDs to a body colour, trim and pattern in `src/shirts.css`. These are original, simplified illustrations of 2026/27 home colours. Some references were provisional. Check the colours each season, including promoted clubs. Missing entries get a white shirt with purple trim. The season export supplies all the names and determines which clubs appear.

## Loading

`originals/` holds the full images and fonts, and `scarves.py` draws the division scarves. `uv run optimize.py` turns them into the small files in `public/`. The fonts only hold plain English characters and the ones in `characters.txt`. If a page needs another, the build stops and tells you to add it. Browsers keep those for a year. `build.ts` adds a version to every link, including links inside the artwork and stylesheets, so you can change any file and keep its name.

Images are AVIF with a WebP copy for browsers that can't show AVIF. Use `src/Picture.astro` in pages, `<picture>` in artwork and `image-set()` after a plain WebP line in artwork stylesheets. In `src/site.css`, put the `image-set()` inside `@supports`.

`build.ts` compresses every page and stylesheet, and `worker.js` serves those copies. Cloudflare won't compress a page marked `no-transform`, and without that mark it adds a bot script. `speculation.json` lets Chromium fetch a page when someone is about to open it. Publish with `bun run deploy` after `bun run findings`.

## Typography studies

Three early studies used these fonts. Only Archivo is in use today. Each family is licensed under the SIL Open Font License 1.1.

| Study | Family | Source | Licence |
| --- | --- | --- | --- |
| A | Anton | [Anton Project](https://github.com/google/fonts/tree/main/ofl/anton) | [OFL](https://github.com/google/fonts/blob/main/ofl/anton/OFL.txt) |
| A | Archivo | [Omnibus-Type](https://github.com/google/fonts/tree/main/ofl/archivo) | [OFL](https://github.com/google/fonts/blob/main/ofl/archivo/OFL.txt) |
| A and B | Fraunces | [Undercase Type](https://github.com/google/fonts/tree/main/ofl/fraunces) | [OFL](https://github.com/google/fonts/blob/main/ofl/fraunces/OFL.txt) |
| B | Source Serif 4 | [Adobe](https://github.com/adobe-fonts/source-serif) | [OFL](https://github.com/adobe-fonts/source-serif/blob/4.004R/LICENSE.md) |
| C | Doto | [Doto Project](https://github.com/google/fonts/tree/main/ofl/doto) | [OFL](https://github.com/google/fonts/blob/main/ofl/doto/OFL.txt) |
| C | Space Grotesk | [Florian Karsten](https://github.com/google/fonts/tree/main/ofl/spacegrotesk) | [OFL](https://github.com/google/fonts/blob/main/ofl/spacegrotesk/OFL.txt) |
| C | IBM Plex Mono | [IBM](https://github.com/google/fonts/tree/main/ofl/ibmplexmono) | [OFL](https://github.com/google/fonts/blob/main/ofl/ibmplexmono/OFL.txt) |

## Icons

The same studies used [Git Compare Arrows](https://lucide.dev/icons/git-compare-arrows) and [Table 2](https://lucide.dev/icons/table-2) from Lucide. The site doesn't use them. The [licence file](public/fonts/lucide.txt) includes Lucide's ISC notice and the MIT notice for icons derived from Feather. Table 2 is on the Feather list. The chart marks are original.
