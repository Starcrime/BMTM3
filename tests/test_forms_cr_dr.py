from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.models import Profile
from financing import analysis, formengine, workflow
from financing.defaults import seed_default_forms, seed_default_stages
from financing.models import Application, FinancingType, FormTemplate, RatioPolicy
from members.models import Member


def user(name, role):
    u = get_user_model().objects.create_user(name, password="x")
    Profile.objects.update_or_create(user=u, defaults={"role": role})
    return u


class AnalysisTests(TestCase):
    def setUp(self):
        self.ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        self.m = Member.objects.create(name="Budi")
        self.n = 0

    def app(self, price=12_000_000, income=5_000_000, tenor=12, **extra):
        self.n += 1
        return Application.objects.create(
            number=f"A{self.n}", financing_type=self.ft, member=self.m, applicant_name="Budi",
            item_name="Motor", item_price=Decimal(price), tenor_months=tenor, income_salary=Decimal(income),
            **{k: Decimal(v) for k, v in extra.items()})

    def policy(self, **kw):
        p = RatioPolicy.for_type(self.ft)
        for k, v in kw.items():
            setattr(p, k, v)
        p.save()
        return p

    def test_installment_without_margin(self):
        self.assertEqual(analysis.installment(Decimal(12_000_000), 12, Decimal(0)), Decimal(1_000_000))

    def test_installment_with_margin_rounds_up(self):
        self.assertEqual(analysis.installment(Decimal(12_000_000), 12, Decimal(10)), Decimal(1_100_000))

    def test_cash_ratio_limit_is_percent_of_income(self):
        r = analysis.report(self.app())                 # angsuran 1jt, batas 30% x 5jt = 1,5jt
        self.assertEqual((r["cr_limit"], r["cr_ok"]), (Decimal(1_500_000), True))
        self.policy(cr_percent=Decimal(15))             # batas 750 rb < angsuran
        self.assertFalse(analysis.report(self.app())["cr_ok"])

    def test_disposable_ratio_uses_income_minus_expense(self):
        r = analysis.report(self.app(exp_living=3_000_000))   # sisa 2jt, batas 80% = 1,6jt >= 1jt
        self.assertEqual((r["disposable"], r["dr_limit"], r["dr_ok"]), (Decimal(2_000_000), Decimal(1_600_000), True))
        r = analysis.report(self.app(exp_living=4_500_000))   # sisa 500rb, batas 400rb < 1jt
        self.assertFalse(r["dr_ok"])

    def test_other_installment_counts_as_expense(self):
        r = analysis.report(self.app(exp_other_installment=2_000_000))
        self.assertEqual(r["disposable"], Decimal(3_000_000))

    def test_cr_can_pass_while_dr_fails_and_policy_decides(self):
        app = self.app(exp_living=4_500_000)
        r = analysis.report(app)
        self.assertTrue(r["cr_ok"])
        self.assertFalse(r["dr_ok"])
        self.assertFalse(r["verdict"])                                       # BOTH (bawaan)
        for rule, expected in (("ANY", True), ("CR", True), ("DR", False)):
            self.policy(eligibility_rule=rule)
            self.assertEqual(analysis.report(app)["verdict"], expected, rule)
        self.policy(eligibility_rule="INFO")
        self.assertIsNone(analysis.report(app)["verdict"])

    def test_zero_income_cannot_be_concluded(self):
        r = analysis.report(self.app(income=0))
        self.assertIsNone(r["cr_ok"])
        self.assertIsNone(r["dr_ok"])
        self.assertIsNone(r["verdict"])

    def test_no_disposable_income_is_not_eligible(self):
        r = analysis.report(self.app(exp_living=5_000_000))
        self.assertFalse(r["dr_ok"])

    def test_facility_to_income_ratio(self):
        r = analysis.report(self.app(price=4_000_000, income=2_000_000))   # 4jt / 24jt = 16,7%
        self.assertEqual((r["rf"], r["rf_score"]), (Decimal("16.7"), 4))
        self.assertEqual(analysis.report(self.app(price=12_000_000, income=2_000_000))["rf_score"], 1)   # 50%


class FormEngineTests(TestCase):
    def setUp(self):
        self.ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        seed_default_stages(self.ft)
        seed_default_forms(self.ft)
        self.m = Member.objects.create(name="Budi")
        self.app = Application.objects.create(
            number="F1", financing_type=self.ft, member=self.m, applicant_name="Budi", item_name="Motor",
            item_price=Decimal(20_000_000), tenor_months=12, income_salary=Decimal(5_000_000))
        self.ao = user("ao", "AO")
        self.support = user("sup", "SUPPORT")
        self.chair = user("chair", "KETUA")
        self.t05 = FormTemplate.objects.get(code="MRBH05B")
        self.t04 = FormTemplate.objects.get(code="MRBH04")

    def post(self, template, pick):
        post = {}
        for sec in template.sections.all():
            for f in sec.fields.filter(kind="CHOICE"):
                opts = formengine.parse_options(f.options_text)
                post[f"f{f.id}"] = pick(opts)[0]
        return post

    def test_standard_scores_total_96(self):
        res = formengine.compute(self.t05, {})
        std = {s["section"].title[:2]: s["standard"] for s in res["sections"] if s["standard"]}
        self.assertEqual(sum(std.values()), Decimal(96))

    def test_best_answers_accepted_worst_rejected(self):
        answers, errors = formengine.read_post(self.t05, self.post(self.t05, lambda o: max(o, key=lambda x: x[1])))
        self.assertEqual(errors, [])
        res = formengine.compute(self.t05, answers)
        self.assertEqual(res["total"], Decimal(96))
        self.assertEqual(res["conclusion"], "Permohonan diterima")
        answers, _ = formengine.read_post(self.t05, self.post(self.t05, lambda o: min(o, key=lambda x: x[1])))
        res = formengine.compute(self.t05, answers)
        self.assertEqual(res["conclusion"], "Permohonan ditolak")

    def test_invalid_choice_is_rejected(self):
        f = self.t05.sections.first().fields.first()
        _, errors = formengine.read_post(self.t05, {f"f{f.id}": "bukan pilihan"})
        self.assertTrue(errors)

    def test_cr_suggestion_matches_score(self):
        sug = formengine.suggestions(self.app, self.t05)     # CR = 20jt/60jt = 33,3% -> skor 2
        label = next(v[0] for v in sug.values())
        self.assertEqual(label, "30% sd 35%")

    def test_required_forms_block_assessment_until_complete(self):
        app = self.app
        workflow.perform(app, self.support, "pass")
        workflow.perform(app, self.chair, "pass")
        self.assertEqual(app.status, "PENILAIAN")
        with self.assertRaises(workflow.WorkflowError):
            workflow.perform(app, self.ao, "pass")
        for t in FormTemplate.objects.filter(financing_type=self.ft):   # MRBH04, 05B, 08 semuanya wajib
            answers, _ = formengine.read_post(t, self.post(t, lambda o: o[0]))
            self.assertTrue(formengine.save_entry(app, t, answers, self.ao).complete)
        workflow.perform(app, self.ao, "pass")
        self.assertNotEqual(app.status, "PENILAIAN")

    def test_only_fill_role_can_fill(self):
        self.assertTrue(formengine.can_fill(self.app, self.ao, self.t05))
        self.assertFalse(formengine.can_fill(self.app, self.chair, self.t05))
