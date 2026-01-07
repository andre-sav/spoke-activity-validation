"""
Spoke Activity Validation - Spoke API Client

Wrapper for Spoke (Circuit) API with authentication, pagination, and rate limiting.
"""

import time
import logging
from typing import Optional, Iterator, Dict, Any, List
from datetime import date, datetime
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config

logger = logging.getLogger(__name__)


class SpokeAPIError(Exception):
    """Base exception for Spoke API errors."""
    def __init__(self, message: str, status_code: Optional[int] = None, response: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class SpokeRateLimitError(SpokeAPIError):
    """Raised when rate limit is exceeded."""
    pass


class SpokeClient:
    """
    Client for interacting with the Spoke (Circuit) API.
    
    Handles authentication, pagination, rate limiting, and retries.
    
    Usage:
        client = SpokeClient(api_key="your_key")
        plans = list(client.list_plans(starts_gte=date(2025, 1, 1)))
        for stop in client.list_stops(plan_id="abc123"):
            print(stop)
    """
    
    def __init__(
        self, 
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 3
    ):
        self.api_key = api_key or config.SPOKE_API_KEY
        self.base_url = (base_url or config.SPOKE_BASE_URL).rstrip("/")
        self.timeout = timeout
        
        if not self.api_key:
            raise ValueError("Spoke API key is required. Set SPOKE_API_KEY env var or pass api_key.")
        
        # Set up session with retries
        self.session = requests.Session()
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PATCH", "DELETE"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        
        # Rate limiting tracking
        self._last_request_time = 0
        self._min_request_interval = 1.0 / config.SPOKE_RATE_LIMIT_READ
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def _rate_limit(self):
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_request_interval:
            time.sleep(self._min_request_interval - elapsed)
        self._last_request_time = time.time()
    
    def _request(
        self, 
        method: str, 
        endpoint: str, 
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Make an API request with rate limiting and error handling.
        """
        self._rate_limit()
        
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        logger.debug(f"{method} {url} params={params}")
        
        try:
            response = self.session.request(
                method=method,
                url=url,
                headers=self._get_headers(),
                params=params,
                json=json_data,
                timeout=self.timeout
            )
            
            if response.status_code == 429:
                raise SpokeRateLimitError(
                    "Rate limit exceeded",
                    status_code=429,
                    response=response.json() if response.text else None
                )
            
            if response.status_code >= 400:
                error_data = response.json() if response.text else {}
                raise SpokeAPIError(
                    f"API error: {error_data.get('message', response.status_code)}",
                    status_code=response.status_code,
                    response=error_data
                )
            
            return response.json() if response.text else {}
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise SpokeAPIError(f"Request failed: {e}")
    
    def _paginate(
        self, 
        endpoint: str, 
        result_key: str,
        params: Optional[Dict] = None,
        max_pages: Optional[int] = None
    ) -> Iterator[Dict[str, Any]]:
        """
        Paginate through API results.
        
        Args:
            endpoint: API endpoint
            result_key: Key containing results in response (e.g., "plans", "stops")
            params: Query parameters
            max_pages: Maximum pages to fetch (None for all)
            
        Yields:
            Individual items from paginated results.
        """
        params = params or {}
        page_count = 0
        
        while True:
            response = self._request("GET", endpoint, params=params)
            items = response.get(result_key, [])
            
            for item in items:
                yield item
            
            page_count += 1
            if max_pages and page_count >= max_pages:
                logger.debug(f"Reached max pages ({max_pages})")
                break
            
            next_token = response.get("nextPageToken")
            if not next_token:
                break
                
            params["pageToken"] = next_token

    # =========================================================================
    # PLANS API
    # =========================================================================
    
    def list_plans(
        self,
        starts_gte: Optional[date] = None,
        starts_lte: Optional[date] = None,
        title: Optional[str] = None,
        max_pages: Optional[int] = None
    ) -> Iterator[Dict[str, Any]]:
        """
        List plans with optional filtering.
        
        Args:
            starts_gte: Filter plans starting on or after this date
            starts_lte: Filter plans starting on or before this date
            title: Filter by plan title
            max_pages: Maximum pages to fetch
            
        Yields:
            Plan dictionaries.
        """
        params = {"maxPageSize": 20}
        
        if starts_gte:
            params["filter.startsGte"] = starts_gte.isoformat()
        if starts_lte:
            params["filter.startsLte"] = starts_lte.isoformat()
        if title:
            params["filter.title"] = title
        
        yield from self._paginate("plans", "plans", params, max_pages)
    
    def get_plan(self, plan_id: str) -> Dict[str, Any]:
        """Get a single plan by ID."""
        # Handle full ID format (plans/xxx) or just the ID
        if plan_id.startswith("plans/"):
            plan_id = plan_id.split("/")[1]
        return self._request("GET", f"plans/{plan_id}")
    
    # =========================================================================
    # STOPS API
    # =========================================================================
    
    def list_stops(
        self,
        plan_id: str,
        max_pages: Optional[int] = None
    ) -> Iterator[Dict[str, Any]]:
        """
        List all stops for a plan.
        
        Args:
            plan_id: Plan ID (with or without 'plans/' prefix)
            max_pages: Maximum pages to fetch
            
        Yields:
            Stop dictionaries.
        """
        if plan_id.startswith("plans/"):
            plan_id = plan_id.split("/")[1]
        
        params = {"maxPageSize": config.SPOKE_PAGE_SIZE}
        yield from self._paginate(f"plans/{plan_id}/stops", "stops", params, max_pages)

    def get_stop(self, plan_id: str, stop_id: str) -> Dict[str, Any]:
        """Get a single stop by ID."""
        if plan_id.startswith("plans/"):
            plan_id = plan_id.split("/")[1]
        if "/" in stop_id:
            stop_id = stop_id.split("/")[-1]
        return self._request("GET", f"plans/{plan_id}/stops/{stop_id}")
    
    # =========================================================================
    # DRIVERS API
    # =========================================================================
    
    def list_drivers(self, max_pages: Optional[int] = None) -> Iterator[Dict[str, Any]]:
        """List all drivers."""
        params = {"maxPageSize": 20}
        yield from self._paginate("drivers", "drivers", params, max_pages)
    
    def get_driver(self, driver_id: str) -> Dict[str, Any]:
        """Get a single driver by ID."""
        if driver_id.startswith("drivers/"):
            driver_id = driver_id.split("/")[1]
        return self._request("GET", f"drivers/{driver_id}")
    
    # =========================================================================
    # ROUTES API
    # =========================================================================
    
    def get_route(self, route_id: str) -> Dict[str, Any]:
        """Get a single route by ID."""
        if route_id.startswith("routes/"):
            route_id = route_id.split("/")[1]
        return self._request("GET", f"routes/{route_id}")
    
    # =========================================================================
    # CONVENIENCE METHODS
    # =========================================================================
    
    def get_completed_stops(
        self,
        plan_id: str
    ) -> Iterator[Dict[str, Any]]:
        """
        Get only completed (attempted) stops from a plan.
        
        Yields stops where deliveryInfo.attempted is True.
        """
        for stop in self.list_stops(plan_id):
            delivery_info = stop.get("deliveryInfo", {})
            if delivery_info and delivery_info.get("attempted"):
                yield stop
    
    def test_connection(self) -> bool:
        """
        Test API connection by fetching driver list.
        
        Returns:
            True if connection successful, raises exception otherwise.
        """
        try:
            # Just get one page of drivers to verify connectivity
            drivers = list(self.list_drivers(max_pages=1))
            logger.info(f"Connection successful. Found {len(drivers)} drivers.")
            return True
        except SpokeAPIError as e:
            logger.error(f"Connection test failed: {e}")
            raise
