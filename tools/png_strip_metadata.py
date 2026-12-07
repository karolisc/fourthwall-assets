#!/usr/bin/env python3
"""Byte-level PNG metadata stripper: drops tEXt/iTXt/zTXt/eXIf chunks, keeps every
other chunk (IHDR, IDAT, PLTE, tRNS, gAMA, pHYs, sRGB, iCCP...) byte-identical.

Because IDAT bytes are copied verbatim, the decoded pixels are guaranteed
identical - no re-encode, no recompression, no colour-management change.

Only capture-named PNGs are touched by default. The captures share
assets/build_guide_support/ with the project's own PNGs (sample.png, ratings.png,
rating-frame.png) and those keep their bytes: build-guide.html links them by
name. Pass --all-pngs to strip text chunks out of non-capture PNGs as well.

usage: png_strip_metadata.py <dir> [--dry-run] [--all-pngs] [--keep-chunk NAME]...
"""
import os, re, sys, hashlib, zlib

CAPTURE_SCHEMA = re.compile(r'^\d+x\d+ \d+x\d+ ui\d{3}(-[a-z])?\.png$')

META = {b'tEXt', b'iTXt', b'zTXt', b'eXIf'}

def chunks(data):
    i = 8
    while i < len(data):
        ln = int.from_bytes(data[i:i+4], 'big')
        typ = data[i+4:i+8]
        body = data[i+8:i+8+ln]
        crc = data[i+8+ln:i+12+ln]
        yield typ, body, crc, i
        i += 12 + ln

def pixels_hash(path):
    from PIL import Image
    im = Image.open(path)
    return hashlib.sha256(im.tobytes()).hexdigest(), im.size, im.mode

def main():
    d = sys.argv[1]
    dry = '--dry-run' in sys.argv
    keep = set()
    if '--keep-chunk' in sys.argv:
        keep = {k.encode() for k in sys.argv[sys.argv.index('--keep-chunk') + 1:]}
    for f in sorted(os.listdir(d)):
        if not f.lower().endswith('.png'):
            continue
        if '--all-pngs' not in sys.argv and not CAPTURE_SCHEMA.match(f):
            print(f'skip {f}: not a capture name (project asset, left byte-identical). '
                  f'--all-pngs overrides this.')
            continue
        p = os.path.join(d, f)
        data = open(p, 'rb').read()
        before_hash, size, mode = pixels_hash(p)
        removed = []
        out = bytearray(data[:8])
        for typ, body, crc, off in chunks(data):
            if typ in META and typ not in keep:
                kw = body.split(b'\x00', 1)
                val = kw[1][:60].decode('utf-8', 'replace') if len(kw) > 1 else ''
                removed.append((typ.decode(), kw[0].decode('utf-8', 'replace'), val))
                continue
            out += data[off:off + 12 + len(body)]
        after_hash, size2, mode2 = None, None, None
        if dry:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(bytes(out)))
            after_hash, size2, mode2 = hashlib.sha256(im.tobytes()).hexdigest(), im.size, im.mode
        else:
            open(p, 'wb').write(bytes(out))
            after_hash, size2, mode2 = pixels_hash(p)
        same = (after_hash == before_hash) and (size == size2) and (mode == mode2)
        print(f'{"[dry] " if dry else ""}{f}')
        for t, k, v in removed:
            print(f'   removed {t}: {k} = {v!r}')
        if not removed:
            print('   no metadata chunks found')
        print(f'   pixels {after_hash[:16]} identical={same}  size {size[0]}x{size[1]} mode {mode} '
              f'bytes {len(data)} -> {len(out)} (-{len(data)-len(out)})')
        if not same:
            raise SystemExit(f'ABORT: {f} pixel/geometry mismatch after strip')

if __name__ == '__main__':
    main()
