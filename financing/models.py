import re
import time
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from core.models import Role, User
from members.models import Member

RESERVED = {"RETURNED", "APPROVED", "REJECTED"}


def rp(n):
    return "Rp " + f"{int(n):,}".replace(",", ".")


class FinancingType(models.Model):
    """Jenis pembiayaan (Murabahah, dst). Jenis baru = baris baru dengan tahap alurnya sendiri."""
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=60)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class WorkflowStage(models.Model):
    """Satu tahap dalam alur. Urutan, peran, dan syarat nominal diatur Admin tanpa mengubah kode.

    Permohonan menunggu di tahap yang kodenya sama dengan statusnya. Setelah tahap terakhir yang
    berlaku diteruskan, permohonan menjadi Disetujui.
    """
    financing_type = models.ForeignKey(FinancingType, on_delete=models.CASCADE, related_name="stages")
    order = models.PositiveIntegerField("Urutan", default=10)
    code = models.CharField("Kode", max_length=30,
                            help_text="Huruf besar, angka, garis bawah. Jangan diubah setelah dipakai.")
    name = models.CharField("Nama tahap", max_length=80)
    role = models.CharField("Dikerjakan oleh", max_length=20, choices=Role.choices)
    min_amount = models.DecimalField("Berlaku jika pokok mulai (Rp)", max_digits=16, decimal_places=0,
                                     null=True, blank=True, help_text="Kosong = tanpa batas bawah.")
    max_amount = models.DecimalField("Berlaku jika pokok di bawah (Rp)", max_digits=16, decimal_places=0,
                                     null=True, blank=True, help_text="Kosong = tanpa batas atas.")
    pass_label = models.CharField("Tombol teruskan", max_length=60, default="Teruskan")
    can_return = models.BooleanField("Boleh dikembalikan ke pemohon", default=True)
    can_reject = models.BooleanField("Boleh menolak", default=False)
    reject_label = models.CharField("Tombol tolak", max_length=60, default="Tolak", blank=True)
    allow_edit = models.BooleanField("AO boleh mengubah data di tahap ini", default=False)
    active = models.BooleanField("Aktif", default=True)
    required_forms = models.ManyToManyField("FormTemplate", blank=True, related_name="required_by",
                                            verbose_name="Form wajib lengkap sebelum diteruskan")

    class Meta:
        ordering = ["financing_type", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["financing_type", "code"], name="uniq_stage_code")]
        verbose_name = "Tahap alur"
        verbose_name_plural = "Tahap alur"

    def __str__(self):
        return f"{self.order}. {self.name}"

    def applies_to(self, amount):
        return ((self.min_amount is None or amount >= self.min_amount)
                and (self.max_amount is None or amount < self.max_amount))

    @property
    def range_text(self):
        lo, hi = self.min_amount, self.max_amount
        if lo is None and hi is None:
            return "Semua nominal"
        if hi is None:
            return f"Pokok ≥ {rp(lo)}"
        if lo is None:
            return f"Pokok < {rp(hi)}"
        return f"Pokok {rp(lo)} sampai < {rp(hi)}"

    def clean(self):
        if not re.fullmatch(r"[A-Z0-9_]+", self.code or ""):
            raise ValidationError({"code": "Kode hanya boleh huruf besar, angka, dan garis bawah."})
        if self.code in RESERVED:
            raise ValidationError({"code": "Kode ini dipakai sistem (RETURNED, APPROVED, REJECTED)."})
        if self.min_amount is not None and self.max_amount is not None and self.min_amount >= self.max_amount:
            raise ValidationError("Batas bawah harus lebih kecil dari batas atas.")


_NAMES = {"t": 0.0, "d": {}}


def stage_names():
    """Cache nama tahap (kedaluwarsa 30 detik) untuk menampilkan status tanpa query berulang."""
    if time.time() - _NAMES["t"] > 30:
        _NAMES["d"] = {(s.financing_type_id, s.code): s.name for s in WorkflowStage.objects.all()}
        _NAMES["t"] = time.time()
    return _NAMES["d"]


@receiver([post_save, post_delete], sender=WorkflowStage)
def _clear_stage_names(**kwargs):
    _NAMES["t"] = 0.0


class Application(models.Model):
    class Status(models.TextChoices):
        RETURNED = "RETURNED", "Dikembalikan ke pemohon"
        APPROVED = "APPROVED", "Disetujui"
        REJECTED = "REJECTED", "Ditolak"

    class Source(models.TextChoices):
        SHEET = "SHEET", "Google Form"
        OFFICE = "OFFICE", "Input di kantor"

    number = models.CharField("No permohonan", max_length=40, unique=True)
    financing_type = models.ForeignKey(FinancingType, on_delete=models.PROTECT)
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="applications")
    # Berisi kode tahap tempat permohonan menunggu, atau RETURNED / APPROVED / REJECTED.
    status = models.CharField(max_length=30, blank=True, default="", db_index=True)
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.OFFICE)
    submitted_at = models.DateTimeField("Waktu pengajuan", null=True, blank=True)

    applicant_name = models.CharField("Nama lengkap", max_length=150)
    nik = models.CharField("NIK", max_length=20, blank=True)
    phone = models.CharField("No HP", max_length=30, blank=True)
    address = models.TextField("Alamat", blank=True)

    item_name = models.CharField("Nama barang", max_length=150)
    item_type = models.CharField("Tipe barang", max_length=100, blank=True)
    item_spec = models.TextField("Spesifikasi", blank=True)
    item_price = models.DecimalField("Estimasi harga", max_digits=16, decimal_places=0, default=0)
    down_payment = models.DecimalField("DP / uang muka", max_digits=16, decimal_places=0, default=0)
    tenor_months = models.PositiveIntegerField("Tenor (bulan)", default=12)

    income_salary = models.DecimalField("Gaji", max_digits=16, decimal_places=0, default=0)
    income_business = models.DecimalField("Usaha", max_digits=16, decimal_places=0, default=0)
    income_other = models.DecimalField("Pendapatan lain", max_digits=16, decimal_places=0, default=0)

    exp_rent = models.DecimalField("Sewa rumah", max_digits=16, decimal_places=0, default=0)
    exp_electricity = models.DecimalField("Listrik", max_digits=16, decimal_places=0, default=0)
    exp_transport = models.DecimalField("Transportasi", max_digits=16, decimal_places=0, default=0)
    exp_education = models.DecimalField("Pendidikan", max_digits=16, decimal_places=0, default=0)
    exp_comm = models.DecimalField("Komunikasi", max_digits=16, decimal_places=0, default=0)
    exp_living = models.DecimalField("Biaya hidup", max_digits=16, decimal_places=0, default=0)
    exp_other = models.DecimalField("Biaya lain", max_digits=16, decimal_places=0, default=0)
    exp_other_installment = models.DecimalField("Cicilan tempat lain", max_digits=16, decimal_places=0, default=0)


    ktp_url = models.URLField("KTP", max_length=500, blank=True)
    kk_url = models.URLField("KK", max_length=500, blank=True)
    signature_url = models.URLField("Tanda tangan", max_length=500, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.number

    def save(self, *args, **kwargs):
        if not self.status:  # permohonan baru masuk ke tahap pertama yang berlaku
            from .workflow import initial_status
            self.status = initial_status(self)
        super().save(*args, **kwargs)

    def get_status_display(self):
        if self.status in self.Status.values:
            return self.Status(self.status).label
        return stage_names().get((self.financing_type_id, self.status), self.status or "Belum ada alur")

    @property
    def badge(self):
        return self.status if self.status in RESERVED else "PROGRESS"

    # --- Perhitungan penilaian awal (bahan bagi AO, bukan keputusan) ---
    @property
    def financing_amount(self):
        return max(self.item_price - self.down_payment, Decimal(0))

    @property
    def total_income(self):
        return self.income_salary + self.income_business + self.income_other

    @property
    def total_expense(self):
        return (self.exp_rent + self.exp_electricity + self.exp_transport + self.exp_education
                + self.exp_comm + self.exp_living + self.exp_other + self.exp_other_installment)

    @property
    def surplus(self):
        return self.total_income - self.total_expense

    @property
    def principal_per_month(self):
        return (self.financing_amount / self.tenor_months) if self.tenor_months else Decimal(0)

    @property
    def burden_ratio(self):
        if self.surplus <= 0:
            return None
        return (self.principal_per_month / self.surplus * 100).quantize(Decimal("1"))


class StatusHistory(models.Model):
    """Setiap perpindahan tahap: siapa, kapan, dan catatannya."""
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=30, blank=True)
    to_status = models.CharField(max_length=30)
    action = models.CharField(max_length=30)
    label = models.CharField(max_length=140, blank=True, default="")
    note = models.TextField(blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    role = models.CharField(max_length=20, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["at", "id"]


# ---------------------------------------------------------------------------
# Analisa rasio CR dan DR
# ---------------------------------------------------------------------------
class RatioPolicy(models.Model):
    """Batas kelayakan angsuran per jenis pembiayaan (diatur Admin di Pengaturan).

    CR (Cash Ratio)       : batas angsuran = CR% x pendapatan per bulan.
    DR (Disposable Ratio) : batas angsuran = DR% x (pendapatan - pengeluaran) per bulan.
    Angsuran di atas batas = tidak layak menurut rasio itu. Kebijakan menggabungkan CR dan DR dipilih di sini.
    RF (fasilitas / pendapatan tahunan) dipakai untuk butir Capacity d di MRBH05b.
    """
    RULES = [("BOTH", "CR dan DR keduanya harus layak"), ("ANY", "Cukup salah satu layak (CR atau DR)"),
             ("CR", "Hanya CR yang menentukan"), ("DR", "Hanya DR yang menentukan"),
             ("INFO", "Hanya informasi, tanpa kesimpulan")]

    financing_type = models.OneToOneField(FinancingType, verbose_name="Jenis pembiayaan", on_delete=models.CASCADE, related_name="ratio_policy")
    cr_percent = models.DecimalField("CR: maksimal angsuran dari pendapatan (%)", max_digits=5, decimal_places=1, default=30)
    dr_percent = models.DecimalField("DR: maksimal angsuran dari sisa pendapatan setelah pengeluaran (%)", max_digits=5,
                                     decimal_places=1, default=80)
    eligibility_rule = models.CharField("Kebijakan kelayakan", max_length=4, choices=RULES, default="BOTH")
    rf_t1 = models.DecimalField("Scoring MRBH05b butir Capacity (d): skor 4 jika fasilitas/pendapatan tahunan maksimal (%)", max_digits=6, decimal_places=1, default=19)
    rf_t2 = models.DecimalField("Scoring MRBH05b butir Capacity (d): skor 3 jika maksimal (%)", max_digits=6, decimal_places=1, default=29)
    rf_t3 = models.DecimalField("Scoring MRBH05b butir Capacity (d): skor 2 jika maksimal (%), di atasnya skor 1", max_digits=6, decimal_places=1, default=35)
    margin_percent = models.DecimalField("Margin murabahah (% per tahun, flat)", max_digits=5, decimal_places=2,
                                         default=0, help_text="Dipakai menghitung angsuran. Isi sesuai kebijakan BMT M3.")

    class Meta:
        verbose_name = "Batas analisa rasio"
        verbose_name_plural = "Batas analisa rasio"

    @classmethod
    def for_type(cls, ftype):
        return cls.objects.get_or_create(financing_type=ftype)[0]

    def __str__(self):
        return f"Rasio {self.financing_type}"


# ---------------------------------------------------------------------------
# Mesin form yang bisa diedit dan diduplikasi
# ---------------------------------------------------------------------------
class FormTemplate(models.Model):
    """Definisi form (checklist, scoring, dst) yang diisi pada permohonan."""
    financing_type = models.ForeignKey(FinancingType, on_delete=models.CASCADE, related_name="form_templates")
    code = models.CharField("Kode form", max_length=20, help_text="Contoh: MRBH04")
    name = models.CharField("Nama form", max_length=150)
    description = models.TextField("Petunjuk pengisian", blank=True)
    scored = models.BooleanField("Ada skor", default=False)
    conclusions_text = models.TextField(
        "Kesimpulan berdasarkan skor", blank=True,
        help_text="Satu baris per kesimpulan: skor minimal = teks. Contoh: 75 = Permohonan diterima")
    percent_mode = models.BooleanField("Nilai kesimpulan dalam persen dari skor maksimum", default=False)
    fill_role = models.CharField("Diisi oleh", max_length=20, choices=Role.choices, default="AO")
    order = models.PositiveIntegerField("Urutan", default=10)
    active = models.BooleanField("Aktif", default=True)

    class Meta:
        ordering = ["financing_type", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["financing_type", "code"], name="uniq_form_code")]
        verbose_name = "Form"
        verbose_name_plural = "Form"

    def __str__(self):
        return f"{self.code} {self.name}"


class FormSection(models.Model):
    template = models.ForeignKey(FormTemplate, on_delete=models.CASCADE, related_name="sections")
    order = models.PositiveIntegerField("Urutan", default=10)
    title = models.CharField("Judul bagian", max_length=150)
    standard_score = models.DecimalField("Skor standar", max_digits=6, decimal_places=1, null=True, blank=True,
                                         help_text="Kosong = otomatis dari jumlah skor tertinggi tiap pertanyaan.")

    class Meta:
        ordering = ["template", "order", "id"]
        verbose_name = "Bagian form"
        verbose_name_plural = "Bagian form"

    def __str__(self):
        return f"{self.template.code} / {self.title}"


class FormField(models.Model):
    class Kind(models.TextChoices):
        CHOICE = "CHOICE", "Pilihan"
        TEXT = "TEXT", "Teks pendek"
        LONG = "LONG", "Teks panjang"
        NUMBER = "NUMBER", "Angka"
        DATE = "DATE", "Tanggal"

    section = models.ForeignKey(FormSection, on_delete=models.CASCADE, related_name="fields")
    order = models.PositiveIntegerField("Urutan", default=10)
    label = models.CharField("Pertanyaan / isian", max_length=300)
    kind = models.CharField("Jenis", max_length=8, choices=Kind.choices, default=Kind.CHOICE)
    required = models.BooleanField("Wajib diisi", default=True)
    options_text = models.TextField("Pilihan jawaban", blank=True,
                                    help_text="Satu baris per pilihan. Beri skor dengan: teks pilihan = 4")
    auto_source = models.CharField("Saran otomatis dari", max_length=4, blank=True,
                                   choices=[("", "Tidak ada"), ("RF", "Rasio fasilitas / pendapatan tahunan")],
                                   help_text="Sistem memilihkan jawaban yang skornya sama dengan skor rasio tersebut (bisa diubah AO).")

    class Meta:
        ordering = ["section", "order", "id"]
        verbose_name = "Pertanyaan form"
        verbose_name_plural = "Pertanyaan form"

    def __str__(self):
        return self.label[:60]


class FormEntry(models.Model):
    """Isian satu form untuk satu permohonan."""
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="form_entries")
    template = models.ForeignKey(FormTemplate, on_delete=models.PROTECT, related_name="entries")
    answers = models.JSONField(default=dict)
    section_scores = models.JSONField(default=dict)
    total_score = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    conclusion = models.CharField(max_length=120, blank=True, default="")
    complete = models.BooleanField(default=False)
    filled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["application", "template"], name="uniq_entry")]


# ---------------------------------------------------------------------------
# Formulir pendukung dari Google Form (MRBH02A, 02B, 03): sistem menarik PDF yang sudah dibuat
# ---------------------------------------------------------------------------
MATCH_CHOICES = [("number", "No permohonan"), ("nik", "NIK pemohon"), ("member_no", "Nomor anggota")]


class ExternalFormSource(models.Model):
    financing_type = models.ForeignKey(FinancingType, on_delete=models.CASCADE, related_name="external_sources")
    code = models.CharField("Kode", max_length=20)
    name = models.CharField("Nama formulir", max_length=150)
    sheet_url = models.CharField("Tautan Google Sheet", max_length=500, blank=True,
                                 help_text="Tautan Sheet jawaban Form (tab yang berisi PDF URL). Dibagikan ke 'siapa saja yang memiliki link'.")
    match_column = models.CharField("Kolom pencocok", max_length=60, default="No Formulir",
                                    help_text="Nama kolom di Sheet yang berisi nomor/NIK pemohon.")
    match_by = models.CharField("Dicocokkan dengan", max_length=10, choices=MATCH_CHOICES, default="number")
    fallback_column = models.CharField("Kolom cadangan", max_length=60, blank=True,
                                       help_text="Dipakai bila pencocokan utama gagal. Boleh kosong.")
    fallback_by = models.CharField("Cadangan dicocokkan dengan", max_length=10, choices=MATCH_CHOICES, default="nik")
    label_column = models.CharField("Kolom nama (tampilan)", max_length=60, blank=True)
    pdf_column = models.CharField("Kolom tautan PDF", max_length=60, default="PDF URL")
    active = models.BooleanField("Aktif", default=True)

    class Meta:
        ordering = ["financing_type", "code"]
        constraints = [models.UniqueConstraint(fields=["financing_type", "code"], name="uniq_ext_source")]
        verbose_name = "Sumber formulir pendukung"
        verbose_name_plural = "Sumber formulir pendukung"

    def __str__(self):
        return f"{self.code} {self.name}"


class ExternalFormEntry(models.Model):
    source = models.ForeignKey(ExternalFormSource, on_delete=models.CASCADE, related_name="entries")
    application = models.ForeignKey(Application, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="external_entries")
    row_key = models.CharField(max_length=200)
    label = models.CharField("Nama", max_length=200, blank=True)
    pdf_url = models.CharField("Tautan PDF", max_length=500, blank=True)
    data = models.JSONField(default=dict)
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-imported_at"]
        constraints = [models.UniqueConstraint(fields=["source", "row_key"], name="uniq_ext_entry")]
        verbose_name = "Isian formulir pendukung"
        verbose_name_plural = "Isian formulir pendukung"


class MemoField(models.Model):
    """Satu baris data pada memo usulan cetak; isi dan urutannya diatur Admin."""
    class Source(models.TextChoices):
        NUMBER = "NUMBER", "Nomor permohonan"
        DATE = "DATE", "Tanggal cetak"
        APPLICANT = "APPLICANT", "Nama pemohon"
        NIK_MEMBER = "NIK_MEMBER", "NIK dan nomor anggota"
        ADDRESS = "ADDRESS", "Alamat pemohon"
        ITEM = "ITEM", "Objek murabahah"
        PRICE_DP = "PRICE_DP", "Harga dan DP"
        POKOK_TENOR = "POKOK_TENOR", "Pokok pembiayaan dan tenor"
        INSTALLMENT = "INSTALLMENT", "Angsuran per bulan dan margin"
        CRDR = "CRDR", "Analisa CR dan DR beserta kesimpulan"
        RF = "RF", "Fasilitas per pendapatan tahunan"
        SCORING = "SCORING", "Hasil scoring (form berskor)"
        AO = "AO", "Nama AO penyusun memo"
        PHONE = "PHONE", "No HP pemohon"
        STATUS = "STATUS", "Status permohonan saat ini"
        TEXT = "TEXT", "Teks tetap (isi kolom Nilai)"
    financing_type = models.ForeignKey(FinancingType, on_delete=models.CASCADE, related_name="memo_fields")
    order = models.PositiveIntegerField("Urutan", default=10)
    label = models.CharField("Label", max_length=80)
    source = models.CharField("Sumber data", max_length=12, choices=Source.choices)
    value = models.CharField("Nilai (khusus sumber Teks tetap)", max_length=200, blank=True)
    active = models.BooleanField("Aktif", default=True)

    class Meta:
        ordering = ["financing_type", "order", "id"]
        verbose_name = "Baris data memo"
        verbose_name_plural = "Baris data memo"

    def __str__(self):
        return f"{self.order}. {self.label}"


class SignatureColumn(models.Model):
    """Satu kolom tanda tangan pada memo cetak; berlaku menurut nominal pokok."""
    financing_type = models.ForeignKey(FinancingType, on_delete=models.CASCADE, related_name="signature_columns")
    order = models.PositiveIntegerField("Urutan", default=10)
    title = models.CharField("Judul kolom", max_length=60)
    footer = models.CharField("Keterangan bawah", max_length=60, blank=True)
    role = models.CharField("Nama dari peran", max_length=20, choices=Role.choices, blank=True)
    manual_names = models.TextField("Nama manual", blank=True, help_text="Menimpa nama dari peran. Satu nama per baris.")
    min_amount = models.DecimalField("Berlaku jika pokok mulai (Rp)", max_digits=16, decimal_places=0, null=True, blank=True)
    max_amount = models.DecimalField("Berlaku jika pokok di bawah (Rp)", max_digits=16, decimal_places=0, null=True, blank=True)
    active = models.BooleanField("Aktif", default=True)

    class Meta:
        ordering = ["financing_type", "order", "id"]
        verbose_name = "Kolom tanda tangan"
        verbose_name_plural = "Kolom tanda tangan"

    def __str__(self):
        return self.title

    def applies_to(self, amount):
        return ((self.min_amount is None or amount >= self.min_amount)
                and (self.max_amount is None or amount < self.max_amount))

    def names(self):
        lines = [x.strip() for x in (self.manual_names or "").splitlines() if x.strip()]
        if lines:
            return lines
        if not self.role:
            return []
        users = User.objects.filter(profile__role=self.role, is_active=True).order_by("first_name", "username")
        return [u.get_full_name() or u.username for u in users]

class Signer(models.Model):
    """Penanda tangan pada satu kolom: nama, jabatan, dan gambar tanda tangan."""
    column = models.ForeignKey(SignatureColumn, on_delete=models.CASCADE, related_name="signers")
    order = models.PositiveIntegerField("Urutan", default=10)
    name = models.CharField("Nama", max_length=80)
    title = models.CharField("Jabatan (opsional)", max_length=80, blank=True)
    image = models.FileField("Gambar tanda tangan", upload_to="signatures/", blank=True)
    active = models.BooleanField("Aktif", default=True)

    class Meta:
        ordering = ["column", "order", "id"]
        verbose_name = "Penanda tangan"
        verbose_name_plural = "Penanda tangan"

    def __str__(self):
        return self.name