from django.contrib import admin
from .models import Member


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("name", "member_no", "nik", "phone", "needs_review")
    list_filter = ("needs_review",)
    search_fields = ("name", "member_no", "nik")
