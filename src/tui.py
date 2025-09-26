"""Terminal User Interface for RiverIntel."""

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, Button, Static, DataTable, Label, ListItem, ListView, Markdown
from textual.screen import Screen
from textual.binding import Binding
from textual import events
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich import box
from typing import Optional, List, Tuple
import asyncio
from datetime import datetime

from .usgs_fetcher import USGSFetcher
from .noaa_fetcher import NOAAFetcher
from .analyzer import FishingAnalyzer


class MainMenu(Screen):
    """Main menu screen."""

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("1", "check_river", "Check River"),
        Binding("2", "list_rivers", "List Rivers"),
        Binding("3", "summary", "Summary"),
        Binding("4", "about", "About"),
    ]

    def compose(self) -> ComposeResult:
        yield Container(
            Static("🎣 RiverIntel - Sierra Nevada Fishing Planner\n"),
            Static("1. Check River Conditions"),
            Static("2. List All Rivers"),
            Static("3. Rivers Summary"),
            Static("4. About"),
            Static("Q. Quit\n"),
            Static("Press 1-4 or Q to navigate"),
            id="main-menu"
        )

    def action_check_river(self) -> None:
        self.app.push_screen(RiverListScreen(check_mode=True))

    def action_list_rivers(self) -> None:
        self.app.push_screen(RiverListScreen(check_mode=False))

    def action_summary(self) -> None:
        self.app.push_screen(SummaryScreen())

    def action_about(self) -> None:
        self.app.push_screen(AboutScreen())

    def action_quit(self) -> None:
        self.app.exit()


class RiverListScreen(Screen):
    """Screen for listing and selecting rivers."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "quit", "Quit"),
        Binding("enter", "select", "Select"),
    ]

    def __init__(self, check_mode: bool = False):
        super().__init__()
        self.check_mode = check_mode
        self.usgs = USGSFetcher()
        self.rivers = []

    def compose(self) -> ComposeResult:
        title = "Select a River to Check" if self.check_mode else "Available Rivers"
        yield Container(
            Static(f"🏔️ {title}\n"),
            ListView(id="river-list"),
            Static("Use arrow keys to navigate, Enter to select, ESC to go back"),
            id="river-container"
        )

    def on_mount(self) -> None:
        """Load rivers when screen mounts."""
        self.load_rivers()

    def load_rivers(self) -> None:
        """Load river list."""
        river_list = self.query_one("#river-list", ListView)

        # Get all rivers and their stations
        for river_name in sorted(self.usgs.SIERRA_NEVADA_STATIONS.keys()):
            stations = self.usgs.get_river_stations(river_name)
            display_name = river_name.replace("_", " ").title()
            station_count = len(stations)

            label = f"{display_name} ({station_count} station{'s' if station_count != 1 else ''})"
            list_item = ListItem(Static(label))
            list_item.data = river_name  # Store river name in data attribute
            river_list.append(list_item)
            self.rivers.append(river_name)

    @on(ListView.Selected)
    def on_list_selected(self, event: ListView.Selected) -> None:
        """Handle river selection."""
        if self.check_mode and event.item.data:
            river_name = event.item.data
            # Get stations for this river
            stations = self.usgs.get_river_stations(river_name)

            if len(stations) > 1:
                # Multiple stations - show station selection
                self.app.push_screen(StationSelectScreen(river_name, stations))
            else:
                # Single station - go directly to conditions
                self.app.push_screen(RiverConditionsScreen(river_name, stations[0][0]))
        elif not self.check_mode and event.item.data:
            # Show detailed river info
            river_name = event.item.data
            self.app.push_screen(RiverDetailScreen(river_name))

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.exit()


class StationSelectScreen(Screen):
    """Screen for selecting a monitoring station."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "quit", "Quit"),
        Binding("enter", "select", "Select"),
    ]

    def __init__(self, river_name: str, stations: List[Tuple[str, str]]):
        super().__init__()
        self.river_name = river_name
        self.stations = stations
        self.usgs = USGSFetcher()

    def compose(self) -> ComposeResult:
        river_display = self.river_name.replace("_", " ").title()
        yield Container(
            Static(f"📍 Select Station for {river_display}\n"),
            ListView(id="station-list"),
            Static("Checking station status...", id="status-message"),
            id="station-container"
        )

    def on_mount(self) -> None:
        """Load stations when screen mounts."""
        self.set_timer(0.1, self.load_stations)

    async def load_stations(self) -> None:
        """Load station list with status."""
        station_list = self.query_one("#station-list", ListView)
        status_msg = self.query_one("#status-message", Static)

        for station_id, description in self.stations:
            # Check station status
            status = self.usgs.check_station_status(station_id)

            if status["has_data"] and status["flow_cfs"] is not None:
                flow = f"{status['flow_cfs']:.0f} cfs"
                label = f"[green]●[/green] {description} [dim]({flow})[/dim]"
            else:
                label = f"[red]○[/red] {description} [dim](No data)[/dim]"

            list_item = ListItem(Static(label))
            list_item.data = station_id
            station_list.append(list_item)

        status_msg.update("Use arrow keys to navigate, Enter to select")

    @on(ListView.Selected)
    def on_list_selected(self, event: ListView.Selected) -> None:
        """Handle station selection."""
        if event.item.data:
            station_id = event.item.data
            self.app.push_screen(RiverConditionsScreen(self.river_name, station_id))

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.exit()


class RiverConditionsScreen(Screen):
    """Screen for displaying river conditions."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self, river_name: str, station_id: str):
        super().__init__()
        self.river_name = river_name
        self.station_id = station_id
        self.usgs = USGSFetcher(cache_ttl=900)
        self.noaa = NOAAFetcher(cache_ttl=900)
        self.analyzer = FishingAnalyzer()

    def compose(self) -> ComposeResult:
        river_display = self.river_name.replace("_", " ").title()
        yield Container(
            Static(f"🎣 Fishing Conditions: {river_display}\n"),
            ScrollableContainer(
                Static("Loading conditions...", id="conditions-content"),
                id="conditions-container"
            ),
            Static("Press R to refresh, ESC to go back"),
            id="river-conditions"
        )

    def on_mount(self) -> None:
        """Load conditions when screen mounts."""
        self.load_conditions()

    def load_conditions(self) -> None:
        """Fetch and display river conditions."""
        content = self.query_one("#conditions-content", Static)

        # Fetch water data
        water_data = self.usgs.get_site_data(self.station_id)

        if not water_data:
            content.update("[red]Error: Could not fetch data for this station[/red]")
            return

        # Fetch weather data
        weather_data = None
        if water_data.get("latitude") and water_data.get("longitude"):
            weather_data = self.noaa.get_forecast(
                water_data["latitude"],
                water_data["longitude"]
            )

        # Analyze conditions
        analysis = self.analyzer.analyze_conditions(water_data, weather_data)

        # Format output
        output = self.format_conditions(water_data, weather_data, analysis)
        content.update(output)

    def format_conditions(self, water_data: dict, weather_data: Optional[dict], analysis: dict) -> str:
        """Format conditions for display."""
        lines = []

        # Overall rating
        rating = analysis["overall_rating"]
        score = analysis["score"]
        lines.append(f"{rating.upper()} - Score: {score}/100\n")

        # Water conditions
        lines.append("💧 Water Conditions")
        water_cond = analysis["water_conditions"]
        lines.append(f"  Flow Rate: {self.format_flow(water_cond.get('flow_cfs'))} ({water_cond.get('flow_rating', 'N/A')})")
        lines.append(f"  Water Temp: {self.format_temp(water_cond.get('temperature_c'))} ({water_cond.get('temperature_rating', 'N/A')})")
        lines.append(f"  Clarity: {water_cond.get('clarity', 'N/A')}")
        lines.append(f"  Location: {water_data.get('site_name', 'N/A')}\n")

        # Weather conditions
        if weather_data:
            lines.append("☁️ Weather Conditions")
            weather_cond = analysis["weather_conditions"]
            lines.append(f"  Air Temp: {weather_cond.get('temperature_f', 'N/A')}°F ({weather_cond.get('temperature_rating', 'N/A')})")
            lines.append(f"  Wind: {weather_cond.get('wind_speed', 'N/A')} ({weather_cond.get('wind_rating', 'N/A')})")
            lines.append(f"  Precipitation: {weather_cond.get('precipitation', 0)}%")
            lines.append(f"  Conditions: {weather_cond.get('conditions', 'N/A')}\n")

        # Recommendations
        if analysis["recommendations"]:
            lines.append("📋 Recommendations")
            for rec in analysis["recommendations"]:
                lines.append(f"  • {rec}")
            lines.append("")

        # Best times
        if analysis["best_times"]:
            lines.append("⏰ Best Fishing Times")
            for time in analysis["best_times"]:
                lines.append(f"  • {time}")
            lines.append("")

        # Warnings
        if analysis["warnings"]:
            lines.append("⚠️ Warnings")
            for warning in analysis["warnings"]:
                if "DANGER" in warning:
                    lines.append(f"  • *** {warning} ***")
                else:
                    lines.append(f"  • {warning}")
            lines.append("")

        # Update time
        timestamp = water_data.get("timestamp")
        if timestamp:
            if isinstance(timestamp, str):
                update_time = timestamp
            else:
                update_time = timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
            lines.append(f"Last updated: {update_time}")

        return "\n".join(lines)

    def get_rating_color(self, rating: str) -> str:
        """Get color for rating display."""
        colors = {
            "excellent": "bright_green",
            "optimal": "bright_green",
            "good": "green",
            "fair": "yellow",
            "poor": "red",
            "unfishable": "bright_red",
            "unknown": "dim",
            "calm": "bright_green",
            "light": "green",
            "moderate": "yellow",
            "strong": "red"
        }
        return colors.get(rating, "white")

    def format_flow(self, cfs: Optional[float]) -> str:
        """Format flow rate for display."""
        if cfs is None:
            return "N/A"
        return f"{cfs:,.0f} cfs"

    def format_temp(self, temp_c: Optional[float]) -> str:
        """Format temperature for display."""
        if temp_c is not None:
            temp_f = temp_c * 9/5 + 32
            return f"{temp_c:.1f}°C / {temp_f:.1f}°F"
        return "N/A"

    def action_refresh(self) -> None:
        """Refresh conditions."""
        self.usgs.cache.clear()
        self.noaa.cache.clear()
        self.load_conditions()

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.exit()


class RiverDetailScreen(Screen):
    """Screen for showing detailed river information."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, river_name: str):
        super().__init__()
        self.river_name = river_name
        self.usgs = USGSFetcher()

    def compose(self) -> ComposeResult:
        river_display = self.river_name.replace("_", " ").title()
        yield Container(
            Static(f"📍 {river_display} - Monitoring Stations\n"),
            ScrollableContainer(
                Static("", id="detail-content"),
                id="detail-container"
            ),
            Static("Press ESC to go back"),
            id="river-detail"
        )

    def on_mount(self) -> None:
        """Load details when screen mounts."""
        self.load_details()

    def load_details(self) -> None:
        """Load river station details."""
        content = self.query_one("#detail-content", Static)
        stations = self.usgs.get_river_stations(self.river_name)

        lines = []
        lines.append(f"[bold]Available Monitoring Stations ({len(stations)} total)[/bold]\n")

        for station_id, description in stations:
            lines.append(f"[cyan]Station ID:[/cyan] {station_id}")
            lines.append(f"[cyan]Location:[/cyan] {description}")

            # Check current status
            status = self.usgs.check_station_status(station_id)
            if status["has_data"]:
                lines.append(f"[green]Status: Active[/green]")
                if status["flow_cfs"] is not None:
                    lines.append(f"Current Flow: {status['flow_cfs']:.0f} cfs")
            else:
                lines.append("[red]Status: No recent data[/red]")
            lines.append("")

        content.update("\n".join(lines))

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.exit()


class SummaryScreen(Screen):
    """Screen for showing summary of all rivers."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self):
        super().__init__()
        self.usgs = USGSFetcher(cache_ttl=900)
        self.analyzer = FishingAnalyzer()

    def compose(self) -> ComposeResult:
        yield Container(
            Static("🎣 Sierra Nevada Rivers Summary\n"),
            ScrollableContainer(
                DataTable(id="summary-table"),
                id="summary-container"
            ),
            Static("Loading summary data...", id="summary-status"),
            Static("Press R to refresh, ESC to go back"),
            id="summary-screen"
        )

    def on_mount(self) -> None:
        """Load summary when screen mounts."""
        self.set_timer(0.1, self.load_summary)

    async def load_summary(self) -> None:
        """Load river summary data."""
        table = self.query_one("#summary-table", DataTable)
        status = self.query_one("#summary-status", Static)

        # Set up table columns
        table.add_column("River", width=20)
        table.add_column("Flow (cfs)", width=12)
        table.add_column("Rating", width=12)
        table.add_column("Score", width=8)

        results = []

        # Fetch data for all rivers
        for river_name in sorted(self.usgs.SIERRA_NEVADA_STATIONS.keys()):
            stations = self.usgs.get_river_stations(river_name)
            if stations:
                # Use first station as default
                water_data = self.usgs.get_site_data(stations[0][0])
                if water_data:
                    analysis = self.analyzer.analyze_conditions(water_data, None)
                    results.append({
                        "river": river_name.replace("_", " ").title(),
                        "flow": water_data.get("flow_cfs"),
                        "rating": analysis["overall_rating"],
                        "score": analysis["score"]
                    })

        # Sort by score
        results.sort(key=lambda x: x["score"], reverse=True)

        # Add rows to table
        for result in results:
            rating = result["rating"]
            color_map = {
                "excellent": "bright_green",
                "good": "green",
                "fair": "yellow",
                "poor": "red",
                "unfishable": "bright_red"
            }
            rating_color = color_map.get(rating, "white")

            flow_str = f"{result['flow']:,.0f}" if result['flow'] else "N/A"

            table.add_row(
                result["river"],
                flow_str,
                f"[{rating_color}]{rating}[/{rating_color}]",
                f"{result['score']}/100"
            )

        status.update(f"[dim]Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/dim]")

    def action_refresh(self) -> None:
        """Refresh summary."""
        table = self.query_one("#summary-table", DataTable)
        table.clear()
        self.usgs.cache.clear()
        self.load_summary()

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.exit()


class AboutScreen(Screen):
    """About screen."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Container(
            Static("🎣 About RiverIntel\n"),
            ScrollableContainer(
                Markdown("""
# RiverIntel - Sierra Nevada Fishing Planner

Get real-time fishing conditions for Sierra Nevada rivers using public USGS and NOAA data.

## Features

- Real-time water flow data from USGS monitoring stations
- Weather forecasts from NOAA
- Fishing condition analysis based on flow, temperature, and weather
- Multiple monitoring stations per river
- No API keys required - uses public data sources

## Data Sources

- USGS: Water flow, temperature, and gauge height
- NOAA: Weather forecasts and conditions

## Rivers Covered

- American River
- Carson River
- Feather River
- Kern River
- Merced River
- Sacramento River
- San Joaquin River
- Stanislaus River
- Truckee River
- Tuolumne River
- Walker River
- Yuba River

## Usage Tips

- Check conditions before heading out
- Early morning and late evening are typically best
- Pay attention to flow warnings for safety
- Clear water requires stealthy approach
- Murky water benefits from brighter lures

---

Stay safe and practice catch & release when appropriate
                """),
                id="about-content"
            ),
            Static("Press ESC to go back"),
            id="about-screen"
        )

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.exit()


class RiverIntelApp(App):
    """Main TUI application."""

    def on_mount(self) -> None:
        """Initialize the app."""
        self.title = "RiverIntel"
        self.sub_title = "Sierra Nevada Fishing Planner"
        self.push_screen(MainMenu())


def run_tui():
    """Run the TUI application."""
    app = RiverIntelApp()
    app.run()