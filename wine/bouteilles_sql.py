from sqlalchemy import func

from bouteilles import TailleBrute
from models import Buy, OutRecord, PositionCave, Size, db


class SqlBouteillesSource:
    def tailles(self, wine_ids):
        identifiants = list(wine_ids)
        if not identifiants:
            return []

        paires = set()
        for modele in (Buy, OutRecord, PositionCave):
            paires.update(
                db.session.query(modele.wine_id, modele.size_id)
                .filter(modele.wine_id.in_(identifiants))
                .all()
            )

        taille_ids = {taille_id for _, taille_id in paires}
        libelles = {
            size.id: size.label
            for size in Size.query.filter(Size.id.in_(taille_ids)).all()
        }
        return [
            TailleBrute(wine_id, taille_id, libelles.get(taille_id, "Inconnu"))
            for wine_id, taille_id in sorted(paires)
        ]

    def _somme(self, modele, wine_id, taille_id):
        total = (
            db.session.query(func.coalesce(func.sum(modele.quantity), 0))
            .filter(
                modele.wine_id == wine_id,
                modele.size_id == taille_id,
            )
            .scalar()
        )
        return int(total or 0)

    def achetees(self, wine_id, taille_id):
        return self._somme(Buy, wine_id, taille_id)

    def sorties(self, wine_id, taille_id):
        return self._somme(OutRecord, wine_id, taille_id)

    def positions(self, wine_id, taille_id):
        return (
            db.session.query(PositionCave.id, PositionCave.quantity)
            .filter(
                PositionCave.wine_id == wine_id,
                PositionCave.size_id == taille_id,
            )
            .order_by(PositionCave.id)
            .all()
        )
