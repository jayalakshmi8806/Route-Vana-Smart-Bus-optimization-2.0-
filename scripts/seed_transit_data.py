"""Idempotent sample transit seed script for local RouteVana development.

Note: Populates clearly labelled sample stops, routes, schedules, and EV/diesel
buses for local API & app development.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models.fleet import Bus, Vehicle
from app.models.transit import BusStop, Route, RouteStop, Schedule
from app.models.user import Operator, User


def seed_transit_data(db: Session) -> dict[str, int]:
    """Insert sample transit network data if not already present."""
    op_user = db.query(User).filter(User.firebase_uid == "seed-operator-1").first()
    if op_user is None:
        op_user = User(
            firebase_uid="seed-operator-1",
            email="seed-ops@routevana.example",
            full_name="RouteVana Sample Transit Agency",
            auth_provider="password",
            role="operator",
            is_active=True,
        )
        db.add(op_user)
        db.flush()

    operator = db.query(Operator).filter(Operator.user_id == op_user.id).first()
    if operator is None:
        operator = Operator(
            user_id=op_user.id,
            agency_name="RouteVana Sample Transit",
            license_number="RV-SEED-OP-01",
            region_code="METRO-CORE",
        )
        db.add(operator)
        db.flush()

    stop_specs = [
        ("CS-01", "Central Station Bay A", 12.9762, 77.5713, True, True),
        ("CP-04", "Civic Plaza North", 12.9810, 77.5845, True, True),
        ("BH-07", "Botanical Hub", 12.9784, 77.5992, True, False),
        ("UG-09", "University Gate", 12.9840, 77.6140, True, True),
        ("GT-12", "Green Tech Park", 12.9912, 77.6320, True, True),
        ("HT-01", "Harbor Terminal", 12.9620, 77.5580, True, True),
        ("MS-03", "Market Square", 12.9690, 77.5720, False, True),
        ("MH-06", "Metro Hospital", 12.9735, 77.5880, True, True),
    ]
    stops_by_code: dict[str, BusStop] = {}
    stops_created = 0
    for code, name, lat, lng, shelter, accessible in stop_specs:
        stop = db.query(BusStop).filter(BusStop.stop_code == code).first()
        if stop is None:
            stop = BusStop(
                stop_code=code,
                name=name,
                latitude=lat,
                longitude=lng,
                shelter_available=shelter,
                wheelchair_accessible=accessible,
            )
            db.add(stop)
            db.flush()
            stops_created += 1
        stops_by_code[code] = stop

    route_specs = [
        (
            "EV-12",
            "Central Station — Tech Park Express",
            "Central Station",
            "Green Tech Park",
            14.2,
            28,
            1.75,
            True,
            ["CS-01", "CP-04", "BH-07", "UG-09", "GT-12"],
            ["07:00:00", "07:15:00", "07:30:00", "08:00:00"],
        ),
        (
            "R-04",
            "Harbor Terminal — Metro Hospital",
            "Harbor Terminal",
            "Metro Hospital",
            9.6,
            22,
            1.50,
            False,
            ["HT-01", "MS-03", "CP-04", "MH-06"],
            ["07:10:00", "07:30:00", "07:50:00"],
        ),
    ]

    routes_by_code: dict[str, Route] = {}
    routes_created = 0
    for code, name, origin, dest, dist, dur, fare, ev_pref, stop_codes, dep_times in route_specs:
        route = db.query(Route).filter(Route.route_code == code).first()
        if route is None:
            route = Route(
                route_code=code,
                name=name,
                origin_name=origin,
                destination_name=dest,
                distance_km=dist,
                estimated_duration_min=dur,
                base_fare=fare,
                ev_preferred=ev_pref,
                is_active=True,
            )
            db.add(route)
            db.flush()
            routes_created += 1

            for seq, s_code in enumerate(stop_codes, start=1):
                db.add(
                    RouteStop(
                        route_id=route.id,
                        stop_id=stops_by_code[s_code].id,
                        stop_sequence=seq,
                        distance_from_start_km=round((dist / max(len(stop_codes) - 1, 1)) * (seq - 1), 2),
                        scheduled_offset_min=(seq - 1) * 6,
                    )
                )

            for dep in dep_times:
                db.add(
                    Schedule(
                        route_id=route.id,
                        day_type="WEEKDAY",
                        departure_time=dep,
                        headway_minutes=15,
                        is_active=True,
                    )
                )
        routes_by_code[code] = route

    bus_specs = [
        ("BUS-EV-104", "RV-EV-104", "electric", True, 320.0, 88.0, "EV-12"),
        ("BUS-EV-209", "RV-EV-209", "electric", True, 320.0, 92.0, "EV-12"),
        ("BUS-DS-087", "RV-DS-087", "diesel", False, None, None, "R-04"),
    ]
    buses_created = 0
    for bus_code, plate, fuel, is_ev, b_cap, b_soc, r_code in bus_specs:
        bus = db.query(Bus).filter(Bus.bus_code == bus_code).first()
        if bus is None:
            vehicle = Vehicle(
                operator_id=operator.id,
                registration_plate=plate,
                vehicle_type="city_bus",
                fuel_type=fuel,
                is_ev=is_ev,
                battery_capacity_kwh=b_cap,
                battery_soc_percent=b_soc,
                capacity=45,
                status="ACTIVE",
            )
            db.add(vehicle)
            db.flush()
            bus = Bus(
                vehicle_id=vehicle.id,
                bus_code=bus_code,
                current_route_id=routes_by_code[r_code].id,
                wheelchair_accessible=True,
                air_conditioned=True,
            )
            db.add(bus)
            buses_created += 1

    db.commit()
    return {"stops_created": stops_created, "routes_created": routes_created, "buses_created": buses_created}


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        summary = seed_transit_data(session)
        print(f"Seed complete: {summary}")
