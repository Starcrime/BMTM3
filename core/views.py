import mimetypes
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView, redirect_to_login
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count
from django.db.models.functions import Coalesce
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils._os import safe_join

from financing import workflow
from django.forms import modelformset_factory

from financing.forms import RatioPolicyForm
from financing.models import FinancingType, RatioPolicy
from .forms import AppSettingForm, ProfileForm
from .models import AppSetting, Profile, audit
from .roles import ADMIN, role_of


@login_required
def dashboard(request):
    visible = workflow.visible_applications(request.user)
    counts = {r["status"]: r["n"] for r in visible.order_by().values("status").annotate(n=Count("id"))}
    stats = [(c, l, counts.get(c, 0)) for c, l in workflow.status_options()]
    flow = workflow.Flow.load()
    newest = list(visible.annotate(tgl=Coalesce("submitted_at", "created_at")).order_by("-tgl", "-id")[:5])
    todo = workflow.queue_for(request.user)
    for a in newest + todo[:5]:
        a.owner = workflow.stage_owner(a, flow)
    return render(request, "dashboard.html", {
        "stats": stats, "newest": newest, "todo": todo[:5], "todo_total": len(todo)})


def media_file(request, path):
    """Sajikan berkas unggahan. Logo (branding/) terbuka untuk halaman login, lainnya wajib login."""
    if not path.startswith("branding/") and not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    try:
        full = Path(safe_join(settings.MEDIA_ROOT, path))
    except Exception:
        raise Http404
    if not full.is_file():
        raise Http404
    resp = FileResponse(open(full, "rb"), content_type=mimetypes.guess_type(full.name)[0] or "application/octet-stream")
    resp["Cache-Control"] = "private, max-age=300"
    return resp


@login_required
def settings_page(request):
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)
    org = AppSetting.get()
    is_admin = role_of(user) == ADMIN
    pform = ProfileForm(prefix="p", initial={
        "first_name": user.first_name, "last_name": user.last_name, "phone": profile.phone,
        "use_custom_color": bool(profile.theme_color), "theme_color": profile.theme_color or org.primary_color})
    oform = AppSettingForm(instance=org, prefix="o")
    for ft in FinancingType.objects.all():
        RatioPolicy.for_type(ft)
    RatioSet = modelformset_factory(RatioPolicy, form=RatioPolicyForm, extra=0)
    ratio_qs = RatioPolicy.objects.select_related("financing_type").order_by("financing_type__name")
    rformset = RatioSet(queryset=ratio_qs, prefix="r")
    if request.method == "POST":
        if "save_profile" in request.POST:
            pform = ProfileForm(request.POST, request.FILES, prefix="p")
            if pform.is_valid():
                cd = pform.cleaned_data
                user.first_name, user.last_name = cd["first_name"], cd["last_name"]
                user.save(update_fields=["first_name", "last_name"])
                profile.phone = cd["phone"]
                if cd["remove_photo"] and profile.photo:
                    profile.photo.delete(save=False)
                    profile.photo = ""
                if cd.get("photo"):
                    if profile.photo:
                        profile.photo.delete(save=False)
                    profile.photo.save(cd["photo"].name, cd["photo"], save=False)
                profile.theme_color = cd["theme_color"] if cd["use_custom_color"] else ""
                profile.save()
                audit(user, "settings.profile", user.username, "", request)
                messages.success(request, "Profil disimpan.")
                return redirect("settings")
        elif "save_app" in request.POST and is_admin:
            oform = AppSettingForm(request.POST, request.FILES, instance=org, prefix="o")
            if oform.is_valid():
                new_logo = request.FILES.get("o-logo")
                old_logo = AppSetting.objects.get(pk=org.pk).logo
                obj = oform.save(commit=False)
                if oform.cleaned_data["remove_logo"] and not new_logo:
                    obj.logo = ""
                obj.save()
                if (new_logo or oform.cleaned_data["remove_logo"]) and old_logo and old_logo.name != (obj.logo.name if obj.logo else ""):
                    old_logo.delete(save=False)
                audit(user, "settings.app", obj.app_name, "", request)
                messages.success(request, "Tampilan aplikasi disimpan.")
                return redirect("settings")
        elif "save_ratio" in request.POST and is_admin:
            rformset = RatioSet(request.POST, queryset=ratio_qs, prefix="r")
            if rformset.is_valid():
                rformset.save()
                audit(user, "settings.ratio", "CR/DR", "", request)
                messages.success(request, "Batas CR dan DR disimpan.")
                return redirect("settings")
    return render(request, "core/settings.html", {"pform": pform, "oform": oform, "is_admin": is_admin,
                                                    "profile": profile, "org": org, "rformset": rformset})


class PasswordChange(SuccessMessageMixin, PasswordChangeView):
    template_name = "registration/password_change_form.html"
    success_url = reverse_lazy("settings")
    success_message = "Kata sandi diganti."
