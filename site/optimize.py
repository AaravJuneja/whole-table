# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

# /// script
# requires-python = ">=3.13"
# dependencies = ["fonttools[woff]", "numpy==2.5.5", "pillow==12.3.0"]
# ///
"""Rebuild the small images and fonts in public/ from originals/. Run `uv run optimize.py` from site/."""
from pathlib import Path
from shutil import copyfile
from fontTools import subset
from PIL import Image
from scarves import scarves

here = Path(__file__).parent
art = here / 'public/art'


def save(source, name, quality, width=None, mode=None):
    image = Image.open(here / 'originals' / f'{source}.webp') if isinstance(source, str) else source
    if mode:
        image = image.convert(mode)
    if width:
        image = image.resize((width, round(image.height * width / image.width)), Image.Resampling.LANCZOS)
    if name.endswith('.webp'):
        image.save(art / name, quality=quality, method=6)
        return
    # Every AVIF gets a WebP copy for browsers that can't show AVIF.
    # 4:4:4 keeps full colour detail, which shows on the knitting and costs about 5% more.
    image.save(art / f'{name}.avif', quality=quality, speed=1, subsampling='4:4:4')
    image.save(art / f'{name}.webp', quality=quality + 15, method=6)


for path in sorted((here / 'originals').glob('*.webp')):
    name = path.stem
    if name.startswith('knit') and name[4:].isdigit():
        # The middle scarf carries the lettering, so it gets more detail.
        save(name, name, 55 if name == 'knit0' else 50)
        copyfile(path, art / path.name)
    elif name.endswith('-print'):
        save(name, name, 55)
for league, scarf in scarves():
    # Draw these fresh each time. Compressing an already compressed copy blurs the stitches.
    save(scarf, f'scarf-{league}', 50)
    save(scarf, f'scarf-{league}-1240', 40, 1240)
save('dust', 'dust', 30, mode='L')
for width in (96, 440):
    save('leather', f'leather-{width}.webp', 78, width)
save('leather', 'leather-768', 50)

# Plain English characters and the ones in characters.txt. The build stops if a page needs any other.
characters = [*range(0x20, 0x7f), *map(ord, (here / 'characters.txt').read_text().strip())]
for path in sorted((here / 'originals').glob('*.ttf')):
    # Keep the hinting. Without it, text wraps differently on Linux and Windows.
    options = subset.Options(flavor='woff2', layout_features=['*'])
    font = subset.load_font(str(path), options)
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=characters)
    subsetter.subset(font)
    subset.save_font(font, str(here / 'public/fonts' / f'{path.stem}.woff2'), options)
