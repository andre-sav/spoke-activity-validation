"""
Spoke Activity Validation - Zoho Creator Client

Wrapper for Zoho Creator API to store and manage discrepancy records.

Note: This is a placeholder implementation. Update with your specific
Zoho Creator configuration and authentication flow.
"""

import logging
from typing import Optional, Dict, Any, List
import requests

import config

logger = logging.getLogger(__name__)


class ZohoAPIError(Exception):
    """Base exception for Zoho API errors."""
    pass


class ZohoClient:
    """
    Client for interacting with Zoho Creator API.
    
    Handles OAuth token refresh and record creation.
    """
    
    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        refresh_token: Optional[str] = None
    ):
        self.client_id = client_id or config.ZOHO_CLIENT_ID
        self.client_secret = client_secret or config.ZOHO_CLIENT_SECRET
        self.refresh_token = refresh_token or config.ZOHO_REFRESH_TOKEN
        self.access_token = None
        
        self.account_name = config.ZOHO_CREATOR_ACCOUNT
        self.app_name = config.ZOHO_CREATOR_APP
        self.report_name = config.ZOHO_CREATOR_REPORT
        
        self._validate_config()
    
    def _validate_config(self):
        """Validate required configuration."""
        missing = []
        if not self.client_id:
            missing.append("ZOHO_CLIENT_ID")
        if not self.client_secret:
            missing.append("ZOHO_CLIENT_SECRET")
        if not self.refresh_token:
            missing.append("ZOHO_REFRESH_TOKEN")
        if not self.account_name:
            missing.append("ZOHO_CREATOR_ACCOUNT")
        
        if missing:
            logger.warning(f"Zoho configuration incomplete. Missing: {', '.join(missing)}")

    def _refresh_access_token(self) -> str:
        """Refresh the OAuth access token."""
        url = "https://accounts.zoho.com/oauth/v2/token"
        params = {
            "refresh_token": self.refresh_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token"
        }
        
        response = requests.post(url, params=params)
        
        if response.status_code != 200:
            raise ZohoAPIError(f"Token refresh failed: {response.text}")
        
        data = response.json()
        self.access_token = data.get("access_token")
        
        if not self.access_token:
            raise ZohoAPIError(f"No access token in response: {data}")
        
        logger.debug("Successfully refreshed Zoho access token")
        return self.access_token
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers with valid access token."""
        if not self.access_token:
            self._refresh_access_token()
        
        return {
            "Authorization": f"Zoho-oauthtoken {self.access_token}",
            "Content-Type": "application/json"
        }
    
    def _get_api_url(self, endpoint: str = "") -> str:
        """Build API URL for Creator."""
        base = f"{config.ZOHO_API_BASE}/{self.account_name}/{self.app_name}"
        if endpoint:
            return f"{base}/{endpoint}"
        return base
    
    def add_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add a record to the discrepancies report.
        
        Args:
            data: Dictionary with field values matching Zoho form fields
            
        Returns:
            API response with created record ID
        """
        url = self._get_api_url(f"report/{self.report_name}")
        
        payload = {"data": data}
        
        try:
            response = requests.post(
                url,
                headers=self._get_headers(),
                json=payload
            )
            
            if response.status_code == 401:
                # Token expired, refresh and retry
                self._refresh_access_token()
                response = requests.post(
                    url,
                    headers=self._get_headers(),
                    json=payload
                )
            
            if response.status_code not in (200, 201):
                raise ZohoAPIError(f"Failed to add record: {response.text}")
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            raise ZohoAPIError(f"Request failed: {e}")

    def add_discrepancy(self, discrepancy: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add a discrepancy record with field mapping.
        
        Maps Discrepancy dataclass fields to Zoho form field names.
        Adjust field names to match your Zoho Creator form.
        """
        # Map internal fields to Zoho form field names
        # Update these mappings to match your actual Zoho form
        zoho_data = {
            "Stop_ID": discrepancy.get("stop_id"),
            "Plan_ID": discrepancy.get("plan_id"),
            "Plan_Title": discrepancy.get("plan_title"),
            "Driver_ID": discrepancy.get("driver_id"),
            "Driver_Name": discrepancy.get("driver_name"),
            "Address": discrepancy.get("address"),
            "Planned_Latitude": discrepancy.get("planned_lat"),
            "Planned_Longitude": discrepancy.get("planned_lon"),
            "Actual_Latitude": discrepancy.get("actual_lat"),
            "Actual_Longitude": discrepancy.get("actual_lon"),
            "Distance_Meters": discrepancy.get("distance_meters"),
            "Tier": discrepancy.get("tier"),
            "Attempted_At": discrepancy.get("attempted_at_formatted"),
            "Delivery_State": discrepancy.get("delivery_state"),
            "Flagged_At": discrepancy.get("flagged_at"),
            "Status": discrepancy.get("status", "new")
        }
        
        return self.add_record(zoho_data)
    
    def add_discrepancies_bulk(
        self, 
        discrepancies: List[Dict[str, Any]],
        batch_size: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Add multiple discrepancy records in batches.
        
        Note: Zoho Creator API supports bulk insert; this is a simple
        sequential implementation. Upgrade to bulk API for better performance.
        """
        results = []
        
        for i, discrepancy in enumerate(discrepancies):
            try:
                result = self.add_discrepancy(discrepancy)
                results.append({"success": True, "result": result, "index": i})
                logger.debug(f"Added discrepancy {i+1}/{len(discrepancies)}")
            except ZohoAPIError as e:
                results.append({"success": False, "error": str(e), "index": i})
                logger.error(f"Failed to add discrepancy {i+1}: {e}")
        
        success_count = sum(1 for r in results if r["success"])
        logger.info(f"Bulk insert complete: {success_count}/{len(discrepancies)} succeeded")
        
        return results
    
    def is_configured(self) -> bool:
        """Check if Zoho client is properly configured."""
        return all([
            self.client_id,
            self.client_secret,
            self.refresh_token,
            self.account_name
        ])
