"""Alur bawaan Murabahah dan pemetaan status lama. Dipakai seed_initial, impor Sheet, dan tes."""
from decimal import Decimal

from .models import Application, FinancingType, WorkflowStage

LIMIT = Decimal(100_000_000)

# urutan, kode, nama, peran, min, max, tombol teruskan, boleh kembali, boleh tolak, tombol tolak, AO boleh ubah, aktif
DEFAULT_STAGES = [
    (10, "VERIFIKASI", "Verifikasi data", "SUPPORT", None, None, "Lolos verifikasi", True, False, "", True, True),
    (20, "DISPOSISI", "Disposisi Ketua", "KETUA", None, None, "Lanjutkan ke analisa", False, True, "Tidak dilanjutkan", False, True),
    (30, "PENILAIAN", "Penilaian AO", "AO", None, None, "Selesai penilaian", True, False, "", True, True),
    (40, "RIVIU_MANAJER", "Riviu Manajer", "MANAGER", LIMIT, None, "Riviu selesai, teruskan", True, False, "", False, True),
    (45, "KEPUTUSAN_MANAJER", "Keputusan Manajer", "MANAGER", None, LIMIT, "Setujui", True, True, "Tolak", False, True),
    (46, "KEPUTUSAN_KETUA_KECIL", "Keputusan Ketua (di bawah batas)", "KETUA", None, LIMIT, "Setujui", False, True, "Tolak", False, False),
    (50, "KEPUTUSAN_KOMITE", "Keputusan Komite", "KOMITE", LIMIT, None, "Setujui", False, True, "Tolak", False, True),
    (60, "PERSETUJUAN_KETUA", "Persetujuan Ketua", "KETUA", LIMIT, None, "Setujui", False, True, "Tolak", False, True),
]


def seed_default_stages(ftype):
    """Buat alur bawaan bila jenis pembiayaan ini belum punya tahap. Mengembalikan jumlah yang dibuat."""
    if ftype.stages.exists():
        return 0
    for o, code, name, role, lo, hi, pl, cr, cj, rl, ae, act in DEFAULT_STAGES:
        WorkflowStage.objects.create(
            financing_type=ftype, order=o, code=code, name=name, role=role, min_amount=lo, max_amount=hi,
            pass_label=pl, can_return=cr, can_reject=cj, reject_label=rl, allow_edit=ae, active=act)
    return len(DEFAULT_STAGES)


def remap_legacy():
    """Pindahkan permohonan bersatus lama (NEW, VERIFIED, ...) ke tahap baru yang setara."""
    moved = 0
    for app in Application.objects.filter(status__in=["NEW", "VERIFIED", "ASSESSED", "REVIEWED", "AWAITING_CHAIR"]):
        big = app.financing_amount >= LIMIT
        new = {"NEW": "VERIFIKASI", "VERIFIED": "PENILAIAN",
               "ASSESSED": "RIVIU_MANAJER" if big else "KEPUTUSAN_MANAJER",
               "REVIEWED": "KEPUTUSAN_KOMITE" if big else "KEPUTUSAN_MANAJER",
               "AWAITING_CHAIR": "PERSETUJUAN_KETUA"}[app.status]
        Application.objects.filter(pk=app.pk).update(status=new)
        moved += 1
    return moved


# ---------------------------------------------------------------------------
# Form bawaan: MRBH04 (ceklist verifikasi) dan MRBH05b (scoring 5C)
# ---------------------------------------------------------------------------
ADA = "Ada\nTidak ada"
ADA_NA = "Ada\nTidak ada\nTidak berlaku"
YA = "Ya\nTidak"

MRBH04 = [
    ("1. Dokumen Pendukung", [
        ("a. Form Permohonan Fasilitas Murabahah", ADA), ("b. Photo Copy KTP", ADA), ("c. Photo Copy KK", ADA),
        ("d. Slip Gaji", ADA), ("e. Rekening Koran Tabungan (3 bulan)", ADA),
        ("f. Surat Keterangan Kerja / Berusaha (Wiraswasta)", ADA),
        ("g.i. Akte Pendirian (jika memiliki perusahaan)", ADA_NA),
        ("g.ii. Surat Izin Usaha (jika memiliki perusahaan)", ADA_NA),
        ("h. Laporan Keuangan 3 tahun terakhir (jika memiliki perusahaan)", ADA_NA),
        ("i. Lembar Persetujuan Penjaminan Kafil", ADA), ("j. Surat Kesediaan Agunan Barang", ADA)]),
    ("2. Syarat Lainnya", [
        ("a. Waktu minimal menjadi anggota (3 bulan)", YA), ("b. Telah menyetor Simpanan Pokok (Rp500.000)", YA),
        ("c. Telah menyetor Simpanan Wajib (Rp50.000/bulan)", YA),
        ("d. Tidak mempunyai tunggakan utang melebihi nilai minimal (10%) ke KSPPS M3", YA)]),
]

SYARIAT = "Taat kepada Allah Subhanahuwataala"
MRBH05B = [
    ("1) Character / Personality (Sifat / Perilaku)", 24, [
        ("a. Karakter integritas dari pemohon (konfirmasi)", [
            (SYARIAT + ", selalu jujur, tepat waktu, sederhana, dalam berperilaku sehari-hari", 4),
            (SYARIAT + ", selalu jujur, tepat waktu, namun kurang sederhana, dalam berperilaku sehari-hari", 3),
            (SYARIAT + ", selalu jujur, namun tidak tepat waktu, & kurang sederhana, dalam berperilaku sehari-hari", 2),
            ("Nampak taat kepada Allah Subhanahuwataala, namun tidak jujur, tidak tepat waktu, & kurang sederhana, dalam berperilaku sehari-hari", 0)], ""),
        ("b. Kebenaran pemohon selaku pemohon fasilitas murabahah (wawancara)", [
            ("Pemohon sendiri", 4), ("Pemohon atas nama orang lain & yang menanggung pemohon", 3),
            ("Pemohon atas nama orang lain & yang menanggung orang lain", 1),
            ("Pemohon atas nama orang lain & belum jelas siapa yang menanggung", 0)], ""),
        ("c. Kesesuaian jenis & type barang serta nilai yang diajukan (wawancara)", [
            ("Jenis, Type & Nilai sesuai dengan yang diajukan", 4),
            ("Jenis & Type sesuai dengan yang diajukan namun tidak untuk nilai", 2),
            ("Jenis & Type tidak sesuai dengan yang diajukan namun nilai telah sesuai", 1),
            ("Jenis, Type & nilai tidak sesuai dengan yang diajukan", 0)], ""),
        ("d. Kesesuaian tujuan & manfaat fasilitas dengan peraturan perundang-undangan dan syariat agama (analisis)", [
            ("Tujuan & manfaat tidak melanggar peraturan perundang-undangan dan syariat agama", 4),
            ("Tujuan & manfaat sesuai dengan syariat agama namun melanggar peraturan perundang-undangan", 2),
            ("Tujuan & manfaat tidak melanggar peraturan perundang-undangan namun tidak sesuai syariat agama", 1),
            ("Tujuan & manfaat melanggar peraturan perundang-undangan dan syariat agama", 0)], ""),
        ("e. Perolehan izin permohonan fasilitas Murabahah oleh suami/isteri/orang tua/wali (wawancara / konfirmasi)", [
            ("Diketahui & disetujui oleh suami/isteri/orang tua/wali dengan sukarela", 4),
            ("Diketahui namun tidak disetujui dengan sukarela oleh suami/isteri/orang tua/wali", 2),
            ("Diketahui namun tidak disetujui sama sekali oleh suami/isteri/orang tua/wali", 1),
            ("Tidak diketahui dan tidak disetujui oleh suami/isteri/orang tua/wali", 0)], ""),
        ("f. Informasi utang / kewajiban kepada pihak/lembaga lain (konfirmasi atau BI checking)", [
            ("Tidak mempunyai utang kepada pihak/lembaga lain", 4),
            ("Mempunyai utang kepada pihak/lembaga lain namun sedikit", 3),
            ("Mempunyai utang kepada pihak/lembaga lain yang jumlahnya di bawah nilai fasilitas yang dimohonkan", 2),
            ("Mempunyai utang kepada pihak/lembaga lain yang jumlahnya di atas nilai fasilitas yang dimohonkan", 1)], ""),
    ]),
    ("2) Capacity / Payment (Kapasitas / Kemampuan untuk membayar kembali)", 28, [
        ("a. Informasi faktual pekerjaan pemohon sesuai Surat Keterangan Kerja (on the spot / konfirmasi)", [
            ("Tempat bekerja, jabatan, dan status kepegawaian telah sesuai", 4),
            ("Tempat bekerja & jabatan telah sesuai namun status kepegawaian tidak sesuai", 3),
            ("Tempat bekerja & status kepegawaian telah sesuai namun jabatan tidak sesuai", 2),
            ("Tempat bekerja, jabatan, dan status kepegawaian tidak sesuai", 0)], ""),
        ("b. Informasi faktual gaji atau pendapatan pemohon sesuai slip gaji atau surat keterangan penghasilan (konfirmasi)", [
            ("Gaji atau pendapatan pemohon telah sesuai dengan slip gaji atau surat keterangan penghasilan", 4),
            ("Gaji atau pendapatan riil pemohon, nilainya di atas slip gaji atau surat keterangan penghasilan", 3),
            ("Gaji atau pendapatan riil pemohon, nilainya di bawah slip gaji atau surat keterangan penghasilan", 1),
            ("Tidak ada gaji atau pendapatan riil pemohon seperti tertera pada slip gaji atau surat keterangan penghasilan", 0)], ""),
        ("c. Rata-rata saldo mengendap 3 bulan terakhir dibandingkan dengan pendapatan (analisis rekening bank dan data pendapatan)", [
            ("Lebih dari 2", 4), ("1 sd 2", 3), ("Kurang dari 1", 2), ("Tidak ada saldo", 0)], ""),
        ("d. Perbandingan nilai fasilitas Murabahah dibandingkan pendapatan per tahun (analisis data) [RF]", [
            ("Kurang dari 19%", 4), ("20% sd 29%", 3), ("30% sd 35%", 2), ("Di atas 35%", 1)], "RF"),
        ("e. Sisa kemampuan nyata pemohon jika tidak mempunyai rekening bank: sisa pendapatan setelah dikurangi seluruh pengeluaran termasuk tagihan utang (analisis data)", [
            ("Sisa kemampuan nyata per bulan di atas besaran cicilan bulanan", 4),
            ("Sisa kemampuan nyata per bulan sama dengan besaran cicilan bulanan", 3),
            ("Sisa kemampuan nyata per bulan di bawah besaran cicilan bulanan", 2),
            ("Tidak ada sisa kemampuan nyata per bulan", 0)], ""),
        ("f. Pemohon mempunyai usaha tambahan dalam meningkatkan pendapatannya (wawancara & on the spot)", [
            ("Usaha tambahan pemohon signifikan menambah pendapatan", 4),
            ("Usaha tambahan pemohon alakadarnya menambah pendapatan", 3),
            ("Usaha tambahan pemohon tidak dapat menutupi biaya hidup", 2),
            ("Tidak ada usaha tambahan pemohon", 0)], ""),
        ("g. Suami / isteri / orang tua / wali pemohon mempunyai penghasilan yang memadai (wawancara on the spot)", [
            ("Penghasilan suami/isteri/orang tua/wali sangat dominan membantu ekonomi keluarga", 4),
            ("Penghasilan suami/isteri/orang tua/wali memadai untuk membantu ekonomi keluarga", 3),
            ("Penghasilan suami/isteri/orang tua/wali cukup untuk membantu ekonomi keluarga", 2),
            ("Tidak ada penghasilan suami/isteri/orang tua/wali", 0)], ""),
    ]),
    ("3) Capital / Party (Harta Kekayaan)", 16, [
        ("a. Status tempat tinggal pemohon (wawancara & on the spot)", [
            ("Milik sendiri", 4), ("Milik orang tua", 3), ("Sewa tahunan", 2), ("Sewa bulanan", 1)], ""),
        ("b. Kualitas rumah tinggal & lingkungannya (on the spot)", [
            ("Mewah", 4), ("Semi mewah", 3), ("Sederhana", 2), ("Sangat sederhana", 1)], ""),
        ("c. Kualitas peralatan rumah tangga yang digunakan (on the spot)", [
            ("Mewah", 4), ("Semi mewah", 3), ("Sederhana", 2), ("Sangat sederhana", 1)], ""),
        ("d. Alat transportasi", [
            ("Roda 4 (mobil)", 4), ("Roda 2 (sepeda motor)", 3), ("Roda 2 (sepeda)", 2), ("Transportasi umum", 1)], ""),
    ]),
    ("4) Condition / Prospect (Kondisi Pemohon)", 20, [
        ("a. Status kependudukan pemohon", [
            ("Penduduk asli di tempat domisilinya", 4), ("Pendatang & telah 10 tahun lebih berdomisili", 3),
            ("Pendatang & telah 2 sd 10 tahun berdomisili", 2), ("Pendatang & di bawah 2 tahun berdomisili", 1)], ""),
        ("b. Usia pemohon pada saat jatuh tempo pembiayaan", [
            ("40 th s.d 55 th", 4), ("25 th s.d 39 th", 3), ("18 th sd 24 th", 2), ("Di bawah 18 th & di atas 55 th", 1)], ""),
        ("c. Masa kerja pemohon pada perusahaan terakhir", [
            ("Lebih dari 4 th", 4), ("2 th sd 4 th", 3), ("1 th sd 2 th", 2), ("Di bawah 1 th", 1)], ""),
        ("d. Skala kegiatan usaha tempat pemohon bekerja", [
            ("Multi nasional", 4), ("Negeri / BUMN / swasta bonafide", 3), ("Swasta perorangan", 2), ("UMKM", 1)], ""),
        ("e. Jumlah tanggungan keluarga", [
            ("Tidak ada", 4), ("1 sd 2 orang", 3), ("3 sd 4 orang", 2), ("Lebih dari 4 orang", 1)], ""),
    ]),
    ("5) Collateral / Protection (Jaminan)", 8, [
        ("a. Jaminan tambahan liquid (wawancara / konfirmasi)", [
            ("Sangat liquid & di atas 50% dari nilai barang objek murabahah", 4),
            ("Sangat liquid & di bawah 50% dari nilai barang objek murabahah", 3),
            ("Jaminan Kafil", 2), ("Tidak ada jaminan tambahan", 0)], ""),
        ("b. Jaminan pokok (utama)", [
            ("Dokumen kepemilikan", 4), ("Kafil", 3), ("Simpanan Pokok & Wajib", 2), ("Tidak ada jaminan pokok", 0)], ""),
    ]),
]


def _opts(pairs):
    return "\n".join(f"{label} = {score}" for label, score in pairs)


def seed_default_forms(ftype):
    """Buat MRBH04 dan MRBH05b bila belum ada, dan wajibkan keduanya di tahap Penilaian AO."""
    from .models import FormField, FormSection, FormTemplate
    created = 0
    if not FormTemplate.objects.filter(financing_type=ftype, code="MRBH04").exists():
        t = FormTemplate.objects.create(
            financing_type=ftype, code="MRBH04", order=10, name="Lembar Verifikasi Permohonan Fasilitas Murabahah",
            description="Daftar simak (ceklist) kelengkapan dokumen dan syarat. Diisi oleh AO.", fill_role="AO")
        for i, (title, items) in enumerate(MRBH04, 1):
            sec = FormSection.objects.create(template=t, order=i * 10, title=title)
            for j, (label, opts) in enumerate(items, 1):
                FormField.objects.create(section=sec, order=j * 10, label=label, kind="CHOICE", options_text=opts)
        sec = FormSection.objects.create(template=t, order=99, title="Catatan")
        FormField.objects.create(section=sec, order=10, label="Catatan verifikasi", kind="LONG", required=False)
        created += 1
    if not FormTemplate.objects.filter(financing_type=ftype, code="MRBH05B").exists():
        t = FormTemplate.objects.create(
            financing_type=ftype, code="MRBH05B", order=20, name="Scoring atas Validasi & Profiling Pemohon",
            description="Konfirmasi dan peninjauan ke lapangan. Pilih satu jawaban tiap pertanyaan. Diisi oleh AO.",
            scored=True, fill_role="AO",
            conclusions_text="75 = Permohonan diterima\n60 = Permohonan diterima dengan catatan\n0 = Permohonan ditolak")
        for i, (title, std, fields) in enumerate(MRBH05B, 1):
            sec = FormSection.objects.create(template=t, order=i * 10, title=title, standard_score=std)
            for j, (label, options, auto) in enumerate(fields, 1):
                FormField.objects.create(section=sec, order=j * 10, label=label, kind="CHOICE",
                                         options_text=_opts(options), auto_source=auto)
        sec = FormSection.objects.create(template=t, order=99, title="Catatan")
        FormField.objects.create(section=sec, order=10, label="Catatan AO", kind="LONG", required=False)
        created += 1
    created += seed_memo_form(ftype)
    if created:
        stage = ftype.stages.filter(code="PENILAIAN").first()
        if stage:
            stage.required_forms.add(*FormTemplate.objects.filter(financing_type=ftype, code__in=["MRBH04", "MRBH05B", "MRBH08"]))
    return created


EXTERNAL_SOURCES = [
    # kode, nama, kolom pencocok, kolom cadangan (nik/member_no), kolom nama
    ("MRBH02A", "Persetujuan Penjaminan Kafil", "No Formulir", ("NIK Anggota", "nik"), "Nama Penjamin"),
    ("MRBH02B", "Surat Kesediaan Agunan Barang", "Nomor Formulir", ("NIK", "nik"), "Nama Lengkap"),
    ("MRBH03", "Surat Pemilik Agunan", "Nomor Formulir", ("Nomor Anggota", "member_no"), "Nama Lengkap"),
]


def seed_external_sources(ftype):
    """Buat sumber MRBH02A, 02B, 03 (tautan Sheet diisi Admin). Tidak menimpa yang sudah ada."""
    from .models import ExternalFormSource
    made = 0
    for code, name, col, (fcol, fby), label in EXTERNAL_SOURCES:
        _, new = ExternalFormSource.objects.get_or_create(
            financing_type=ftype, code=code,
            defaults=dict(name=name, match_column=col, match_by="number", fallback_column=fcol,
                          fallback_by=fby, label_column=label, pdf_column="PDF URL"))
        made += new
    return made


def seed_memo_form(ftype):
    """MRBH08: ceklist syariah dan usulan AO. Dipakai sebagai isi memo usulan."""
    from .models import FormField, FormSection, FormTemplate
    if FormTemplate.objects.filter(financing_type=ftype, code="MRBH08").exists():
        return 0
    t = FormTemplate.objects.create(
        financing_type=ftype, code="MRBH08", order=30, name="Memo Usulan Pembiayaan", fill_role="AO",
        description="Ceklist syariah dan usulan AO. Memo lengkap beserta lampiran dicetak dari halaman permohonan.")
    sec = FormSection.objects.create(template=t, order=10, title="Ceklist Syariah")
    for j, label in enumerate(["Pembiayaan ini telah diverifikasi AO bebas dari riba",
                               "Pembiayaan ini telah diverifikasi AO bebas dari zholim",
                               "Pembiayaan ini telah diverifikasi AO bebas dari gharar (ketidakjelasan)"], 1):
        FormField.objects.create(section=sec, order=j * 10, label=label, kind="CHOICE", options_text="Ya\nTidak")
    sec = FormSection.objects.create(template=t, order=20, title="Usulan AO")
    FormField.objects.create(section=sec, order=10, label="Usulan AO", kind="CHOICE",
                             options_text="Diusulkan disetujui\nDiusulkan disetujui dengan catatan\nDiusulkan ditolak")
    FormField.objects.create(section=sec, order=20, label="Alasan dan catatan usulan", kind="LONG", required=False)
    return 1


def migrate_ratio_v3():
    """Rasio v3: CR = Cash Ratio, DR = Disposable Ratio. Saran otomatis form hanya memakai RF."""
    from .models import FormField
    old = FormField.objects.filter(label__contains="[CR]")
    for f in old:
        f.label = f.label.replace("[CR]", "[RF]")
        f.save()
    n = FormField.objects.filter(auto_source="CR").update(auto_source="RF")
    FormField.objects.filter(auto_source="DR").update(auto_source="")
    return n



MEMO_FIELDS = [
    (10, "Nomor Permohonan", "NUMBER"), (20, "Tanggal", "DATE"), (30, "Nama Pemohon", "APPLICANT"),
    (40, "NIK / No. Anggota", "NIK_MEMBER"), (50, "Alamat", "ADDRESS"), (60, "Objek Murabahah", "ITEM"),
    (70, "Harga / DP", "PRICE_DP"), (80, "Pokok Pembiayaan", "POKOK_TENOR"),
    (90, "Angsuran per Bulan", "INSTALLMENT"), (100, "Analisa CR dan DR", "CRDR"),
    (110, "Fasilitas / Pendapatan Tahunan", "RF"), (120, "Hasil Scoring (MRBH05B)", "SCORING"),
    (130, "Disusun oleh (AO)", "AO"),
]
SIGN_COLUMNS = [
    (10, "DIAJUKAN OLEH", "Account Officer", "AO", None, None),
    (20, "CHECKER", "Manager", "MANAGER", None, None),
    (30, "KOMITE PEMBIAYAAN", "Komite Pembiayaan", "KOMITE", LIMIT, None),
    (40, "MENYETUJUI", "Ketua", "KETUA", None, None),
]

def seed_memo_config(ftype):
    """Baris data memo dan kolom tanda tangan bawaan. Tidak menimpa yang sudah ada."""
    from .models import MemoField, SignatureColumn
    made = 0
    if not MemoField.objects.filter(financing_type=ftype).exists():
        for o, label, src in MEMO_FIELDS:
            MemoField.objects.create(financing_type=ftype, order=o, label=label, source=src, active=(src != "AO"))
        made += len(MEMO_FIELDS)
    if not SignatureColumn.objects.filter(financing_type=ftype).exists():
        for o, title, footer, role, lo, hi in SIGN_COLUMNS:
            SignatureColumn.objects.create(financing_type=ftype, order=o, title=title, footer=footer,
                                           role=role, min_amount=lo, max_amount=hi)
        made += len(SIGN_COLUMNS)
    return made