"""Django Admin untuk pengguna, peran, dan audit log.

Profile dibuat otomatis oleh sinyal saat akun dibuat. Form inline tidak boleh membuat Profile kedua,
jadi simpannya memakai update_or_create. Foto dan warna diatur pemiliknya di halaman Pengaturan.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .audit_admin import AuditLogAdmin  # noqa: F401  (mendaftarkan audit log)
from .models import Profile, User


class ProfileInline(admin.StackedInline):
    model = Profile
    fields = ("role", "phone", "is_active")
    can_delete = False
    extra = 1
    max_num = 1
    verbose_name_plural = "Profil dan peran"


@admin.register(User)
class UserAdminWithRole(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "first_name", "last_name", "email", "get_role", "is_staff", "is_active")
    list_filter = ("profile__role", "is_staff", "is_active")
    search_fields = ("username", "first_name", "last_name", "email", "profile__phone")

    @admin.display(description="Peran")
    def get_role(self, obj):
        profile = Profile.objects.filter(user=obj).first()
        return profile.get_role_display() if profile else "-"

    def save_formset(self, request, form, formset, change):
        if formset.model is not Profile:
            return super().save_formset(request, form, formset, change)
        formset.new_objects, formset.changed_objects, formset.deleted_objects = [], [], []
        for f in formset.forms:
            data = getattr(f, "cleaned_data", None)
            if not f.has_changed() or not data or data.get("DELETE"):
                continue
            profile, _ = Profile.objects.update_or_create(
                user=form.instance,
                defaults={"role": data["role"], "phone": data.get("phone", ""),
                          "is_active": data.get("is_active", True)})
            formset.new_objects.append(profile)
