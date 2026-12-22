#!/usr/bin/env python3
"""Import a Flickr data export ("Your Flickr data" in account settings) into /photos.

    python3 _photos_import/flickr.py ~/Downloads/flickr-export

Put all the zips Flickr sends in one folder (the account zip with photo_<id>.json files and the
data-download-*.zip files with the originals), unzipped or not. Only public photos come in
unless you pass --include-private. Each links back to its Flickr page. Videos are skipped.
"""
import argparse
import glob
import html
import json
import os
import re
import sys
import tempfile
import zipfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

CAMERA_FILENAME = re.compile(r'^(img|dsc|dscf|dscn|dsc_|_mg|p\d|pict|imag|photo|image)[\s_-]?\d+', re.I)


def unzip_all(folder):
    zips = glob.glob(os.path.join(folder, '*.zip'))
    if not zips:
        return folder
    tmp = tempfile.mkdtemp(prefix='flickr-')
    for z in zips:
        zipfile.ZipFile(z).extractall(tmp)
    for item in os.listdir(folder):  # anything already unzipped too
        if not item.endswith('.zip'):
            os.symlink(os.path.join(folder, item), os.path.join(tmp, item))
    return tmp


def index_files(root):
    """photo id -> image file path, from names like 'sunset_5104238293_o.jpg'."""
    by_id = {}
    for path in glob.glob(os.path.join(root, '**', '*'), recursive=True):
        ext = os.path.splitext(path)[1].lower()
        if ext not in common.IMAGE_EXTS:
            continue
        for token in re.findall(r'(?:^|_)(\d{6,})(?=_|$)', os.path.splitext(os.path.basename(path))[0]):
            by_id.setdefault(token, path)
    return by_id


def caption(meta, image_path):
    title = html.unescape(meta.get('name') or '').strip()
    stem = os.path.splitext(os.path.basename(image_path))[0]
    if CAMERA_FILENAME.match(title) or title.lower() in stem.lower():
        title = ''
    desc = html.unescape(meta.get('description') or '').strip()
    parts = []
    if title:
        parts.append(common.caption_markdown(title).strip())
    if desc:
        parts.append(desc if '<' in desc else common.caption_markdown(desc).strip())
    return ('\n\n'.join(parts) + '\n') if parts else ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('export', help='folder holding the Flickr export zips (or their unzipped contents)')
    ap.add_argument('--include-private', action='store_true', help='also import photos that were private or friends/family only')
    ap.add_argument('--repo', default=common.repo_root())
    ap.add_argument('--limit', type=int, help='stop after this many photos (for a trial run)')
    args = ap.parse_args()

    root = unzip_all(args.export)
    metas = glob.glob(os.path.join(root, '**', 'photo_*.json'), recursive=True)
    if not metas:
        sys.exit(f'No photo_<id>.json files under {args.export}. Is the account zip there?')
    files = index_files(root)
    have = common.existing_slugs(args.repo)

    added = skipped = private = missing = crossposts = 0
    for mpath in sorted(metas):
        with open(mpath, encoding='utf-8') as fh:
            meta = json.load(fh)
        pid = str(meta.get('id') or re.search(r'photo_(\d+)', mpath).group(1))
        slug = f'flickr-{pid}'
        if slug in have:
            skipped += 1
            continue
        if (meta.get('privacy') or 'public') != 'public' and not args.include_private:
            private += 1
            continue
        tags = {(t.get('tag') or '').lower() for t in meta.get('tags') or []}
        if 'ifttt' in tags or 'via instagram' in (meta.get('description') or '').lower():
            crossposts += 1  # copies of Instagram posts, which come in from the Instagram export
            continue
        img = files.get(pid)
        if not img:
            missing += 1  # usually a video, or a data zip that isn't in the folder
            continue
        when = meta.get('date_taken') or meta.get('date_imported')
        try:
            date = datetime.strptime(when[:19], '%Y-%m-%d %H:%M:%S')
        except (TypeError, ValueError):
            date = datetime.fromtimestamp(int(meta.get('date_imported') or 0))
        fm, exif = common.save_images(img, args.repo, date.year, slug)
        fm.update(source='flickr', source_url=meta.get('photopage'), exif=exif,
                  tags=[t.get('tag') for t in meta.get('tags') or [] if t.get('tag')][:20])
        common.write_doc(args.repo, date, slug, fm, caption(meta, img))
        have.add(slug)
        added += 1
        print(f'{date:%Y-%m-%d} {slug}')
        if args.limit and added >= args.limit:
            break
    print(f'\nAdded {added} photos. Skipped {skipped} already imported, {private} not public, {crossposts} Instagram cross-posts, '
          f'{missing} with no image file (videos, or a data zip not in the folder).')


if __name__ == '__main__':
    main()
