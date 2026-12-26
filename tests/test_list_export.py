from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Profile
from financing import exporter
from financing.defaults import seed_default_stages
from financing.models import Application, FinancingType
from members.models import Member


class ListAndExportTests(TestCase):
    def setUp(self):
        ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        seed_default_stages(ft)
        m = Member.objects.create(name="Budi", member_no="A1")
        now = timezone.now()
        for i, price in enumerate([3_000_000, 9_000_000, 5_000_000]):
            Application.objects.create(
                number=f"N{i}", financing_type=ft, member=m, applicant_name=f"Orang{i}", item_name="Motor",
                item_price=Decimal(price), submitted_at=now - timedelta(days=3 - i))
        u = get_user_model().objects.create_user("ao", password="x")
        Profile.objects.update_or_create(user=u, defaults={"role": "AO"})
        self.client.login(username="ao", password="x")

    def numbers(self, qs=""):
        r = self.client.get(reverse("app_list") + qs)
        return [a.number for a in r.context["page"].object_list]

    def test_default_sort_is_newest_first(self):
        self.assertEqual(self.numbers(), ["N2", "N1", "N0"])

    def test_sort_by_amount(self):
        self.assertEqual(self.numbers("?sort=pembiayaan&dir=desc"), ["N1", "N2", "N0"])
        self.assertEqual(self.numbers("?sort=pembiayaan&dir=asc"), ["N0", "N2", "N1"])

    def test_csv_export_uses_sheet_columns(self):
        r = self.client.get(reverse("app_export") + "?format=csv")
        text = r.content.decode("utf-8-sig")
        header = text.splitlines()[0].split(",")
        self.assertEqual(header[:27], exporter.SHEET_ORDER)
        self.assertIn("Pokok Pembiayaan", header)
        self.assertIn("9000000", text)

    def test_xlsx_export_is_valid_file(self):
        r = self.client.get(reverse("app_export") + "?format=xlsx")
        self.assertEqual(r.content[:2], b"PK")
