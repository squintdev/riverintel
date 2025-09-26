"""NOAA Weather Data Fetcher Module

Fetches weather forecasts from NOAA/NWS public API.
No authentication required.
"""

import requests
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import logging
from cachetools import TTLCache
from dateutil import parser

logger = logging.getLogger(__name__)


class NOAAFetcher:
    """Fetches weather data from NOAA National Weather Service API."""
    
    POINTS_URL = "https://api.weather.gov/points/{lat},{lon}"
    
    def __init__(self, cache_ttl: int = 1800):
        """Initialize NOAA fetcher with cache.
        
        Args:
            cache_ttl: Cache time-to-live in seconds (default 30 minutes)
        """
        self.cache = TTLCache(maxsize=50, ttl=cache_ttl)
        self.headers = {
            "User-Agent": "RiverIntel/1.0 (https://github.com/user/riverintel)"
        }
    
    def get_forecast(self, latitude: float, longitude: float) -> Optional[Dict[str, Any]]:
        """Get weather forecast for specific coordinates.
        
        Args:
            latitude: Location latitude
            longitude: Location longitude
            
        Returns:
            Weather forecast data including temperature, precipitation, wind
        """
        cache_key = f"{latitude:.4f},{longitude:.4f}"
        if cache_key in self.cache:
            logger.debug(f"Returning cached weather for {cache_key}")
            return self.cache[cache_key]
        
        forecast_url = self._get_forecast_url(latitude, longitude)
        if not forecast_url:
            return None
            
        try:
            response = requests.get(forecast_url, headers=self.headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            result = self._parse_forecast(data)
            if result:
                self.cache[cache_key] = result
            return result
            
        except requests.RequestException as e:
            logger.error(f"Error fetching NOAA forecast: {e}")
            return None
    
    def _get_forecast_url(self, latitude: float, longitude: float) -> Optional[str]:
        """Get the forecast URL for given coordinates.
        
        Args:
            latitude: Location latitude
            longitude: Location longitude
            
        Returns:
            Forecast endpoint URL
        """
        try:
            url = self.POINTS_URL.format(lat=latitude, lon=longitude)
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            properties = data.get("properties", {})
            return properties.get("forecast")
            
        except requests.RequestException as e:
            logger.error(f"Error getting forecast URL: {e}")
            return None
    
    def _parse_forecast(self, data: Dict) -> Optional[Dict[str, Any]]:
        """Parse NOAA forecast response.
        
        Args:
            data: Raw NOAA API response
            
        Returns:
            Parsed weather forecast
        """
        try:
            properties = data.get("properties", {})
            periods = properties.get("periods", [])
            
            if not periods:
                return None
            
            current = periods[0]
            next_12h = periods[1] if len(periods) > 1 else None
            
            result = {
                "current": {
                    "name": current.get("name"),
                    "temperature": current.get("temperature"),
                    "temperature_unit": current.get("temperatureUnit"),
                    "wind_speed": current.get("windSpeed"),
                    "wind_direction": current.get("windDirection"),
                    "short_forecast": current.get("shortForecast"),
                    "detailed_forecast": current.get("detailedForecast"),
                    "is_daytime": current.get("isDaytime"),
                    "precipitation_chance": self._extract_precipitation_chance(
                        current.get("detailedForecast", "")
                    )
                },
                "next_12h": None,
                "updated": datetime.now().isoformat()
            }
            
            if next_12h:
                result["next_12h"] = {
                    "name": next_12h.get("name"),
                    "temperature": next_12h.get("temperature"),
                    "wind_speed": next_12h.get("windSpeed"),
                    "short_forecast": next_12h.get("shortForecast"),
                    "precipitation_chance": self._extract_precipitation_chance(
                        next_12h.get("detailedForecast", "")
                    )
                }
            
            # Extract 48-hour summary
            result["48h_summary"] = self._get_48h_summary(periods[:4])
            
            return result
            
        except (KeyError, ValueError) as e:
            logger.error(f"Error parsing NOAA forecast: {e}")
            return None
    
    def _extract_precipitation_chance(self, forecast_text: str) -> Optional[int]:
        """Extract precipitation percentage from forecast text.
        
        Args:
            forecast_text: Detailed forecast description
            
        Returns:
            Precipitation chance as percentage (0-100)
        """
        import re
        match = re.search(r'(\d+)\s*percent chance', forecast_text.lower())
        if match:
            return int(match.group(1))
        return 0 if "no precipitation" in forecast_text.lower() else None
    
    def _get_48h_summary(self, periods: List[Dict]) -> Dict[str, Any]:
        """Generate 48-hour weather summary.
        
        Args:
            periods: List of forecast periods
            
        Returns:
            Summary of temperature ranges and conditions
        """
        if not periods:
            return {}
            
        temps = [p.get("temperature") for p in periods if p.get("temperature")]
        
        summary = {
            "min_temp": min(temps) if temps else None,
            "max_temp": max(temps) if temps else None,
            "temp_unit": periods[0].get("temperatureUnit") if periods else None,
            "conditions": []
        }
        
        # Collect unique weather conditions
        seen_conditions = set()
        for period in periods:
            condition = period.get("shortForecast", "").lower()
            if condition and condition not in seen_conditions:
                summary["conditions"].append(period.get("shortForecast"))
                seen_conditions.add(condition)
        
        return summary
    
    def get_river_weather(self, river_locations: Dict[str, Tuple[float, float]]) -> Dict[str, Optional[Dict]]:
        """Get weather for multiple river locations.
        
        Args:
            river_locations: Dictionary mapping river names to (lat, lon) tuples
            
        Returns:
            Weather data for each river location
        """
        results = {}
        for river_name, (lat, lon) in river_locations.items():
            if lat and lon:
                results[river_name] = self.get_forecast(lat, lon)
            else:
                results[river_name] = None
        return results