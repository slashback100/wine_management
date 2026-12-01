from datetime import date

import pytest

from app import app
from bouteilles import Bouteilles
from bouteilles_sql import SqlBouteillesSource
from models import CasierCapacity, OutRecord, PositionCave, db
from placement import CommandePlacement, ErreurPlacement, Placement


def service():
    return Placement(Bouteilles(SqlBouteillesSource()), db.session)


def commande(wine_id=2, taille_id=1, wall="north", casier="A", quantity=2, position_id=None):
    return CommandePlacement(
        wine_id=wine_id,
        taille_id=taille_id,
        wall=wall,
        casier=casier,
        quantity=quantity,
        position_id=position_id,
    )


def test_apercu_calcule_stock_et_capacite(client):
    with app.app_context():
        apercu = service().apercu(commande())

    assert apercu.possedees == 8
    assert apercu.deja_placees == 3
    assert apercu.position_actuelle == 0
    assert apercu.apres_placement == 5
    assert apercu.a_ranger == 3
    assert apercu.capacite == 20
    assert apercu.occupees_autres == 6
    assert apercu.places_libres == 14
    assert apercu.max_placeable == 5


def test_apercu_autorise_la_quantite_deja_placee(client):
    with app.app_context():
        apercu = service().apercu(
            commande(
                wine_id=1,
                taille_id=1,
                wall="north",
                casier="A",
                quantity=4,
                position_id=1,
            )
        )

    assert apercu.a_ranger == 0
    assert apercu.max_placeable == 4


def test_apercu_bloque_une_position_deja_surplacee(client):
    with app.app_context():
        apercu = service().apercu(
            commande(
                wine_id=3,
                taille_id=1,
                wall="south",
                casier="B",
                quantity=12,
                position_id=4,
            )
        )

    assert apercu.a_ranger == -2
    assert apercu.max_placeable == 10


def test_ranger_refuse_le_depassement_de_capacite(client):
    with app.app_context():
        db.session.get(CasierCapacity, 1).capacity = 5
        db.session.commit()
        with pytest.raises(ErreurPlacement) as excinfo:
            service().ranger(commande())

    assert excinfo.value.code == "HORS_CAPACITE"
    assert excinfo.value.status == 409


def test_ranger_refuse_une_taille_inconnue(client):
    with app.app_context():
        with pytest.raises(ErreurPlacement) as excinfo:
            service().ranger(commande(taille_id=999))

    assert excinfo.value.code == "TAILLE_INCONNUE"
    assert excinfo.value.status == 400


def test_ranger_ne_ecrase_pas_une_autre_taille(client):
    with app.app_context():
        placement = service()
        resultat = placement.ranger(
            commande(wine_id=1, taille_id=2, wall="north", casier="A", quantity=2)
        )
        positions = {
            row.id: (row.size_id, row.quantity)
            for row in db.session.query(PositionCave).all()
        }

    assert resultat.position["id"] == 2
    assert positions[1] == (1, 4)
    assert positions[2] == (2, 2)


def test_retirer_enregistre_la_sortie_et_ajuste_la_position(client):
    with app.app_context():
        resultat = service().retirer(
            commande(wall="south", casier="B", quantity=2, position_id=3),
            out_date=date(2026, 11, 29),
        )
        sorties = db.session.query(OutRecord).filter_by(wine_id=2).all()
        position = db.session.get(PositionCave, 3)

    assert resultat.position["quantity"] == 1
    assert any(
        sortie.size_id == 1
        and sortie.quantity == 2
        and sortie.out_date == date(2026, 11, 29)
        for sortie in sorties
    )
    assert position.quantity == 1


def test_retirer_annule_tout_si_la_second_ecriture_echoue(client, monkeypatch):
    with app.app_context():
        placement = service()

        def echec(position, quantite):
            raise RuntimeError("panne simulée")

        monkeypatch.setattr(placement, "_ajuster_position", echec)
        with pytest.raises(RuntimeError):
            placement.retirer(
                commande(wall="south", casier="B", quantity=2, position_id=3),
                out_date=date(2026, 11, 29),
            )

        sorties = db.session.query(OutRecord).filter_by(wine_id=2).all()
        assert len(sorties) == 1
        assert sorties[0].out_date is None
        assert db.session.get(PositionCave, 3).quantity == 3


def test_preview_endpoint_renvoie_le_snapshot(client):
    response = client.post(
        "/wine/api/placement/preview",
        json={
            "wine_id": 2,
            "size_id": 1,
            "wall": "north",
            "casier": "A",
            "quantity": 2,
        },
    )

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["deja_placees"] == 3
    assert data["a_ranger"] == 3
    assert data["max_placeable"] == 5


def test_positions_post_met_a_jour_la_position_existante_par_taille(client):
    response = client.post(
        "/wine/api/positions",
        json={
            "wine_id": 1,
            "wall": "north",
            "casier": "A",
            "quantity": 4,
            "size_id": 1,
        },
    )

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["id"] == 1
    assert data["quantity"] == 4
    with app.app_context():
        positions = PositionCave.query.filter_by(wine_id=1, size_id=1).all()
        assert len(positions) == 1


def test_positions_post_renvoie_le_code_hors_capacite(client):
    with app.app_context():
        db.session.get(CasierCapacity, 1).capacity = 5
        db.session.commit()

    response = client.post(
        "/wine/api/positions",
        json={
            "wine_id": 2,
            "wall": "north",
            "casier": "A",
            "quantity": 2,
            "size_id": 1,
        },
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "HORS_CAPACITE"


def test_placement_remove_endpoint_est_transactionnel(client):
    response = client.post(
        "/wine/api/placement/remove",
        json={
            "wine_id": 2,
            "size_id": 1,
            "wall": "south",
            "casier": "B",
            "quantity": 2,
            "out_date": "2026-11-29",
            "position_id": 3,
        },
    )

    assert response.status_code == 200
    assert response.get_json()["data"]["quantity"] == 1
    with app.app_context():
        assert db.session.query(OutRecord).filter_by(wine_id=2).count() == 2
