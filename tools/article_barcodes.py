"""Resolve every barcode association and the product families used by product info."""
from sqlalchemy import and_, or_, false
from extensions import db
from models import Articoli, Barcode


def barcode_family_filter(barcode):
    # id_art is authoritative when present; never resurrect a stale legacy code.
    codes = db.session.query(Articoli.cod_art).join(Barcode, or_(
        Barcode.id_art == Articoli.id_art,
        and_(Barcode.id_art.is_(None), Barcode.cod_art == Articoli.cod_art),
    )).filter(Barcode.cod_bar == barcode).distinct().all()
    families = {code.split('-')[0] for (code,) in codes if code}
    conditions = []
    for family in families:
        escaped = family.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        conditions.extend((Articoli.cod_art == family,
                           Articoli.cod_art.like(escaped + '-%', escape='\\')))
    return (or_(*conditions) if conditions else false()), bool(codes)
