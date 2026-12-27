from django.urls import path
from . import views, memostudio

urlpatterns = [
    path("", views.application_list, name="app_list"),
    path("alur/", views.workflow_page, name="flow_page"),
    path("form-editor/", views.form_editor_list, name="form_editor_list"),
    path("form-editor/baru/", views.form_editor_new, name="form_editor_new"),
    path("form-editor/<int:tid>/", views.form_editor, name="form_editor"),
    path("form-editor/<int:tid>/hapus/", views.form_editor_delete, name="form_editor_delete"),
    path("form-editor/<int:tid>/duplikasi/", views.form_editor_copy, name="form_editor_copy"),
    path("ekspor/", views.application_export, name="app_export"),
    path("baru/", views.application_new, name="app_new"),
    path("<int:pk>/", views.application_detail, name="app_detail"),
    path("<int:pk>/ubah/", views.application_edit, name="app_edit"),
    path("<int:pk>/memo/", views.memo_print, name="memo_print"),
    path("<int:pk>/form/<int:tid>/", views.form_fill, name="form_fill"),
    path("<int:pk>/form/<int:tid>/cetak/", views.form_print, name="form_print"),
    path("memo-studio/", memostudio.studio, name="memo_studio"),
    path("memo-studio/simpan/", memostudio.save, name="memo_studio_save"),
    path("memo-studio/unggah/", memostudio.upload, name="memo_studio_upload"),
    path("memo-studio/reset/", memostudio.reset, name="memo_studio_reset"),
]
