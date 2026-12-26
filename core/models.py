import uuid
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class User(AbstractUser):
    class Meta:
        db_table = "core_user"
        verbose_name = "Pengguna"
        verbose_name_plural = "Pengguna"


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Administrator"
    SUPPORT = "SUPPORT", "Unit Support"
    AO = "AO", "Account Officer"
    MANAGER = "MANAGER", "Manager"
    KOMITE = "KOMITE", "Komite Pembiayaan"
    KETUA = "KETUA", "Ketua"


def upload_avatar(instance, filename):
    return f"avatars/{instance.user_id}-{uuid.uuid4().hex[:8]}{Path(filename).suffix.lower()}"


def upload_logo(instance, filename):
    return f"branding/logo-{uuid.uuid4().hex[:8]}{Path(filename).suffix.lower()}"


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SUPPORT)
    phone = models.CharField(max_length=30, blank=True)
    photo = models.FileField("Foto", upload_to=upload_avatar, blank=True)
    theme_color = models.CharField("Warna tema pribadi", max_length=7, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "core_profile"

    def __str__(self):
        return f"{self.user} ({self.get_role_display()})"


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    """Setiap akun baru otomatis punya Profile."""
    if created:
        Profile.objects.get_or_create(
            user=instance, defaults={"role": Role.ADMIN if instance.is_superuser else Role.SUPPORT})


class AppSetting(models.Model):
    """Tampilan aplikasi (satu baris saja): nama, logo, warna utama bawaan."""
    app_name = models.CharField("Nama aplikasi", max_length=60, default="BMT M3")
    logo = models.FileField("Logo", upload_to=upload_logo, blank=True)
    primary_color = models.CharField("Warna utama", max_length=7, default="#0f4c45")

    @classmethod
    def get(cls):
        return cls.objects.first() or cls.objects.create()

    def __str__(self):
        return self.app_name


class AuditLog(models.Model):
    """Jejak siapa melakukan apa dan kapan. Hanya ditambah, tidak diubah."""
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=60)
    target = models.CharField(max_length=120, blank=True)
    detail = models.TextField(blank=True)
    request_id = models.CharField(max_length=16, blank=True)

    class Meta:
        ordering = ["-created_at"]


def audit(user, action, target="", detail="", request=None):
    AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action, target=str(target)[:120], detail=detail,
        request_id=getattr(request, "request_id", "") if request else "")
