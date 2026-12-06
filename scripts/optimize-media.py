#!/usr/bin/env python3
"""Make web-sized copies of the CMS images and videos (one-time job, 6 Dec 2026).

in:  a folder of original files laid out as <bucket>/<path> (the 24 Nov backup)
out: media/<path> (web-sized) + media/map.json {original storage path: new path}
Photos: longest side 2000px, JPEG quality 82 (progressive, sRGB, metadata removed).
Images with real transparency stay PNG (resized, optimised). Videos: H.264, max 1280px wide,
no sound track, CRF 28, fast-start. Anything else is copied unchanged.
"""
import json, os, subprocess, sys
from PIL import Image, ImageOps
src, out = sys.argv[1], sys.argv[2]
MAX = 2000
mapping, report = {}, []
for root, _, files in os.walk(src):
    for fn in sorted(files):
        full = os.path.join(root, fn)
        rel = os.path.relpath(full, src)            # cms-images/site/x.png
        bucket, _, path = rel.partition('/')
        if bucket != 'cms-images' or not path:
            continue
        base, ext = os.path.splitext(path)
        ext = ext.lower()
        before = os.path.getsize(full)
        try:
            if ext in ('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.bmp', '.heic'):
                im = Image.open(full)
                im = ImageOps.exif_transpose(im)
                alpha = im.mode in ('RGBA', 'LA', 'PA') or (im.mode == 'P' and 'transparency' in im.info)
                if alpha:
                    rgba = im.convert('RGBA')
                    alpha = rgba.getchannel('A').getextrema()[0] < 250   # only if transparency is really used
                    im = rgba
                im.thumbnail((MAX, MAX), Image.LANCZOS)
                if alpha:
                    new = base + '.png'
                    dst = os.path.join(out, new); os.makedirs(os.path.dirname(dst), exist_ok=True)
                    im.save(dst, 'PNG', optimize=True)
                else:
                    new = base + '.jpg'
                    dst = os.path.join(out, new); os.makedirs(os.path.dirname(dst), exist_ok=True)
                    im.convert('RGB').save(dst, 'JPEG', quality=82, optimize=True, progressive=True)
            elif ext in ('.mp4', '.mov', '.webm', '.m4v'):
                new = base + '.mp4'
                dst = os.path.join(out, new); os.makedirs(os.path.dirname(dst), exist_ok=True)
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', full, '-vf', "scale='min(1280,iw)':-2",
                                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', '-pix_fmt', 'yuv420p',
                                '-an', '-movflags', '+faststart', dst], check=True)
                if os.path.getsize(dst) >= before:      # never make a file bigger
                    subprocess.run(['cp', full, dst], check=True)
            else:
                new = path
                dst = os.path.join(out, new); os.makedirs(os.path.dirname(dst), exist_ok=True)
                subprocess.run(['cp', full, dst], check=True)
        except Exception as e:
            print('FAILED', path, e); new = path
            dst = os.path.join(out, new); os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run(['cp', full, dst], check=True)
        after = os.path.getsize(dst)
        mapping[path] = new
        report.append((before, after, path, new))
json.dump(mapping, open(os.path.join(out, 'map.json'), 'w'), indent=1, sort_keys=True)
tb = sum(r[0] for r in report); ta = sum(r[1] for r in report)
print(f'files={len(report)} before={tb/1048576:.1f}MB after={ta/1048576:.1f}MB')
for b, a, p, n in sorted(report, reverse=True)[:15]:
    print(f'{b/1048576:7.1f}MB -> {a/1048576:6.2f}MB  {p}')
