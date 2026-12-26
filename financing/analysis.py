"""Analisa kelayakan angsuran: CR (Cash Ratio), DR (Disposable Ratio), dan RF. Rumus ada di file ini saja.

Angsuran = (pokok + pokok x margin% x tenor/12) / tenor, dibulatkan ke atas ke rupiah.
CR : batas angsuran = CR% x pendapatan per bulan.
DR : batas angsuran = DR% x (pendapatan - pengeluaran) per bulan. Pengeluaran sudah termasuk cicilan tempat lain.
Angsuran di bawah atau sama dengan batas = layak; di atas batas = tidak layak.
Kebijakan menggabungkan CR dan DR (RatioPolicy.eligibility_rule) menentukan kesimpulan akhir.
RF : pokok / pendapatan per tahun, dasar butir Capacity d di MRBH05b (skor 4/3/2/1 dari batas rf_t1..3).
"""
from decimal import ROUND_CEILING, Decimal

from .models import RatioPolicy

Q = Decimal("0.1")
LOW = {4: "Sangat baik", 3: "Baik", 2: "Perlu perhatian", 1: "Melebihi batas"}
RULE_LABELS = dict(RatioPolicy.RULES)


def score_low(value, t1, t2, t3):
    if value is None:
        return None
    return 4 if value <= t1 else 3 if value <= t2 else 2 if value <= t3 else 1


def installment(pokok, months, margin_percent):
    if not months:
        return Decimal(0)
    total = pokok + pokok * margin_percent / 100 * Decimal(months) / 12
    return (total / months).to_integral_value(rounding=ROUND_CEILING)


def _status(ok):
    return "Layak" if ok else "Tidak layak"


def verdict(rule, cr_ok, dr_ok):
    """Kesimpulan akhir menurut kebijakan. None = tidak dapat disimpulkan."""
    if rule == "INFO" or cr_ok is None or dr_ok is None:
        return None
    return {"BOTH": cr_ok and dr_ok, "ANY": cr_ok or dr_ok, "CR": cr_ok, "DR": dr_ok}[rule]


def report(app, policy=None):
    p = policy or RatioPolicy.for_type(app.financing_type)
    income, expense, pokok = app.total_income, app.total_expense, app.financing_amount
    disposable = income - expense
    ang = installment(pokok, app.tenor_months, p.margin_percent)

    cr_limit = (income * p.cr_percent / 100).to_integral_value() if income > 0 else None
    cr_used = (ang / income * 100).quantize(Q) if income > 0 else None
    cr_ok = None if cr_limit is None else ang <= cr_limit

    if income > 0:
        dr_limit = (max(disposable, Decimal(0)) * p.dr_percent / 100).to_integral_value()
        dr_used = (ang / disposable * 100).quantize(Q) if disposable > 0 else None
        dr_ok = ang <= dr_limit and disposable > 0
    else:
        dr_limit = dr_used = dr_ok = None

    ok = verdict(p.eligibility_rule, cr_ok, dr_ok)
    if p.eligibility_rule == "INFO":
        verdict_label = "Tanpa kesimpulan (kebijakan belum ditetapkan)"
    elif ok is None:
        verdict_label = "Tidak dapat disimpulkan (pendapatan belum diisi)"
    else:
        verdict_label = _status(ok)

    rf = (pokok / (income * 12) * 100).quantize(Q) if income > 0 else None
    rf_s = score_low(rf, p.rf_t1, p.rf_t2, p.rf_t3)

    return {"policy": p, "income": income, "expense": expense, "disposable": disposable, "pokok": pokok,
            "margin": p.margin_percent, "installment": ang,
            "cr_limit": cr_limit, "cr_used": cr_used, "cr_ok": cr_ok,
            "cr_label": "Pendapatan belum diisi" if cr_ok is None else _status(cr_ok),
            "dr_limit": dr_limit, "dr_used": dr_used, "dr_ok": dr_ok,
            "dr_label": "Pendapatan belum diisi" if dr_ok is None else _status(dr_ok),
            "verdict": ok, "verdict_label": verdict_label, "rule_label": RULE_LABELS[p.eligibility_rule],
            "rf": rf, "rf_score": rf_s, "rf_label": LOW.get(rf_s, "Pendapatan belum diisi")}
