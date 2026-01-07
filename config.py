"""
Spoke Activity Validation - Configuration

Centralized configuration for thresholds, API settings, and constants.
Values can be overridden via environment variables or Streamlit secrets.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file (local dev)
load_dotenv()

def get_secret(key: str, default: str = None) -> str:
    """Get secret from Streamlit Cloud or fall back to env var."""
    try:
        import streamlit as st
        return st.secrets.get(key, os.getenv(key, default))
    except Exception:
        return os.getenv(key, default)

# =============================================================================
# SPOKE API CONFIGURATION
# =============================================================================
SPOKE_API_KEY = get_secret("SPOKE_API_KEY")
SPOKE_BASE_URL = get_secret("SPOKE_BASE_URL", "https://api.getcircuit.com/public/v0.2b")

# Rate limiting (per Spoke docs)
SPOKE_RATE_LIMIT_READ = 10  # requests per second
SPOKE_RATE_LIMIT_WRITE = 5  # requests per second
SPOKE_PAGE_SIZE = 10  # max items per page for stops

# =============================================================================
# DISCREPANCY THRESHOLDS (meters)
# =============================================================================
# Tier 1: Normal - No flag (GPS drift, parking lot, geocoding variance)
THRESHOLD_NORMAL_METERS = 250

# Tier 2: Review - Log for analysis (possible issue, could be legitimate)
THRESHOLD_REVIEW_METERS = int(os.getenv("THRESHOLD_REVIEW_METERS", "250"))

# Tier 3: Escalate - Flag for immediate review (very likely not at location)
THRESHOLD_ESCALATE_METERS = int(os.getenv("THRESHOLD_ESCALATE_METERS", "500"))

# =============================================================================
# ZOHO CONFIGURATION
# =============================================================================
ZOHO_CLIENT_ID = os.getenv("ZOHO_CLIENT_ID")
ZOHO_CLIENT_SECRET = os.getenv("ZOHO_CLIENT_SECRET")
ZOHO_REFRESH_TOKEN = os.getenv("ZOHO_REFRESH_TOKEN")
ZOHO_CREATOR_ACCOUNT = os.getenv("ZOHO_CREATOR_ACCOUNT")
ZOHO_CREATOR_APP = os.getenv("ZOHO_CREATOR_APP", "spoke-activity-validation")
ZOHO_CREATOR_REPORT = os.getenv("ZOHO_CREATOR_REPORT", "Spoke_Activity_Discrepancies")
ZOHO_API_BASE = "https://creator.zoho.com/api/v2"

# =============================================================================
# OPERATIVE EXCLUSIONS
# =============================================================================
EXCLUDED_OPERATIVES = [
    "Andre Savkin",
]

# =============================================================================
# LOGGING
# =============================================================================
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# =============================================================================
# CLASSIFICATION LABELS
# =============================================================================
class DiscrepancyTier:
    """Enum-like class for discrepancy classification."""
    NORMAL = "normal"
    REVIEW = "review"
    ESCALATE = "escalate"

class DiscrepancyStatus:
    """Enum-like class for review status."""
    NEW = "new"
    REVIEWED = "reviewed"
    DISMISSED = "dismissed"
    ESCALATED = "escalated"

# =============================================================================
# VALIDATION
# =============================================================================
def validate_config():
    """Validate that required configuration is present."""
    errors = []
    
    if not SPOKE_API_KEY:
        errors.append("SPOKE_API_KEY is required")
    
    if errors:
        raise ValueError(f"Configuration errors: {'; '.join(errors)}")
    
    return True


if __name__ == "__main__":
    # Quick config check
    print("=== Configuration Status ===")
    print(f"Spoke API Key: {'✓ Set' if SPOKE_API_KEY else '✗ Missing'}")
    print(f"Spoke Base URL: {SPOKE_BASE_URL}")
    print(f"Review Threshold: {THRESHOLD_REVIEW_METERS}m")
    print(f"Escalate Threshold: {THRESHOLD_ESCALATE_METERS}m")
    print(f"Zoho Client ID: {'✓ Set' if ZOHO_CLIENT_ID else '✗ Missing'}")
