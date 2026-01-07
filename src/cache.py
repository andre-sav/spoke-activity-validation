"""
SQLite cache for Spoke activity data.

Reduces API calls by caching validated stop data locally.
"""

import sqlite3
import json
from datetime import date, datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
import pandas as pd

# Default database path
DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "cache.db"


class ActivityCache:
    """SQLite cache for activity validation data."""
    
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _get_conn(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """Initialize database schema."""
        conn = self._get_conn()
        try:
            conn.executescript("""
                -- Plans table
                CREATE TABLE IF NOT EXISTS plans (
                    plan_id TEXT PRIMARY KEY,
                    plan_title TEXT,
                    plan_date DATE,
                    driver_name TEXT,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                -- Stops table  
                CREATE TABLE IF NOT EXISTS stops (
                    stop_id TEXT PRIMARY KEY,
                    plan_id TEXT,
                    plan_title TEXT,
                    driver_name TEXT,
                    address TEXT,
                    planned_lat REAL,
                    planned_lon REAL,
                    actual_lat REAL,
                    actual_lon REAL,
                    distance_meters REAL,
                    tier TEXT,
                    delivery_state TEXT,
                    attempted_date DATE,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (plan_id) REFERENCES plans(plan_id)
                );
                
                -- Index for date queries
                CREATE INDEX IF NOT EXISTS idx_stops_attempted_date ON stops(attempted_date);
                CREATE INDEX IF NOT EXISTS idx_plans_date ON plans(plan_date);
                CREATE INDEX IF NOT EXISTS idx_stops_tier ON stops(tier);
                CREATE INDEX IF NOT EXISTS idx_stops_driver ON stops(driver_name);
            """)
            conn.commit()
        finally:
            conn.close()
    
    def get_cached_plans(self, start_date: date, end_date: date) -> List[str]:
        """Get list of plan IDs already cached for date range."""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT plan_id FROM plans 
                WHERE plan_date >= ? AND plan_date <= ?
            """, (start_date.isoformat(), end_date.isoformat()))
            return [row["plan_id"] for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def save_plan(self, plan_id: str, plan_title: str, plan_date: date, driver_name: str):
        """Save a plan to cache."""
        conn = self._get_conn()
        try:
            conn.execute("""
                INSERT OR REPLACE INTO plans (plan_id, plan_title, plan_date, driver_name, fetched_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (plan_id, plan_title, plan_date.isoformat(), driver_name))
            conn.commit()
        finally:
            conn.close()
    
    def save_stops(self, stops: List[Dict[str, Any]]):
        """Save multiple stops to cache."""
        if not stops:
            return
        
        conn = self._get_conn()
        try:
            conn.executemany("""
                INSERT OR REPLACE INTO stops 
                (stop_id, plan_id, plan_title, driver_name, address, 
                 planned_lat, planned_lon, actual_lat, actual_lon,
                 distance_meters, tier, delivery_state, attempted_date, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, [
                (s["stop_id"], s["plan_id"], s["plan_title"], s["driver_name"], s["address"],
                 s["planned_lat"], s["planned_lon"], s["actual_lat"], s["actual_lon"],
                 s["distance_meters"], s["tier"], s["delivery_state"], s["attempted_date"])
                for s in stops
            ])
            conn.commit()
        finally:
            conn.close()
    
    def get_stops(self, start_date: date, end_date: date) -> pd.DataFrame:
        """Get cached stops for date range as DataFrame."""
        conn = self._get_conn()
        try:
            query = """
                SELECT * FROM stops 
                WHERE attempted_date >= ? AND attempted_date <= ?
                ORDER BY attempted_date DESC, distance_meters DESC
            """
            df = pd.read_sql_query(query, conn, params=(start_date.isoformat(), end_date.isoformat()))
            return df
        finally:
            conn.close()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        conn = self._get_conn()
        try:
            stats = {}
            
            # Total counts
            cursor = conn.execute("SELECT COUNT(*) as count FROM plans")
            stats["total_plans"] = cursor.fetchone()["count"]
            
            cursor = conn.execute("SELECT COUNT(*) as count FROM stops")
            stats["total_stops"] = cursor.fetchone()["count"]
            
            # Date range
            cursor = conn.execute("SELECT MIN(plan_date) as min_date, MAX(plan_date) as max_date FROM plans")
            row = cursor.fetchone()
            stats["earliest_date"] = row["min_date"]
            stats["latest_date"] = row["max_date"]
            
            # Last fetch
            cursor = conn.execute("SELECT MAX(fetched_at) as last_fetch FROM stops")
            stats["last_fetch"] = cursor.fetchone()["last_fetch"]
            
            return stats
        finally:
            conn.close()
    
    def get_all_drivers(self) -> List[str]:
        """Get all distinct driver names from entire cache (not date-filtered)."""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT DISTINCT driver_name FROM stops 
                WHERE driver_name IS NOT NULL 
                ORDER BY driver_name
            """)
            return [row["driver_name"] for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def clear_cache(self):
        """Clear all cached data."""
        conn = self._get_conn()
        try:
            conn.execute("DELETE FROM stops")
            conn.execute("DELETE FROM plans")
            conn.commit()
        finally:
            conn.close()
    
    def clear_date_range(self, start_date: date, end_date: date):
        """Clear cached data for a specific date range (for refresh)."""
        conn = self._get_conn()
        try:
            conn.execute("""
                DELETE FROM stops WHERE attempted_date >= ? AND attempted_date <= ?
            """, (start_date.isoformat(), end_date.isoformat()))
            conn.execute("""
                DELETE FROM plans WHERE plan_date >= ? AND plan_date <= ?
            """, (start_date.isoformat(), end_date.isoformat()))
            conn.commit()
        finally:
            conn.close()
    
    def get_active_drivers(self, since_date: date) -> List[str]:
        """Get all distinct driver names with activity since a given date."""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT DISTINCT driver_name 
                FROM stops 
                WHERE attempted_date >= ?
                ORDER BY driver_name
            """, (since_date.isoformat(),))
            return [row["driver_name"] for row in cursor.fetchall()]
        finally:
            conn.close()
    
    def get_drivers_with_min_stops(self, min_stops: int = 100) -> List[str]:
        """Get driver names with at least min_stops total stops in cache."""
        conn = self._get_conn()
        try:
            cursor = conn.execute("""
                SELECT driver_name, COUNT(*) as stop_count
                FROM stops 
                WHERE driver_name IS NOT NULL
                GROUP BY driver_name
                HAVING stop_count >= ?
                ORDER BY driver_name
            """, (min_stops,))
            return [row["driver_name"] for row in cursor.fetchall()]
        finally:
            conn.close()
