from django.core.management.base import BaseCommand

from financing.defaults import migrate_ratio_v3, remap_legacy, seed_default_forms, seed_default_stages, seed_external_sources, seed_memo_config
from financing.models import FinancingType, RatioPolicy


class Command(BaseCommand):
    help = "Isi data awal: Murabahah, alur bawaan, form MRBH04 dan MRBH05b, batas CR/DR. Aman diulang."

    def handle(self, *a, **kw):
        ft, _ = FinancingType.objects.get_or_create(code="MRBH", defaults={"name": "Murabahah"})
        migrate_ratio_v3()
        n = seed_default_stages(ft)
        f = seed_default_forms(ft)
        RatioPolicy.for_type(ft)
        e = seed_external_sources(ft)
        mc = seed_memo_config(ft)
        m = remap_legacy()
        self.stdout.write(self.style.SUCCESS(
            f"Data awal siap. Tahap: {n}, form: {f}, sumber pendukung: {e}, permohonan lama dipindah: {m}, memo&ttd: {mc}."))
