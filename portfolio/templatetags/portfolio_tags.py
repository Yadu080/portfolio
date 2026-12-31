import re
from pathlib import Path

import markdown as md
from django import template
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

register = template.Library()

_EM = re.compile(r"\*(.+?)\*")


@register.filter
def accent(value: str):
    """Escape text, then turn *words* into <em> (rendered as italic serif)."""
    escaped = conditional_escape(value or "")
    return mark_safe(_EM.sub(r"<em>\1</em>", escaped))


@register.filter
def linked(value: str, url: str):
    """Escape text, then link *words* to `url` (or leave them plain without one)."""
    escaped = conditional_escape(value or "")
    link = f'<a href="{conditional_escape(url)}" target="_blank" rel="noopener">\\1</a>' if url else r"\1"
    return mark_safe(_EM.sub(link, escaped))


@register.filter
def markdown(value: str):
    # Content is authored by the site owner in the admin; raw HTML is escaped.
    html = md.markdown(
        conditional_escape(value or ""),
        extensions=["extra", "sane_lists", "smarty"],
    )
    return mark_safe(html)


@register.filter
def sections(value: str):
    """Split a case study on its '## ' headings: [{'title', 'body'}]. Text before the first heading is skipped."""
    parts = re.split(r"^##\s+(.+)$", value or "", flags=re.M)
    return [{"title": t.strip(), "body": b.strip()} for t, b in zip(parts[1::2], parts[2::2])]


@register.filter
def breakable(name: str):
    """Let long_repository-names wrap after their separators instead of mid-word."""
    return mark_safe(re.sub(r"([_-])", r"\1<wbr>", conditional_escape(name)))


@register.filter
def isoday(value: str):
    """'2026-12-28T13:22:04+00:00' -> date, for GitHub timestamps kept as text."""
    from django.utils.dateparse import parse_datetime

    return parse_datetime(value) if value else None


@register.simple_tag
def tone(project):
    """Inline custom properties for a project's colour field (see portfolio/tone.py)."""
    from portfolio.tone import of

    t = of(project)
    return mark_safe(f'data-tone="{t["kind"]}" style="--panel:{t["bg"]};--ink:{t["ink"]};--mute:{t["mute"]};--len:{max(8, len(project.title))}"')


@register.simple_tag
def aspect(field):
    """'width/height' of an image so the browser can reserve its space."""
    try:
        return f"{field.width}/{field.height}"
    except (OSError, ValueError):
        return "16/10"


@register.filter
def pad2(value):
    try:
        return f"{int(value):02d}"
    except (TypeError, ValueError):
        return value


@register.filter
def words(value: str):
    """Split a string into words for per-word reveal animations."""
    return (value or "").split()


def _resized(field, width):
    """URL of a WebP copy of `field` at `width` px (made once under media/resized/), or None if not smaller."""
    from django.core.files.storage import default_storage
    from PIL import Image

    src = Path(field.path)
    with Image.open(src) as im:
        if width >= im.width:
            return None
        rel = Path("resized") / Path(field.name).parent / f"{src.stem}-{width}w.webp"
        dst = Path(default_storage.path(str(rel)))
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            dst.parent.mkdir(parents=True, exist_ok=True)
            im.convert("RGB").resize((width, round(im.height * width / im.width)), Image.LANCZOS).save(
                dst, "WEBP", quality=80, method=6
            )
    return default_storage.url(str(rel))


@register.filter
def thumb(field, width=800):
    """One smaller copy of an image, e.g. for hover previews; falls back to the original."""
    if not field:
        return ""
    try:
        return _resized(field, int(width)) or field.url
    except (OSError, ValueError):
        return field.url


@register.filter
def srcset(field, widths="640,1200"):
    """srcset for an ImageField: smaller WebP copies made once under media/resized/, plus the original."""
    from PIL import Image

    if not field:
        return ""
    try:
        with Image.open(field.path) as im:
            full = im.width
        entries = [
            f"{url} {w}w"
            for w in sorted(int(x) for x in str(widths).split(","))
            if (url := _resized(field, w))
        ]
    except (OSError, ValueError):
        return ""
    entries.append(f"{field.url} {full}w")
    return ", ".join(entries)
