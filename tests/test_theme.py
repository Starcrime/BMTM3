from django.test import SimpleTestCase
from core import theme


class ThemeTests(SimpleTestCase):
    def test_validation(self):
        self.assertTrue(theme.is_valid_brand("#0f4c45"))
        self.assertFalse(theme.is_valid_brand("#ffee00"))   # terlalu terang
        self.assertFalse(theme.is_valid_brand("hijau"))
        self.assertFalse(theme.is_valid_brand(""))

    def test_palette_falls_back_to_default(self):
        self.assertEqual(theme.palette("bukan-warna")["primary"], theme.DEFAULT)
        p = theme.palette("#1d3557")
        self.assertEqual(p["primary"], "#1d3557")
        self.assertTrue(theme.luminance(p["dark"]) < theme.luminance(p["primary"]))
