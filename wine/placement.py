from dataclasses import dataclass, replace
from typing import Any

from bouteilles import Bouteilles
from models import CasierCapacity, OutRecord, PositionCave, Size


@dataclass(frozen=True)
class CommandePlacement:
    wine_id: int
    taille_id: int | None
    wall: str
    casier: str
    quantity: int
    position_id: int | None = None


@dataclass(frozen=True)
class ApercuPlacement:
    possedees: int
    deja_placees: int
    position_actuelle: int
    apres_placement: int
    a_ranger: int
    capacite: int
    occupees_autres: int
    places_libres: int
    max_placeable: int


@dataclass(frozen=True)
class ResultatPlacement:
    position: dict[str, Any] | None
    apercu: ApercuPlacement
    created: bool = False


class ErreurPlacement(Exception):
    def __init__(self, message: str, code: str, status: int = 400, details=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.details = details or {}


class Placement:
    def __init__(self, bouteilles: Bouteilles, session):
        self._bouteilles = bouteilles
        self._session = session

    def _taille(self, taille_id):
        taille = self._session.get(Size, taille_id) if taille_id is not None else None
        if taille is None:
            raise ErreurPlacement("Taille inconnue", "TAILLE_INCONNUE")
        return taille

    def _position(self, commande):
        if commande.position_id is not None:
            position = self._session.get(PositionCave, commande.position_id)
            attendu = (
                commande.wine_id,
                commande.wall,
                commande.casier,
                commande.taille_id,
            )
            observe = (
                getattr(position, "wine_id", None),
                getattr(position, "wall", None),
                getattr(position, "casier", None),
                getattr(position, "size_id", None),
            )
            if position is None or observe != attendu:
                raise ErreurPlacement("Position introuvable", "POSITION_INTROUVABLE", 404)
            return position
        return (
            self._session.query(PositionCave)
            .filter_by(
                wine_id=commande.wine_id,
                wall=commande.wall,
                casier=commande.casier,
                size_id=commande.taille_id,
            )
            .first()
        )

    def _capacite(self, wall, casier):
        lignes = (
            self._session.query(CasierCapacity)
            .filter_by(wall=wall, casier=casier)
            .all()
        )
        return sum(int(ligne.capacity or 0) for ligne in lignes)

    def _occupees(self, wall, casier, position_id):
        requete = self._session.query(PositionCave).filter_by(wall=wall, casier=casier)
        if position_id is not None:
            requete = requete.filter(PositionCave.id != position_id)
        return sum(int(position.quantity or 0) for position in requete.all())

    def apercu(self, commande):
        if commande.quantity < 0:
            raise ErreurPlacement("Quantité invalide", "QUANTITE_INVALIDE")

        taille = self._taille(commande.taille_id)
        position = self._position(commande)
        quantites = self._bouteilles.pour_taille(
            commande.wine_id,
            taille.id,
            exclure_position_id=position.id if position else None,
        )
        apres_placement = quantites.placees + commande.quantity
        capacite = self._capacite(commande.wall, commande.casier)
        occupees_autres = self._occupees(
            commande.wall,
            commande.casier,
            position.id if position else None,
        )
        places_libres = capacite - occupees_autres
        a_ranger = quantites.possedees - apres_placement
        max_placeable = max(0, min(quantites.possedees - quantites.placees, places_libres))

        return ApercuPlacement(
            possedees=quantites.possedees,
            deja_placees=quantites.placees,
            position_actuelle=position.quantity if position else 0,
            apres_placement=apres_placement,
            a_ranger=a_ranger,
            capacite=capacite,
            occupees_autres=occupees_autres,
            places_libres=places_libres,
            max_placeable=max_placeable,
        )

    def ranger(self, commande):
        apercu = self.apercu(commande)
        position = self._position(commande)

        created = False
        if commande.quantity == 0:
            if position is not None:
                self._session.delete(position)
                self._session.commit()
            position = None
            position_data = None
        else:
            if apercu.apres_placement > apercu.possedees:
                maximum = apercu.possedees - apercu.deja_placees
                raise ErreurPlacement(
                    "Quantité trop élevée : maximum {} bouteille(s) à ranger (stock possédé {}, déjà en cave {})".format(
                        maximum, apercu.possedees, apercu.deja_placees
                    ),
                    "HORS_STOCK",
                    details={
                        "maximum": maximum,
                        "possedees": apercu.possedees,
                        "deja_placees": apercu.deja_placees,
                    },
                )
            if commande.quantity > apercu.places_libres:
                maximum = max(0, apercu.places_libres)
                raise ErreurPlacement(
                    "Capacité insuffisante : maximum {} bouteille(s) dans ce casier".format(maximum),
                    "HORS_CAPACITE",
                    409,
                    details={"maximum": maximum, "capacite": apercu.capacite},
                )

            try:
                if position is None:
                    created = True
                    position = PositionCave(
                        wine_id=commande.wine_id,
                        wall=commande.wall,
                        casier=commande.casier,
                        quantity=commande.quantity,
                        size_id=commande.taille_id,
                    )
                    self._session.add(position)
                else:
                    position.wall = commande.wall
                    position.casier = commande.casier
                    position.quantity = commande.quantity
                    position.size_id = commande.taille_id
                self._session.commit()
            except Exception:
                self._session.rollback()
                raise
            position_data = position.to_dict()

        apres = replace(
            commande,
            quantity=commande.quantity if position else 0,
            position_id=position.id if position else None,
        )
        return ResultatPlacement(position_data, self.apercu(apres), created)

    def _ajuster_position(self, position, delta):
        restant = int(position.quantity or 0) + delta
        if restant <= 0:
            self._session.delete(position)
        else:
            position.quantity = restant

    def retirer(self, commande, out_date):
        if commande.quantity <= 0:
            raise ErreurPlacement("Quantité invalide", "QUANTITE_INVALIDE")

        taille = self._taille(commande.taille_id)
        position = self._position(commande)
        if position is None:
            raise ErreurPlacement("Position introuvable", "POSITION_INTROUVABLE", 404)
        if commande.quantity > position.quantity:
            raise ErreurPlacement("Quantité supérieure au placement", "QUANTITE_INVALIDE")
        quantites = self._bouteilles.pour_taille(
            commande.wine_id,
            taille.id,
            exclure_position_id=position.id,
        )
        if commande.quantity > quantites.possedees:
            raise ErreurPlacement("Stock insuffisant", "HORS_STOCK")

        restant = int(position.quantity or 0) - commande.quantity
        try:
            self._session.add(
                OutRecord(
                    wine_id=commande.wine_id,
                    quantity=commande.quantity,
                    size_id=taille.id,
                    out_date=out_date,
                )
            )
            self._ajuster_position(position, -commande.quantity)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        position_data = position.to_dict() if restant > 0 else None
        apres = replace(
            commande,
            quantity=max(0, restant),
            position_id=position.id if restant > 0 else None,
        )
        return ResultatPlacement(position_data, self.apercu(apres))

    def supprimer(self, position_id):
        position = self._session.get(PositionCave, position_id)
        if position is None:
            raise ErreurPlacement("Position introuvable", "POSITION_INTROUVABLE", 404)
        self._session.delete(position)
        self._session.commit()
