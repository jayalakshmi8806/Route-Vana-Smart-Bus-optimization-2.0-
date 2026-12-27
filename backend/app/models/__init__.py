"""Export all SQLAlchemy ORM models so Alembic and metadata discovery find every table."""

from app.core.database import Base
from app.models.fleet import Bus, EVEnergyLog, MaintenanceRecord, Vehicle
from app.models.sustainability import EcoPoint, Notification, RewardCatalogue, RewardRedemption
from app.models.telemetry import ArrivalPrediction, PassengerCount, TrafficObservation, VehicleLocation
from app.models.ticketing import Payment, Ticket, TripHistory
from app.models.transit import BusStop, Route, RouteStop, Schedule
from app.models.user import Administrator, Driver, Operator, Passenger, User

__all__ = [
    "Base",
    "User",
    "Passenger",
    "Driver",
    "Operator",
    "Administrator",
    "Vehicle",
    "Bus",
    "MaintenanceRecord",
    "EVEnergyLog",
    "Route",
    "BusStop",
    "RouteStop",
    "Schedule",
    "VehicleLocation",
    "ArrivalPrediction",
    "TrafficObservation",
    "PassengerCount",
    "Payment",
    "Ticket",
    "TripHistory",
    "EcoPoint",
    "RewardCatalogue",
    "RewardRedemption",
    "Notification",
]
