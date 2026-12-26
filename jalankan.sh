#!/bin/bash
# Menyalakan server untuk dipakai staf lewat WiFi. Jalankan: ./jalankan.sh
cd "$(dirname "$0")"
source venv/bin/activate
echo "Alamat untuk staf: http://$(ipconfig getifaddr en0 || ipconfig getifaddr en1):8000"
caffeinate -i python manage.py runserver 0.0.0.0:8000
