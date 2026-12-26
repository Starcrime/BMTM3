from pathlib import Path

from django import forms

from . import theme
from .models import AppSetting

ALLOWED = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_BYTES = 2 * 1024 * 1024


def validate_image(f):
    if Path(f.name).suffix.lower() not in ALLOWED:
        raise forms.ValidationError("Format harus PNG, JPG, WEBP, atau GIF.")
    if f.size > MAX_BYTES:
        raise forms.ValidationError("Ukuran maksimal 2 MB.")


COLOR = forms.TextInput(attrs={"type": "color"})


class ProfileForm(forms.Form):
    first_name = forms.CharField(label="Nama depan", max_length=150, required=False)
    last_name = forms.CharField(label="Nama belakang", max_length=150, required=False)
    phone = forms.CharField(label="No HP", max_length=30, required=False)
    photo = forms.FileField(label="Foto profil", required=False, widget=forms.FileInput(attrs={"accept": "image/*"}),
                            validators=[validate_image])
    remove_photo = forms.BooleanField(label="Hapus foto", required=False)
    use_custom_color = forms.BooleanField(label="Pakai warna pribadi (kosong = ikut warna bawaan)", required=False)
    theme_color = forms.CharField(label="Warna pribadi", required=False, widget=COLOR)

    def clean(self):
        data = super().clean()
        if data.get("use_custom_color") and not theme.is_valid_brand(data.get("theme_color")):
            self.add_error("theme_color", "Warna terlalu terang atau tidak valid. Pilih warna yang lebih gelap agar teks putih terbaca.")
        return data


class AppSettingForm(forms.ModelForm):
    remove_logo = forms.BooleanField(label="Hapus logo", required=False)

    class Meta:
        model = AppSetting
        fields = ["app_name", "logo", "primary_color"]
        widgets = {"logo": forms.FileInput(attrs={"accept": "image/*"}), "primary_color": COLOR}

    def clean_logo(self):
        f = self.cleaned_data.get("logo")
        if f and hasattr(f, "size") and not getattr(f, "_committed", True):
            validate_image(f)
        return f

    def clean_primary_color(self):
        c = self.cleaned_data["primary_color"]
        if not theme.is_valid_brand(c):
            raise forms.ValidationError("Warna terlalu terang atau tidak valid. Pilih warna yang lebih gelap agar teks putih terbaca.")
        return c
