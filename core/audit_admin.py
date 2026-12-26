"""Tampilan audit log di Django Admin (hanya baca). Diimpor dari core/admin.py."""
from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "target", "request_id")
    list_filter = ("action",)
    search_fields = ("target", "detail")

    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
