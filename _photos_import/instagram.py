#!/usr/bin/env python3
"""Import an Instagram "Download your information" export (JSON format) into /photos.

    python3 _photos_import/instagram.py ~/Downloads/instagram-thoughtwax-2026-12-22

Point it at the unzipped export folder (or the .zip). Every photo in every post becomes a
photo marked "Originally posted to Instagram". Carousels become one photo per slide, each
with the post's caption. Videos are skipped. Running it again skips photos already imported.
"""
import argparse
import glob
import json
import os
import sys
import tempfile
import zipfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def fix_text(s):
    # Instagram's export writes UTF-8 bytes as \u00xx escapes ("cafÃ©"), so undo that.
    if not s:
        return ''
    try:
        return s.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def exif_from_export(media):
    """Newer exports carry camera info in media_metadata; it never has a place name."""
    meta = (media.get('media_metadata') or {}).get('photo_metadata') or {}
    data = {}
    for row in meta.get('exif_data') or []:
        data.update(row)
    out = {
        'camera': common.camera_name(data.get('device_make'), data.get('device_model')),  # device_id is an opaque id, not a name
        'lens': data.get('lens_model'),
        'focal': common.fmt_focal(data.get('focal_length')),
        'aperture': common.fmt_aperture(data.get('aperture')),
        'shutter': common.fmt_shutter(data.get('shutter_speed')),
        'iso': data.get('iso'),
    }
    return {k: v for k, v in out.items() if v}


def posts(root):
    files = sorted(glob.glob(os.path.join(root, '**', 'posts_*.json'), recursive=True))
    if not files:
        sys.exit(f'No posts_*.json under {root}. Is this an Instagram export in JSON format?')
    for f in files:
        with open(f, encoding='utf-8') as fh:
            data = json.load(fh)
        for post in data if isinstance(data, list) else data.get('ig_posts', []):
            yield post


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('export', help='unzipped Instagram export folder, or the .zip')
    ap.add_argument('--profile', default='https://www.instagram.com/thoughtwax/', help='where "Originally posted to Instagram" links')
    ap.add_argument('--repo', default=common.repo_root())
    ap.add_argument('--limit', type=int, help='stop after this many photos (for a trial run)')
    args = ap.parse_args()

    root = args.export
    if root.endswith('.zip'):
        tmp = tempfile.mkdtemp(prefix='ig-')
        zipfile.ZipFile(root).extractall(tmp)
        root = tmp

    have = common.existing_slugs(args.repo)
    added = skipped = videos = 0
    for post in posts(root):
        media = post.get('media') or []
        caption = fix_text(post.get('title') or (media[0].get('title') if len(media) == 1 else ''))
        stamp = post.get('creation_timestamp') or (media[0].get('creation_timestamp') if media else None)
        for n, m in enumerate(media):
            uri = m.get('uri', '')
            if os.path.splitext(uri)[1].lower() not in common.IMAGE_EXTS:
                videos += 1
                continue
            path = os.path.join(root, uri)
            if not os.path.exists(path):
                print('missing', uri, file=sys.stderr)
                continue
            ts = m.get('creation_timestamp') or stamp
            date = datetime.fromtimestamp(ts)
            stem = os.path.splitext(os.path.basename(uri))[0].split('_')[0]
            slug = f'ig-{stem}'
            if slug in have:
                skipped += 1
                continue
            fm, exif = common.save_images(path, args.repo, date.year, slug)
            fm.update(source='instagram', source_url=args.profile, exif=exif or exif_from_export(m))
            common.write_doc(args.repo, date, slug, fm, common.caption_markdown(caption))
            have.add(slug)
            added += 1
            print(f'{date:%Y-%m-%d} {slug}')
            if args.limit and added >= args.limit:
                break
        if args.limit and added >= args.limit:
            break
    print(f'\nAdded {added} photos, skipped {skipped} already imported, left out {videos} videos.')


if __name__ == '__main__':
    main()
