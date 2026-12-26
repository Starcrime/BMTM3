"""Logika editor form bergaya Google Form: ubah struktur form <-> data JSON dari halaman editor."""
from decimal import Decimal, InvalidOperation

import re

from django.db import transaction

from core.models import Role
from .formengine import parse_options
from .models import FormField, FormSection

AUTO_CHOICES = {"", "RF"}


def _fmt(score):
    """Skor sebagai teks rapi: Decimal('4.0') -> '4'."""
    return format(Decimal(str(score)).normalize(), "f")


def to_payload(template):
    """Struktur form sebagai dict untuk editor."""
    sections = []
    for sec in template.sections.prefetch_related("fields"):
        fields = []
        for f in sec.fields.all():
            options = [{"label": label, "score": "" if score is None else _fmt(score)}
                       for label, score in parse_options(f.options_text)]
            fields.append({"id": f.id, "label": f.label, "kind": f.kind, "required": f.required,
                           "auto_source": f.auto_source, "options": options})
        sections.append({"id": sec.id, "title": sec.title, "fields": fields,
                         "standard_score": "" if sec.standard_score is None else _fmt(sec.standard_score)})
    return {"template": {"code": template.code, "order": template.order, "name": template.name,
                         "description": template.description, "scored": template.scored,
                         "conclusions_text": template.conclusions_text, "percent_mode": template.percent_mode,
                         "fill_role": template.fill_role, "active": template.active},
            "sections": sections}


def _int(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return -1


def apply(template, payload):
    """Validasi lalu simpan. Mengembalikan daftar kesalahan (kosong bila berhasil)."""
    errors = []
    t = payload.get("template") or {}
    name = (t.get("name") or "").strip()
    if not name:
        errors.append("Nama form wajib diisi.")
    code = (t.get("code") or template.code).strip().upper()
    if not re.fullmatch(r"[A-Z0-9_-]{1,20}", code):
        errors.append("Kode form hanya boleh huruf, angka, garis bawah, dan strip (maksimal 20 karakter).")
    elif code != template.code and type(template).objects.filter(
            financing_type=template.financing_type, code=code).exclude(pk=template.pk).exists():
        errors.append(f"Kode {code} sudah dipakai form lain.")
    order = _int(t.get("order")) if t.get("order") not in (None, "") else template.order
    if order is None or order < 0:
        errors.append("Urutan harus angka 0 atau lebih.")
    role = t.get("fill_role") or template.fill_role
    if role not in Role.values:
        errors.append("Peran pengisi tidak dikenal.")
    valid_sections = set(template.sections.values_list("id", flat=True))
    valid_fields = set(FormField.objects.filter(section__template=template).values_list("id", flat=True))

    parsed = []
    for i, s in enumerate(payload.get("sections") or [], 1):
        sid = _int(s.get("id"))
        if sid is not None and sid not in valid_sections:
            errors.append(f"Bagian {i} tidak dikenal. Muat ulang halaman.")
            continue
        std = None
        raw_std = str(s.get("standard_score") if s.get("standard_score") is not None else "").strip()
        if raw_std:
            try:
                std = Decimal(raw_std)
            except InvalidOperation:
                errors.append(f"Bagian {i}: skor standar harus angka.")
        fields = []
        for j, f in enumerate(s.get("fields") or [], 1):
            where = f"Bagian {i}, pertanyaan {j}"
            label = (f.get("label") or "").strip()
            if not label:
                errors.append(f"{where}: teks pertanyaan kosong.")
                continue
            kind = f.get("kind")
            if kind not in FormField.Kind.values:
                errors.append(f"{where}: jenis tidak dikenal.")
                continue
            fid = _int(f.get("id"))
            if fid is not None and fid not in valid_fields:
                errors.append(f"{where}: tidak dikenal. Muat ulang halaman.")
                continue
            lines = []
            if kind == "CHOICE":
                for o in f.get("options") or []:
                    text = (o.get("label") or "").strip()
                    if not text:
                        continue
                    if "=" in text:
                        errors.append(f"{where}: tanda = tidak boleh ada di teks pilihan ({text[:30]}).")
                        continue
                    raw = str(o.get("score") if o.get("score") is not None else "").strip()
                    if raw:
                        try:
                            lines.append(f"{text} = {_fmt(raw)}")
                        except InvalidOperation:
                            errors.append(f"{where}: skor '{raw}' bukan angka.")
                    else:
                        lines.append(text)
                if len(lines) < 2:
                    errors.append(f"{where}: pilihan ganda butuh minimal 2 opsi.")
            auto = f.get("auto_source") or ""
            fields.append({"id": fid, "label": label[:300], "kind": kind, "required": bool(f.get("required")),
                           "options_text": "\n".join(lines), "auto_source": auto if (kind == "CHOICE" and auto in AUTO_CHOICES) else ""})
        parsed.append({"id": sid, "title": ((s.get("title") or "").strip() or f"Bagian {i}")[:150], "std": std, "fields": fields})
    if errors:
        return errors

    with transaction.atomic():
        template.code, template.order = code, order
        template.percent_mode = bool(t.get("percent_mode"))
        template.name, template.description = name[:150], (t.get("description") or "").strip()
        template.scored, template.fill_role = bool(t.get("scored")), role
        template.conclusions_text = (t.get("conclusions_text") or "").strip()
        template.active = bool(t.get("active"))
        template.save()
        keep_sections, keep_fields = set(), set()
        for i, s in enumerate(parsed, 1):
            sec = FormSection.objects.get(pk=s["id"]) if s["id"] is not None else FormSection(template=template)
            sec.title, sec.order, sec.standard_score = s["title"], i * 10, s["std"]
            sec.save()
            keep_sections.add(sec.id)
            for j, f in enumerate(s["fields"], 1):
                fld = FormField.objects.get(pk=f["id"]) if f["id"] is not None else FormField()
                fld.section, fld.order, fld.label, fld.kind = sec, j * 10, f["label"], f["kind"]
                fld.required, fld.options_text, fld.auto_source = f["required"], f["options_text"], f["auto_source"]
                fld.save()
                keep_fields.add(fld.id)
        FormField.objects.filter(section__template=template).exclude(id__in=keep_fields).delete()
        template.sections.exclude(id__in=keep_sections).delete()
    return []
