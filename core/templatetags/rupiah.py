from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def rupiah(value):
    """2000000 -> 'Rp 2.000.000', apa pun bahasa browser (tidak bergantung locale)."""
    try:
        n = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return "-"
    sign = "-" if n < 0 else ""
    return f"{sign}Rp {int(round(abs(n))):,}".replace(",", ".")
