# Artwork sources and licences

Both source photographs are stored in `_src/` so builds never fetch artwork. Their halftoned
outputs (`assets/bust.png`, `assets/emblem.png`) are committed alongside them.

| Use | Source file | Original |
| --- | --- | --- |
| Hero bust | `_src/napoleon-source.jpg` | Antoine-Denis Chaudet, *Buste van Napoleon Bonaparte*, Museum voor Schone Kunsten Gent. Photo: Dominique Provost / Art in Flanders. 1512×2000. Public domain. https://commons.wikimedia.org/wiki/File:Buste_van_Napoleon_Bonaparte_-_Antoine-Denis_Chaudet_-_Museum_voor_Schone_Kunsten_Gent_-_1.jpg · https://artinflanders.be/en/artwork/0020539002 |
| Fastfetch emblem | `_src/emblem-source.jpg` | Antonio Canova, *Bust of Napoleon I of France* (after 1802), Fürstlich Fürstenbergische Sammlungen Donaueschingen. 1635×2626. Public domain. https://commons.wikimedia.org/wiki/File:Bust_Napoleon_I_of_France.jpg |

The hero backdrop was removed with an adaptive luminance flood-fill (`_src/artwork.py`), then
both plates were halftoned to silver monochrome dot screens. Run `python _src/artwork.py` to
regenerate `_src/napoleon-src.jpg`, `assets/bust.png` (900×1320) and `assets/emblem.png`
(420×562). The daily build does not run this step; it uses the committed plates.

The panel architecture, fonts and visual system are adapted from
[github.com/rjdotdev/rjdotdev](https://github.com/rjdotdev/rjdotdev). Vendored fonts in
`_src/fonts/` retain their original OFL licence files (Source Serif Pro, IBM Plex Mono,
Fraunces, Noto Serif CJK JP).
