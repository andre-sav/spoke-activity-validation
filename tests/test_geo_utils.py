"""
Tests for geo_utils module.
"""

import pytest
from src.geo_utils import (
    haversine_distance,
    validate_coordinates,
    extract_coordinates,
    format_distance
)


class TestHaversineDistance:
    """Tests for haversine_distance function."""
    
    def test_same_point_returns_zero(self):
        """Same coordinates should return 0 distance."""
        dist = haversine_distance(37.7749, -122.4194, 37.7749, -122.4194)
        assert dist == 0.0
    
    def test_known_distance_sf_to_oakland(self):
        """SF to Oakland is approximately 13km."""
        sf = (37.7749, -122.4194)
        oakland = (37.8044, -122.2712)
        dist = haversine_distance(*sf, *oakland)
        # Should be approximately 13,000 meters (allow 10% tolerance)
        assert 11_500 < dist < 14_500
    
    def test_short_distance_accuracy(self):
        """Test accuracy at short distances (~100m)."""
        # Two points approximately 100m apart
        lat1, lon1 = 37.7749, -122.4194
        lat2, lon2 = 37.7758, -122.4185
        dist = haversine_distance(lat1, lon1, lat2, lon2)
        # Should be approximately 100-150m
        assert 80 < dist < 180
    
    def test_symmetric(self):
        """Distance A->B should equal B->A."""
        a = (40.7128, -74.0060)  # NYC
        b = (34.0522, -118.2437)  # LA
        dist_ab = haversine_distance(*a, *b)
        dist_ba = haversine_distance(*b, *a)
        assert abs(dist_ab - dist_ba) < 0.01


class TestValidateCoordinates:
    """Tests for validate_coordinates function."""
    
    def test_valid_coordinates(self):
        assert validate_coordinates(37.7749, -122.4194) is True
        assert validate_coordinates(0, 0) is True
        assert validate_coordinates(-90, 180) is True
        assert validate_coordinates(90, -180) is True
    
    def test_invalid_latitude(self):
        assert validate_coordinates(91, 0) is False
        assert validate_coordinates(-91, 0) is False
    
    def test_invalid_longitude(self):
        assert validate_coordinates(0, 181) is False
        assert validate_coordinates(0, -181) is False
    
    def test_none_values(self):
        assert validate_coordinates(None, -122.4194) is False
        assert validate_coordinates(37.7749, None) is False
        assert validate_coordinates(None, None) is False
    
    def test_non_numeric_values(self):
        assert validate_coordinates("37.7749", -122.4194) is False
        assert validate_coordinates(37.7749, "bad") is False


class TestExtractCoordinates:
    """Tests for extract_coordinates function."""
    
    def test_standard_keys(self):
        loc = {"latitude": 37.7749, "longitude": -122.4194}
        lat, lon = extract_coordinates(loc)
        assert lat == 37.7749
        assert lon == -122.4194
    
    def test_short_keys(self):
        loc = {"lat": 37.7749, "lon": -122.4194}
        lat, lon = extract_coordinates(loc)
        assert lat == 37.7749
        assert lon == -122.4194
    
    def test_lng_key(self):
        loc = {"lat": 37.7749, "lng": -122.4194}
        lat, lon = extract_coordinates(loc)
        assert lat == 37.7749
        assert lon == -122.4194
    
    def test_empty_dict(self):
        lat, lon = extract_coordinates({})
        assert lat is None
        assert lon is None
    
    def test_none_input(self):
        lat, lon = extract_coordinates(None)
        assert lat is None
        assert lon is None
    
    def test_invalid_values(self):
        loc = {"latitude": "invalid", "longitude": -122.4194}
        lat, lon = extract_coordinates(loc)
        assert lat is None
        assert lon is None


class TestFormatDistance:
    """Tests for format_distance function."""
    
    def test_meters(self):
        assert format_distance(50) == "50m"
        assert format_distance(500) == "500m"
        assert format_distance(999) == "999m"
    
    def test_kilometers_one_decimal(self):
        assert format_distance(1000) == "1.0km"
        assert format_distance(1500) == "1.5km"
        assert format_distance(5678) == "5.7km"
    
    def test_kilometers_no_decimal(self):
        assert format_distance(10000) == "10km"
        assert format_distance(15000) == "15km"
