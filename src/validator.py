"""
Spoke Activity Validation - Core Validator

Fetches stops, calculates GPS discrepancies, and classifies them by tier.
"""

import logging
from datetime import date, datetime, timedelta
from typing import Optional, Iterator, Dict, Any, List
from dataclasses import dataclass, asdict

import config
from src.spoke_client import SpokeClient
from src.geo_utils import extract_coordinates, haversine_distance, format_distance

logger = logging.getLogger(__name__)


@dataclass
class Discrepancy:
    """Represents a GPS discrepancy finding."""
    stop_id: str
    plan_id: str
    plan_title: str
    driver_id: Optional[str]
    driver_name: Optional[str]
    
    # Location data
    address: str
    planned_lat: float
    planned_lon: float
    actual_lat: float
    actual_lon: float
    
    # Calculated values
    distance_meters: float
    tier: str  # normal, review, escalate
    
    # Timing
    attempted_at: Optional[int]  # Unix timestamp
    attempted_at_formatted: Optional[str]
    
    # Metadata
    delivery_state: Optional[str]
    flagged_at: str
    status: str = "new"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON/API output."""
        return asdict(self)


def classify_discrepancy(distance_meters: float) -> str:
    """
    Classify a discrepancy into a tier based on distance.
    
    Args:
        distance_meters: Distance between planned and actual location
        
    Returns:
        Tier string: 'normal', 'review', or 'escalate'
    """
    if distance_meters >= config.THRESHOLD_ESCALATE_METERS:
        return config.DiscrepancyTier.ESCALATE
    elif distance_meters >= config.THRESHOLD_REVIEW_METERS:
        return config.DiscrepancyTier.REVIEW
    else:
        return config.DiscrepancyTier.NORMAL


class ActivityValidator:
    """
    Validates BD field activity by comparing planned vs actual GPS coordinates.
    
    Usage:
        validator = ActivityValidator()
        discrepancies = validator.validate_date_range(
            start_date=date(2025, 1, 1),
            end_date=date(2025, 1, 7)
        )
        for d in discrepancies:
            if d.tier in ('review', 'escalate'):
                print(f"Flag: {d.driver_name} - {d.distance_meters}m off")
    """
    
    def __init__(self, client: Optional[SpokeClient] = None):
        self.client = client or SpokeClient()
        self._driver_cache: Dict[str, Dict] = {}
    
    def _get_driver_info(self, driver_id: Optional[str]) -> Dict[str, Any]:
        """Get driver info with caching."""
        if not driver_id:
            return {"id": None, "name": None}
        
        if driver_id not in self._driver_cache:
            try:
                driver = self.client.get_driver(driver_id)
                self._driver_cache[driver_id] = {
                    "id": driver_id,
                    "name": driver.get("displayName") or driver.get("name") or driver.get("email")
                }
            except Exception as e:
                logger.warning(f"Could not fetch driver {driver_id}: {e}")
                self._driver_cache[driver_id] = {"id": driver_id, "name": None}
        
        return self._driver_cache[driver_id]

    def validate_stop(
        self, 
        stop: Dict[str, Any], 
        plan_id: str, 
        plan_title: str
    ) -> Optional[Discrepancy]:
        """
        Validate a single stop and return discrepancy if applicable.
        
        Returns None if:
        - Stop was not attempted
        - No GPS data available
        - Coordinates are invalid
        """
        delivery_info = stop.get("deliveryInfo", {})
        
        # Only check attempted stops
        if not delivery_info or not delivery_info.get("attempted"):
            return None
        
        # Extract planned location
        planned_lat, planned_lon = extract_coordinates(stop.get("address", {}))
        if planned_lat is None or planned_lon is None:
            logger.debug(f"Stop {stop.get('id')}: No valid planned coordinates")
            return None
        
        # Extract actual location
        attempted_loc = delivery_info.get("attemptedLocation", {})
        actual_lat, actual_lon = extract_coordinates(attempted_loc)
        if actual_lat is None or actual_lon is None:
            logger.debug(f"Stop {stop.get('id')}: No attemptedLocation data")
            return None
        
        # Calculate distance
        distance = haversine_distance(planned_lat, planned_lon, actual_lat, actual_lon)
        tier = classify_discrepancy(distance)
        
        # Get driver info
        driver_id = stop.get("driverIdentifier")
        driver_info = self._get_driver_info(driver_id)
        
        # Format timestamp
        attempted_at = delivery_info.get("attemptedAt")
        attempted_formatted = None
        if attempted_at:
            try:
                attempted_formatted = datetime.fromtimestamp(attempted_at / 1000).isoformat()
            except (ValueError, TypeError):
                pass
        
        return Discrepancy(
            stop_id=stop.get("id", ""),
            plan_id=plan_id,
            plan_title=plan_title,
            driver_id=driver_info["id"],
            driver_name=driver_info["name"],
            address=stop.get("address", {}).get("address", ""),
            planned_lat=planned_lat,
            planned_lon=planned_lon,
            actual_lat=actual_lat,
            actual_lon=actual_lon,
            distance_meters=round(distance, 1),
            tier=tier,
            attempted_at=attempted_at,
            attempted_at_formatted=attempted_formatted,
            delivery_state=delivery_info.get("state"),
            flagged_at=datetime.utcnow().isoformat()
        )

    def validate_plan(self, plan_id: str, plan_title: str = "") -> List[Discrepancy]:
        """
        Validate all stops in a single plan.
        
        Returns list of all discrepancies (including 'normal' tier).
        """
        discrepancies = []
        
        for stop in self.client.list_stops(plan_id):
            result = self.validate_stop(stop, plan_id, plan_title)
            if result:
                discrepancies.append(result)
        
        return discrepancies
    
    def validate_date_range(
        self,
        start_date: date,
        end_date: Optional[date] = None,
        include_normal: bool = False
    ) -> Iterator[Discrepancy]:
        """
        Validate all stops in plans within a date range.
        
        Args:
            start_date: Start of date range
            end_date: End of date range (defaults to today)
            include_normal: If True, include 'normal' tier (no flag) in results
            
        Yields:
            Discrepancy objects for each validated stop.
        """
        end_date = end_date or date.today()
        
        logger.info(f"Validating plans from {start_date} to {end_date}")
        
        plan_count = 0
        stop_count = 0
        discrepancy_count = {"normal": 0, "review": 0, "escalate": 0}
        
        for plan in self.client.list_plans(starts_gte=start_date, starts_lte=end_date):
            plan_id = plan.get("id", "").replace("plans/", "")
            plan_title = plan.get("title", "Untitled")
            plan_count += 1
            
            logger.debug(f"Processing plan: {plan_title}")
            
            for discrepancy in self.validate_plan(plan_id, plan_title):
                stop_count += 1
                discrepancy_count[discrepancy.tier] += 1
                
                # Filter out normal tier unless requested
                if discrepancy.tier == config.DiscrepancyTier.NORMAL and not include_normal:
                    continue
                
                yield discrepancy
        
        # Log summary
        logger.info(f"Validation complete: {plan_count} plans, {stop_count} stops analyzed")
        logger.info(f"  Normal (< {config.THRESHOLD_REVIEW_METERS}m): {discrepancy_count['normal']}")
        logger.info(f"  Review ({config.THRESHOLD_REVIEW_METERS}-{config.THRESHOLD_ESCALATE_METERS}m): {discrepancy_count['review']}")
        logger.info(f"  Escalate (> {config.THRESHOLD_ESCALATE_METERS}m): {discrepancy_count['escalate']}")
