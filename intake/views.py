from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from core.models import audit
from core.roles import ADMIN, AO, SUPPORT, role_of
from . import autosync, external, sheet
from .models import ImportLog


@login_required
def import_page(request):
    if role_of(request.user) not in (SUPPORT, AO, ADMIN):
        messages.error(request, "Hanya Unit Support dan AO yang dapat mengimpor atau menyinkronkan data.")
        return redirect("dashboard")
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "sync_ext":
            res = external.sync_all(request.user)
            if not res:
                messages.warning(request, "Belum ada sumber formulir pendukung yang tautannya diisi (Panel admin).")
            for code, r in res.items():
                if isinstance(r, str):
                    messages.error(request, f"{code}: {r}")
                else:
                    messages.success(request, f"{code}: {r[0]} baru, {r[1]} diperbarui, {r[2]} belum tertaut.")
            return redirect("import_page")
        try:
            if action in ("sync", "preview"):
                rows, label, dry = sheet.fetch_rows(), "Sinkron Google Sheet", action == "preview"
            elif action == "import":
                f = request.FILES.get("file")
                if not f:
                    raise ValueError("Pilih file CSV terlebih dahulu.")
                rows = sheet.rows_from_csv_text(f.read().decode("utf-8-sig"))
                label, dry = f"Impor file {f.name}", bool(request.POST.get("dry"))
            else:
                raise ValueError("Aksi tidak dikenal.")
            r = sheet.sync(request.user, rows=rows, dry_run=dry, label=label)
            if dry:
                messages.info(request, f"Pratinjau, belum disimpan: {r.created} permohonan akan masuk, "
                                       f"{r.skipped} sudah ada atau dilewati, {r.failed} bermasalah.")
            else:
                audit(request.user, "intake.sync", label, f"baru={r.created} gagal={r.failed}", request)
                (messages.success if not r.failed else messages.warning)(
                    request, f"Selesai: {r.created} permohonan baru, {r.skipped} dilewati, {r.failed} gagal.")
            if r.failed:
                messages.error(request, "Baris bermasalah: " + " | ".join(r.detail.splitlines()[1:4]))
        except Exception as e:
            messages.error(request, f"Gagal: {e}")
        return redirect("import_page")
    return render(request, "intake/import.html", {
        "logs": ImportLog.objects.all()[:10], "auto": autosync.STATE, "ext_sources": external.status(), "configured": sheet.configured(),
        "source_hint": sheet.source_hint() if sheet.configured() else ""})
