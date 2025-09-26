"""Fishing Conditions Analyzer Module

Analyzes water flow and weather data to determine fishing conditions.
"""

from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class FishingAnalyzer:
    """Analyzes conditions to provide fishing recommendations."""
    
    # Flow rate thresholds (CFS - cubic feet per second)
    FLOW_CONDITIONS = {
        "optimal": (100, 500),      # Ideal range for most fishing
        "good": (50, 100, 500, 800),  # Extended good range
        "fair": (30, 50, 800, 1200),  # Fishable but challenging
        "poor": (0, 30, 1200, float('inf'))  # Too low or too high
    }
    
    # Temperature thresholds (Celsius)
    WATER_TEMP_CONDITIONS = {
        "optimal": (10, 18),     # Trout most active
        "good": (8, 10, 18, 20),
        "fair": (5, 8, 20, 23),
        "poor": (0, 5, 23, 30)
    }
    
    # Air temperature thresholds (Fahrenheit)
    AIR_TEMP_CONDITIONS = {
        "optimal": (55, 75),
        "good": (45, 55, 75, 85),
        "fair": (35, 45, 85, 95),
        "poor": (0, 35, 95, 120)
    }
    
    def __init__(self):
        """Initialize the fishing analyzer."""
        pass
    
    def analyze_conditions(self, 
                          water_data: Optional[Dict[str, Any]], 
                          weather_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze combined water and weather data for fishing conditions.
        
        Args:
            water_data: USGS water metrics
            weather_data: NOAA weather forecast
            
        Returns:
            Comprehensive fishing conditions analysis
        """
        analysis = {
            "overall_rating": "unknown",
            "score": 0,
            "water_conditions": {},
            "weather_conditions": {},
            "recommendations": [],
            "best_times": [],
            "warnings": [],
            "timestamp": datetime.now().isoformat()
        }
        
        # Analyze water conditions
        if water_data:
            analysis["water_conditions"] = self._analyze_water(water_data)
        
        # Analyze weather conditions
        if weather_data:
            analysis["weather_conditions"] = self._analyze_weather(weather_data)
        
        # Calculate overall score and rating
        analysis["score"] = self._calculate_score(
            analysis["water_conditions"], 
            analysis["weather_conditions"]
        )
        analysis["overall_rating"] = self._get_rating(analysis["score"])
        
        # Generate recommendations
        analysis["recommendations"] = self._generate_recommendations(
            analysis["water_conditions"],
            analysis["weather_conditions"],
            analysis["overall_rating"]
        )
        
        # Suggest best fishing times
        analysis["best_times"] = self._suggest_best_times(weather_data)
        
        # Add any warnings
        analysis["warnings"] = self._generate_warnings(water_data, weather_data)
        
        return analysis
    
    def _analyze_water(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze water conditions.
        
        Args:
            data: USGS water data
            
        Returns:
            Water conditions analysis
        """
        conditions = {
            "flow_rating": "unknown",
            "flow_cfs": data.get("flow_cfs"),
            "temperature_rating": "unknown",
            "temperature_c": data.get("temperature_c"),
            "clarity": "unknown"
        }
        
        # Rate flow conditions
        if conditions["flow_cfs"] is not None:
            conditions["flow_rating"] = self._rate_flow(conditions["flow_cfs"])
            
            # Estimate water clarity based on flow
            if conditions["flow_cfs"] < 200:
                conditions["clarity"] = "clear"
            elif conditions["flow_cfs"] < 500:
                conditions["clarity"] = "slightly_murky"
            elif conditions["flow_cfs"] < 1000:
                conditions["clarity"] = "murky"
            else:
                conditions["clarity"] = "muddy"
        
        # Rate temperature conditions
        if conditions["temperature_c"] is not None:
            conditions["temperature_rating"] = self._rate_water_temp(conditions["temperature_c"])
        
        return conditions
    
    def _analyze_weather(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze weather conditions.
        
        Args:
            data: NOAA weather data
            
        Returns:
            Weather conditions analysis
        """
        current = data.get("current", {})
        
        conditions = {
            "temperature_rating": "unknown",
            "temperature_f": current.get("temperature"),
            "wind_rating": "unknown",
            "wind_speed": current.get("wind_speed"),
            "precipitation": current.get("precipitation_chance", 0),
            "conditions": current.get("short_forecast", ""),
            "barometric_trend": "stable"  # Would need historical data for real trend
        }
        
        # Rate temperature
        if conditions["temperature_f"]:
            conditions["temperature_rating"] = self._rate_air_temp(conditions["temperature_f"])
        
        # Rate wind conditions
        if conditions["wind_speed"]:
            wind_mph = self._parse_wind_speed(conditions["wind_speed"])
            if wind_mph < 5:
                conditions["wind_rating"] = "calm"
            elif wind_mph < 15:
                conditions["wind_rating"] = "light"
            elif wind_mph < 25:
                conditions["wind_rating"] = "moderate"
            else:
                conditions["wind_rating"] = "heavy"
        
        return conditions
    
    def _rate_flow(self, flow_cfs: float) -> str:
        """Rate flow conditions for fishing.
        
        Args:
            flow_cfs: Flow rate in cubic feet per second
            
        Returns:
            Flow rating
        """
        if self.FLOW_CONDITIONS["optimal"][0] <= flow_cfs <= self.FLOW_CONDITIONS["optimal"][1]:
            return "optimal"
        elif (self.FLOW_CONDITIONS["good"][0] <= flow_cfs < self.FLOW_CONDITIONS["optimal"][0] or
              self.FLOW_CONDITIONS["optimal"][1] < flow_cfs <= self.FLOW_CONDITIONS["good"][3]):
            return "good"
        elif (self.FLOW_CONDITIONS["fair"][0] <= flow_cfs < self.FLOW_CONDITIONS["good"][0] or
              self.FLOW_CONDITIONS["good"][3] < flow_cfs <= self.FLOW_CONDITIONS["fair"][3]):
            return "fair"
        else:
            return "poor"
    
    def _rate_water_temp(self, temp_c: float) -> str:
        """Rate water temperature for fishing.
        
        Args:
            temp_c: Water temperature in Celsius
            
        Returns:
            Temperature rating
        """
        if self.WATER_TEMP_CONDITIONS["optimal"][0] <= temp_c <= self.WATER_TEMP_CONDITIONS["optimal"][1]:
            return "optimal"
        elif (self.WATER_TEMP_CONDITIONS["good"][0] <= temp_c < self.WATER_TEMP_CONDITIONS["optimal"][0] or
              self.WATER_TEMP_CONDITIONS["optimal"][1] < temp_c <= self.WATER_TEMP_CONDITIONS["good"][3]):
            return "good"
        elif (self.WATER_TEMP_CONDITIONS["fair"][0] <= temp_c < self.WATER_TEMP_CONDITIONS["good"][0] or
              self.WATER_TEMP_CONDITIONS["good"][3] < temp_c <= self.WATER_TEMP_CONDITIONS["fair"][3]):
            return "fair"
        else:
            return "poor"
    
    def _rate_air_temp(self, temp_f: float) -> str:
        """Rate air temperature for fishing comfort.
        
        Args:
            temp_f: Air temperature in Fahrenheit
            
        Returns:
            Temperature rating
        """
        if self.AIR_TEMP_CONDITIONS["optimal"][0] <= temp_f <= self.AIR_TEMP_CONDITIONS["optimal"][1]:
            return "optimal"
        elif (self.AIR_TEMP_CONDITIONS["good"][0] <= temp_f < self.AIR_TEMP_CONDITIONS["optimal"][0] or
              self.AIR_TEMP_CONDITIONS["optimal"][1] < temp_f <= self.AIR_TEMP_CONDITIONS["good"][3]):
            return "good"
        elif (self.AIR_TEMP_CONDITIONS["fair"][0] <= temp_f < self.AIR_TEMP_CONDITIONS["good"][0] or
              self.AIR_TEMP_CONDITIONS["good"][3] < temp_f <= self.AIR_TEMP_CONDITIONS["fair"][3]):
            return "fair"
        else:
            return "poor"
    
    def _parse_wind_speed(self, wind_str: str) -> float:
        """Parse wind speed string to numeric value.
        
        Args:
            wind_str: Wind speed string (e.g., "10 mph", "5 to 10 mph")
            
        Returns:
            Wind speed in mph
        """
        import re
        numbers = re.findall(r'\d+', wind_str)
        if numbers:
            # If range, take average
            speeds = [float(n) for n in numbers]
            return sum(speeds) / len(speeds)
        return 0
    
    def _calculate_score(self, water: Dict, weather: Dict) -> int:
        """Calculate overall fishing conditions score.
        
        Args:
            water: Water conditions analysis
            weather: Weather conditions analysis
            
        Returns:
            Score from 0-100
        """
        score = 50  # Base score
        
        # Water flow impact (most important)
        flow_rating = water.get("flow_rating", "unknown")
        if flow_rating == "optimal":
            score += 25
        elif flow_rating == "good":
            score += 15
        elif flow_rating == "fair":
            score += 5
        elif flow_rating == "poor":
            score -= 15
        
        # Water temperature impact
        water_temp_rating = water.get("temperature_rating", "unknown")
        if water_temp_rating == "optimal":
            score += 15
        elif water_temp_rating == "good":
            score += 10
        elif water_temp_rating == "fair":
            score += 5
        elif water_temp_rating == "poor":
            score -= 10
        
        # Weather temperature impact
        air_temp_rating = weather.get("temperature_rating", "unknown")
        if air_temp_rating == "optimal":
            score += 10
        elif air_temp_rating == "good":
            score += 5
        elif air_temp_rating == "poor":
            score -= 5
        
        # Wind impact
        wind_rating = weather.get("wind_rating", "unknown")
        if wind_rating == "calm":
            score += 5
        elif wind_rating == "light":
            score += 3
        elif wind_rating == "heavy":
            score -= 10
        
        # Precipitation impact
        precip = weather.get("precipitation", 0)
        if precip is not None:
            if precip > 50:
                score -= 10
            elif precip > 30:
                score -= 5
        
        # Water clarity impact
        clarity = water.get("clarity", "unknown")
        if clarity == "clear":
            score += 5
        elif clarity == "muddy":
            score -= 10
        
        # Ensure score is within bounds
        return max(0, min(100, score))
    
    def _get_rating(self, score: int) -> str:
        """Convert numeric score to rating.
        
        Args:
            score: Fishing conditions score (0-100)
            
        Returns:
            Rating string
        """
        if score >= 80:
            return "excellent"
        elif score >= 65:
            return "good"
        elif score >= 45:
            return "fair"
        elif score >= 25:
            return "poor"
        else:
            return "unfishable"
    
    def _generate_recommendations(self, water: Dict, weather: Dict, rating: str) -> List[str]:
        """Generate fishing recommendations.
        
        Args:
            water: Water conditions
            weather: Weather conditions
            rating: Overall rating
            
        Returns:
            List of recommendations
        """
        recommendations = []
        
        # Flow-based recommendations
        flow_rating = water.get("flow_rating")
        if flow_rating == "optimal":
            recommendations.append("Flow conditions are ideal - fish should be active")
        elif flow_rating == "good":
            recommendations.append("Good flow conditions - focus on pools and runs")
        elif flow_rating == "fair":
            flow_cfs = water.get("flow_cfs", 0)
            if flow_cfs < 50:
                recommendations.append("Low water - fish deep pools and shaded areas")
            else:
                recommendations.append("High water - fish edges and slower water")
        elif flow_rating == "poor":
            recommendations.append("Challenging flow conditions - consider alternative locations")
        
        # Temperature-based recommendations
        water_temp = water.get("temperature_c")
        if water_temp:
            if water_temp < 10:
                recommendations.append("Cold water - fish slower, use smaller presentations")
            elif water_temp > 18:
                recommendations.append("Warm water - fish early morning or evening")
        
        # Weather-based recommendations
        wind = weather.get("wind_rating")
        if wind == "heavy":
            recommendations.append("High winds - seek sheltered areas")
        elif wind == "calm":
            recommendations.append("Calm conditions - use stealthy approach")
        
        # Clarity-based recommendations
        clarity = water.get("clarity")
        if clarity == "clear":
            recommendations.append("Clear water - use light line and natural colors")
        elif clarity == "murky":
            recommendations.append("Off-color water - use brighter lures or bait")
        elif clarity == "muddy":
            recommendations.append("Muddy water - use scented bait or noisy lures")
        
        # General recommendations based on rating
        if rating == "excellent":
            recommendations.append("Conditions are prime - don't miss this opportunity!")
        elif rating == "unfishable":
            recommendations.append("Consider postponing your trip")
        
        return recommendations
    
    def _suggest_best_times(self, weather_data: Optional[Dict]) -> List[str]:
        """Suggest best fishing times based on conditions.
        
        Args:
            weather_data: Weather forecast data
            
        Returns:
            List of suggested fishing times
        """
        suggestions = []
        
        if not weather_data:
            return ["Early morning (dawn)", "Late evening (dusk)"]
        
        current = weather_data.get("current", {})
        is_daytime = current.get("is_daytime", True)
        temp = current.get("temperature", 70)
        
        # Temperature-based suggestions
        if temp > 80:
            suggestions.append("Early morning (5-9 AM)")
            suggestions.append("Late evening (6-9 PM)")
        elif temp < 50:
            suggestions.append("Midday (11 AM - 3 PM) when water is warmest")
        else:
            suggestions.append("Morning (7-11 AM)")
            suggestions.append("Evening (4-8 PM)")
        
        # Add insect hatch times
        suggestions.append("Watch for insect hatches around dusk")
        
        return suggestions
    
    def _generate_warnings(self, water_data: Optional[Dict], weather_data: Optional[Dict]) -> List[str]:
        """Generate safety warnings based on conditions.
        
        Args:
            water_data: USGS water data
            weather_data: NOAA weather data
            
        Returns:
            List of warnings
        """
        warnings = []
        
        # Water-based warnings
        if water_data:
            flow = water_data.get("flow_cfs", 0)
            if flow > 1500:
                warnings.append("DANGER: High water levels - exercise extreme caution")
            elif flow > 1000:
                warnings.append("Warning: Elevated water levels - strong currents possible")
            
            water_temp = water_data.get("temperature_c")
            if water_temp and water_temp < 5:
                warnings.append("Warning: Very cold water - hypothermia risk")
        
        # Weather-based warnings
        if weather_data:
            current = weather_data.get("current", {})
            
            # Check for severe weather
            forecast = current.get("short_forecast", "").lower()
            if "thunder" in forecast or "lightning" in forecast:
                warnings.append("DANGER: Thunderstorms possible - seek shelter immediately")
            elif "snow" in forecast or "blizzard" in forecast:
                warnings.append("Warning: Winter weather conditions")
            
            # Wind warnings
            wind = current.get("wind_speed", "")
            if "30" in wind or "40" in wind or "50" in wind:
                warnings.append("Warning: High winds - secure gear and use caution")
            
            # Temperature warnings
            temp = current.get("temperature")
            if temp and temp > 95:
                warnings.append("Warning: High temperature - stay hydrated")
            elif temp and temp < 32:
                warnings.append("Warning: Freezing conditions - ice hazard possible")
        
        return warnings