import json
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.clickjacking import xframe_options_sameorigin
from core.models import Role, audit
from core.roles import ADMIN, role_of
from . import analysis, exporter, formeditor, formengine, formtools, workflow, memodata
from .forms import ApplicationForm, sectioned
from .models import FinancingType, FormField, FormSection, FormTemplate

SORTS = {"tanggal": "tgl", "no": "number", "nama": "applicant_name", "barang": "item_name",
         "pembiayaan": "pokok", "status": "status"}
COLS = [("no", "No"), ("nama", "Pemohon"), ("barang", "Barang"), ("pembiayaan", "Pembiayaan"),
        ("tanggal", "Tanggal"), ("status", "Posisi")]
DESC_FIRST = {"tanggal", "pembiayaan"}


def _form_page(request, form, title):
    form.fields["financing_type"].queryset = FinancingType.objects.filter(active=True)
    return render(request, "financing/form.html", {"form": form, "sections": sectioned(form), "title": title})


def _query(request):
    """Daftar permohonan sesuai hak akses, pencarian, filter, dan urutan (dipakai daftar dan ekspor)."""
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    todo_only = request.GET.get("tindakan") == "1"
    sort = request.GET.get("sort", "tanggal")
    sort = sort if sort in SORTS else "tanggal"
    direction = "asc" if request.GET.get("dir") == "asc" else "desc"
    apps = workflow.visible_applications(request.user).annotate(
        tgl=Coalesce("submitted_at", "created_at"), pokok=F("item_price") - F("down_payment"))
    if q:
        apps = apps.filter(Q(number__icontains=q) | Q(applicant_name__icontains=q) | Q(nik__icontains=q))
    if status:
        apps = apps.filter(status=status)
    if todo_only:
        apps = apps.filter(pk__in=[a.pk for a in workflow.queue_for(request.user)])
    apps = apps.order_by(("-" if direction == "desc" else "") + SORTS[sort], "-id")
    params = {k: v for k, v in {"q": q, "status": status, "tindakan": "1" if todo_only else ""}.items() if v}
    return apps, dict(q=q, status=status, todo_only=todo_only, sort=sort, dir=direction, params=params)


@login_required
def application_list(request):
    apps, c = _query(request)
    page = Paginator(apps, 25).get_page(request.GET.get("page"))
    flow = workflow.Flow.load()
    for a in page.object_list:
        a.owner = workflow.stage_owner(a, flow)
        a.can_edit = workflow.can_edit(a, request.user, flow)
    cols = []
    for key, label in COLS:
        active = c["sort"] == key
        new_dir = ("asc" if c["dir"] == "desc" else "desc") if active else ("desc" if key in DESC_FIRST else "asc")
        cols.append({"label": label, "qs": urlencode({**c["params"], "sort": key, "dir": new_dir}),
                     "arrow": (" ▲" if c["dir"] == "asc" else " ▼") if active else "", "right": key == "pembiayaan"})
    keep = urlencode({**c["params"], "sort": c["sort"], "dir": c["dir"]})
    return render(request, "financing/list.html", {
        "page": page, "q": c["q"], "status": c["status"], "tindakan": c["todo_only"],
        "sort": c["sort"], "dir": c["dir"], "cols": cols, "sort_options": COLS,
        "statuses": workflow.status_options(), "keep_qs": keep})


@login_required
def application_export(request):
    apps, c = _query(request)
    headers, rows, money = exporter.build_rows(apps)
    fmt = "xlsx" if request.GET.get("format") == "xlsx" else "csv"
    stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
    if fmt == "xlsx":
        try:
            data = exporter.build_xlsx(headers, rows, money)
        except ImportError:
            messages.error(request, "Ekspor Excel butuh paket openpyxl. Jalankan: pip install openpyxl")
            return redirect("app_list")
        resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else:
        resp = HttpResponse(exporter.build_csv(headers, rows), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="permohonan-{stamp}.{fmt}"'
    audit(request.user, "application.export", fmt, f"{len(rows)} baris", request)
    return resp


@login_required
def application_detail(request, pk):
    app = get_object_or_404(workflow.visible_applications(request.user).select_related("member"), pk=pk)
    if request.method == "POST":
        try:
            workflow.perform(app, request.user, request.POST.get("action", ""),
                             request.POST.get("note", ""), request)
            messages.success(request, "Tersimpan. Status: " + app.get_status_display())
        except workflow.WorkflowError as e:
            messages.error(request, str(e))
        return redirect("app_detail", pk=app.pk)
    actions = workflow.available_actions(app, request.user)
    return render(request, "financing/detail.html", {
        "app": app, "actions": actions, "stage_name": workflow.stage_name(app),
        "owner": workflow.stage_owner(app), "can_edit": workflow.can_edit(app, request.user),
        "ratio": analysis.report(app), "forms_panel": formengine.panel(app, request.user),
        "external": app.external_entries.select_related("source"),
        "view_only": not actions and app.status not in workflow.TERMINAL,
        "history": app.history.select_related("by")})


@login_required
def application_new(request):
    if not workflow.can_create(request.user):
        messages.error(request, "Hanya Account Officer yang dapat menginput permohonan.")
        return redirect("dashboard")
    if not FinancingType.objects.filter(active=True).exists():
        messages.error(request, "Belum ada jenis pembiayaan. Jalankan: python manage.py seed_initial")
        return redirect("dashboard")
    form = ApplicationForm(request.POST or None,
                           initial={"financing_type": FinancingType.objects.filter(active=True).first()})
    if request.method == "POST" and form.is_valid():
        app = form.save()
        audit(request.user, "application.create", app.number, "Input di kantor", request)
        messages.success(request, f"Permohonan {app.number} dibuat.")
        return redirect("app_detail", pk=app.pk)
    return _form_page(request, form, "Input permohonan")


@login_required
def application_edit(request, pk):
    app = get_object_or_404(workflow.visible_applications(request.user), pk=pk)
    if not workflow.can_edit(app, request.user):
        messages.error(request, "Data hanya dapat diubah oleh AO sebelum penilaian selesai.")
        return redirect("app_detail", pk=app.pk)
    form = ApplicationForm(request.POST or None, instance=app)
    if request.method == "POST" and form.is_valid():
        changed = ", ".join(form.changed_data)
        form.save()
        audit(request.user, "application.edit", app.number, f"Diubah: {changed}", request)
        messages.success(request, "Perubahan tersimpan.")
        return redirect("app_detail", pk=app.pk)
    return _form_page(request, form, f"Ubah permohonan {app.number}")


@login_required
def workflow_page(request):
    """Tampilan alur proses tiap jenis pembiayaan (khusus Admin). Perubahan dilakukan di Panel admin."""
    if role_of(request.user) != ADMIN:
        messages.error(request, "Halaman ini khusus Administrator.")
        return redirect("dashboard")
    return render(request, "financing/flow.html", {"types": FinancingType.objects.prefetch_related("stages")})


def _form_context(request, pk, tid):
    app = get_object_or_404(workflow.visible_applications(request.user).select_related("member"), pk=pk)
    template = get_object_or_404(FormTemplate, pk=tid, financing_type=app.financing_type, active=True)
    entry = app.form_entries.filter(template=template).first()
    return app, template, entry


@login_required
def form_fill(request, pk, tid):
    app, template, entry = _form_context(request, pk, tid)
    editable = formengine.can_fill(app, request.user, template)
    if request.method == "POST":
        if not editable:
            messages.error(request, "Form ini hanya dapat diisi oleh " + template.get_fill_role_display() + ".")
            return redirect("form_fill", pk=pk, tid=tid)
        answers, errors = formengine.read_post(template, request.POST)
        if errors:
            messages.error(request, "; ".join(errors))
        else:
            entry = formengine.save_entry(app, template, answers, request.user)
            audit(request.user, "form.save", f"{app.number} {template.code}",
                  f"skor={entry.total_score} lengkap={entry.complete}", request)
            messages.success(request, "Form disimpan." + ("" if entry.complete else " Masih ada isian wajib yang kosong."))
            return redirect("form_fill", pk=pk, tid=tid)
    sections, result = formengine.build_rows(app, template, entry)
    return render(request, "financing/form_fill.html", {
        "app": app, "template": template, "sections": sections, "result": result, "editable": editable,
        "ratio": analysis.report(app)})


@login_required
@xframe_options_sameorigin
def form_print(request, pk, tid):
    app, template, entry = _form_context(request, pk, tid)
    sections, result = formengine.build_rows(app, template, entry)
    return render(request, "financing/form_print.html", {
        "app": app, "template": template, "sections": sections, "result": result,
        "ratio": analysis.report(app) if template.scored else None,
        "ranges": formengine.conclusion_ranges(template)})

@login_required
@xframe_options_sameorigin
def memo_print(request, pk):
    """Cetak Memo Usulan Pembiayaan."""
    app = get_object_or_404(
        workflow.visible_applications(request.user).select_related("member"),
        pk=pk
    )
    return render(request, "financing/memo_print.html", {
        "app": app,
        "ratio": analysis.report(app),
    })

@login_required
@xframe_options_sameorigin
def memo_print(request, pk):
    """Memo usulan: sampul, ceklist syariah, lalu lampiran semua form yang sudah terisi dan PDF pendukung."""
    app = get_object_or_404(workflow.visible_applications(request.user).select_related("member"), pk=pk)
    entries = {e.template_id: e for e in app.form_entries.select_related("filled_by")}
    blocks = []
    for t in FormTemplate.objects.filter(financing_type=app.financing_type, active=True):
        e = entries.get(t.id)
        if e:
            sections, result = formengine.build_rows(app, t, e)
            blocks.append({"template": t, "entry": e, "sections": sections, "result": result})
    memo = next((b for b in blocks if b["template"].code == "MRBH08"), None)
    scoring = next((b for b in blocks if b["template"].scored), None)
    return render(request, "financing/memo_print.html", {
        "app": app, "ratio": analysis.report(app), "memo": memo,
        "lampiran": [b for b in blocks if b["template"].code != "MRBH08"],
        "external": app.external_entries.select_related("source"),
        "scoring": scoring,
        "pairs": memodata.pairs(memodata.memo_rows(app, memo, scoring)),
        "signs": memodata.sign_columns(app),
        })


# ---------------------------------------------------------------------------
# Editor form bergaya Google Form (khusus Admin)
# ---------------------------------------------------------------------------
def _admin_only(request):
    if role_of(request.user) != ADMIN:
        messages.error(request, "Halaman ini khusus Administrator.")
        return redirect("dashboard")
    return None


@login_required
def form_editor_list(request):
    denied = _admin_only(request)
    if denied:
        return denied
    templates = FormTemplate.objects.select_related("financing_type").prefetch_related("sections__fields")
    rows = [{"t": t, "questions": sum(s.fields.count() for s in t.sections.all()),
             "filled": t.entries.count(), "required": t.required_by.count()} for t in templates]
    return render(request, "financing/form_editor_list.html", {
        "rows": rows, "types": FinancingType.objects.filter(active=True)})


@login_required
def form_editor_new(request):
    denied = _admin_only(request)
    if denied or request.method != "POST":
        return denied or redirect("form_editor_list")
    ftype = get_object_or_404(FinancingType, pk=request.POST.get("financing_type"))
    code = (request.POST.get("code") or "").strip().upper()[:20]
    name = (request.POST.get("name") or "").strip()[:150]
    if not code or not name:
        messages.error(request, "Kode dan nama form wajib diisi.")
        return redirect("form_editor_list")
    if FormTemplate.objects.filter(financing_type=ftype, code=code).exists():
        messages.error(request, f"Kode {code} sudah dipakai.")
        return redirect("form_editor_list")
    t = FormTemplate.objects.create(financing_type=ftype, code=code, name=name, order=90)
    FormSection.objects.create(template=t, order=10, title="Bagian 1")
    audit(request.user, "formeditor.create", code, "", request)
    return redirect("form_editor", tid=t.pk)


@login_required
def form_editor_copy(request, tid):
    denied = _admin_only(request)
    if denied or request.method != "POST":
        return denied or redirect("form_editor_list")
    src = get_object_or_404(FormTemplate, pk=tid)
    ftype, base, name = src.financing_type, src.code[:16], src.name
    n = 2
    while FormTemplate.objects.filter(financing_type=ftype, code=f"{base}-{n}").exists():
        n += 1
    new = formtools.copy_template(src, ftype, f"{base}-{n}", f"{name} (salinan)")
    audit(request.user, "formeditor.copy", new.code, "", request)
    messages.success(request, "Form disalin dalam keadaan nonaktif. Ubah isinya, lalu aktifkan.")
    return redirect("form_editor", tid=new.pk)


@login_required
def form_editor_delete(request, tid):
    denied = _admin_only(request)
    if denied or request.method != "POST":
        return denied or redirect("form_editor_list")
    t = get_object_or_404(FormTemplate, pk=tid)
    if t.entries.exists():
        messages.error(request, f"{t.code} sudah diisi pada permohonan, jadi tidak bisa dihapus. Nonaktifkan saja di editor.")
        return redirect("form_editor", tid=tid)
    if t.required_by.exists():
        messages.error(request, f"{t.code} masih diwajibkan di tahap alur. Lepaskan dulu di Alur proses.")
        return redirect("form_editor", tid=tid)
    code = t.code
    t.delete()
    audit(request.user, "formeditor.delete", code, "", request)
    messages.success(request, f"Form {code} dihapus.")
    return redirect("form_editor_list")


@login_required
def form_editor(request, tid):
    denied = _admin_only(request)
    if denied:
        return denied
    template = get_object_or_404(FormTemplate, pk=tid)
    payload = None
    if request.method == "POST":
        try:
            payload = json.loads(request.POST.get("payload", ""))
        except ValueError:
            payload = None
            messages.error(request, "Data editor tidak terbaca. Muat ulang halaman lalu coba lagi.")
        if payload is not None:
            errors = formeditor.apply(template, payload)
            if errors:
                for e in errors[:6]:
                    messages.error(request, e)
            else:
                audit(request.user, "formeditor.save", template.code, "", request)
                messages.success(request, "Form disimpan.")
                return redirect("form_editor", tid=tid)
    return render(request, "financing/form_editor.html", {
        "template": template, "payload": payload or formeditor.to_payload(template), "roles": Role.choices,
        "filled": template.entries.count(), "required": template.required_by.count()})
