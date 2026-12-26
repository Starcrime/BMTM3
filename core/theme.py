"""Pengolah warna tema. Tanpa ketergantungan Django."""
import re

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DEFAULT = "#0f4c45"


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in rgb)


def darken(h, f=0.78):
    return _hex([c * f for c in _rgb(h)])


def tint(h, a=0.88):
    return _hex([c + (255 - c) * a for c in _rgb(h)])


def luminance(h):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def is_valid_brand(h):
    """Hex 6 digit dan cukup gelap agar teks putih di atasnya terbaca."""
    return bool(h and HEX.match(h)) and luminance(h) <= 0.25


def palette(h):
    h = h if is_valid_brand(h) else DEFAULT
    return {"primary": h, "dark": darken(h), "soft": tint(h)}
