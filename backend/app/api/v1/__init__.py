"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    buses,
    city,
    fleet,
    green,
    optimization,
    predictions,
    rewards,
    routes,
    schedules,
    stops,
    ticketing,
    tracking,
    users,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(stops.router)
api_v1_router.include_router(routes.router)
api_v1_router.include_router(schedules.router)
api_v1_router.include_router(buses.router)
api_v1_router.include_router(fleet.router)
api_v1_router.include_router(city.router)
api_v1_router.include_router(tracking.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(optimization.router)
api_v1_router.include_router(green.router)
api_v1_router.include_router(ticketing.router)
api_v1_router.include_router(rewards.router)
