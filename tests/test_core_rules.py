"""Tes aturan inti. Jalankan: python manage.py test tests"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.models import Profile
from core.roles import AO, CHAIR, COMMITTEE, MANAGER, SUPPORT
from financing import workflow
from financing.defaults import seed_default_stages
from financing.models import Application, FinancingType, WorkflowStage
from intake.sheet import parse_money, sync
from members.models import Member


def make_user(name, role):
    u = get_user_model().objects.create_user(name, password="x")
    Profile.objects.update_or_create(user=u, defaults={"role": role})
    return u


class FlowTests(TestCase):
    def setUp(self):
        self.ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        seed_default_stages(self.ft)
        self.m = Member.objects.create(name="Budi")
        self.u = {r: make_user(r, r) for r in (SUPPORT, AO, MANAGER, COMMITTEE, CHAIR)}

    def mk(self, price):
        return Application.objects.create(
            number=f"T{price}", financing_type=self.ft, member=self.m, applicant_name="Budi",
            item_name="Motor", item_price=Decimal(price), tenor_months=12)

    def step(self, app, role, code="pass", note=""):
        workflow.perform(app, self.u[role], code, note)

    def test_new_application_starts_at_first_stage(self):
        self.assertEqual(self.mk(50_000_000).status, "VERIFIKASI")

    def test_small_path_manager_decides_after_disposisi(self):
        app = self.mk(50_000_000)
        self.step(app, SUPPORT)
        self.assertEqual(app.status, "DISPOSISI")
        self.step(app, CHAIR)
        self.step(app, AO)
        self.assertEqual(app.status, "KEPUTUSAN_MANAJER")
        self.step(app, MANAGER)
        self.assertEqual(app.status, workflow.APPROVED)

    def test_large_path_committee_then_chair(self):
        app = self.mk(150_000_000)
        for role in (SUPPORT, CHAIR, AO, MANAGER):
            self.step(app, role)
        self.assertEqual(app.status, "KEPUTUSAN_KOMITE")
        self.assertEqual(workflow.available_actions(app, self.u[CHAIR]), [])
        self.step(app, COMMITTEE)
        self.assertEqual(app.status, "PERSETUJUAN_KETUA")
        self.step(app, CHAIR)
        self.assertEqual(app.status, workflow.APPROVED)

    def test_disposisi_can_reject_and_needs_note(self):
        app = self.mk(50_000_000)
        self.step(app, SUPPORT)
        with self.assertRaises(workflow.WorkflowError):
            self.step(app, CHAIR, "reject", "")
        self.step(app, CHAIR, "reject", "Tidak sesuai kebijakan")
        self.assertEqual(app.status, workflow.REJECTED)

    def test_disposisi_role_is_configurable(self):
        WorkflowStage.objects.filter(code="DISPOSISI").update(role="MANAGER")
        app = self.mk(50_000_000)
        self.step(app, SUPPORT)
        self.assertEqual(workflow.available_actions(app, self.u[CHAIR]), [])
        self.step(app, MANAGER)
        self.assertEqual(app.status, "PENILAIAN")

    def test_wrong_role_rejected(self):
        app = self.mk(10_000_000)
        with self.assertRaises(workflow.WorkflowError):
            self.step(app, AO)

    def test_without_manager_chair_decides_small(self):
        WorkflowStage.objects.filter(code="KEPUTUSAN_MANAJER").update(active=False)
        WorkflowStage.objects.filter(code="KEPUTUSAN_KETUA_KECIL").update(active=True)
        app = self.mk(50_000_000)
        for role in (SUPPORT, CHAIR, AO):
            self.step(app, role)
        self.assertEqual(app.status, "KEPUTUSAN_KETUA_KECIL")
        self.step(app, CHAIR)
        self.assertEqual(app.status, workflow.APPROVED)

    def test_committee_sees_only_large(self):
        small, big = self.mk(50_000_000), self.mk(150_000_000)
        seen = set(workflow.visible_applications(self.u[COMMITTEE]).values_list("number", flat=True))
        self.assertEqual(seen, {big.number})
        self.assertEqual(workflow.visible_applications(self.u[CHAIR]).count(), 2)

    def test_edit_rules_and_resubmit(self):
        app = self.mk(50_000_000)
        self.assertTrue(workflow.can_edit(app, self.u[AO]))
        self.assertFalse(workflow.can_edit(app, self.u[SUPPORT]))
        self.step(app, SUPPORT)               # di DISPOSISI: AO tidak boleh mengubah
        self.assertFalse(workflow.can_edit(app, self.u[AO]))
        app.status = "PENILAIAN"; app.save(update_fields=["status"])
        self.step(app, AO, "return", "Data kurang")
        self.assertEqual(app.status, workflow.RETURNED)
        self.assertTrue(workflow.can_edit(app, self.u[AO]))
        self.step(app, AO, "resubmit")
        self.assertEqual(app.status, "VERIFIKASI")


class IntakeTests(TestCase):
    def test_parse_money(self):
        self.assertEqual(parse_money("Rp 1.500.000"), Decimal(1500000))
        self.assertEqual(parse_money(""), Decimal(0))

    def test_sync_is_idempotent_and_starts_flow(self):
        rows = [{"No Permohonan": "A1", "Nama Lengkap": "Siti", "NIK": "123", "Nama Barang": "HP",
                 "Estimasi Harga Barang": "Rp 3.000.000", "DP": "500000", "Tenor Bulan": "6 bulan"}]
        self.assertEqual(sync(rows=rows).created, 1)
        self.assertEqual(sync(rows=rows).created, 0)
        app = Application.objects.get(number="A1")
        self.assertEqual(app.financing_amount, Decimal(2500000))
        self.assertEqual(app.status, "VERIFIKASI")
