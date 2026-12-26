"""Adapter Google Sheet -> Application.

Dua cara membaca Sheet (dipilih otomatis dari .env):
  1. GOOGLE_SHEET_URL (atau GOOGLE_SHEET_CSV_URL): tautan Sheet biasa. Sheet harus dibagikan
     "Siapa saja yang memiliki link: Pelihat".
  2. Tambah GOOGLE_SERVICE_ACCOUNT_FILE: Sheet tetap privat, dibaca lewat akun layanan Google
     (butuh `pip install gspread`).
Sheet hanya DIBACA. Kunci anti-ganda: kolom "No Permohonan".
Jika header Google Form berubah, ubah HEADER_MAP, hanya di sini.
"""
import csv, io, logging, os, re, urllib.error, urllib.request
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from financing.defaults import seed_default_stages
from financing.models import Application, FinancingType
from members.models import match_or_create
from .models import ImportLog
from .sheeturl import normalize_sheet_url, sheet_id

log = logging.getLogger("intake")

HEADER_MAP = {
    "No Permohonan": "number", "Timestamp": "submitted_at", "Nama Lengkap": "applicant_name",
    "NIK": "nik", "No Handphone": "phone", "Alamat": "address", "Nama Barang": "item_name",
    "Tipe Barang": "item_type", "Spesifikasi": "item_spec", "Estimasi Harga Barang": "item_price",
    "Tenor Bulan": "tenor_months", "Pendapatan Gaji": "income_salary",
    "Pendapatan Usaha": "income_business", "Pendapatan Lain": "income_other",
    "Sewa Rumah": "exp_rent", "Biaya Listrik": "exp_electricity", "Biaya Transportasi": "exp_transport",
    "Biaya Pendidikan": "exp_education", "Biaya Komunikasi": "exp_comm", "Biaya Hidup": "exp_living",
    "Biaya Lain": "exp_other", "Cicilan Tempat Lain": "exp_other_installment", "DP": "down_payment",
    "Upload KTP": "ktp_url", "Upload KK": "kk_url", "Upload Tanda Tangan": "signature_url",
    "Nomor Anggota": "member_no",
}
MONEY = {"item_price", "down_payment", "income_salary", "income_business", "income_other", "exp_rent",
         "exp_electricity", "exp_transport", "exp_education", "exp_comm", "exp_living", "exp_other",
         "exp_other_installment"}


from .moneyparse import parse_money  # noqa: E402,F401


def parse_time(v):
    for fmt in ("%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return timezone.make_aware(datetime.strptime(v.strip(), fmt))
        except (ValueError, AttributeError):
            continue
    return None


# ---------- Sumber data ----------
def _sheet_url():
    return (os.environ.get("GOOGLE_SHEET_URL") or getattr(settings, "GOOGLE_SHEET_CSV_URL", "") or "").strip()


def configured():
    return bool(_sheet_url())


def source_hint():
    sid = sheet_id(_sheet_url())
    mode = "akun layanan" if os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE") else "tautan"
    return f"{mode}, ID …{sid[-6:]}" if sid else mode


def _check_header(fields, required="No Permohonan"):
    if required not in (fields or []):
        raise ValueError(
            f"Kolom '{required}' tidak ditemukan. Pastikan tab yang dipilih benar dan Sheet sudah "
            "dibagikan ke 'Siapa saja yang memiliki link'.")


def rows_from_csv_text(text, required="No Permohonan"):
    reader = csv.DictReader(io.StringIO(text))
    _check_header(reader.fieldnames, required)
    return list(reader)


def _fetch_csv(url, required="No Permohonan"):
    req = urllib.request.Request(normalize_sheet_url(url), headers={"User-Agent": "BMT-M3"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8-sig")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Google menolak akses (kode {e.code}). Bagikan Sheet ke "
                           "'Siapa saja yang memiliki link: Pelihat', atau pakai akun layanan.") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Tidak bisa terhubung ke Google. Cek internet. ({e.reason})") from e
    if text.lstrip().lower().startswith(("<!doctype", "<html")):
        raise RuntimeError("Google mengirim halaman login, bukan data. Sheet belum dibagikan "
                           "ke 'Siapa saja yang memiliki link: Pelihat'.")
    return rows_from_csv_text(text, required)


def _fetch_service_account(url, required="No Permohonan"):
    try:
        import gspread
    except ImportError as e:
        raise RuntimeError("Library gspread belum terpasang. Jalankan: pip install gspread") from e
    gid = re.search(r"[#&?]gid=(\d+)", url)
    sh = gspread.service_account(filename=os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"]).open_by_key(sheet_id(url))
    ws = sh.get_worksheet_by_id(int(gid.group(1))) if gid else sh.sheet1
    values = ws.get_all_values()
    header = values[0] if values else []
    _check_header(header, required)
    return [dict(zip(header, r)) for r in values[1:]]


def fetch_rows(url=None, required="No Permohonan"):
    """Baca baris dari Sheet utama (url kosong) atau Sheet lain (mis. formulir pendukung)."""
    url = url or _sheet_url()
    if not url:
        raise RuntimeError("Tautan Google Sheet belum diisi.")
    if os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE"):
        return _fetch_service_account(url, required)
    return _fetch_csv(url, required)


# ---------- Konversi dan simpan ----------
def _convert(row):
    data = {}
    for header, field in HEADER_MAP.items():
        raw = (row.get(header) or "").strip()
        if field in MONEY:
            data[field] = parse_money(raw)
        elif field == "tenor_months":
            data[field] = int(re.sub(r"\D", "", raw) or 12)
        elif field == "submitted_at":
            data[field] = parse_time(raw)
        else:
            data[field] = raw
    return data


def sync(user=None, rows=None, dry_run=False, label="Sinkron Google Sheet", quiet=False):
    """Masukkan baris baru saja. Aman diulang. dry_run=True: hanya hitung, tidak menyimpan.
    quiet=True (sinkron otomatis): riwayat hanya dicatat bila ada data baru atau gagal."""
    rows = rows if rows is not None else fetch_rows()
    ftype, _ = FinancingType.objects.get_or_create(code="MRBH", defaults={"name": "Murabahah"})
    seed_default_stages(ftype)
    created = skipped = failed = 0
    errors = []
    seen = set()
    for i, row in enumerate(rows, start=2):  # baris 1 = header
        number = (row.get("No Permohonan") or "").strip()
        if not number or number in seen or Application.objects.filter(number=number).exists():
            skipped += 1
            continue
        seen.add(number)
        try:
            with transaction.atomic():
                d = _convert(row)
                if dry_run:
                    created += 1
                    continue
                member_no = d.pop("member_no")
                member, _new = match_or_create(member_no, d["nik"], d["applicant_name"], d["phone"], d["address"])
                Application.objects.create(member=member, financing_type=ftype,
                                           source=Application.Source.SHEET, **d)
            created += 1
        except Exception as e:  # satu baris gagal tidak menghentikan yang lain
            failed += 1
            errors.append(f"Baris {i} ({number}): {e}")
            log.exception("Gagal impor baris %s", i)
    result = ImportLog(by=user, created=created, skipped=skipped, failed=failed,
                       detail="\n".join([f"Sumber: {label}"] + errors))
    if not dry_run and (not quiet or created or failed):
        result.save()
    log.info("%s%s: baru=%s lewat=%s gagal=%s", label, " (pratinjau)" if dry_run else "", created, skipped, failed)
    return result
