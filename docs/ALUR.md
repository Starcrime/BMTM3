# Alur persetujuan

NEW -> (Unit Support) -> VERIFIED -> (AO) -> ASSESSED -> (Manajer)
- Pokok pembiayaan < batas (default Rp100 juta): Manajer memutuskan (bisa diganti ke Ketua).
- Pokok >= batas: Manajer riviu -> REVIEWED -> Komite -> AWAITING_CHAIR -> Ketua -> APPROVED
  (langkah Ketua bisa dimatikan; Komite lalu final).
Tiap tahap bisa "kembalikan" -> RETURNED -> Unit Support "ajukan ulang" -> NEW.

Aturan ada di satu tempat: `financing/workflow.py` (`_actions_for`).
Batas dan pemutus diubah lewat Admin > Workflow settings (tanpa mengubah kode).
Header Google Form dipetakan di `intake/sheet.py` (HEADER_MAP).
Admin/superuser boleh menjalankan semua tahap untuk masa uji.
