"""Mesin alur berbasis tahap (WorkflowStage) yang diatur Admin, plus aturan akses.

Prinsip: status permohonan = kode tahap tempat ia menunggu. Tahap berlaku menurut nominal pokok.
Mengubah alur (urutan, peran, syarat nominal, tombol) cukup dilakukan di Panel admin > Tahap alur.
"""
from django.db import transaction
from django.db.models import F, Q

from core.models import Role, audit
from core.roles import ADMIN, AO, COMMITTEE, SUPPORT, role_of
from .models import Application as A, StatusHistory, WorkflowStage

RETURNED, APPROVED, REJECTED = "RETURNED", "APPROVED", "REJECTED"
TERMINAL = {APPROVED, REJECTED}
RESUBMIT_ROLES = {SUPPORT, AO}      # siapa boleh mengajukan ulang permohonan yang dikembalikan
SCOPED_ROLES = {COMMITTEE}          # peran yang hanya melihat pengajuan yang melewati tahap miliknya
NOTE_REQUIRED = {"return", "reject"}
LABELS = dict(Role.choices)


class WorkflowError(Exception):
    pass


class Flow:
    """Potret tahap aktif. Muat sekali per permintaan agar tidak mengulang query."""

    def __init__(self, stages):
        self.by_type = {}
        for s in stages:
            self.by_type.setdefault(s.financing_type_id, []).append(s)

    @classmethod
    def load(cls):
        return cls(WorkflowStage.objects.filter(active=True).order_by("order", "id"))

    def applicable(self, app):
        amount = app.financing_amount
        return [s for s in self.by_type.get(app.financing_type_id, []) if s.applies_to(amount)]

    def first(self, app):
        stages = self.applicable(app)
        return stages[0] if stages else None

    def current(self, app):
        return next((s for s in self.applicable(app) if s.code == app.status), None)

    def after(self, app, stage):
        stages = self.applicable(app)
        i = [s.pk for s in stages].index(stage.pk)
        return stages[i + 1] if i + 1 < len(stages) else None


def initial_status(app):
    first = Flow.load().first(app)
    return first.code if first else ""


def available_actions(app, user, flow=None):
    """Aksi yang boleh dilakukan pengguna pada permohonan ini. Admin boleh semua tahap (masa uji)."""
    flow = flow or Flow.load()
    role = role_of(user)
    is_admin = role == ADMIN
    if app.status in TERMINAL:
        return []
    if app.status == RETURNED:
        first = flow.first(app)
        if first and (is_admin or role in RESUBMIT_ROLES):
            return [dict(code="resubmit", label="Ajukan ulang", to=first.code, style="primary")]
        return []
    stage = flow.current(app)
    if stage is None:  # tahap hilang/nonaktif: hanya Admin yang bisa memindahkan
        first = flow.first(app)
        return [dict(code="restart", label="Atur ulang ke tahap awal", to=first.code, style="ghost")] \
            if (is_admin and first) else []
    if not (is_admin or role == stage.role):
        return []
    nxt = flow.after(app, stage)
    acts = [dict(code="pass", label=stage.pass_label or "Teruskan", to=nxt.code if nxt else APPROVED, style="primary")]
    if stage.can_reject:
        acts.append(dict(code="reject", label=stage.reject_label or "Tolak", to=REJECTED, style="danger"))
    if stage.can_return:
        acts.append(dict(code="return", label="Kembalikan ke pemohon", to=RETURNED, style="ghost"))
    return acts


def stage_name(app, flow=None):
    flow = flow or Flow.load()
    stage = flow.current(app)
    return stage.name if stage else ""


def stage_owner(app, flow=None):
    """Siapa yang sedang ditunggu, untuk ditampilkan ke peran lain (hanya lihat)."""
    flow = flow or Flow.load()
    if app.status in TERMINAL:
        return ""
    if app.status == RETURNED:
        return " / ".join(sorted(LABELS.get(r, r) for r in RESUBMIT_ROLES))
    stage = flow.current(app)
    return LABELS.get(stage.role, stage.role) if stage else "Administrator"


def status_options():
    """Pilihan status untuk filter dan counter: semua tahap (sesuai urutan) lalu status akhir."""
    seen = {}
    for code, name in WorkflowStage.objects.order_by("order", "id").values_list("code", "name"):
        seen.setdefault(code, name)
    return list(seen.items()) + [(c, l) for c, l in A.Status.choices]


def visible_applications(user):
    """Permohonan yang boleh dilihat. Peran terbatas (Komite) hanya melihat yang melewati tahapnya."""
    qs = A.objects.select_related("financing_type")
    role = role_of(user)
    if role in SCOPED_ROLES:
        cond = Q(pk__in=[])
        for s in WorkflowStage.objects.filter(active=True, role=role):
            q = Q(financing_type_id=s.financing_type_id)
            if s.min_amount is not None:
                q &= Q(_pokok__gte=s.min_amount)
            if s.max_amount is not None:
                q &= Q(_pokok__lt=s.max_amount)
            cond |= q
        qs = qs.annotate(_pokok=F("item_price") - F("down_payment")).filter(cond)
    return qs


def can_create(user):
    return role_of(user) in (AO, ADMIN)


def can_edit(app, user, flow=None):
    """AO mengubah data hanya di tahap yang mengizinkan atau saat dikembalikan."""
    if not can_create(user) or app.status in TERMINAL:
        return False
    if app.status == RETURNED:
        return True
    stage = (flow or Flow.load()).current(app)
    return bool(stage and stage.allow_edit)


@transaction.atomic
def perform(app, user, code, note="", request=None):
    """Jalankan satu aksi: validasi hak akses, ubah status, simpan riwayat dan audit."""
    flow = Flow.load()
    match = next((a for a in available_actions(app, user, flow) if a["code"] == code), None)
    if not match:
        raise WorkflowError("Aksi tidak tersedia untuk peran Anda pada tahap ini.")
    note = (note or "").strip()
    if code in NOTE_REQUIRED and not note:
        raise WorkflowError("Catatan wajib diisi untuk aksi ini.")
    stage = flow.current(app)
    if code == "pass" and stage:
        from .formengine import missing_forms
        missing = missing_forms(app, stage)
        if missing:
            raise WorkflowError("Lengkapi form wajib dulu: " + ", ".join(missing))
    if code in ("pass", "reject", "return"):
        label = f"{stage.name}: {match['label']}"
    elif code == "resubmit":
        label = "Diajukan ulang"
    else:
        label = "Diatur ulang oleh Admin"
    old = app.status
    app.status = match["to"]
    app.save(update_fields=["status", "updated_at"])
    StatusHistory.objects.create(application=app, from_status=old, to_status=app.status, action=code,
                                 label=label, note=note, by=user, role=role_of(user) or "")
    audit(user, f"workflow.{code}", app.number, f"{old} -> {app.status}. {note}", request)
    return app


def queue_for(user):
    """Permohonan yang menunggu tindakan pengguna ini."""
    flow = Flow.load()
    active = visible_applications(user).exclude(status__in=TERMINAL)
    return [a for a in active if available_actions(a, user, flow)]
