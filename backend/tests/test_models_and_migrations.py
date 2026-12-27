"""Schema and Alembic migration verification tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base
from app.models.fleet import Vehicle
from app.models.user import Operator, User

EXPECTED_TABLES = {
    "users",
    "passengers",
    "drivers",
    "operators",
    "administrators",
    "vehicles",
    "buses",
    "maintenance_records",
    "ev_energy_logs",
    "routes",
    "bus_stops",
    "route_stops",
    "schedules",
    "vehicle_locations",
    "arrival_predictions",
    "traffic_observations",
    "passenger_counts",
    "payments",
    "tickets",
    "trip_history",
    "eco_points",
    "reward_catalogue",
    "reward_redemptions",
    "notifications",
}


def test_all_required_tables_are_registered() -> None:
    registered = set(Base.metadata.tables.keys())
    missing = EXPECTED_TABLES - registered
    assert not missing, f"Missing ORM tables: {missing}"


def test_db_check_constraints_reject_invalid_values(db_session: Session) -> None:
    bad_user = User(firebase_uid="bad-role-uid", role="superuser")
    db_session.add(bad_user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    op_user = User(firebase_uid="op-uid-check", role="operator")
    db_session.add(op_user)
    db_session.flush()
    op = Operator(user_id=op_user.id, agency_name="Test Agency", license_number="LIC-1")
    db_session.add(op)
    db_session.flush()

    bad_vehicle = Vehicle(
        operator_id=op.id,
        registration_plate="RV-001",
        fuel_type="rocket_fuel",
        capacity=40,
    )
    db_session.add(bad_vehicle)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_alembic_upgrade_and_downgrade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    backend_dir = Path(__file__).resolve().parent.parent
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    from app.core.config import get_settings

    get_settings.cache_clear()

    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    from sqlalchemy import create_engine

    engine = create_engine(db_url)
    inspector = inspect(engine)
    created_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(created_tables)
    engine.dispose()

    command.downgrade(alembic_cfg, "base")

    engine = create_engine(db_url)
    inspector = inspect(engine)
    remaining_tables = set(inspector.get_table_names()) - {"alembic_version"}
    assert remaining_tables == set()
    engine.dispose()

    get_settings.cache_clear()
