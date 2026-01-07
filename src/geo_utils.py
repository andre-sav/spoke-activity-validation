"""
Spoke Activity Validation - Geo Utilities

Haversine distance calculation and coordinate validation.
"""

import math
from typing import Tuple, Optional

# Earth's radius in meters
EARTH_RADIUS_METERS = 6_371_000


def haversine_distance(
    lat1: float, 
    lon1: float, 
    lat2: float, 
    lon2: float
) -> float:
    """
    Calculate the great-circle distance between two points on Earth.
    
    Uses the Haversine formula for accuracy over short distances.
    
    Args:
        lat1: Latitude of first point (degrees)
        lon1: Longitude of first point (degrees)
        lat2: Latitude of second point (degrees)
        lon2: Longitude of second point (degrees)
        
    Returns:
        Distance in meters between the two points.
        
    Example:
        >>> haversine_distance(37.7749, -122.4194, 37.7751, -122.4180)
        128.5  # approximately 128 meters
    """
    # Convert to radians
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    # Haversine formula
    a = (
        math.sin(delta_lat / 2) ** 2 +
        math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return EARTH_RADIUS_METERS * c


def validate_coordinates(lat: Optional[float], lon: Optional[float]) -> bool:
    """
    Validate that coordinates are within valid ranges.
    
    Args:
        lat: Latitude (-90 to 90)
        lon: Longitude (-180 to 180)
        
    Returns:
        True if coordinates are valid, False otherwise.
    """
    if lat is None or lon is None:
        return False
    
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return False
    
    return -90 <= lat <= 90 and -180 <= lon <= 180


def extract_coordinates(location_dict: Optional[dict]) -> Tuple[Optional[float], Optional[float]]:
    """
    Extract latitude and longitude from a location dictionary.
    
    Handles various key names used in Spoke API responses.
    
    Args:
        location_dict: Dictionary containing lat/lon keys
        
    Returns:
        Tuple of (latitude, longitude), or (None, None) if invalid.
    """
    if not location_dict or not isinstance(location_dict, dict):
        return None, None
    
    lat = location_dict.get("latitude") or location_dict.get("lat")
    lon = location_dict.get("longitude") or location_dict.get("lon") or location_dict.get("lng")
    
    if validate_coordinates(lat, lon):
        return float(lat), float(lon)
    
    return None, None


def format_distance(meters: float) -> str:
    """
    Format distance for human-readable display.
    
    Args:
        meters: Distance in meters
        
    Returns:
        Formatted string (e.g., "128m", "1.2km", "5.3mi")
    """
    if meters < 1000:
        return f"{meters:.0f}m"
    elif meters < 10000:
        return f"{meters/1000:.1f}km"
    else:
        return f"{meters/1000:.0f}km"


if __name__ == "__main__":
    # Quick test
    # San Francisco to Oakland (approx 13km)
    sf = (37.7749, -122.4194)
    oakland = (37.8044, -122.2712)
    dist = haversine_distance(*sf, *oakland)
    print(f"SF to Oakland: {format_distance(dist)}")
    
    # Two points ~100m apart
    p1 = (37.7749, -122.4194)
    p2 = (37.7758, -122.4185)
    dist2 = haversine_distance(*p1, *p2)
    print(f"Test points: {format_distance(dist2)}")
