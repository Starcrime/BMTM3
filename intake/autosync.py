"""Sinkron otomatis Google Sheet di latar belakang (default tiap 30 menit).

Diatur lewat .env: AUTOSYNC_MINUTES=30 (0 = mati). Berjalan selama server menyala.
Hanya menambah permohonan BARU. Data yang sudah masuk (dan mungkin sudah diubah AO) tidak ditimpa.
"""
import logging, os, threading, time

from django.db import close_old_connections
from django.utils import timezone

log = logging.getLogger("intake.autosync")
STATE = {"at": None, "ok": None, "msg": "", "interval": 0}
_started = False


def run_once():
    from . import external, sheet
    msgs, ok = [], True
    try:
        if sheet.configured():
            r = sheet.sync(label="Sinkron otomatis", quiet=True)
            ok = ok and not r.failed
            msgs.append(f"{r.created} baru, {r.failed} gagal")
        ext = external.sync_all()
        for code, res in ext.items():
            if isinstance(res, str):
                ok = False
                msgs.append(f"{code}: {res}")
            elif res[0] or res[1]:
                msgs.append(f"{code}: {res[0]} baru, {res[1]} diperbarui")
        STATE.update(at=timezone.now(), ok=ok if msgs else None, msg="; ".join(msgs) or "Tidak ada sumber yang diisi")
    except Exception as e:
        STATE.update(at=timezone.now(), ok=False, msg=str(e))
        log.warning("Sinkron otomatis gagal: %s", e)
    finally:
        close_old_connections()


def _loop(minutes):
    time.sleep(20)  # beri waktu server selesai menyala
    while True:
        run_once()
        time.sleep(minutes * 60)


def start():
    global _started
    try:
        minutes = float(os.environ.get("AUTOSYNC_MINUTES", "30") or 0)
    except ValueError:
        minutes = 30
    if _started or minutes <= 0:
        return
    _started = True
    STATE["interval"] = int(minutes)
    threading.Thread(target=_loop, args=(minutes,), daemon=True, name="autosync").start()
    log.info("Sinkron otomatis aktif tiap %s menit", minutes)
