from dataclasses import dataclass
from typing import Iterable, Protocol


@dataclass(frozen=True)
class Quantites:
    possedees: int
    placees: int
    a_ranger: int


@dataclass(frozen=True)
class Ligne:
    taille_id: int
    taille: str
    quantites: Quantites


@dataclass(frozen=True)
class TailleBrute:
    wine_id: int
    taille_id: int
    taille: str


class Source(Protocol):
    def tailles(self, wine_ids: Iterable[int]) -> Iterable[TailleBrute]:
        ...

    def achetees(self, wine_id: int, taille_id: int) -> int:
        ...

    def sorties(self, wine_id: int, taille_id: int) -> int:
        ...

    def positions(self, wine_id: int, taille_id: int) -> Iterable[tuple[int, int]]:
        ...


class Bouteilles:
    def __init__(self, source: Source):
        self._source = source

    def _quantites(self, wine_id: int, taille_id: int, exclure_position_id=None) -> Quantites:
        possedees = self._source.achetees(wine_id, taille_id) - self._source.sorties(wine_id, taille_id)
        placees = sum(
            quantite
            for position_id, quantite in self._source.positions(wine_id, taille_id)
            if position_id != exclure_position_id
        )
        return Quantites(
            possedees=possedees,
            placees=placees,
            a_ranger=possedees - placees,
        )

    def pour_taille(self, wine_id: int, taille_id: int, exclure_position_id=None) -> Quantites:
        return self._quantites(wine_id, taille_id, exclure_position_id)

    def lignes(self, wine_ids: Iterable[int]) -> dict[int, list[Ligne]]:
        identifiants = [int(wine_id) for wine_id in wine_ids]
        resultat: dict[int, list[Ligne]] = {wine_id: [] for wine_id in identifiants}
        for brute in self._source.tailles(identifiants):
            resultat[brute.wine_id].append(
                Ligne(
                    brute.taille_id,
                    brute.taille,
                    self._quantites(brute.wine_id, brute.taille_id),
                )
            )
        return resultat

    def totaux(self, wine_ids: Iterable[int]) -> Quantites:
        possedees = 0
        placees = 0
        for lignes in self.lignes(wine_ids).values():
            for ligne in lignes:
                possedees += ligne.quantites.possedees
                placees += ligne.quantites.placees
        return Quantites(
            possedees=possedees,
            placees=placees,
            a_ranger=possedees - placees,
        )
