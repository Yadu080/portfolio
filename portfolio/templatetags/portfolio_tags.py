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
def markdown(value: str):
    # Content is authored by the site owner in the admin; raw HTML is escaped.
    html = md.markdown(
        conditional_escape(value or ""),
        extensions=["extra", "sane_lists", "smarty"],
    )
    return mark_safe(html)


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


@register.filter
def srcset(field, widths="640,1200"):
    """srcset for an ImageField: smaller WebP copies made once under media/resized/, plus the original."""
    from django.core.files.storage import default_storage
    from PIL import Image

    if not field:
        return ""
    try:
        src = Path(field.path)
        with Image.open(src) as im:
            full = im.width
            entries = []
            for w in sorted(int(x) for x in str(widths).split(",")):
                if w >= full:
                    continue
                rel = Path("resized") / Path(field.name).parent / f"{src.stem}-{w}w.webp"
                dst = Path(default_storage.path(str(rel)))
                if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    im.convert("RGB").resize((w, round(im.height * w / full)), Image.LANCZOS).save(dst, "WEBP", quality=80, method=6)
                entries.append(f"{default_storage.url(str(rel))} {w}w")
    except (OSError, ValueError):
        return ""
    entries.append(f"{field.url} {full}w")
    return ", ".join(entries)
