"""Tarik data dan tautan PDF dari Google Form pendukung (MRBH02A, 02B, 03) dan kaitkan ke permohonan.

Sheet hanya dibaca. Baris yang sudah ada tidak diduplikasi; tautan PDF yang baru muncul
(Apps Script membuatnya belakangan) dan kaitan ke permohonan yang baru cocok akan diperbarui.
"""
import hashlib
import json
import logging

from core.models import audit
from financing.models import Application, ExternalFormEntry, ExternalFormSource
from . import sheet

log = logging.getLogger("intake.external")
MATCH_FIELDS = {"number": "number", "nik": "nik", "member_no": "member__member_no"}


def find_application(source, row):
    """Cari permohonan: kolom utama dulu, lalu kolom cadangan."""
    pairs = [(source.match_column, source.match_by)]
    if source.fallback_column:
        pairs.append((source.fallback_column, source.fallback_by))
    for column, by in pairs:
        value = (row.get(column) or "").strip()
        if not value:
            continue
        app = (Application.objects.filter(financing_type=source.financing_type, **{MATCH_FIELDS[by]: value})
               .order_by("-created_at").first())
        if app:
            return app
    return None


def _row_key(row, match_value):
    base = f"{(row.get('Timestamp') or '').strip()}|{match_value}".strip("|")
    return base or hashlib.sha1(json.dumps(row, sort_keys=True).encode()).hexdigest()


def sync_source(source, rows=None):
    """Mengembalikan (baru, diperbarui, belum_tertaut)."""
    if rows is None:
        rows = sheet.fetch_rows(source.sheet_url, required=source.match_column)
    created = updated = unlinked = 0
    for row in rows:
        key = _row_key(row, (row.get(source.match_column) or "").strip())
        pdf = (row.get(source.pdf_column) or "").strip() if source.pdf_column else ""
        label = (row.get(source.label_column) or "").strip() if source.label_column else ""
        app = find_application(source, row)
        entry = ExternalFormEntry.objects.filter(source=source, row_key=key).first()
        if entry is None:
            ExternalFormEntry.objects.create(source=source, row_key=key, application=app, label=label,
                                             pdf_url=pdf, data=row)
            created += 1
            unlinked += 0 if app else 1
            continue
        changed = False
        if pdf and entry.pdf_url != pdf:
            entry.pdf_url, changed = pdf, True
        if entry.application_id is None and app:
            entry.application, changed = app, True
        if changed:
            entry.save()
            updated += 1
    return created, updated, unlinked


def sync_all(user=None):
    """Sinkronkan semua sumber aktif yang tautannya terisi. Mengembalikan {kode: hasil atau pesan galat}."""
    out = {}
    for source in ExternalFormSource.objects.filter(active=True).exclude(sheet_url=""):
        try:
            out[source.code] = sync_source(source)
        except Exception as e:  # satu sumber gagal tidak menghentikan yang lain
            out[source.code] = f"Gagal: {e}"
            log.warning("Sinkron %s gagal: %s", source.code, e)
    if user is not None:
        audit(user, "intake.external", "formulir pendukung", json.dumps(out, default=str)[:400])
    return out


def status():
    """Ringkasan tiap sumber untuk halaman Impor dan sinkron."""
    rows = []
    for s in ExternalFormSource.objects.all():
        qs = s.entries.all()
        rows.append({"source": s, "configured": bool(s.sheet_url), "total": qs.count(),
                     "unlinked": qs.filter(application__isnull=True).count(),
                     "with_pdf": qs.exclude(pdf_url="").count()})
    return rows
