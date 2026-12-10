from dataclasses import dataclass
import math
from typing import List, Optional

from app.engine.domain import EngineParams, FacilityInfo, MedicineInfo, VehicleInfo


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


@dataclass
class TransportEvaluation:
    feasible: bool
    distance_km: float
    transit_hours: float
    eta_days: float
    vehicle: Optional[VehicleInfo]
    trips: int
    transport_cost: float
    max_qty_by_vehicle: int
    failure_reason: Optional[str] = None


def evaluate_transport(
    donor: FacilityInfo,
    receiver: FacilityInfo,
    medicine: MedicineInfo,
    qty: int,
    vehicles: List[VehicleInfo],
    params: EngineParams,
) -> TransportEvaluation:
    crow_km = haversine_km(donor.latitude, donor.longitude, receiver.latitude, receiver.longitude)
    distance_km = crow_km * params.road_factor
    transit_hours = distance_km / max(1.0, params.avg_truck_speed_kmh)
    eta_days = (params.handling_hours + transit_hours) / 24.0

    if distance_km > params.max_transfer_distance_km:
        return TransportEvaluation(
            feasible=False,
            distance_km=distance_km,
            transit_hours=transit_hours,
            eta_days=eta_days,
            vehicle=None,
            trips=0,
            transport_cost=0.0,
            max_qty_by_vehicle=0,
            failure_reason=(
                f"Road distance {distance_km:.1f} km exceeds max {params.max_transfer_distance_km:.0f} km"
            ),
        )

    if medicine.cold_chain_required and not receiver.cold_chain_capable:
        return TransportEvaluation(
            feasible=False,
            distance_km=distance_km,
            transit_hours=transit_hours,
            eta_days=eta_days,
            vehicle=None,
            trips=0,
            transport_cost=0.0,
            max_qty_by_vehicle=0,
            failure_reason=f"Receiver {receiver.code} is not cold-chain capable",
        )

    available = [v for v in vehicles if v.is_available]
    if medicine.cold_chain_required:
        available = [v for v in available if v.cold_chain]
        if not available:
            return TransportEvaluation(
                feasible=False,
                distance_km=distance_km,
                transit_hours=transit_hours,
                eta_days=eta_days,
                vehicle=None,
                trips=0,
                transport_cost=0.0,
                max_qty_by_vehicle=0,
                failure_reason="No available cold-chain vehicle",
            )

    in_range = [v for v in available if v.max_range_km >= distance_km]
    if not in_range:
        return TransportEvaluation(
            feasible=False,
            distance_km=distance_km,
            transit_hours=transit_hours,
            eta_days=eta_days,
            vehicle=None,
            trips=0,
            transport_cost=0.0,
            max_qty_by_vehicle=0,
            failure_reason=f"No available vehicle has range >= {distance_km:.1f} km",
        )

    weight_per_unit = max(0.001, medicine.weight_per_unit_kg)
    load_kg = qty * weight_per_unit

    # Pick cheapest vehicle able to carry in 1 trip, else 2 trips
    single_trip = [v for v in in_range if v.capacity_kg >= load_kg]
    if single_trip:
        chosen = min(single_trip, key=lambda v: (v.cost_per_km, v.id))
        trips = 1
        max_units = int(math.floor(chosen.capacity_kg / weight_per_unit))
    else:
        two_trip = [v for v in in_range if (2.0 * v.capacity_kg) >= load_kg]
        if two_trip:
            chosen = min(two_trip, key=lambda v: (v.cost_per_km, v.id))
            trips = 2
            max_units = int(math.floor((2.0 * chosen.capacity_kg) / weight_per_unit))
        else:
            # Can cap to max capacity of largest vehicle (up to 2 trips)
            largest = max(in_range, key=lambda v: (v.capacity_kg, -v.cost_per_km))
            max_units = int(math.floor((2.0 * largest.capacity_kg) / weight_per_unit))
            if max_units < medicine.transfer_multiple:
                return TransportEvaluation(
                    feasible=False,
                    distance_km=distance_km,
                    transit_hours=transit_hours,
                    eta_days=eta_days,
                    vehicle=None,
                    trips=0,
                    transport_cost=0.0,
                    max_qty_by_vehicle=0,
                    failure_reason=(
                        f"Load {load_kg:.1f} kg exceeds max vehicle capacity "
                        f"({2.0 * largest.capacity_kg:.1f} kg over 2 trips)"
                    ),
                )
            chosen = largest
            trips = 2 if (max_units * weight_per_unit) > largest.capacity_kg else 1

    cost = distance_km * chosen.cost_per_km * trips
    return TransportEvaluation(
        feasible=True,
        distance_km=distance_km,
        transit_hours=transit_hours,
        eta_days=eta_days,
        vehicle=chosen,
        trips=trips,
        transport_cost=round(cost, 2),
        max_qty_by_vehicle=max_units,
    )
