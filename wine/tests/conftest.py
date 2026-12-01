import sys
import types
from pathlib import Path

import pytest
WINE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINE_DIR))

config = types.ModuleType("config")


class Config:
    SECRET_KEY = "test"
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ALLOWED_IPS = ["127.0.0.1"]
    WINE_API_KEY = ""


config.Config = Config
sys.modules["config"] = config

import app as app_module
from models import (
    Buy,
    CasierCapacity,
    Color,
    db,
    OutRecord,
    PositionCave,
    Region,
    Size,
    Wine,
)

def seed():
    db.session.add_all(
        [
            Size(id=1, label="75 cl", volume=0.75),
            Size(id=2, label="150 cl", volume=1.5),
            Color(id=1, label="Rouge"),
            Color(id=2, label="Blanc"),
            Region(id=1, label="Bordeaux", country_id=None),
            Wine(id=1, name_climat="Test un", year=2020, propriete="Domaine", color_id=1, region_id=1),
            Wine(id=2, name_climat="Test deux", year=2021, propriete="Domaine", color_id=1, region_id=1),
            Wine(id=3, name_climat="Test trois", year=2019, propriete="Domaine", color_id=2, region_id=1),
            Wine(id=4, name_climat="Test quatre", year=2018, propriete="Domaine", color_id=2, region_id=1),
        ]
    )
    db.session.flush()
    db.session.add_all(
        [
            Buy(id=1, wine_id=1, size_id=1, quantity=6, unit_price=10.0),
            Buy(id=2, wine_id=1, size_id=2, quantity=2, unit_price=20.0),
            Buy(id=3, wine_id=2, size_id=1, quantity=10, unit_price=12.0),
            Buy(id=4, wine_id=3, size_id=1, quantity=10, unit_price=15.0),
            OutRecord(id=1, wine_id=1, size_id=1, quantity=2),
            OutRecord(id=2, wine_id=2, size_id=1, quantity=2),
            PositionCave(id=1, wine_id=1, size_id=1, wall="north", casier="A", quantity=4),
            PositionCave(id=2, wine_id=1, size_id=2, wall="north", casier="A", quantity=2),
            PositionCave(id=3, wine_id=2, size_id=1, wall="south", casier="B", quantity=3),
            PositionCave(id=4, wine_id=3, size_id=1, wall="south", casier="B", quantity=12),
            CasierCapacity(id=1, wall="north", casier="A", capacity=20),
            CasierCapacity(id=2, wall="south", casier="B", capacity=20),
        ]
    )
    db.session.commit()


@pytest.fixture
def client():
    with app_module.app.app_context():
        db.session.remove()
        db.drop_all()
        db.metadata.create_all(bind=db.engine)
        seed()
    yield app_module.app.test_client()
    with app_module.app.app_context():
        db.session.remove()
        db.drop_all()
