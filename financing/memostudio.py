"""Studio Memo: konfigurasi baris data memo & kolom tanda tangan dengan pratinjau langsung."""
import json
import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import Role, audit
from core.roles import ADMIN, role_of
from .models import Application, FinancingType, MemoField, SignatureColumn, Signer


def _gate(request):
    if role_of(request.user) != ADMIN:
        messages.error(request, "Halaman ini khusus Administrator.")
        return redirect("dashboard")
    return None


def _dec(v):
    if v in (None, ""):
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def _payload(ftype):
    rows = [{"id": f.id, "order": f.order, "label": f.label, "source": f.source,
             "value": f.value, "active": f.active}
            for f in MemoField.objects.filter(financing_type=ftype)]
    cols = []
    for c in SignatureColumn.objects.filter(financing_type=ftype):
        cols.append({"id": c.id, "order": c.order, "title": c.title, "footer": c.footer,
                     "role": c.role, "manual_names": c.manual_names,
                     "min": "" if c.min_amount is None else str(c.min_amount),
                     "max": "" if c.max_amount is None else str(c.max_amount),
                     "active": c.active,
                     "signers": [{"id": s.id, "order": s.order, "name": s.name, "title": s.title,
                                  "image": s.image.url if s.image else "", "image_name": s.image.name if s.image else "",
                                  "active": s.active} for s in c.signers.all()]})
    return {"rows": rows, "cols": cols}


@login_required
def studio(request):
    gate = _gate(request)
    if gate:
        return gate
    ftype = FinancingType.objects.filter(pk=request.GET.get("ftype")).first() or FinancingType.objects.first()
    if not ftype:
        messages.error(request, "Belum ada jenis pembiayaan. Jalankan: python manage.py seed_initial")
        return redirect("dashboard")
    apps = Application.objects.order_by("-id")[:60]
    sel = request.GET.get("app") or (apps[0].pk if apps else "")
    return render(request, "financing/memo_studio.html", {
        "ftype": ftype, "types": FinancingType.objects.all(),
        "payload": json.dumps(_payload(ftype)),
        "sources_json": json.dumps(MemoField.Source.choices),
        "roles_json": json.dumps(Role.choices),
        "apps": apps, "sel_app": sel,
        "preview_url": reverse("memo_print", args=[sel]) if sel else ""})


@login_required
@require_POST
def save(request):
    gate = _gate(request)
    if gate:
        return gate
    ftype = get_object_or_404(FinancingType, pk=request.GET.get("ftype"))
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": False, "error": "Data tidak terbaca."}, status=400)

    keep = set()
    for i, r in enumerate(data.get("rows", []), 1):
        label = (r.get("label") or "").strip()[:80]
        if not label or r.get("source") not in MemoField.Source.values:
            continue
        o = MemoField.objects.filter(pk=r.get("id"), financing_type=ftype).first() or MemoField(financing_type=ftype)
        o.order, o.label, o.source = i * 10, label, r["source"]
        o.value = (r.get("value") or "")[:200]
        o.active = bool(r.get("active"))
        o.save()
        keep.add(o.pk)
    MemoField.objects.filter(financing_type=ftype).exclude(pk__in=keep).delete()

    keepc = set()
    for i, c in enumerate(data.get("cols", []), 1):
        title = (c.get("title") or "").strip()[:60]
        if not title:
            continue
        col = SignatureColumn.objects.filter(pk=c.get("id"), financing_type=ftype).first() or SignatureColumn(financing_type=ftype)
        col.order, col.title = i * 10, title
        col.footer = (c.get("footer") or "")[:60]
        col.role = c.get("role") if c.get("role") in Role.values else ""
        col.manual_names = c.get("manual_names") or ""
        col.min_amount, col.max_amount = _dec(c.get("min")), _dec(c.get("max"))
        col.active = bool(c.get("active"))
        col.save()
        keepc.add(col.pk)
        keeps = set()
        for j, s in enumerate(c.get("signers", []), 1):
            name = (s.get("name") or "").strip()[:80]
            if not name:
                continue
            g = Signer.objects.filter(pk=s.get("id"), column=col).first() or Signer(column=col)
            g.order, g.name = j * 10, name
            g.title = (s.get("title") or "")[:80]
            g.active = bool(s.get("active", True))
            if s.get("image_name"):
                g.image = s["image_name"]
            elif not s.get("image"):
                g.image = ""
            g.save()
            keeps.add(g.pk)
        Signer.objects.filter(column=col).exclude(pk__in=keeps).delete()
    SignatureColumn.objects.filter(financing_type=ftype).exclude(pk__in=keepc).delete()
    audit(request.user, "memostudio.save", ftype.code, "", request)
    return JsonResponse({"ok": True, "payload": _payload(ftype)})


@login_required
@require_POST
def upload(request):
    gate = _gate(request)
    if gate:
        return gate
    f = request.FILES.get("file")
    if not f:
        return JsonResponse({"ok": False, "error": "Tidak ada berkas."}, status=400)
    if f.size > 2 * 1024 * 1024:
        return JsonResponse({"ok": False, "error": "Maksimal 2 MB."}, status=400)
    ext = Path(f.name).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        return JsonResponse({"ok": False, "error": "Format: PNG, JPG, WEBP, GIF."}, status=400)
    name = default_storage.save(f"signatures/{uuid.uuid4().hex[:10]}{ext}", f)
    return JsonResponse({"ok": True, "name": name, "url": default_storage.url(name)})


@login_required
@require_POST
def reset(request):
    gate = _gate(request)
    if gate:
        return gate
    ftype = get_object_or_404(FinancingType, pk=request.GET.get("ftype"))
    from .defaults import seed_memo_config
    MemoField.objects.filter(financing_type=ftype).delete()
    SignatureColumn.objects.filter(financing_type=ftype).delete()
    seed_memo_config(ftype)
    audit(request.user, "memostudio.reset", ftype.code, "", request)
    return JsonResponse({"ok": True, "payload": _payload(ftype)})