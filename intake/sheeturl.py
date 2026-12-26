"""Ubah tautan Google Sheet apa pun menjadi tautan ekspor CSV. Tanpa ketergantungan Django."""
import re


def sheet_id(url):
    m = re.search(r"/spreadsheets/d/(?!e/)([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else ""


def normalize_sheet_url(url):
    url = (url or "").strip().strip("\"'")
    if "output=csv" in url or "format=csv" in url:
        return url
    gid_m = re.search(r"[#&?]gid=(\d+)", url)
    gid = gid_m.group(1) if gid_m else ""
    if "/spreadsheets/d/e/" in url:  # tautan "Publikasikan ke web"
        base = url.split("?")[0].split("#")[0].replace("/pubhtml", "/pub")
        return f"{base}?output=csv" + (f"&gid={gid}" if gid else "")
    sid = sheet_id(url)
    if not sid:
        return url
    return f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv&gid={gid or 0}"
