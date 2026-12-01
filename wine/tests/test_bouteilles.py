from bouteilles import Bouteilles, TailleBrute


def source_memoire(lignes):
    achats = {}
    sorties = {}
    positions = {}
    libelles = {}
    for wine_id, taille_id, taille, achetees, sorties_qty, places in lignes:
        cle = (wine_id, taille_id)
        libelles[cle] = taille
        achats[cle] = achetees
        sorties[cle] = sorties_qty
        positions[cle] = places

    class SourceMemoire:
        def __init__(self):
            self.wine_ids_vus = None

        def tailles(self, wine_ids):
            self.wine_ids_vus = list(wine_ids)
            return [
                TailleBrute(wine_id, taille_id, libelles[(wine_id, taille_id)])
                for wine_id, taille_id in sorted(libelles)
                if wine_id in wine_ids
            ]

        def achetees(self, wine_id, taille_id):
            return achats.get((wine_id, taille_id), 0)

        def sorties(self, wine_id, taille_id):
            return sorties.get((wine_id, taille_id), 0)

        def positions(self, wine_id, taille_id):
            return positions.get((wine_id, taille_id), [])

    return SourceMemoire()


def test_lignes_calculent_les_trois_quantites_par_taille():
    source = source_memoire(
        [
            (1, 1, "75 cl", 10, 2, [(1, 5)]),
            (1, 2, "150 cl", 4, 0, [(2, 1)]),
        ]
    )

    lignes = Bouteilles(source).lignes([1])[1]

    assert [(ligne.taille, ligne.quantites.possedees, ligne.quantites.placees) for ligne in lignes] == [
        ("75 cl", 8, 5),
        ("150 cl", 4, 1),
    ]
    assert [ligne.quantites.a_ranger for ligne in lignes] == [3, 3]


def test_sur_placement_reste_negatif():
    source = source_memoire([(1, 1, "75 cl", 10, 0, [(1, 12)])])

    quantites = Bouteilles(source).lignes([1])[1][0].quantites

    assert quantites.a_ranger == -2


def test_totaux_somment_les_tailles_sans_joker_none():
    source = source_memoire(
        [
            (1, 1, "75 cl", 10, 2, [(1, 5)]),
            (1, 2, "150 cl", 4, 0, [(2, 1)]),
            (2, 1, "75 cl", 2, 2, [(3, 2)]),
        ]
    )
    bouteilles = Bouteilles(source)

    totaux = bouteilles.totaux([1])

    assert (totaux.possedees, totaux.placees, totaux.a_ranger) == (12, 6, 6)
    assert source.wine_ids_vus == [1]
    assert None not in source.wine_ids_vus


def test_pour_taille_peut_exclure_une_position():
    source = source_memoire([(1, 1, "75 cl", 8, 0, [(4, 2), (5, 3)])])

    quantites = Bouteilles(source).pour_taille(1, 1, exclure_position_id=5)

    assert (quantites.possedees, quantites.placees, quantites.a_ranger) == (8, 2, 6)


def test_vin_sans_ligne_donne_des_quantites_vides():
    bouteilles = Bouteilles(source_memoire([]))

    assert bouteilles.lignes([7]) == {7: []}
    assert (bouteilles.totaux([7]).possedees, bouteilles.totaux([7]).placees) == (0, 0)
