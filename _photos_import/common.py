"""Shared bits for the photo importers: resize, read EXIF, write one _photos/ file per photo.

Each photo becomes:
  photos/img/YYYY/<slug>.jpg      2048px on the long edge, for the lightbox and photo page
  photos/img/YYYY/<slug>-t.jpg    1000px wide, for the grid
  _photos/YYYY-MM-DD-<slug>.md    front matter + caption
Published JPEGs carry no EXIF, so no GPS leaves your machine. Camera details go in front matter.
"""
import os
import re
from fractions import Fraction

from PIL import Image, ImageOps

LARGE = 2048
THUMB = 1000
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.heic', '.gif', '.tif', '.tiff'}

try:  # HEIC needs pillow-heif; everything else works without it.
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass


def repo_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def existing_slugs(repo):
    d = os.path.join(repo, '_photos')
    if not os.path.isdir(d):
        return set()
    return {re.sub(r'^\d{4}-\d{2}-\d{2}-', '', os.path.splitext(f)[0]) for f in os.listdir(d)}


def _num(v):
    try:
        return float(Fraction(str(v))) if not isinstance(v, (int, float)) else float(v)
    except (ValueError, ZeroDivisionError):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None


def fmt_focal(v):
    n = _num(v)
    return f'{n:g}mm' if n else None


def fmt_aperture(v):
    n = _num(v)
    return f'ƒ/{n:.1f}'.replace('.0', '') if n else None


def fmt_shutter(v):
    n = _num(v)
    if not n:
        return None
    if n >= 1:
        return f'{n:g}s'
    return f'1/{round(1 / n)}s'


def camera_name(make, model):
    make = (make or '').strip().strip('\x00')
    model = (model or '').strip().strip('\x00')
    if not model:
        return make or None
    first = make.split(' ')[0].lower()
    if not make or first in model.lower() or make.lower() in ('apple', 'google'):
        return model
    return f'{make.title() if make.isupper() else make} {model}'


def read_exif(img):
    """Camera details from the file's own EXIF, or {} if it has none."""
    try:
        exif = img.getexif()
    except Exception:
        return {}
    if not exif:
        return {}
    sub = exif.get_ifd(0x8769)
    out = {
        'camera': camera_name(exif.get(0x010F), exif.get(0x0110)),
        'lens': (sub.get(0xA434) or '').strip().strip('\x00') or None,
        'focal': fmt_focal(sub.get(0x920A)),
        'aperture': fmt_aperture(sub.get(0x829D)),
        'shutter': fmt_shutter(sub.get(0x829A)),
        'iso': sub.get(0x8827),
    }
    if isinstance(out['iso'], tuple):
        out['iso'] = out['iso'][0]
    taken = sub.get(0x9003)
    out = {k: v for k, v in out.items() if v}
    if taken:
        out['_taken'] = taken
    return out


def save_images(src_path, repo, year, slug):
    """Write the large and thumbnail JPEGs. Returns (front-matter dict, exif dict)."""
    img = Image.open(src_path)
    exif = read_exif(img)
    img = ImageOps.exif_transpose(img)
    if img.mode not in ('RGB', 'L'):
        img = img.convert('RGB')
    out_dir = os.path.join(repo, 'photos', 'img', str(year))
    os.makedirs(out_dir, exist_ok=True)

    large = img.copy()
    large.thumbnail((LARGE, LARGE), Image.LANCZOS)
    large.save(os.path.join(out_dir, f'{slug}.jpg'), 'JPEG', quality=82, progressive=True)

    thumb = img.copy()
    if thumb.width > THUMB:
        thumb = thumb.resize((THUMB, round(thumb.height * THUMB / thumb.width)), Image.LANCZOS)
    thumb.save(os.path.join(out_dir, f'{slug}-t.jpg'), 'JPEG', quality=78, progressive=True)

    r, g, b = img.convert('RGB').resize((1, 1), Image.BOX).getpixel((0, 0))
    fm = {
        'src': f'/photos/img/{year}/{slug}.jpg',
        'thumb': f'/photos/img/{year}/{slug}-t.jpg',
        'width': large.width,
        'height': large.height,
        'color': f'#{r:02x}{g:02x}{b:02x}',
    }
    return fm, exif


def yaml_str(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ') + '"'


def caption_markdown(text):
    """Plain caption text to Markdown: keep line breaks, stop #hashtags turning into headings."""
    text = (text or '').strip()
    if not text:
        return ''
    lines = []
    for line in text.split('\n'):
        line = line.rstrip()
        if line.startswith('#'):
            line = '\\' + line
        lines.append(line)
    out = '\n'.join(lines)
    out = re.sub(r'(?<!\n)\n(?!\n)', '  \n', out)  # single newline = <br>
    return out + '\n'


def write_doc(repo, date, slug, fm, body):
    d = os.path.join(repo, '_photos')
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f'{date:%Y-%m-%d}-{slug}.md')
    lines = ['---', 'layout: photo', f'date: {date:%Y-%m-%d %H:%M:%S}']
    for k in ('src', 'thumb', 'width', 'height', 'color', 'alt', 'source', 'source_url', 'location'):
        v = fm.get(k)
        if v in (None, ''):
            continue
        lines.append(f'{k}: {v if isinstance(v, int) else yaml_str(v)}')
    exif = {k: v for k, v in (fm.get('exif') or {}).items() if not k.startswith('_') and v}
    if exif:
        lines.append('exif:')
        for k in ('camera', 'lens', 'focal', 'aperture', 'shutter', 'iso'):
            if exif.get(k):
                v = exif[k]
                lines.append(f'  {k}: {v if isinstance(v, int) else yaml_str(v)}')
    if fm.get('tags'):
        lines.append('tags: [' + ', '.join(yaml_str(t) for t in fm['tags']) + ']')
    lines.append('---')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n' + body)
    return path
