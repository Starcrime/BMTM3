"""Logika mesin form: membaca pilihan, menghitung skor, kesimpulan, dan saran otomatis CR/DR."""
import re
from decimal import Decimal, InvalidOperation

from core.roles import ADMIN, role_of
from .models import FormEntry, FormField, FormTemplate

TERMINAL = ("APPROVED", "REJECTED")


def parse_options(text):
    """'Teks = 4' -> ('Teks', Decimal(4)). Tanpa '= angka' -> skor None."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        label, sep, tail = line.rpartition("=")
        if sep and re.fullmatch(r"\s*\d+(\.\d+)?\s*", tail):
            out.append((label.strip(), Decimal(tail.strip())))
        else:
            out.append((line, None))
    return out


def parse_conclusions(text):
    rows = []
    for line in (text or "").splitlines():
        head, sep, label = line.partition("=")
        try:
            rows.append((Decimal(head.strip()), label.strip()))
        except (InvalidOperation, ValueError):
            continue
    return sorted(rows, key=lambda r: r[0], reverse=True)


def _sections(template):
    return template.sections.prefetch_related("fields").all()


def compute(template, answers):
    """Skor per bagian, total, kesimpulan, dan kelengkapan dari jawaban tersimpan."""
    sections, total, max_total, missing = [], Decimal(0), Decimal(0), []
    for sec in _sections(template):
        got = mx = Decimal(0)
        for f in sec.fields.all():
            ans = answers.get(str(f.id)) or {}
            answered = ans.get("v") not in (None, "")
            if f.required and not answered:
                missing.append(f.label)
            scores = [s for _, s in parse_options(f.options_text) if s is not None] if f.kind == "CHOICE" else []
            if scores:
                mx += max(scores)
                if answered:
                    got += Decimal(str(ans.get("s") or 0))
        std = sec.standard_score if sec.standard_score is not None else mx
        sections.append({"section": sec, "score": got, "standard": std})
        total += got
        max_total += std
    percent = (total / max_total * 100).quantize(Decimal("0.1")) if max_total else None
    conclusion = ""
    if template.scored:
        value = percent if template.percent_mode else total
        for minimum, label in parse_conclusions(template.conclusions_text):
            if value is not None and value >= minimum:
                conclusion = label
                break
    return {"sections": sections, "total": total, "max_total": max_total, "percent": percent,
            "conclusion": conclusion, "complete": not missing, "missing": missing}


def _fmt(n):
    return str(int(n)) if n == int(n) else str(n)


def conclusion_ranges(template):
    """Rentang skor tiap kesimpulan, mis. '75 ke atas', '60 sd 74', 'di bawah 60' (untuk cetak form)."""
    out, prev = [], None
    for minimum, label in parse_conclusions(template.conclusions_text):
        if prev is None:
            text = f"{_fmt(minimum)} ke atas"
        elif minimum <= 0:
            text = f"di bawah {_fmt(prev)}"
        else:
            text = f"{_fmt(minimum)} sd {_fmt(prev - 1)}"
        out.append({"label": label, "text": text})
        prev = minimum
    return out


def read_post(template, post):
    """Ambil jawaban dari POST. Mengembalikan (jawaban, daftar_kesalahan)."""
    answers, errors = {}, []
    for sec in _sections(template):
        for f in sec.fields.all():
            raw = (post.get(f"f{f.id}") or "").strip()
            if not raw:
                continue
            if f.kind == "CHOICE":
                options = dict(parse_options(f.options_text))
                if raw not in options:
                    errors.append(f"Pilihan tidak valid: {f.label[:50]}")
                    continue
                item = {"v": raw}
                if options[raw] is not None:
                    item["s"] = str(options[raw])
                answers[str(f.id)] = item
            elif f.kind == "NUMBER":
                try:
                    answers[str(f.id)] = {"v": str(Decimal(raw.replace(",", ".")))}
                except InvalidOperation:
                    errors.append(f"Harus angka: {f.label[:50]}")
            else:
                answers[str(f.id)] = {"v": raw}
    return answers, errors


def save_entry(app, template, answers, user):
    res = compute(template, answers)
    entry, _ = FormEntry.objects.get_or_create(application=app, template=template)
    entry.answers = answers
    entry.section_scores = {s["section"].title: float(s["score"]) for s in res["sections"]}
    entry.total_score = res["total"] if template.scored else None
    entry.conclusion = res["conclusion"]
    entry.complete = res["complete"]
    entry.filled_by = user
    entry.save()
    return entry


def can_fill(app, user, template):
    return app.status not in TERMINAL and role_of(user) in (template.fill_role, ADMIN)


def suggestions(app, template):
    """Jawaban yang disarankan sistem dari skor CR/DR untuk pertanyaan ber-auto_source."""
    from . import analysis
    rep, out = None, {}
    for sec in _sections(template):
        for f in sec.fields.all():
            if f.kind != "CHOICE" or not f.auto_source:
                continue
            rep = rep or analysis.report(app)
            sc, val = rep[f"{f.auto_source.lower()}_score"], rep[f.auto_source.lower()]
            if sc is None:
                continue
            for label, s in parse_options(f.options_text):
                if s == Decimal(sc):
                    shown = f"{val}%" if val is not None else rep[f.auto_source.lower() + "_label"]
                    out[f.id] = (label, f"Saran sistem: {f.auto_source} {shown} ({rep[f.auto_source.lower() + '_label']}, skor {sc}).")
                    break
    return out


def build_rows(app, template, entry):
    """Struktur siap tampil: bagian, pertanyaan, pilihan, nilai tersimpan atau saran."""
    answers = entry.answers if entry else {}
    res = compute(template, answers)
    sugg = suggestions(app, template)
    sections = []
    for sc in res["sections"]:
        rows = []
        for f in sc["section"].fields.all():
            saved = (answers.get(str(f.id)) or {}).get("v", "")
            sug = sugg.get(f.id)
            rows.append({
                "id": f.id, "label": f.label, "kind": f.kind, "required": f.required,
                "options": [{"label": l, "score": s} for l, s in parse_options(f.options_text)],
                "value": saved or (sug[0] if sug else ""), "saved": saved,
                "note": sug[1] if sug and not saved else "",
                "score": (answers.get(str(f.id)) or {}).get("s")})
        sections.append({"title": sc["section"].title, "score": sc["score"], "standard": sc["standard"], "rows": rows})
    return sections, res


def missing_forms(app, stage):
    """Kode form wajib di tahap ini yang belum lengkap."""
    names = []
    for t in stage.required_forms.filter(active=True):
        e = FormEntry.objects.filter(application=app, template=t).first()
        if not (e and e.complete):
            names.append(t.code)
    return names


def panel(app, user):
    """Daftar form untuk kartu 'Form' di halaman detail."""
    from . import workflow
    stage = workflow.Flow.load().current(app)
    required = set(stage.required_forms.values_list("id", flat=True)) if stage else set()
    entries = {e.template_id: e for e in app.form_entries.all()}
    rows = []
    for t in FormTemplate.objects.filter(financing_type=app.financing_type, active=True):
        e = entries.get(t.id)
        rows.append({"template": t, "entry": e, "required": t.id in required, "can_fill": can_fill(app, user, t),
                     "state": "Belum diisi" if not e else ("Lengkap" if e.complete else "Belum lengkap")})
    return rows
