# RiverIntel - Sierra-Nevada Fishing Data 

Real-time fishing conditions analyzer for Sierra Nevada rivers using public USGS and NOAA data. No API keys required!

## Features

- **Real-time Water Data**: Fetches current flow rates, water temperature, and gage height from USGS
- **Weather Integration**: Gets local weather forecasts from NOAA including temperature, wind, and precipitation
- **Intelligent Analysis**: Combines water and weather data to provide fishing condition ratings and recommendations
- **Multiple Rivers**: Supports several major Sierra Nevada rivers and streams
- **Smart Caching**: Reduces API calls with intelligent TTL-based caching
- **Rich CLI Output**: Beautiful terminal output with tables, colors, and formatted data
- **JSON Export**: Machine-readable JSON output for integration with other tools

## Installation

```bash
# Clone this repo
git clone https://github.com/squintdev/riverintel.git
cd riverintel

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Check a Specific River

```bash
python riverintel.py check merced_river
```

This displays:
- Current flow rate and water temperature
- Weather conditions at the river location
- Overall fishing rating (excellent/good/fair/poor/unfishable)
- Specific recommendations based on conditions
- Best fishing times for the day
- Safety warnings if applicable

### List Available Rivers

```bash
python riverintel.py list
```

### Get Summary of All Rivers

```bash
python riverintel.py summary
```

Shows a quick overview of all rivers sorted by fishing conditions score.

### Check Weather at Coordinates

```bash
python riverintel.py weather 37.5 -119.5
```

### Export as JSON

Add `--json-output` flag to any command:

```bash
python riverintel.py check american_river --json-output
```

### Skip Cache

Force fresh data fetch with `--no-cache`:

```bash
python riverintel.py check truckee_river --no-cache
```

## How It Works

### Data Sources

1. **USGS Water Data**: 
   - Uses USGS National Water Information System REST API
   - No authentication required
   - Fetches discharge (flow), temperature, and gage height
   - Updates every 15 minutes

2. **NOAA Weather Data**:
   - Uses National Weather Service API  
   - No authentication required
   - Provides forecast, temperature, wind, precipitation
   - Location-based using river coordinates

### Condition Analysis

The analyzer evaluates multiple factors:

**Water Conditions**:
- Flow rate (optimal: 100-500 cfs)
- Water temperature (optimal: 10-18°C for trout)
- Water clarity (estimated from flow rate)

**Weather Conditions**:
- Air temperature comfort
- Wind speed impact on casting
- Precipitation effects
- Barometric pressure trends

**Scoring System**:
- Base score: 50 points
- Flow rating: ±25 points (most important)
- Water temperature: ±15 points
- Air temperature: ±10 points
- Wind conditions: ±10 points
- Precipitation: ±10 points
- Water clarity: ±10 points

Final scores:
- 80-100: Excellent conditions
- 65-79: Good conditions
- 45-64: Fair conditions
- 25-44: Poor conditions
- 0-24: Unfishable

## Caching

- USGS data cached for 15 minutes
- NOAA data cached for 30 minutes
- Cache stored in memory (not persistent between runs)
- Use `--no-cache` flag to force fresh data

## Error Handling

- Gracefully handles network failures
- Falls back to cached data when available
- Provides clear error messages
- Continues analysis with partial data when possible

## Future Enhancements (TODOs)

- [ ] Add historical data tracking and trends
- [ ] Implement insect hatch predictions based on conditions
- [ ] Add sunrise/sunset and moon phase data
- [ ] Create persistent file-based cache
- [ ] Implement email/SMS alerts for optimal conditions
- [ ] Add fishing regulation reminders for each river
- [ ] Create interactive maps TUI

## Contributing

This is just a fun project. If you have any improvements to offer, just open a PR.

## License

MIT License

## Disclaimer

Fishing conditions are estimates based on available data. Always check local regulations, obtain proper licenses, and prioritize safety. Weather and water conditions can change rapidly in mountain environments.
