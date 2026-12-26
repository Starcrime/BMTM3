"""Ekspor permohonan dengan urutan kolom yang sama seperti Google Sheet pengajuan.

Kolom tambahan (Status, Pokok Pembiayaan) ada di ujung kanan sehingga berkas tetap bisa diimpor ulang.
"""
import csv, io

from django.utils import timezone

SHEET_ORDER = [
    "Timestamp", "No Permohonan", "Nama Lengkap", "NIK", "No Handphone", "Alamat", "Nama Barang",
    "Tipe Barang", "Spesifikasi", "Estimasi Harga Barang", "Tenor Bulan", "Pendapatan Gaji",
    "Pendapatan Usaha", "Pendapatan Lain", "Sewa Rumah", "Biaya Listrik", "Biaya Transportasi",
    "Biaya Pendidikan", "Biaya Komunikasi", "Biaya Hidup", "Biaya Lain", "Cicilan Tempat Lain", "DP",
    "Upload KTP", "Upload KK", "Upload Tanda Tangan", "Nomor Anggota",
]
EXTRA = ["Status", "Pokok Pembiayaan", "Angsuran Perbulan", "Batas Angsuran CR", "CR", "Sisa Pendapatan",
         "Batas Angsuran DR", "DR", "Kelayakan", "Fasilitas/Pendapatan Tahunan (%)"]


def _ts(dt):
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M:%S") if dt else ""


def build_rows(apps):
    from intake.sheet import HEADER_MAP, MONEY  # di sini agar tidak melingkar
    money_cols = {h for h in SHEET_ORDER if HEADER_MAP[h] in MONEY} | {"Pokok Pembiayaan", "Angsuran Perbulan", "Batas Angsuran CR",
                                                                      "Sisa Pendapatan", "Batas Angsuran DR"}
    from . import analysis
    policies, rows = {}, []
    for a in apps.select_related("member"):
        row = []
        for h in SHEET_ORDER:
            f = HEADER_MAP[h]
            if f == "submitted_at":
                v = _ts(a.submitted_at or a.created_at)
            elif f == "member_no":
                v = a.member.member_no
            else:
                v = getattr(a, f)
                if f in MONEY:
                    v = int(v)
            row.append(v)
        if a.financing_type_id not in policies:
            policies[a.financing_type_id] = analysis.RatioPolicy.for_type(a.financing_type)
        pol = policies[a.financing_type_id]
        rep = analysis.report(a, pol)
        num = lambda v: int(v) if v is not None else ""  # noqa: E731
        rows.append(row + [a.get_status_display(), int(a.financing_amount), int(rep["installment"]),
                           num(rep["cr_limit"]), rep["cr_label"], int(rep["disposable"]),
                           num(rep["dr_limit"]), rep["dr_label"], rep["verdict_label"],
                           float(rep["rf"]) if rep["rf"] is not None else ""])
    return SHEET_ORDER + EXTRA, rows, money_cols


def build_csv(headers, rows):
    buf = io.StringIO()
    buf.write("\ufeff")  # agar Excel membaca UTF-8
    w = csv.writer(buf)
    w.writerow(headers)
    w.writerows(rows)
    return buf.getvalue()


def build_xlsx(headers, rows, money_cols):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Permohonan"
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F4C45")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
    for i, h in enumerate(headers, 1):
        if h in money_cols:
            for (cell,) in ws.iter_rows(min_row=2, min_col=i, max_col=i):
                cell.number_format = '"Rp" #,##0'
        longest = max([len(str(h))] + [len(str(r[i - 1])) for r in rows[:200]])
        ws.column_dimensions[get_column_letter(i)].width = min(longest + 2, 45)
    ws.freeze_panes = "A2"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
