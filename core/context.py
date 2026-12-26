import os

from django.contrib.staticfiles import finders

from . import theme
from .models import AppSetting, Profile, Role
from .roles import ADMIN, AO, COMMITTEE, SUPPORT, role_of


def _css_version():
    """Penanda versi app.css (waktu ubah berkas) agar browser selalu memuat CSS terbaru setelah update."""
    path = finders.find("css/app.css")
    try:
        return str(int(os.path.getmtime(path))) if path else "0"
    except OSError:
        return "0"


def nav(request):
    user = request.user
    role = role_of(user)
    org = AppSetting.get()
    profile = Profile.objects.filter(user=user).first() if user.is_authenticated else None
    color = profile.theme_color if (profile and profile.theme_color) else org.primary_color
    return {
        "user_role": role, "is_admin_role": role == ADMIN,
        "role_label": dict(Role.choices).get(role, "") if role else "",
        "can_create": role in (AO, ADMIN),
        "can_import": role in (SUPPORT, AO, ADMIN),
        "can_members": bool(role) and role != COMMITTEE,
        # Tampilan
        "app_name": org.app_name, "logo_name": org.logo.name if org.logo else "",
        "avatar_name": profile.photo.name if (profile and profile.photo) else "",
        "theme": theme.palette(color), "css_version": _css_version(),
    }
