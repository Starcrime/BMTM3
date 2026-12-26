from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Profile
from financing import formeditor, formengine
from financing.defaults import seed_default_forms, seed_default_stages
from financing.models import FinancingType, FormField, FormTemplate


class FormEditorLogicTests(TestCase):
    def setUp(self):
        self.ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        seed_default_stages(self.ft)
        seed_default_forms(self.ft)
        self.t = FormTemplate.objects.get(code="MRBH05B")

    def options(self, template):
        return {f.id: formengine.parse_options(f.options_text) for s in template.sections.all() for f in s.fields.all()}

    def test_round_trip_keeps_options_and_scores(self):
        before = self.options(self.t)
        self.assertEqual(formeditor.apply(self.t, formeditor.to_payload(self.t)), [])
        self.assertEqual(self.options(FormTemplate.objects.get(pk=self.t.pk)), before)

    def test_change_one_score(self):
        p = formeditor.to_payload(self.t)
        q = p["sections"][2]["fields"][0]                  # Capital a. Status tempat tinggal
        q["options"][0]["score"] = "5"
        self.assertEqual(formeditor.apply(self.t, p), [])
        f = FormField.objects.get(pk=q["id"])
        self.assertEqual(formengine.parse_options(f.options_text)[0][1], 5)

    def test_add_question_with_options_and_delete_another(self):
        p = formeditor.to_payload(self.t)
        gone = p["sections"][0]["fields"].pop()["id"]
        p["sections"][0]["fields"].append({"id": None, "label": "Pertanyaan baru", "kind": "CHOICE", "required": True,
                                           "auto_source": "", "options": [{"label": "Ya", "score": "2"}, {"label": "Tidak", "score": ""}]})
        self.assertEqual(formeditor.apply(self.t, p), [])
        self.assertFalse(FormField.objects.filter(pk=gone).exists())
        new = FormField.objects.get(label="Pertanyaan baru")
        self.assertEqual(new.options_text, "Ya = 2\nTidak")

    def test_validation_errors(self):
        p = formeditor.to_payload(self.t)
        p["sections"][0]["fields"][0]["label"] = ""
        self.assertTrue(formeditor.apply(self.t, p))
        p = formeditor.to_payload(self.t)
        p["sections"][0]["fields"][0]["options"] = [{"label": "Hanya satu", "score": "1"}]
        self.assertTrue(formeditor.apply(self.t, p))
        p = formeditor.to_payload(self.t)
        p["sections"][0]["fields"][0]["options"][0]["label"] = "a = b"
        self.assertTrue(formeditor.apply(self.t, p))
        p = formeditor.to_payload(self.t)
        p["sections"][0]["fields"][0]["options"][0]["score"] = "abc"
        self.assertTrue(formeditor.apply(self.t, p))

    def test_unknown_ids_are_rejected(self):
        p = formeditor.to_payload(self.t)
        p["sections"][0]["id"] = 999999
        self.assertTrue(formeditor.apply(self.t, p))

    def test_scores_still_compute_after_edit(self):
        p = formeditor.to_payload(self.t)
        self.assertEqual(formeditor.apply(self.t, p), [])
        t = FormTemplate.objects.get(pk=self.t.pk)
        post = {}
        for sec in t.sections.all():
            for f in sec.fields.filter(kind="CHOICE"):
                post[f"f{f.id}"] = max(formengine.parse_options(f.options_text), key=lambda o: o[1])[0]
        answers, errors = formengine.read_post(t, post)
        self.assertEqual(errors, [])
        self.assertEqual(formengine.compute(t, answers)["total"], 96)


class FormEditorViewTests(TestCase):
    def setUp(self):
        self.ft = FinancingType.objects.create(code="MRBH", name="Murabahah")
        seed_default_stages(self.ft)
        seed_default_forms(self.ft)
        self.t = FormTemplate.objects.get(code="MRBH04")
        self.admin = get_user_model().objects.create_superuser("root", password="x")
        ao = get_user_model().objects.create_user("ao", password="x")
        Profile.objects.update_or_create(user=ao, defaults={"role": "AO"})

    def test_only_admin_can_open_editor(self):
        self.client.login(username="ao", password="x")
        self.assertEqual(self.client.get(reverse("form_editor", args=[self.t.pk])).status_code, 302)
        self.client.login(username="root", password="x")
        r = self.client.get(reverse("form_editor", args=[self.t.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "payload-data")

    def test_save_via_post_and_duplicate(self):
        self.client.login(username="root", password="x")
        import json
        p = formeditor.to_payload(self.t)
        p["template"]["name"] = "Nama baru"
        r = self.client.post(reverse("form_editor", args=[self.t.pk]), {"payload": json.dumps(p)})
        self.assertEqual(r.status_code, 302)
        self.t.refresh_from_db()
        self.assertEqual(self.t.name, "Nama baru")
        n = FormTemplate.objects.count()
        self.client.post(reverse("form_editor_copy", args=[self.t.pk]))
        self.assertEqual(FormTemplate.objects.count(), n + 1)
        copy = FormTemplate.objects.exclude(pk=self.t.pk).get(code="MRBH04-2")
        self.assertFalse(copy.active)
        self.assertEqual(FormField.objects.filter(section__template=copy).count(),
                         FormField.objects.filter(section__template=self.t).count())

    def test_code_order_percent_can_be_changed_and_duplicate_code_rejected(self):
        p = formeditor.to_payload(self.t)
        self.assertEqual((p["template"]["code"], p["template"]["order"]), ("MRBH04", 10))
        p["template"].update(code="mrbh04x", order="15", percent_mode=True)
        self.assertEqual(formeditor.apply(self.t, p), [])
        self.t.refresh_from_db()
        self.assertEqual((self.t.code, self.t.order, self.t.percent_mode), ("MRBH04X", 15, True))
        p["template"]["code"] = "MRBH05B"
        self.assertTrue(formeditor.apply(self.t, p))
        p["template"]["code"] = "kode salah!"
        self.assertTrue(formeditor.apply(self.t, p))

    def test_delete_blocked_when_filled_or_required_else_allowed(self):
        self.client.login(username="root", password="x")
        url = reverse("form_editor_delete", args=[self.t.pk])
        self.client.post(url)                       # MRBH04 diwajibkan di tahap Penilaian AO
        self.assertTrue(FormTemplate.objects.filter(pk=self.t.pk).exists())
        free = FormTemplate.objects.create(financing_type=self.ft, code="BEBAS", name="Bebas")
        self.client.post(reverse("form_editor_delete", args=[free.pk]))
        self.assertFalse(FormTemplate.objects.filter(pk=free.pk).exists())

    def test_django_admin_no_longer_edits_forms(self):
        from django.contrib import admin
        self.assertNotIn(FormTemplate, admin.site._registry)

    def test_editor_list_renders(self):
        self.client.login(username="root", password="x")
        r = self.client.get(reverse("form_editor_list"))
        self.assertContains(r, "MRBH05B")
