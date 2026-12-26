import time
from django.core.management.base import BaseCommand
from intake import sheet


class Command(BaseCommand):
    help = "Tarik permohonan baru dari Google Sheet. --every 300 = ulangi tiap 5 menit (Ctrl+C untuk berhenti)."

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, default=0, help="Ulangi tiap N detik. 0 = sekali saja.")

    def handle(self, *args, **opts):
        while True:
            try:
                r = sheet.sync(label="Sinkron otomatis")
                self.stdout.write(f"baru={r.created} lewat={r.skipped} gagal={r.failed}")
            except Exception as e:
                self.stderr.write(f"Gagal: {e}")
            if not opts["every"]:
                break
            time.sleep(opts["every"])
