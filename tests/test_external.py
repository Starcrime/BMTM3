from decimal import Decimal

from django.test import TestCase

from financing.defaults import seed_default_stages, seed_external_sources
from financing.models import Application, ExternalFormEntry, ExternalFormSource, FinancingType
from intake import external
from members.models import Member


class ExternalFormTests(TestCase):
    def setUp(self):
        self.ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        seed_default_stages(self.ft)
        seed_external_sources(self.ft)
        m = Member.objects.create(name="Budi", member_no="A7", nik="3201")
        self.app = Application.objects.create(
            number="MRBH-1", financing_type=self.ft, member=m, applicant_name="Budi", nik="3201",
            item_name="Motor", item_price=Decimal(9_000_000))
        self.src = ExternalFormSource.objects.get(code="MRBH02A")

    def test_links_by_number_and_updates_pdf_later(self):
        row = {"Timestamp": "t1", "No Formulir": "MRBH-1", "Nama Penjamin": "Ali", "PDF URL": ""}
        self.assertEqual(external.sync_source(self.src, [row]), (1, 0, 0))
        self.assertEqual(external.sync_source(self.src, [row]), (0, 0, 0))     # tidak ganda
        row["PDF URL"] = "https://drive.example/x.pdf"
        self.assertEqual(external.sync_source(self.src, [row]), (0, 1, 0))     # PDF muncul belakangan
        e = ExternalFormEntry.objects.get()
        self.assertEqual((e.application_id, e.pdf_url), (self.app.id, "https://drive.example/x.pdf"))

    def test_fallback_to_nik_and_unlinked(self):
        row = {"Timestamp": "t2", "No Formulir": "SALAH", "NIK Anggota": "3201", "Nama Penjamin": "Ali"}
        self.assertEqual(external.sync_source(self.src, [row])[2], 0)
        self.assertEqual(ExternalFormEntry.objects.get().application_id, self.app.id)
        other = {"Timestamp": "t3", "No Formulir": "TIDAK ADA", "NIK Anggota": "9999"}
        self.assertEqual(external.sync_source(self.src, [other]), (1, 0, 1))   # belum tertaut
