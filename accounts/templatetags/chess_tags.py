from django import template
from django.utils.safestring import mark_safe

from accounts.countries import get_country_flag_url, get_country_name

register = template.Library()


@register.simple_tag
def country_flag(code: str, size: str = "md"):
    """Renders a crisp country flag image with an offline ISO badge fallback."""
    c = (code or "UN").upper()
    name = get_country_name(c)
    url = get_country_flag_url(c)
    dims = {
        "sm": (18, 13),
        "md": (22, 16),
        "lg": (28, 21),
    }.get(size, (22, 16))
    w, h = dims
    if not url:
        return mark_safe(
            f'<span class="flag-fallback flag-{size}" title="{name}">{c}</span>'
        )
    return mark_safe(
        f'<span class="flag-wrap flag-{size}" title="{name}">'
        f'<img src="{url}" alt="{c}" width="{w}" height="{h}" loading="lazy" '
        f'onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'inline-flex\';" />'
        f'<span class="flag-fallback flag-{size}" style="display:none;">{c}</span>'
        f'</span>'
    )


@register.simple_tag
def country_logo(code: str, size: str = "md", show_name: bool = False):
    """Renders a branded country logo pill: crisp flag emblem + ISO code (+ optional country name)."""
    c = (code or "UN").upper()
    name = get_country_name(c)
    url = get_country_flag_url(c)
    dims = {
        "sm": (18, 13),
        "md": (22, 16),
        "lg": (28, 21),
    }.get(size, (22, 16))
    w, h = dims
    img_html = (
        f'<img src="{url}" alt="{name}" width="{w}" height="{h}" loading="lazy" '
        f'onerror="this.style.display=\'none\';" />'
        if url
        else ""
    )
    label_html = (
        f'<span class="cl-name">{name}</span><span class="cl-code">{c}</span>'
        if show_name
        else f'<span class="cl-code">{c}</span>'
    )
    return mark_safe(
        f'<span class="country-logo country-logo-{size}" title="{name} ({c})">'
        f'<span class="cl-flag">{img_html}</span>'
        f'{label_html}'
        f'</span>'
    )


@register.filter
def country_label(code: str):
    return get_country_name(code)


@register.filter
def format_clock(seconds):
    try:
        secs = max(0, float(seconds))
    except (TypeError, ValueError):
        return "--:--"
    total = int(secs)
    if secs < 10 and secs > 0:
        tenths = int((secs - total) * 10)
        return f"0:0{total}.{tenths}"
    mins, s = divmod(total, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{s:02d}"
    return f"{mins}:{s:02d}"


@register.filter
def signed_int(val):
    try:
        n = int(val)
    except (TypeError, ValueError):
        return "0"
    if n > 0:
        return f"+{n}"
    return str(n)


@register.filter
def time_control_badge(game):
    sec = getattr(game, "time_control_seconds", 0)
    inc = getattr(game, "increment_seconds", 0)
    if not sec:
        return "Unlimited"
    mins = sec // 60
    if sec < 60:
        base = f"{sec}s"
    else:
        base = f"{mins}"
    return f"{base}+{inc}" if inc else f"{base} min"
