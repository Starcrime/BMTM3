"""Alat bersama untuk form: salin form beserta bagian dan pertanyaannya."""


def copy_template(src, ftype, code, name):
    """Salin form (nonaktif) beserta semua bagian dan pertanyaannya. `src` ikut berubah menjadi salinan."""
    sections = list(src.sections.prefetch_related("fields"))
    src.pk = None
    src.financing_type, src.code, src.name, src.active = ftype, code, name, False
    src.save()
    for sec in sections:
        fields = list(sec.fields.all())
        sec.pk = None
        sec.template = src
        sec.save()
        for f in fields:
            f.pk = None
            f.section = sec
            f.save()
    return src
