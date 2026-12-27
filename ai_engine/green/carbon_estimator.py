"""Documented-factor Carbon Emission Estimator for RouteVana Green.

All figures are documented-factor estimates (not direct tailpipe or meter measurements)
and explicitly disclose occupancy, grid intensity, and emission factor assumptions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal

TransportMode = Literal["electric_bus", "hybrid_bus", "cng_bus", "diesel_bus", "petrol_car"]


@dataclass(frozen=True)
class EmissionFactorSpec:
    mode: TransportMode
    label: str
    vehicle_category: str
    fuel_or_energy: str
    vehicle_kg_co2e_per_km: float
    default_occupancy: float
    reference: str


# Documented reference baseline factors (adapted from UK DESNZ/DEFRA & US EPA transit GHG factors):
# - Diesel city bus tank-to-wheel ~0.822 kg CO2e / vehicle-km (avg ~20-25 riders)
# - Electric bus grid electricity proxy: ~1.20 kWh/km * 0.42 kg CO2e/kWh = 0.504 kg CO2e / vehicle-km
# - Private petrol passenger car ~0.171 kg CO2e / vehicle-km (avg ~1.2 occupants -> ~0.143 kg/pax-km)
EMISSION_FACTORS: Dict[TransportMode, EmissionFactorSpec] = {
    "electric_bus": EmissionFactorSpec(
        mode="electric_bus",
        label="Electric Bus (EV)",
        vehicle_category="bus",
        fuel_or_energy="grid_electricity",
        vehicle_kg_co2e_per_km=0.504,
        default_occupancy=22.0,
        reference="1.20 kWh/km transit bus duty * 0.42 kg CO2e/kWh grid-mix proxy",
    ),
    "hybrid_bus": EmissionFactorSpec(
        mode="hybrid_bus",
        label="Hybrid Electric Bus",
        vehicle_category="bus",
        fuel_or_energy="diesel_hybrid",
        vehicle_kg_co2e_per_km=0.616,
        default_occupancy=22.0,
        reference="DESNZ/DEFRA-aligned ~25% hybrid urban duty reduction vs diesel bus",
    ),
    "cng_bus": EmissionFactorSpec(
        mode="cng_bus",
        label="CNG Bus",
        vehicle_category="bus",
        fuel_or_energy="compressed_natural_gas",
        vehicle_kg_co2e_per_km=0.710,
        default_occupancy=22.0,
        reference="EPA/DEFRA CNG heavy-duty transit vehicle proxy",
    ),
    "diesel_bus": EmissionFactorSpec(
        mode="diesel_bus",
        label="Diesel City Bus",
        vehicle_category="bus",
        fuel_or_energy="diesel",
        vehicle_kg_co2e_per_km=0.822,
        default_occupancy=22.0,
        reference="UK DESNZ/DEFRA local bus vehicle-km factor proxy",
    ),
    "petrol_car": EmissionFactorSpec(
        mode="petrol_car",
        label="Private Petrol Car",
        vehicle_category="passenger_car",
        fuel_or_energy="petrol",
        vehicle_kg_co2e_per_km=0.171,
        default_occupancy=1.2,
        reference="UK DESNZ/DEFRA average petrol car factor (1.2 assumed occupancy)",
    ),
}


def estimate_trip_emissions(
    distance_km: float,
    selected_mode: TransportMode = "electric_bus",
    bus_occupancy: float = 22.0,
    car_occupancy: float = 1.2,
    grid_intensity_kg_per_kwh: float = 0.42,
) -> Dict[str, object]:
    """Estimate passenger trip CO2e emissions and compare across all modes."""
    dist = max(0.0, float(distance_km))
    bus_occ = max(1.0, float(bus_occupancy))
    car_occ = max(1.0, float(car_occupancy))
    grid = max(0.0, float(grid_intensity_kg_per_kwh))

    comparisons: List[Dict[str, object]] = []
    by_mode: Dict[str, float] = {}

    for mode, spec in EMISSION_FACTORS.items():
        if mode == "electric_bus":
            veh_factor = round(1.20 * grid, 4)
        else:
            veh_factor = spec.vehicle_kg_co2e_per_km

        occ = car_occ if mode == "petrol_car" else bus_occ
        per_pax_factor = veh_factor / occ
        trip_kg = round(dist * per_pax_factor, 3)
        by_mode[mode] = trip_kg
        comparisons.append(
            {
                "mode": mode,
                "label": spec.label,
                "vehicle_category": spec.vehicle_category,
                "fuel_or_energy": spec.fuel_or_energy,
                "assumed_occupancy": occ,
                "vehicle_emission_factor_kg_per_km": veh_factor,
                "passenger_emission_factor_kg_per_km": round(per_pax_factor, 4),
                "estimated_trip_emissions_kg": trip_kg,
                "reference": spec.reference,
            }
        )

    selected_kg = by_mode[selected_mode]
    car_kg = by_mode["petrol_car"]
    avoided_kg = round(max(0.0, car_kg - selected_kg), 3)

    return {
        "distance_km": round(dist, 2),
        "selected_mode": selected_mode,
        "estimated_trip_emissions_kg": selected_kg,
        "baseline_car_emissions_kg": car_kg,
        "estimated_emissions_avoided_kg": avoided_kg,
        "is_estimate": True,
        "assumptions": {
            "bus_occupancy": bus_occ,
            "car_occupancy": car_occ,
            "ev_energy_kwh_per_km": 1.20,
            "grid_intensity_kg_co2e_per_kwh": grid,
        },
        "disclosure": (
            "Estimated values computed from documented vehicle-km emission factors and assumed "
            "occupancies/grid intensity; these are planning estimates, not direct measurements."
        ),
        "comparisons": comparisons,
    }
