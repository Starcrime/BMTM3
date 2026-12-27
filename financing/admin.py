from django.contrib import admin

from .formtools import copy_template as _copy_template
from .models import (Application, ExternalFormEntry, ExternalFormSource, FinancingType, FormEntry,
                     FormField, FormSection, FormTemplate, MemoField, RatioPolicy, SignatureColumn,
                     StatusHistory, WorkflowStage)


@admin.register(FinancingType)
class FinancingTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "active", "memo_link")
    actions = ["duplicate"]
    def memo_link(self, obj):
        from django.urls import reverse
        from django.utils.html import format_html
        return format_html('<a href="{}?ftype={}">Studio memo &amp; tanda tangan</a>', reverse("memo_studio"), obj.pk)
    memo_link.short_description = "Memo & tanda tangan"

    @admin.action(description="Duplikasi jenis pembiayaan beserta tahap alur dan form")
    def duplicate(self, request, queryset):
        for t in queryset:
            n = 2
            while FinancingType.objects.filter(code=f"{t.code[:6]}-{n}").exists():
                n += 1
            new = FinancingType.objects.create(code=f"{t.code[:6]}-{n}", name=f"{t.name} (salinan)", active=False)
            for s in t.stages.all():
                s.pk = None
                s.financing_type = new
                s.save()
            for f in t.form_templates.all():
                _copy_template(f, new, f.code, f.name)
        self.message_user(request, "Selesai. Salinan dibuat nonaktif; aktifkan setelah disesuaikan.")


@admin.register(WorkflowStage)
class WorkflowStageAdmin(admin.ModelAdmin):
    list_display = ("financing_type", "order", "name", "role", "range_text", "pass_label",
                    "can_return", "can_reject", "allow_edit", "active")
    list_editable = ("order", "role", "active")
    list_filter = ("financing_type", "role", "active")
    filter_horizontal = ("required_forms",)
    ordering = ("financing_type", "order")
    actions = ["duplicate"]

    @admin.action(description="Duplikasi tahap terpilih")
    def duplicate(self, request, queryset):
        for s in queryset:
            n = 2
            while WorkflowStage.objects.filter(financing_type=s.financing_type, code=f"{s.code[:26]}_{n}").exists():
                n += 1
            forms = list(s.required_forms.all())
            s.pk = None
            s.code, s.name, s.order, s.active = f"{s.code[:26]}_{n}", f"{s.name} (salinan)", s.order + 1, False
            s.save()
            s.required_forms.set(forms)
        self.message_user(request, "Tahap disalin dalam keadaan nonaktif.")


# Form (pertanyaan, skor, kesimpulan) diubah di menu "Editor form" pada laman depan, bukan di sini.


@admin.register(RatioPolicy)
class RatioPolicyAdmin(admin.ModelAdmin):
    list_display = ("financing_type", "cr_percent", "dr_percent", "rf_t1", "rf_t2", "rf_t3",
                    "margin_percent", "eligibility_rule")


class HistoryInline(admin.TabularInline):
    model = StatusHistory
    extra = 0
    readonly_fields = ("from_status", "to_status", "action", "label", "note", "by", "role", "at")
    can_delete = False


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("number", "applicant_name", "status", "item_price", "created_at")
    list_filter = ("status", "financing_type", "source")
    search_fields = ("number", "applicant_name", "nik")
    inlines = [HistoryInline]


@admin.register(ExternalFormSource)
class ExternalFormSourceAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "financing_type", "match_column", "match_by", "sheet_url", "active")
    list_editable = ("active",)
    list_filter = ("financing_type", "active")


@admin.register(ExternalFormEntry)
class ExternalFormEntryAdmin(admin.ModelAdmin):
    list_display = ("source", "label", "application", "pdf_url", "imported_at")
    list_filter = ("source",)
    search_fields = ("label", "row_key", "application__number")
    raw_id_fields = ("application",)


