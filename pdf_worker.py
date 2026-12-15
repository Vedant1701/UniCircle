"""Run outside the web process. Only image-only copies reach readers."""

import io, sys

if sys.platform.startswith("linux"):
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
import pypdfium2 as pdf
from PIL import Image

raw = sys.stdin.buffer.read()
if not raw.startswith(b"%PDF-"):
    sys.exit(1)
doc = pdf.PdfDocument(raw)
if not 1 <= len(doc) <= 30:
    sys.exit(1)
images = []
for page in doc:
    w, h = page.get_size()
    if min(w, h) < 10 or max(w, h) > 5000:
        sys.exit(1)
    images.append(page.render(scale=min(2, 1500 / max(w, h))).to_pil().convert("RGB"))
buf = io.BytesIO()
images[0].save(
    buf,
    format="PDF",
    save_all=True,
    append_images=images[1:],
    resolution=144,
    quality=80,
)
if buf.tell() > 12000000:
    sys.exit(1)
sys.stdout.buffer.write(buf.getvalue())
