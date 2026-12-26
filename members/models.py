from django.db import models


class Member(models.Model):
    """Anggota koperasi. Anggota dari pengajuan baru ditandai needs_review."""
    member_no = models.CharField("Nomor anggota", max_length=30, blank=True, db_index=True)
    name = models.CharField("Nama lengkap", max_length=150)
    nik = models.CharField("NIK", max_length=20, blank=True, db_index=True)
    phone = models.CharField("No HP", max_length=30, blank=True)
    address = models.TextField("Alamat", blank=True)
    needs_review = models.BooleanField("Anggota baru, perlu verifikasi", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.member_no or 'baru'})"


def match_or_create(member_no, nik, name, phone, address):
    """Cocokkan lewat nomor anggota lalu NIK. Jika tak ada, buat anggota baru bertanda."""
    member = None
    if member_no:
        member = Member.objects.filter(member_no=member_no).first()
    if not member and nik:
        member = Member.objects.filter(nik=nik).first()
    if member:
        return member, False
    return Member.objects.create(
        member_no=member_no, name=name, nik=nik, phone=phone, address=address,
        needs_review=not member_no), True
