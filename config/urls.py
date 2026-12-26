from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("anggota/", include("members.urls")),
    path("pembiayaan/", include("financing.urls")),
    path("impor/", include("intake.urls")),
]
