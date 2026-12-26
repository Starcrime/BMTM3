"""Baca angka rupiah dari Sheet/CSV dengan format apa pun. Tanpa ketergantungan Django.

Contoh yang terbaca sebagai 2000000: "2.000.000", "2,000,000", "Rp 2.000.000,00",
"2,000,000.00", "Rp2.000.000,-", "2000000".
Aturan: jika ada dua jenis pemisah, yang terakhir dianggap desimal bila diikuti 1-2 digit.
Jika hanya satu jenis: muncul berulang atau diikuti tepat 3 digit = pemisah ribuan, selain itu desimal.
Pecahan dibuang karena rupiah dihitung bulat.
"""
import re
from decimal import Decimal


def parse_money(value):
    s = re.sub(r"[^\d.,]", "", str(value or "")).strip(".,")
    if not s:
        return Decimal(0)
    has_dot, has_comma = "." in s, "," in s
    if has_dot and has_comma:
        last = max(s.rfind("."), s.rfind(","))
        head, frac = s[:last], s[last + 1:]
        digits = head if len(frac) <= 2 else s
    elif has_dot or has_comma:
        parts = s.split("." if has_dot else ",")
        digits = s if (len(parts) > 2 or len(parts[1]) == 3) else parts[0]
    else:
        digits = s
    return Decimal(re.sub(r"\D", "", digits) or 0)
