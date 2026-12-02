"""Bounded image decoding and atomic publication of JPEG derivatives."""
import io
import os
import tempfile
from PIL import Image, ImageOps
from limits import MAX_IMAGE_PIXELS, MAX_UPLOAD_IMAGE_BYTES


def jpeg(stream, size, quality, max_bytes=MAX_UPLOAD_IMAGE_BYTES):
    raw = stream.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError('Imagen demasiado grande')
    with Image.open(io.BytesIO(raw)) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise ValueError('Imagen demasiado grande')
        image = ImageOps.exif_transpose(image)
        image.thumbnail(size)
        rgb = image.convert('RGB')
        # Do not copy EXIF, ICC or other source metadata.
        clean = Image.new('RGB', rgb.size)
        clean.paste(rgb)
        out = io.BytesIO()
        # Bound stored size independently of input size, including noisy photos.
        while True:
            for q in range(min(85, quality), 44, -10):
                out.seek(0); out.truncate()
                clean.save(out, format='JPEG', quality=q, optimize=True)
                if out.tell() <= 500 * 1024:
                    return out.getvalue()
            if out.tell() <= 1024 * 1024:
                return out.getvalue()
            clean.thumbnail((max(1, int(clean.width * .75)), max(1, int(clean.height * .75))))


def atomic_write(path, data):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.photo-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
