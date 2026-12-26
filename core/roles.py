"""Konstanta peran (sama dengan nilai di Profile.Role) dan helper hak akses."""
SUPPORT, AO, MANAGER, COMMITTEE, CHAIR, ADMIN = (
    "SUPPORT", "AO", "MANAGER", "KOMITE", "KETUA", "ADMIN")


def role_of(user):
    """Peran pengguna. Superuser dianggap ADMIN. Tidak bergantung pada related_name Profile."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMIN
    from .models import Profile
    profile = Profile.objects.filter(user=user).only("role").first()
    return profile.role if profile else None
