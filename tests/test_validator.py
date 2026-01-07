"""
Tests for validator module.
"""

import pytest
from unittest.mock import Mock, patch
from src.validator import classify_discrepancy, ActivityValidator, Discrepancy
import config


class TestClassifyDiscrepancy:
    """Tests for classify_discrepancy function."""
    
    def test_normal_tier(self):
        """Distance below review threshold is normal."""
        assert classify_discrepancy(0) == "normal"
        assert classify_discrepancy(100) == "normal"
        assert classify_discrepancy(249) == "normal"
    
    def test_review_tier(self):
        """Distance at or above review threshold, below escalate."""
        assert classify_discrepancy(250) == "review"
        assert classify_discrepancy(300) == "review"
        assert classify_discrepancy(499) == "review"
    
    def test_escalate_tier(self):
        """Distance at or above escalate threshold."""
        assert classify_discrepancy(500) == "escalate"
        assert classify_discrepancy(1000) == "escalate"
        assert classify_discrepancy(5000) == "escalate"
    
    def test_boundary_conditions(self):
        """Test exact boundary values."""
        review_threshold = config.THRESHOLD_REVIEW_METERS
        escalate_threshold = config.THRESHOLD_ESCALATE_METERS
        
        assert classify_discrepancy(review_threshold - 1) == "normal"
        assert classify_discrepancy(review_threshold) == "review"
        assert classify_discrepancy(escalate_threshold - 1) == "review"
        assert classify_discrepancy(escalate_threshold) == "escalate"


class TestActivityValidator:
    """Tests for ActivityValidator class."""
    
    @pytest.fixture
    def mock_client(self):
        """Create a mock Spoke client."""
        return Mock()
    
    @pytest.fixture
    def validator(self, mock_client):
        """Create validator with mock client."""
        return ActivityValidator(client=mock_client)
    
    def test_validate_stop_not_attempted(self, validator):
        """Stop not attempted should return None."""
        stop = {
            "id": "stop1",
            "address": {"latitude": 37.77, "longitude": -122.42},
            "deliveryInfo": {"attempted": False}
        }
        result = validator.validate_stop(stop, "plan1", "Test Plan")
        assert result is None

    def test_validate_stop_no_location_data(self, validator):
        """Stop without attemptedLocation should return None."""
        stop = {
            "id": "stop1",
            "address": {"latitude": 37.77, "longitude": -122.42},
            "deliveryInfo": {"attempted": True}  # No attemptedLocation
        }
        result = validator.validate_stop(stop, "plan1", "Test Plan")
        assert result is None
    
    def test_validate_stop_success(self, validator):
        """Stop with all data should return Discrepancy."""
        stop = {
            "id": "plans/plan1/stops/stop1",
            "address": {"latitude": 37.7749, "longitude": -122.4194},
            "driverIdentifier": "drivers/driver1",
            "deliveryInfo": {
                "attempted": True,
                "attemptedAt": 1704067200000,
                "attemptedLocation": {"latitude": 37.7750, "longitude": -122.4190},
                "state": "delivered_to_recipient"
            }
        }
        
        # Mock driver lookup
        validator._driver_cache["drivers/driver1"] = {"id": "drivers/driver1", "name": "John Doe"}
        
        result = validator.validate_stop(stop, "plan1", "Test Plan")
        
        assert result is not None
        assert result.stop_id == "plans/plan1/stops/stop1"
        assert result.plan_id == "plan1"
        assert result.driver_name == "John Doe"
        assert result.tier == "normal"  # Very close coordinates
        assert result.distance_meters < 100
    
    def test_validate_stop_large_discrepancy(self, validator):
        """Stop with large distance should be escalated."""
        stop = {
            "id": "stop1",
            "address": {"latitude": 37.7749, "longitude": -122.4194},  # SF
            "driverIdentifier": None,
            "deliveryInfo": {
                "attempted": True,
                "attemptedAt": 1704067200000,
                "attemptedLocation": {"latitude": 37.8044, "longitude": -122.2712},  # Oakland
                "state": "delivered_to_recipient"
            }
        }
        
        result = validator.validate_stop(stop, "plan1", "Test Plan")
        
        assert result is not None
        assert result.tier == "escalate"
        assert result.distance_meters > 10000  # > 10km


class TestDiscrepancy:
    """Tests for Discrepancy dataclass."""
    
    def test_to_dict(self):
        """Discrepancy should convert to dict properly."""
        d = Discrepancy(
            stop_id="stop1",
            plan_id="plan1",
            plan_title="Test Plan",
            driver_id="driver1",
            driver_name="John Doe",
            address="123 Main St",
            planned_lat=37.77,
            planned_lon=-122.42,
            actual_lat=37.78,
            actual_lon=-122.43,
            distance_meters=500.5,
            tier="escalate",
            attempted_at=1704067200000,
            attempted_at_formatted="2024-01-01T00:00:00",
            delivery_state="delivered",
            flagged_at="2024-01-01T12:00:00",
            status="new"
        )
        
        result = d.to_dict()
        
        assert isinstance(result, dict)
        assert result["stop_id"] == "stop1"
        assert result["distance_meters"] == 500.5
        assert result["tier"] == "escalate"
