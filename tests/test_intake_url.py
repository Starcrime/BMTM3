from django.test import SimpleTestCase
from intake.sheeturl import normalize_sheet_url as n


class UrlTests(SimpleTestCase):
    def test_edit_url_with_gid(self):
        self.assertEqual(n("https://docs.google.com/spreadsheets/d/ABC123/edit?gid=55#gid=55"),
                         "https://docs.google.com/spreadsheets/d/ABC123/export?format=csv&gid=55")

    def test_no_gid_defaults_to_first_tab(self):
        self.assertTrue(n("https://docs.google.com/spreadsheets/d/ABC123/edit").endswith("gid=0"))

    def test_csv_links_unchanged(self):
        u = "https://docs.google.com/spreadsheets/d/e/2PACX-x/pub?output=csv"
        self.assertEqual(n(u), u)

    def test_pubhtml_becomes_csv(self):
        self.assertEqual(n("https://docs.google.com/spreadsheets/d/e/2PACX-x/pubhtml?gid=5&single=true"),
                         "https://docs.google.com/spreadsheets/d/e/2PACX-x/pub?output=csv&gid=5")
