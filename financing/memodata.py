"""Baris data dan kolom tanda tangan untuk cetak memo usulan; dikonfigurasi Admin per jenis pembiayaan."""
from django.utils import timezone

from . import analysis
from .models import MemoField, SignatureColumn, rp


def memo_rows(app, memo=None, scoring=None):
    rep = analysis.report(app)
    ao = ""
    if memo and memo.get("entry") is not None and memo["entry"].filled_by:
        u = memo["entry"].filled_by
        ao = u.get_full_name() or u.username
    cr_lim = rp(rep["cr_limit"]) if rep["cr_limit"] is not None else "-"
    dr_lim = rp(rep["dr_limit"]) if rep["dr_limit"] is not None else "-"
    values = {
        MemoField.Source.NUMBER: dict(value=app.number),
        MemoField.Source.DATE: dict(value=timezone.localtime().strftime("%d %B %Y")),
        MemoField.Source.APPLICANT: dict(value=app.applicant_name),
        MemoField.Source.NIK_MEMBER: dict(value=f"{app.nik or '-'} / {app.member.member_no if app.member_id else '-'}"),
        MemoField.Source.ADDRESS: dict(value=app.address),
        MemoField.Source.ITEM: dict(value=f"{app.item_name} {app.item_type}".strip()),
        MemoField.Source.PRICE_DP: dict(value=f"{rp(app.item_price)} / {rp(app.down_payment)}"),
        MemoField.Source.POKOK_TENOR: dict(value=f"{rp(app.financing_amount)} · tenor {app.tenor_months} bulan"),
        MemoField.Source.INSTALLMENT: dict(value=f"{rp(rep['installment'])} (margin {rep['margin']}% per tahun)"),
        MemoField.Source.CRDR: dict(value=f"CR {rep['cr_label']} (batas {cr_lim}) · DR {rep['dr_label']} (batas {dr_lim})",
                                    tail=rep["verdict_label"]),
        MemoField.Source.RF: dict(value=f"{rep['rf']}%" if rep["rf"] is not None else "-"),
        MemoField.Source.SCORING: (dict(pre=str(scoring["result"]["total"]),
                                        value=f"dari {scoring['result']['max_total']} · {scoring['result']['conclusion'] or '-'}")
                                   if scoring else dict(value="-")),
        MemoField.Source.AO: dict(value=ao or "-"),
        MemoField.Source.PHONE: dict(value=app.phone),
        MemoField.Source.STATUS: dict(value=app.get_status_display()),
    }
    rows = []
    for f in MemoField.objects.filter(financing_type=app.financing_type, active=True):
        if f.source == MemoField.Source.TEXT:
            rows.append({"label": f.label, "pre": "", "value": f.value, "tail": ""})
        else:
            d = values.get(f.source, {"value": "-"})
            rows.append({"label": f.label, "pre": d.get("pre", ""), "value": d.get("value", "-"), "tail": d.get("tail", "")})
    return rows


def pairs(rows):
    return [rows[i:i + 2] for i in range(0, len(rows), 2)]


def sign_columns(app):
   def sign_columns(app):
    """Kolom tanda tangan yang berlaku; penanda tangan bertanda tangan gambar bila ada."""
    amount = app.financing_amount
    out = []
    for c in SignatureColumn.objects.filter(financing_type=app.financing_type, active=True):
        if not c.applies_to(amount):
            continue
        signers = [{"name": s.name, "title": s.title, "image": s.image.url if s.image else ""}
                   for s in c.signers.filter(active=True)]
        if not signers:
            signers = [{"name": n, "title": "", "image": ""} for n in (c.names() or [""])]
        out.append({"title": c.title, "footer": c.footer, "signers": signers})
    return out