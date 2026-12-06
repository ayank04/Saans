import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.stations import get_stations
from app.db.database import get_db
from app.models.schema import Ward
from app.services.geo_utils import haversine_km

logger = logging.getLogger(__name__)

wards_router = APIRouter(prefix="/wards", tags=["wards"])
routes_router = APIRouter(prefix="/routes", tags=["routes"])


# Reference Bengaluru urban zones mapped to known station names for coverage assessment
STATION_ZONE_MAP: Dict[str, str] = {
    "Silk Board": "South-East (Bommanahalli / ORR)",
    "BTM Layout": "South (Bommanahalli / BTM)",
    "Jayanagar": "South (Jayanagar)",
    "Hombegowda": "South-Central (Wilson Garden)",
    "City Railway": "West-Central (Majestic)",
    "Bapuji Nagar": "West (Mysore Road)",
    "Sanegurava": "West (Basaveshwaranagar)",
    "Peenya": "North-West (Peenya Industrial)",
    "Shivapura": "North-West (Peenya)",
    "Hebbal": "North (Yelahanka / Hebbal)",
    "Kasturi Nagar": "East (KR Puram / Indiranagar North)",
}

UNDERSERVED_CORRIDORS = [
    {
        "zone_name": "Far East / Whitefield & ITPL Corridor",
        "center_lat": 12.9698,
        "center_lon": 77.7499,
        "note": "No active CPCB/KSPCB station currently reporting in this feed; nearest station lies > 9 km west.",
    },
    {
        "zone_name": "South-East / Electronic City & Hosur Road",
        "center_lat": 12.8452,
        "center_lon": 77.6602,
        "note": "No active station in Electronic City; relies on Silk Board station > 8 km north-west.",
    },
    {
        "zone_name": "Outer East / Sarjapur & Bellandur",
        "center_lat": 12.9121,
        "center_lon": 77.6742,
        "note": "No dedicated sensor node; spatial interpolation cannot resolve hyperlocal roadside gradients here.",
    },
    {
        "zone_name": "Far North / Yelahanka New Town",
        "center_lat": 13.1007,
        "center_lon": 77.5963,
        "note": "Relies on Hebbal station (~8 km south) for regional context.",
    },
]


class StationCoverageItem(BaseModel):
    station_id: str
    station_name: str
    zone_label: str
    latitude: float
    longitude: float
    aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    dominant_pollutant: Optional[str] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    pm_unit: str = "aqi_subindex"
    measurement_semantics: str = "cpcb_subindex"
    nearest_neighbor_km: Optional[float] = None
    last_updated: Optional[datetime] = None


class CoverageGapItem(BaseModel):
    zone_name: str
    center_lat: float
    center_lon: float
    nearest_station_name: Optional[str] = None
    nearest_station_km: Optional[float] = None
    nearest_station_aqi: Optional[int] = None
    note: str


class WardCoverageResponse(BaseModel):
    has_official_boundaries: bool
    persisted_wards_count: int
    kriging_operational: bool
    active_stations_count: int
    mean_nearest_neighbor_km: Optional[float] = None
    data_freshness_status: str
    latest_observation_time: Optional[datetime] = None
    station_coverage: List[StationCoverageItem]
    coverage_gaps: List[CoverageGapItem]
    limitation_notice: str
    data_classification: str = "measured_subindex"
    measurement_semantics: str = "cpcb_subindex"


# Well-known Bengaluru transit hubs for Clean Routes comparison
BENGALURU_HUBS: Dict[str, Tuple[float, float]] = {
    "Silk Board": (12.9173, 77.6228),
    "BTM Layout": (12.9135, 77.5951),
    "Jayanagar": (12.9210, 77.5849),
    "Koramangala": (12.9352, 77.6245),
    "Indiranagar": (12.9784, 77.6408),
    "City Railway Station / Majestic": (12.9757, 77.5661),
    "Hebbal": (13.0292, 77.5859),
    "Peenya": (13.0270, 77.4941),
    "Kasturi Nagar": (13.0039, 77.6642),
    "Whitefield": (12.9698, 77.7499),
}


class RouteStationMatch(BaseModel):
    station_name: str
    distance_to_route_km: float
    aqi: Optional[int] = None
    aqi_category: Optional[str] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    pm_unit: str = "aqi_subindex"
    measurement_semantics: str = "cpcb_subindex"
    last_updated: Optional[datetime] = None


class RouteOptionResponse(BaseModel):
    id: str
    label: str
    corridor_type: str  # "direct_arterial" or "alternate_corridor"
    waypoints: List[Tuple[float, float]]
    waypoint_names: List[str]
    approximate_distance_km: float
    estimated_duration_minutes: int
    nearby_stations: List[RouteStationMatch]
    mean_nearby_aqi: Optional[float] = None
    mean_nearby_pm25: Optional[float] = None
    pm_unit: str = "aqi_subindex"
    measurement_semantics: str = "cpcb_subindex"
    coverage_status: str
    notes: str


class RouteComparisonResponse(BaseModel):
    origin: str
    destination: str
    available_hubs: List[str]
    routes: List[RouteOptionResponse]
    data_freshness_status: str
    latest_observation_time: Optional[datetime] = None
    routing_provider: str
    methodology_note: str
    data_classification: str = "estimated"
    measurement_semantics: str = "cpcb_subindex"


def _match_zone(station_name: str) -> str:
    for prefix, zone in STATION_ZONE_MAP.items():
        if prefix.lower() in station_name.lower():
            return zone
    return "Bengaluru Metropolitan Area"


@wards_router.get("/coverage", response_model=WardCoverageResponse)
def get_ward_coverage(db: Session = Depends(get_db)):
    """
    Serve ward/spatial coverage intelligence.
    Checks whether official BBMP ward polygons exist in the `wards` table;
    if absent, provides transparent nearest-station coverage and spatial gap analysis
    without fabricating 198 ward AQI numbers or fake Kriging results.
    """
    try:
        persisted_wards_count = db.query(Ward).count()
        station_list = get_stations(limit=100, offset=0, source="cpcb_datagov", db=db)
        stations = [s for s in station_list.stations if s.latitude is not None and s.longitude is not None]

        # Compute geodesic nearest-neighbor distances among active stations
        nn_distances: List[float] = []
        coverage_items: List[StationCoverageItem] = []

        for s in stations:
            min_dist: Optional[float] = None
            for other in stations:
                if other.id == s.id:
                    continue
                d = haversine_km(s.latitude, s.longitude, other.latitude, other.longitude)
                if min_dist is None or d < min_dist:
                    min_dist = d
            if min_dist is not None:
                nn_distances.append(min_dist)

            pm25_r = s.pollutants.get("PM2.5")
            pm10_r = s.pollutants.get("PM10")

            coverage_items.append(
                StationCoverageItem(
                    station_id=s.id,
                    station_name=s.name,
                    zone_label=_match_zone(s.name),
                    latitude=s.latitude,
                    longitude=s.longitude,
                    aqi=s.aqi,
                    aqi_category=s.aqi_category,
                    dominant_pollutant=s.dominant_pollutant,
                    pm25=pm25_r.value if pm25_r else None,
                    pm10=pm10_r.value if pm10_r else None,
                    nearest_neighbor_km=round(min_dist, 2) if min_dist is not None else None,
                    last_updated=s.last_updated,
                )
            )

        gaps: List[CoverageGapItem] = []
        for gap in UNDERSERVED_CORRIDORS:
            nearest_st = None
            nearest_km: Optional[float] = None
            for s in stations:
                d = haversine_km(gap["center_lat"], gap["center_lon"], s.latitude, s.longitude)
                if nearest_km is None or d < nearest_km:
                    nearest_km = d
                    nearest_st = s

            gaps.append(
                CoverageGapItem(
                    zone_name=gap["zone_name"],
                    center_lat=gap["center_lat"],
                    center_lon=gap["center_lon"],
                    nearest_station_name=nearest_st.name if nearest_st else None,
                    nearest_station_km=round(nearest_km, 2) if nearest_km is not None else None,
                    nearest_station_aqi=nearest_st.aqi if nearest_st else None,
                    note=gap["note"],
                )
            )

        mean_nn = round(sum(nn_distances) / len(nn_distances), 2) if nn_distances else None

        return WardCoverageResponse(
            has_official_boundaries=persisted_wards_count > 0,
            persisted_wards_count=persisted_wards_count,
            kriging_operational=False,
            active_stations_count=len(stations),
            mean_nearest_neighbor_km=mean_nn,
            data_freshness_status=station_list.data_freshness_status,
            latest_observation_time=station_list.latest_observation_time,
            station_coverage=coverage_items,
            coverage_gaps=gaps,
            limitation_notice=(
                "Official BBMP 198-ward GeoJSON boundaries are not yet loaded into the `wards` table, "
                f"and Ordinary Kriging spatial interpolation is not yet implemented. With {len(stations)} sparse regulatory monitors "
                f"(mean inter-station distance: {mean_nn or 'N/A'} km), ward-level AQI values are not fabricated; "
                "nearest-station coverage and spatial gaps are shown instead."
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error computing ward coverage: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute spatial coverage: {str(e)}",
        )


def _point_to_segment_distance_km(
    p_lat: float, p_lon: float, a_lat: float, a_lon: float, b_lat: float, b_lon: float
) -> float:
    """Approximate minimum geodesic distance from point P to segment AB by sampling 10 points."""
    min_d = haversine_km(p_lat, p_lon, a_lat, a_lon)
    for step in range(1, 11):
        t = step / 10.0
        lat = a_lat + t * (b_lat - a_lat)
        lon = a_lon + t * (b_lon - a_lon)
        d = haversine_km(p_lat, p_lon, lat, lon)
        if d < min_d:
            min_d = d
    return min_d


def _polyline_distance_km(points: List[Tuple[float, float]]) -> float:
    total = 0.0
    for i in range(len(points) - 1):
        total += haversine_km(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
    return total


@routes_router.get("/compare", response_model=RouteComparisonResponse)
def compare_routes(
    origin: str = Query("Silk Board", description="Origin hub name"),
    destination: str = Query("Hebbal", description="Destination hub name"),
    db: Session = Depends(get_db),
):
    """
    Compare two candidate corridors between Bengaluru hubs using nearby live CPCB station readings.
    Does not fabricate exposure reduction percentages or fake road-network routing when no routing engine is configured.
    """
    hub_names = list(BENGALURU_HUBS.keys())
    if origin not in BENGALURU_HUBS:
        raise HTTPException(status_code=400, detail=f"Unknown origin '{origin}'. Choose from: {', '.join(hub_names)}")
    if destination not in BENGALURU_HUBS:
        raise HTTPException(status_code=400, detail=f"Unknown destination '{destination}'. Choose from: {', '.join(hub_names)}")
    if origin == destination:
        raise HTTPException(status_code=400, detail="Origin and destination must be different.")

    try:
        station_list = get_stations(limit=100, offset=0, source="cpcb_datagov", db=db)
        stations = [s for s in station_list.stations if s.latitude is not None and s.longitude is not None]

        orig_pt = BENGALURU_HUBS[origin]
        dest_pt = BENGALURU_HUBS[destination]

        # Build Route 1: Direct / Arterial Corridor (origin -> midpoint -> destination)
        mid_lat = (orig_pt[0] + dest_pt[0]) / 2.0
        mid_lon = (orig_pt[1] + dest_pt[1]) / 2.0
        direct_pts = [orig_pt, (mid_lat, mid_lon), dest_pt]

        # Build Route 2: Offset Alternate Corridor (shifted ~0.02 deg perpendicular to direct line to sample different urban zone)
        d_lat = dest_pt[0] - orig_pt[0]
        d_lon = dest_pt[1] - orig_pt[1]
        norm = max(0.001, (d_lat ** 2 + d_lon ** 2) ** 0.5)
        perp_lat = -d_lon / norm * 0.025
        perp_lon = d_lat / norm * 0.025
        alt_mid = (mid_lat + perp_lat, mid_lon + perp_lon)
        alt_pts = [orig_pt, alt_mid, dest_pt]

        # Pick descriptive alternate hub name nearest to alt_mid
        nearest_alt_hub = min(
            (h for h in hub_names if h not in (origin, destination)),
            key=lambda h: haversine_km(alt_mid[0], alt_mid[1], BENGALURU_HUBS[h][0], BENGALURU_HUBS[h][1]),
        )
        alt_hub_pt = BENGALURU_HUBS[nearest_alt_hub]
        # Use actual alternate hub waypoint if within 12 km of midpoint so the corridor passes a real Bengaluru area
        if haversine_km(alt_mid[0], alt_mid[1], alt_hub_pt[0], alt_hub_pt[1]) <= 12.0:
            alt_pts = [orig_pt, alt_hub_pt, dest_pt]
            alt_names = [origin, nearest_alt_hub, destination]
        else:
            alt_names = [origin, "Alternate Urban Corridor", destination]

        def evaluate_corridor(
            route_id: str,
            label: str,
            corridor_type: str,
            waypoints: List[Tuple[float, float]],
            waypoint_names: List[str],
        ) -> RouteOptionResponse:
            geodesic_km = _polyline_distance_km(waypoints)
            # Typical Bengaluru urban road tortuosity factor ~1.25x geodesic distance
            approx_road_km = round(geodesic_km * 1.25, 1)
            # Approximate Bengaluru urban average speed ~22 km/h
            est_minutes = max(5, round((approx_road_km / 22.0) * 60))

            matched: List[RouteStationMatch] = []
            matched_freshness: Dict[str, str] = {}
            for s in stations:
                min_seg_d = min(
                    _point_to_segment_distance_km(
                        s.latitude, s.longitude, waypoints[i][0], waypoints[i][1], waypoints[i + 1][0], waypoints[i + 1][1]
                    )
                    for i in range(len(waypoints) - 1)
                )
                if min_seg_d <= 4.5:
                    pm25_r = s.pollutants.get("PM2.5")
                    pm10_r = s.pollutants.get("PM10")
                    matched_freshness[s.name] = s.data_freshness_status
                    matched.append(
                        RouteStationMatch(
                            station_name=s.name,
                            distance_to_route_km=round(min_seg_d, 2),
                            aqi=s.aqi,
                            aqi_category=s.aqi_category,
                            pm25=pm25_r.value if pm25_r else None,
                            pm10=pm10_r.value if pm10_r else None,
                            last_updated=s.last_updated,
                        )
                    )

            matched.sort(key=lambda m: m.distance_to_route_km)

            # Exclude outdated stations (>72h old or >24h older than citywide latest observation cycle)
            # from corridor arithmetic means so stale historical readings are never silently mixed with current values.
            ref_dt = station_list.latest_observation_time
            if ref_dt and ref_dt.tzinfo is None:
                ref_dt = ref_dt.replace(tzinfo=timezone.utc)

            current_stations: List[RouteStationMatch] = []
            excluded_stale_names: List[str] = []
            for m in matched:
                if matched_freshness.get(m.station_name) == "outdated":
                    excluded_stale_names.append(m.station_name)
                    continue
                if ref_dt and m.last_updated:
                    st_dt = m.last_updated if m.last_updated.tzinfo else m.last_updated.replace(tzinfo=timezone.utc)
                    if abs((ref_dt - st_dt).total_seconds()) > 86400:
                        excluded_stale_names.append(m.station_name)
                        continue
                current_stations.append(m)

            valid_aqis = [m.aqi for m in current_stations if m.aqi is not None]
            valid_pm25 = [m.pm25 for m in current_stations if m.pm25 is not None]

            mean_aqi = round(sum(valid_aqis) / len(valid_aqis), 1) if valid_aqis else None
            mean_pm25 = round(sum(valid_pm25) / len(valid_pm25), 1) if valid_pm25 else None

            if len(current_stations) >= 2:
                cov = f"Moderate ({len(current_stations)} recent stations within 4.5 km)"
            elif len(current_stations) == 1:
                cov = "Sparse (1 recent station within 4.5 km)"
            elif matched:
                cov = f"Outdated ({len(matched)} station(s) >24h old)"
            else:
                cov = "No CPCB stations within 4.5 km"

            note_parts = [
                "Distances and durations are geodesic/urban-factor approximations without live traffic routing.",
                "Air quality reflects arithmetic mean of nearby CPCB stations within 24h of the latest cycle, not full street-by-street dispersion.",
            ]
            if excluded_stale_names:
                note_parts.append(
                    f"Excluded outdated (>24h) station(s) from corridor mean: {', '.join(excluded_stale_names)}."
                )

            return RouteOptionResponse(
                id=route_id,
                label=label,
                corridor_type=corridor_type,
                waypoints=waypoints,
                waypoint_names=waypoint_names,
                approximate_distance_km=approx_road_km,
                estimated_duration_minutes=est_minutes,
                nearby_stations=matched,
                mean_nearby_aqi=mean_aqi,
                mean_nearby_pm25=mean_pm25,
                coverage_status=cov,
                notes=" ".join(note_parts),
            )

        route1 = evaluate_corridor(
            "direct",
            f"Direct Corridor ({origin} → {destination})",
            "direct_arterial",
            direct_pts,
            [origin, destination],
        )
        route2 = evaluate_corridor(
            "alternate",
            f"Alternate via {alt_names[1]}",
            "alternate_corridor",
            alt_pts,
            alt_names,
        )

        return RouteComparisonResponse(
            origin=origin,
            destination=destination,
            available_hubs=hub_names,
            routes=[route1, route2],
            data_freshness_status=station_list.data_freshness_status,
            latest_observation_time=station_list.latest_observation_time,
            routing_provider="Geodesic Corridor Approximation (No external OSRM/Mapbox routing engine configured)",
            methodology_note=(
                "Corridors are compared solely against measured CPCB stations within 4.5 km of each path. "
                "PM2.5/PM10 values represent CPCB 0-500 pollutant AQI sub-indices (aqi_subindex), not raw µg/m³ concentrations. "
                "Exposure reduction percentages are omitted where sparse monitor coverage does not support continuous street-level modeling."
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error comparing routes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compare routes: {str(e)}",
        )
