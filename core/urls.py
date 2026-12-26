from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("masuk/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("keluar/", auth_views.LogoutView.as_view(), name="logout"),
    path("pengaturan/", views.settings_page, name="settings"),
    path("pengaturan/sandi/", views.PasswordChange.as_view(), name="password_change"),
    path("berkas/<path:path>", views.media_file, name="media_file"),
]
