"""Pack the landing page into one portable, dependency-free HTML file."""

from base64 import b64encode
from pathlib import Path
import re
import sys

WEB = Path(__file__).parent / "web"


def read(name):
    return (WEB / name).read_text(encoding="utf-8")


def export(output):
    page = read("landing.html").replace(
        '<html lang="en">', '<html lang="en" data-preview>'
    )
    css = read("landing.css")
    page = re.sub(
        r'<link\s+rel="stylesheet"\s+href="/static/landing.css"\s*/?>',
        lambda _: "<style>\n" + css + "\n</style>",
        page,
    )
    for name, mime in [
        ("jakarta.woff2", "font/woff2"),
        ("logo.svg", "image/svg+xml"),
        ("knot.webp", "image/webp"),
    ]:
        data = b64encode((WEB / name).read_bytes()).decode("ascii")
        page = page.replace("/static/" + name, f"data:{mime};base64,{data}")
    for name in ("three.min.js", "sculpture.js", "landing.js"):
        script = read(name).replace("</script", "<\\/script")
        page = page.replace(
            f'<script src="/static/{name}" defer></script>',
            f"<script>\n{script}\n</script>",
        )
    if "/static/" in page:
        raise ValueError("Unresolved local dependency.")
    notices = read("THIRD-PARTY.txt")
    output.write_text(
        page.replace("</body>", f"<!--\n{notices}\n-->\n</body>"), encoding="utf-8"
    )
    print("Wrote", output)


if __name__ == "__main__":
    export(Path(sys.argv[1] if len(sys.argv) > 1 else "UniCircle-3D.html"))
