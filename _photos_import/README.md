# Photo importers

Each photo on /photos is a file in `_photos/` plus two JPEGs in `photos/img/YYYY/`.
These scripts make them from the platforms' own data exports. They need Python 3 and Pillow
(`pip3 install pillow`, and `pillow-heif` for HEIC files).

    python3 _photos_import/instagram.py path/to/instagram-export     # folder or .zip
    python3 _photos_import/flickr.py    path/to/flickr-export-folder # all the zips Flickr sent

Add `--limit 10` for a trial run. Running again skips photos already imported, so a later export
only adds what's new. Delete a photo by deleting its `_photos/` file and its two JPEGs.

- Instagram: Accounts Centre → Download your information → Content, format JSON, quality High.
  The export has no link to each post, so photos link to the profile (`--profile` to change it).
  Carousels become one photo per slide. Videos are left out.
- Flickr: Settings → Your Flickr data → Request my Flickr data. Only public photos come in unless
  you pass `--include-private`. Each links to its Flickr page. Titles that are just camera file
  names (IMG_1234) are dropped.

Published JPEGs have their EXIF stripped (no GPS); camera, lens and settings go in front matter.

## Adding a photo by hand

    ---
    layout: photo
    date: 2026-12-22 14:05:00
    src: /photos/img/2026/harbour.jpg
    thumb: /photos/img/2026/harbour-t.jpg   # optional, 1000px wide
    width: 2048
    height: 1365
    alt: Boats in Dún Laoghaire harbour
    exif: { camera: Fujifilm X100V, focal: 23mm, aperture: ƒ/4, shutter: 1/500s, iso: 160 }
    ---
    Optional caption, in Markdown.

Leave out `source` and it counts as posted here.
