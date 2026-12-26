from django import forms
from django.utils import timezone

from members.models import match_or_create
from .models import Application


class ApplicationForm(forms.ModelForm):
    """Formulir Mrbh 01, diisi dan diubah oleh AO."""
    member_no = forms.CharField(label="Nomor anggota", required=False)

    class Meta:
        model = Application
        fields = ["financing_type", "applicant_name", "nik", "phone", "address",
                  "item_name", "item_type", "item_spec", "item_price", "down_payment", "tenor_months",
                  "income_salary", "income_business", "income_other",
                  "exp_rent", "exp_electricity", "exp_transport", "exp_education",
                  "exp_comm", "exp_living", "exp_other", "exp_other_installment",
                  "ktp_url", "kk_url", "signature_url"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2}), "item_spec": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            if isinstance(f, forms.DecimalField):   # kolom uang: tampil petunjuk "Rp ..." saat mengetik
                f.widget.attrs.update({"class": "money", "inputmode": "numeric", "min": "0"})
        if self.instance.pk:
            self.fields["member_no"].initial = self.instance.member.member_no

    def save(self, commit=True):
        app = super().save(commit=False)
        member_no = self.cleaned_data.get("member_no", "")
        if app.pk is None:
            app.member, _ = match_or_create(member_no, app.nik, app.applicant_name, app.phone, app.address)
            app.source = Application.Source.OFFICE
            app.submitted_at = timezone.now()
            if not app.number:
                app.number = f"{app.financing_type.code}-{timezone.localtime():%Y%m%d%H%M%S}"
        elif {"member_no", "nik"} & set(self.changed_data):
            app.member, _ = match_or_create(member_no, app.nik, app.applicant_name, app.phone, app.address)
        if commit:
            app.save()
        return app


SECTIONS = [
    ("Data pemohon", ["financing_type", "member_no", "applicant_name", "nik", "phone", "address"]),
    ("Barang yang dibiayai", ["item_name", "item_type", "item_spec", "item_price", "down_payment", "tenor_months"]),
    ("Pendapatan per bulan", ["income_salary", "income_business", "income_other"]),
    ("Pengeluaran per bulan", ["exp_rent", "exp_electricity", "exp_transport", "exp_education",
                               "exp_comm", "exp_living", "exp_other", "exp_other_installment"]),
    ("Lampiran (tautan)", ["ktp_url", "kk_url", "signature_url"]),
]


def sectioned(form):
    return [(title, [form[n] for n in names]) for title, names in SECTIONS]


from .models import RatioPolicy  # noqa: E402


class RatioPolicyForm(forms.ModelForm):
    class Meta:
        model = RatioPolicy
        fields = ["cr_percent", "dr_percent", "eligibility_rule", "rf_t1", "rf_t2", "rf_t3", "margin_percent"]

    def clean(self):
        d = super().clean()
        for name in ("cr_percent", "dr_percent"):
            v = d.get(name)
            if v is not None and not (0 < v <= 100):
                self.add_error(name, "Isi antara 0 sampai 100 persen.")
        v = [d.get(f"rf_t{i}") for i in (1, 2, 3)]
        if None not in v and not (0 < v[0] < v[1] < v[2]):
            raise forms.ValidationError("Batas fasilitas/pendapatan harus menaik: batas 1 < batas 2 < batas 3.")
        if d.get("margin_percent") is not None and d["margin_percent"] < 0:
            self.add_error("margin_percent", "Margin tidak boleh negatif.")
        return d
