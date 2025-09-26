"""USGS Water Data Fetcher Module

Fetches real-time water flow data from USGS public REST API.
No authentication required.
"""

import requests
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import logging
from cachetools import TTLCache
from dateutil import parser

logger = logging.getLogger(__name__)


class USGSFetcher:
    """Fetches water data from USGS National Water Information System."""

    BASE_URL = "https://waterservices.usgs.gov/nwis/iv/"

    # Sierra Nevada rivers and streams organized by basin/watershed
    # Format: river_name -> [(station_id, station_description), ...]
    SIERRA_NEVADA_STATIONS = {
        # TRUCKEE RIVER BASIN
        "truckee_river": [
            ("10337000", "Lake Tahoe at Tahoe City CA"),
            ("10337500", "Truckee R at Tahoe City CA"),
            ("10338000", "Truckee R Nr Truckee CA"),
            ("10344505", "Truckee R at Boca Bridge Nr Truckee CA"),
            ("10346000", "Truckee R at Farad CA"),
            ("10348000", "Truckee RV at Reno NV"),
            ("10351600", "Truckee R at Vista NV"),
            ("10351650", "Truckee R at Lockwood NV"),
            ("10351700", "Truckee R at Sparks NV"),
            ("10339410", "Truckee R Bl Martis C Nr Truckee CA"),
        ],
        "little_truckee_river": [
            ("10344400", "Little Truckee R Ab Boca Res Nr Truckee CA"),
            ("10344500", "Little Truckee R Bl Boca Dam Nr Truckee CA"),
        ],
        "prosser_creek": [
            ("10340500", "Prosser C Bl Prosser C Dam Nr Truckee CA"),
            ("10340300", "Prosser C Res Nr Truckee CA"),
            ("392213120065800", "Prosser CK at Mouth Nr Truckee CA"),
        ],
        "martis_creek": [
            ("10339400", "Martis C Nr Truckee CA"),
            ("10339380", "Martis C Lk Nr Truckee CA"),
        ],
        "sagehen_creek": [
            ("10343500", "Sagehen C Nr Truckee CA"),
        ],
        "donner_creek": [
            ("10338500", "Donner C a Donner Lk Nr Truckee CA"),
            ("10338700", "Donner C at Hwy 89 Nr Truckee CA"),
            ("10338400", "Donner Lk Nr Truckee CA"),
        ],
        "steamboat_creek": [
            ("10349849", "Steamboat CK at Short LN at Reno NV"),
            ("10349980", "Steamboat CK at Cleanwater Way NR Reno NV"),
            ("10349300", "Steamboat CK at Steamboat NV"),
        ],
        "galena_creek": [
            ("10348850", "Galena CK at Galena CK State Park NV"),
            ("10348995", "Galena CK Blw Galena CK Brdg at Pleasant Vly NV"),
        ],
        "whites_creek": [
            ("10349700", "Whites CK Nr Steamboat NV"),
        ],
        "hunter_creek": [
            ("10347600", "Hunter CK NR Reno NV"),
            ("10347620", "Hunter CK Abv Last Chance Ditch NR Reno NV"),
        ],

        # LAKE TAHOE TRIBUTARIES
        "upper_truckee_river": [
            ("10336610", "Upper Truckee RV at South Lake Tahoe CA"),
        ],
        "trout_creek": [
            ("10336580", "Trout Creek Nr Tahoe Valley CA"),
            ("10336700", "Trout Creek at South Lake Tahoe CA"),
        ],
        "blackwood_creek": [
            ("10336660", "Blackwood Creek Nr Tahoe City CA"),
        ],
        "ward_creek": [
            ("10336780", "Ward Creek Nr Tahoe City CA"),
        ],
        "general_creek": [
            ("10336676", "General Creek Nr Tahoe City CA"),
        ],
        "logan_house_creek": [
            ("10336645", "Logan House Creek Nr Tahoe City CA"),
        ],

        # CARSON RIVER BASIN
        "carson_river_west_fork": [
            ("10310000", "W Fk Carson RV at Woodfords CA"),
        ],
        "carson_river_east_fork": [
            ("10308200", "E Fk Carson RV Blw Markleeville CK Nr Markleeville CA"),
            ("10309000", "E Fk Carson RV Nr Gardnerville NV"),
        ],
        "carson_river": [
            ("10311000", "Carson RV Nr Carson City NV"),
            ("10311400", "Carson RV at Deer Run RD Nr Carson City NV"),
            ("10311750", "Carson R Abv Sixmile Cyn CK Blw Dayton NV"),
            ("10312000", "Carson RV Nr Fort Churchill NV"),
        ],
        "clear_creek": [
            ("10310500", "Clear CK Nr Carson City NV"),
        ],

        # WALKER RIVER BASIN
        "west_walker_river": [
            ("10296500", "W Walker RV Nr Coleville CA"),
            ("10296000", "W Walker RV Blw L Walker RV Nr Coleville CA"),
        ],
        "east_walker_river": [
            ("10293000", "E Walker RV Nr Bridgeport CA"),
            ("10293500", "E Walker RV Abv Strosnider Ditch Nr Mason NV"),
        ],
        "bridgeport_reservoir": [
            ("10292500", "Bridgeport RE Nr Bridgeport CA"),
        ],
        "buckeye_creek": [
            ("10290500", "Buckeye Creek Nr Bridgeport CA"),
        ],
        "robinson_creek": [
            ("10289000", "Robinson Creek Nr Bridgeport CA"),
        ],

        # SUSAN RIVER & NORTHERN BASINS
        "susan_river": [
            ("10356500", "Susan R at Susanville CA"),
            ("10356380", "Susan R Abv Willard C Nr Susanville CA"),
        ],
        "willow_creek": [
            ("10359490", "Madeline Plains Trib Nr Ravendale CA"),
        ],
        "honey_lake_tributaries": [
            ("10359490", "Madeline Plains Trib Nr Ravendale CA"),
        ],

        # SIERRA WEST-SLOPE
        "american_river": [
            ("11446500", "American R at Fair Oaks CA"),
        ],
        "american_river_south_fork": [
            ("11439500", "S Fk American R (near Kyburz area)"),
            ("11444500", "SF American R Nr Placerville CA"),
        ],
        "american_river_middle_fork": [
            ("11433300", "MF American R Nr Foresthill CA"),
        ],

        # UPPER OWENS / CROWLEY-LONG VALLEY (HUC-8 18090102)
        "owens_river_upper": [
            ("10268000", "Owens R a Pleasant Valley Nr Bishop CA"),
        ],
        "hot_creek": [
            ("10265150", "Hot C a Flume Nr Mammoth Lakes CA"),
        ],
        "rock_creek": [
            ("10265702", "Rock C Ab Div Nr Toms Place CA"),
        ],
        "bishop_creek": [
            ("10270800", "SF Bishop C Bl S Lk Nr Bishop CA"),
            ("10271200", "Bishop C Above PP#6 Nr Bishop CA"),
        ],

        # LOWER OWENS / OWENS VALLEY (HUC-8 18090103)
        "big_pine_creek": [
            ("10276000", "Big Pine C Nr Big Pine CA"),
        ],
        "independence_creek": [
            ("10281800", "Independence C Bl Pinyon C Nr Independence CA"),
            ("10282000", "Independence C Nr Independence CA"),
        ],

        # LEGACY RIVERS (keeping existing for compatibility)
        "feather_river": [
            ("11402000", "Spanish Creek at Keddie"),
            ("11389000", "Butte Creek near Chico"),
        ],
        "kern_river": [
            ("11189500", "South Fork Kern near Onyx"),
        ],
        "merced_river": [
            ("11264500", "Happy Isles Bridge - Yosemite"),
            ("11266500", "Pohono Bridge - Yosemite Valley"),
        ],
        "sacramento_river": [
            ("11377100", "Above Bend Bridge near Red Bluff"),
            ("11370500", "At Keswick"),
            ("11376000", "Cottonwood Creek near Cottonwood"),
            ("11376550", "Battle Creek near Cottonwood"),
        ],
        "san_joaquin_river": [
            ("11251000", "Below Friant Dam"),
            ("11253310", "Cantua Creek near Cantua Creek"),
            ("11261100", "Salt Slough near Stevinson"),
        ],
        "stanislaus_river": [
            ("11303000", "Ripon - Lower River"),
            ("11299600", "Black Creek near Copperopolis"),
        ],
        "tuolumne_river": [
            ("11276500", "Near Hetch Hetchy"),
            ("11276600", "Above Early Intake near Mather"),
            ("11277300", "Cherry Creek below Valley Dam"),
            ("11274500", "Orestimba Creek near Newman"),
        ],
        "yuba_river": [
            # Main Stem
            ("11421000", "Main Stem - Near Marysville"),
            # North Fork
            ("11413000", "North Fork - Below Goodyears Bar"),
            # Tributaries
            ("11418500", "Deer Creek - Near Smartsville"),
            # Note: South Fork and Middle Fork stations are currently offline
            # Historical stations that may come back online:
            # SF Yuba: 11414000 (near Cisco), 11417500 (Jones Bar)
            # MF Yuba: 11408550 (Our House Dam), 11409300 (Oregon Creek)
        ],
    }

    def __init__(self, cache_ttl: int = 900):
        """Initialize USGS fetcher with cache.

        Args:
            cache_ttl: Cache time-to-live in seconds (default 15 minutes)
        """
        self.cache = TTLCache(maxsize=100, ttl=cache_ttl)

    def get_river_stations(self, river_name: str) -> List[Tuple[str, str]]:
        """Get list of available stations for a river.

        Args:
            river_name: Name of the river

        Returns:
            List of (station_id, description) tuples
        """
        return self.SIERRA_NEVADA_STATIONS.get(
            river_name.lower().replace(" ", "_"), []
        )

    def check_station_status(self, site_code: str) -> Dict[str, Any]:
        """Quick check if a station has recent data.

        Args:
            site_code: USGS site code

        Returns:
            Dict with status info including has_data, last_reading, flow_cfs
        """
        cache_key = f"status_{site_code}"
        if cache_key in self.cache:
            return self.cache[cache_key]

        params = {
            "sites": site_code,
            "parameterCd": "00060",  # Just discharge for quick check
            "format": "json",
            "period": "PT1H"  # Last hour
        }

        try:
            response = requests.get(self.BASE_URL, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()

            status = {"has_data": False, "last_reading": None, "flow_cfs": None}

            if data.get("value", {}).get("timeSeries"):
                ts = data["value"]["timeSeries"][0]
                values = ts.get("values", [{}])[0].get("value", [])
                if values:
                    latest = values[-1]
                    status["has_data"] = True
                    status["flow_cfs"] = float(latest.get("value", 0))
                    status["last_reading"] = latest.get("dateTime")

            self.cache[cache_key] = status
            return status

        except Exception:
            return {"has_data": False, "last_reading": None, "flow_cfs": None}

    def get_site_data(self, site_code: str) -> Optional[Dict[str, Any]]:
        """Fetch current water data for a specific USGS site.

        Args:
            site_code: USGS site code

        Returns:
            Dictionary with flow rate, temperature, and other water metrics
        """
        if site_code in self.cache:
            logger.debug(f"Returning cached data for site {site_code}")
            return self.cache[site_code]

        params = {
            "sites": site_code,
            "parameterCd": "00060,00010,00065",  # Discharge, temperature, gage height
            "format": "json",
            "period": "PT2H"  # Last 2 hours
        }

        try:
            response = requests.get(self.BASE_URL, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            result = self._parse_site_data(data)
            if result:
                result["site_code"] = site_code  # Add site code to result
                self.cache[site_code] = result
            return result

        except requests.RequestException as e:
            logger.error(f"Error fetching USGS data for site {site_code}: {e}")
            return None

    def _parse_site_data(self, data: Dict) -> Optional[Dict[str, Any]]:
        """Parse USGS JSON response into structured data.

        Args:
            data: Raw USGS API response

        Returns:
            Parsed water metrics dictionary
        """
        try:
            if not data.get("value") or not data["value"].get("timeSeries"):
                return None

            result = {
                "site_name": None,
                "latitude": None,
                "longitude": None,
                "flow_cfs": None,
                "temperature_c": None,
                "gage_height_ft": None,
                "timestamp": None
            }

            time_series = data["value"]["timeSeries"]

            for series in time_series:
                site_info = series.get("sourceInfo", {})
                if not result["site_name"]:
                    result["site_name"] = site_info.get("siteName")
                    geo_loc = site_info.get("geoLocation", {}).get("geogLocation", {})
                    result["latitude"] = geo_loc.get("latitude")
                    result["longitude"] = geo_loc.get("longitude")

                variable = series.get("variable", {})
                variable_code = variable.get("variableCode", [{}])[0].get("value")

                values = series.get("values", [{}])[0].get("value", [])
                if not values:
                    continue

                latest_value = values[-1]
                value = float(latest_value.get("value", 0))
                timestamp = latest_value.get("dateTime")

                if variable_code == "00060":  # Discharge
                    result["flow_cfs"] = value
                    result["timestamp"] = parser.parse(timestamp) if timestamp else None
                elif variable_code == "00010":  # Temperature
                    result["temperature_c"] = value
                elif variable_code == "00065":  # Gage height
                    result["gage_height_ft"] = value

            return result if result["flow_cfs"] is not None else None

        except (KeyError, ValueError, IndexError) as e:
            logger.error(f"Error parsing USGS data: {e}")
            return None

    def get_river_data(self, river_name: str, site_code: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get water data for a named Sierra Nevada river.

        Args:
            river_name: Name of the river (e.g., "merced_river")
            site_code: Optional specific site code. If not provided, uses first available station

        Returns:
            Water metrics for the specified river
        """
        stations = self.get_river_stations(river_name)
        if not stations:
            logger.warning(f"Unknown river: {river_name}")
            return None

        # If no specific site code provided, use the first station
        if not site_code:
            site_code = stations[0][0]

        return self.get_site_data(site_code)

    def get_all_rivers(self) -> Dict[str, Optional[Dict[str, Any]]]:
        """Fetch data for all configured Sierra Nevada rivers.

        Returns:
            Dictionary mapping river names to their water data
        """
        results = {}
        for river_name, stations in self.SIERRA_NEVADA_STATIONS.items():
            if stations:
                # Use first station as default
                results[river_name] = self.get_site_data(stations[0][0])
        return results

    # Legacy compatibility
    @property
    def SIERRA_NEVADA_SITES(self) -> Dict[str, str]:
        """Legacy property for backwards compatibility."""
        return {
            river: stations[0][0] if stations else None
            for river, stations in self.SIERRA_NEVADA_STATIONS.items()
        }