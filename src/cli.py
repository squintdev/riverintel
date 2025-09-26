"""Command-line interface for RiverIntel."""

import click
import json
import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich import box
from typing import Optional, List, Tuple
from datetime import datetime

from .usgs_fetcher import USGSFetcher
from .noaa_fetcher import NOAAFetcher
from .analyzer import FishingAnalyzer

console = Console()


def format_flow(cfs: Optional[float]) -> str:
    """Format flow rate for display."""
    if cfs is None:
        return "N/A"
    return f"{cfs:,.0f} cfs"


def format_temp(temp_c: Optional[float], temp_f: Optional[float] = None) -> str:
    """Format temperature for display."""
    if temp_c is not None:
        temp_f = temp_c * 9/5 + 32
        return f"{temp_c:.1f}°C / {temp_f:.1f}°F"
    elif temp_f is not None:
        return f"{temp_f:.0f}°F"
    return "N/A"


def get_rating_color(rating: str) -> str:
    """Get color for rating display."""
    colors = {
        "excellent": "bright_green",
        "optimal": "bright_green",
        "good": "green",
        "fair": "yellow",
        "poor": "red",
        "unfishable": "bright_red",
        "unknown": "dim"
    }
    return colors.get(rating, "white")


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """RiverIntel - Sierra-Nevada Fishing Planner

    Get real-time fishing conditions for Sierra Nevada rivers using
    public USGS and NOAA data. No API keys required!

    Run without arguments to launch the interactive TUI interface.
    """
    if ctx.invoked_subcommand is None:
        # No command provided - launch TUI
        try:
            from .tui import run_tui
            run_tui()
        except ImportError as e:
            console.print(f"[red]Error: Could not load TUI interface: {e}[/red]")
            console.print("[yellow]Try running with specific commands like 'riverintel list' or 'riverintel check <river>'[/yellow]")
        except Exception as e:
            console.print(f"[red]Error launching TUI: {e}[/red]")
            console.print("[yellow]Try running with specific commands like 'riverintel list' or 'riverintel check <river>'[/yellow]")


@cli.command()
@click.argument('river_name')
@click.option('--json-output', is_flag=True, help='Output as JSON')
@click.option('--no-cache', is_flag=True, help='Skip cache and fetch fresh data')
@click.option('--station', help='Specific station ID to use (skips selection menu)')
def check(river_name: str, json_output: bool, no_cache: bool, station: Optional[str]):
    """Check fishing conditions for a specific river.

    RIVER_NAME: Name of the river (e.g., truckee_river, carson_river)

    Basin-organized rivers:

    TRUCKEE BASIN:
    - truckee_river, little_truckee_river, prosser_creek, martis_creek

    LAKE TAHOE:
    - upper_truckee_river, blackwood_creek, ward_creek, general_creek

    CARSON BASIN:
    - carson_river, carson_river_west_fork, carson_river_east_fork, clear_creek

    WALKER BASIN:
    - west_walker_river, east_walker_river, bridgeport_reservoir

    NORTHERN BASINS:
    - susan_river

    SIERRA WEST-SLOPE:
    - american_river, american_river_south_fork

    Use 'riverintel list' to see all available rivers and stations.
    """
    # Initialize fetchers
    cache_ttl = 0 if no_cache else 900
    usgs = USGSFetcher(cache_ttl=cache_ttl)
    noaa = NOAAFetcher(cache_ttl=cache_ttl)
    analyzer = FishingAnalyzer()

    # Get available stations for this river
    stations = usgs.get_river_stations(river_name)
    if not stations:
        console.print(f"[red]Error: Unknown river '{river_name}'[/red]")
        console.print("Use 'riverintel list' to see available rivers")
        return

    # Select station
    selected_station = None
    if station:
        # User provided specific station ID
        selected_station = station
    elif len(stations) > 1:
        # Multiple stations available - show selection menu
        selected_station = select_station(river_name, stations, usgs)
        if not selected_station:
            console.print("[yellow]Station selection cancelled[/yellow]")
            return
    else:
        # Only one station available
        selected_station = stations[0][0]

    # Fetch water data
    with console.status(f"Fetching water data for {river_name}..."):
        water_data = usgs.get_site_data(selected_station)

        if not water_data:
            console.print(f"[red]Error: Could not fetch data for station {selected_station}[/red]")
            return

        # Fetch weather data if we have coordinates
        weather_data = None
        if water_data.get("latitude") and water_data.get("longitude"):
            weather_data = noaa.get_forecast(
                water_data["latitude"],
                water_data["longitude"]
            )

    # Analyze conditions
    analysis = analyzer.analyze_conditions(water_data, weather_data)

    if json_output:
        # Output as JSON
        output = {
            "river": river_name,
            "station_id": selected_station,
            "water_data": water_data,
            "weather_data": weather_data,
            "analysis": analysis
        }
        console.print(json.dumps(output, indent=2, default=str))
    else:
        # Display formatted output
        display_conditions(river_name, water_data, weather_data, analysis)


def display_conditions(river_name: str, water_data: dict, weather_data: dict, analysis: dict):
    """Display fishing conditions in a formatted table."""
    
    # Header
    console.print()
    rating = analysis["overall_rating"]
    score = analysis["score"]
    color = get_rating_color(rating)
    
    title = f"🎣 Fishing Conditions: {river_name.replace('_', ' ').title()}"
    console.print(Panel(
        f"[{color} bold]{rating.upper()}[/{color} bold] - Score: {score}/100",
        title=title,
        border_style=color
    ))
    
    # Water conditions table
    water_table = Table(title="💧 Water Conditions", box=box.ROUNDED)
    water_table.add_column("Metric", style="cyan")
    water_table.add_column("Value", style="white")
    water_table.add_column("Rating", style="white")
    
    water_cond = analysis["water_conditions"]
    water_table.add_row(
        "Flow Rate",
        format_flow(water_cond.get("flow_cfs")),
        f"[{get_rating_color(water_cond.get('flow_rating'))}]{water_cond.get('flow_rating', 'N/A')}[/]"
    )
    water_table.add_row(
        "Water Temp",
        format_temp(water_cond.get("temperature_c")),
        f"[{get_rating_color(water_cond.get('temperature_rating'))}]{water_cond.get('temperature_rating', 'N/A')}[/]"
    )
    water_table.add_row(
        "Clarity",
        water_cond.get("clarity", "N/A"),
        ""
    )
    water_table.add_row(
        "Location",
        water_data.get("site_name", "N/A"),
        ""
    )
    
    # Weather conditions table
    weather_table = Table(title="☁️ Weather Conditions", box=box.ROUNDED)
    weather_table.add_column("Metric", style="cyan")
    weather_table.add_column("Value", style="white")
    weather_table.add_column("Rating", style="white")
    
    if weather_data:
        weather_cond = analysis["weather_conditions"]
        weather_table.add_row(
            "Air Temp",
            format_temp(None, weather_cond.get("temperature_f")),
            f"[{get_rating_color(weather_cond.get('temperature_rating'))}]{weather_cond.get('temperature_rating', 'N/A')}[/]"
        )
        weather_table.add_row(
            "Wind",
            weather_cond.get("wind_speed", "N/A"),
            f"[{get_rating_color(weather_cond.get('wind_rating'))}]{weather_cond.get('wind_rating', 'N/A')}[/]"
        )
        weather_table.add_row(
            "Precipitation",
            f"{weather_cond.get('precipitation', 0)}%",
            ""
        )
        weather_table.add_row(
            "Conditions",
            weather_cond.get("conditions", "N/A"),
            ""
        )
    else:
        weather_table.add_row("Status", "Weather data unavailable", "")
    
    # Display tables side by side
    console.print(Columns([water_table, weather_table], padding=1))
    
    # Recommendations
    if analysis["recommendations"]:
        console.print("\n📋 [bold cyan]Recommendations:[/bold cyan]")
        for rec in analysis["recommendations"]:
            console.print(f"  • {rec}")
    
    # Best times
    if analysis["best_times"]:
        console.print("\n⏰ [bold cyan]Best Fishing Times:[/bold cyan]")
        for time in analysis["best_times"]:
            console.print(f"  • {time}")
    
    # Warnings
    if analysis["warnings"]:
        console.print("\n⚠️  [bold red]Warnings:[/bold red]")
        for warning in analysis["warnings"]:
            if "DANGER" in warning:
                console.print(f"  • [bold red]{warning}[/bold red]")
            else:
                console.print(f"  • [yellow]{warning}[/yellow]")
    
    # Footer
    timestamp = water_data.get("timestamp")
    if timestamp:
        if isinstance(timestamp, str):
            update_time = timestamp
        else:
            update_time = timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        console.print(f"\n[dim]Last updated: {update_time}[/dim]")


@cli.command()
@click.option('--detailed', is_flag=True, help='Show all stations for each river')
@click.option('--flat', is_flag=True, help='Show flat list instead of grouped by basin')
def list(detailed: bool, flat: bool):
    """List all available Sierra Nevada rivers organized by basin/watershed."""
    usgs = USGSFetcher()

    if not flat:
        # Group rivers by basin in table format
        basins = {
            "TRUCKEE RIVER BASIN": [
                "truckee_river", "little_truckee_river", "prosser_creek", "martis_creek",
                "sagehen_creek", "donner_creek", "steamboat_creek", "galena_creek",
                "whites_creek", "hunter_creek"
            ],
            "LAKE TAHOE TRIBUTARIES": [
                "upper_truckee_river", "trout_creek", "blackwood_creek", "ward_creek",
                "general_creek", "logan_house_creek"
            ],
            "CARSON RIVER BASIN": [
                "carson_river_west_fork", "carson_river_east_fork", "carson_river",
                "clear_creek"
            ],
            "WALKER RIVER BASIN": [
                "west_walker_river", "east_walker_river",
                "bridgeport_reservoir", "buckeye_creek", "robinson_creek"
            ],
            "SUSAN RIVER & NORTHERN BASINS": [
                "susan_river", "willow_creek", "honey_lake_tributaries"
            ],
            "SIERRA WEST-SLOPE": [
                "american_river", "american_river_south_fork", "american_river_middle_fork"
            ],
            "UPPER OWENS / CROWLEY-LONG VALLEY": [
                "owens_river_upper", "hot_creek", "rock_creek", "bishop_creek"
            ],
            "LOWER OWENS / OWENS VALLEY": [
                "big_pine_creek", "independence_creek"
            ],
            "LEGACY RIVERS": [
                "feather_river", "kern_river", "merced_river", "sacramento_river",
                "san_joaquin_river", "stanislaus_river", "tuolumne_river", "yuba_river"
            ]
        }

        for basin_name, river_list in basins.items():
            console.print(f"\n[bold cyan]🏔️ {basin_name}[/bold cyan]")

            # Create table for this basin
            table = Table(box=box.ROUNDED, show_header=True, header_style="bold blue")
            table.add_column("River/Stream Name", style="cyan", width=35)
            table.add_column("Command", style="green", width=25)
            table.add_column("Stations", style="dim", justify="center", width=8)
            if detailed:
                table.add_column("Station Details", style="white", width=50)

            for river_name in river_list:
                if river_name in usgs.SIERRA_NEVADA_STATIONS:
                    stations = usgs.get_river_stations(river_name)
                    display_name = river_name.replace("_", " ").title()
                    station_count = str(len(stations))

                    if detailed:
                        # Show station details
                        station_details = "\n".join([f"[{station_id}] {desc}" for station_id, desc in stations[:3]])
                        if len(stations) > 3:
                            station_details += f"\n... and {len(stations) - 3} more"
                        table.add_row(display_name, river_name, station_count, station_details)
                    else:
                        table.add_row(display_name, river_name, station_count)

            console.print(table)

        console.print("\n[dim]Usage: riverintel check <command_name>[/dim]")
        console.print("[dim]       riverintel list --detailed   (show station details)[/dim]")

    elif flat:
        if detailed:
            # Show detailed flat view with all stations
            for river_name in sorted(usgs.SIERRA_NEVADA_STATIONS.keys()):
                stations = usgs.get_river_stations(river_name)
                display_name = river_name.replace("_", " ").title()

                console.print(f"\n[bold cyan]{display_name}[/bold cyan]")
                console.print(f"  Command: [green]{river_name}[/green]")

                if stations:
                    for station_id, description in stations:
                        console.print(f"    • [{station_id}] {description}")
                else:
                    console.print("    [yellow]No stations configured[/yellow]")

            console.print("\n[dim]Usage: riverintel check <command_name>[/dim]")
        else:
            # Simple table view (flat)
            table = Table(title="🏔️ Available Sierra Nevada Rivers", box=box.ROUNDED)
            table.add_column("River Name", style="cyan")
            table.add_column("Command Name", style="green")
            table.add_column("Stations", style="dim", justify="center")

            for river_name in sorted(usgs.SIERRA_NEVADA_STATIONS.keys()):
                stations = usgs.get_river_stations(river_name)
                display_name = river_name.replace("_", " ").title()
                station_count = str(len(stations))
                table.add_row(display_name, river_name, station_count)

            console.print(table)
            console.print("\n[dim]Usage: riverintel check <command_name>[/dim]")
            console.print("[dim]       riverintel list --detailed --flat   (to see all stations)[/dim]")
            console.print("[dim]       riverintel list                      (group by watershed)[/dim]")


@cli.command()
@click.option('--json-output', is_flag=True, help='Output as JSON')
def summary():
    """Get a summary of all Sierra Nevada river conditions."""
    usgs = USGSFetcher()
    analyzer = FishingAnalyzer()
    
    results = []
    
    with console.status("Fetching data for all rivers..."):
        for river_name in sorted(usgs.SIERRA_NEVADA_SITES.keys()):
            water_data = usgs.get_river_data(river_name)
            if water_data:
                analysis = analyzer.analyze_conditions(water_data, None)
                results.append({
                    "river": river_name,
                    "flow": water_data.get("flow_cfs"),
                    "rating": analysis["overall_rating"],
                    "score": analysis["score"]
                })
    
    if json_output:
        console.print(json.dumps(results, indent=2))
    else:
        # Display summary table
        table = Table(title="🎣 Sierra Nevada Rivers Summary", box=box.ROUNDED)
        table.add_column("River", style="cyan")
        table.add_column("Flow (cfs)", justify="right")
        table.add_column("Rating", justify="center")
        table.add_column("Score", justify="right")
        
        # Sort by score
        results.sort(key=lambda x: x["score"], reverse=True)
        
        for result in results:
            rating = result["rating"]
            color = get_rating_color(rating)
            table.add_row(
                result["river"].replace("_", " ").title(),
                format_flow(result["flow"]),
                f"[{color}]{rating}[/{color}]",
                f"{result['score']}/100"
            )
        
        console.print(table)
        console.print(f"\n[dim]Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/dim]")


def select_station(river_name: str, stations: List[Tuple[str, str]], usgs: 'USGSFetcher') -> Optional[str]:
    """Interactive station selection menu.

    Args:
        river_name: Name of the river
        stations: List of (station_id, description) tuples
        usgs: USGS fetcher instance for checking station status

    Returns:
        Selected station ID or None if cancelled
    """
    # Build choices with real-time status
    choices = []

    console.print(f"\n🏔️  [bold cyan]Select monitoring station for {river_name.replace('_', ' ').title()}:[/bold cyan]\n")

    with console.status("Checking station status..."):
        for station_id, description in stations:
            status = usgs.check_station_status(station_id)

            # Format the choice label
            if status["has_data"]:
                flow = f"{status['flow_cfs']:.0f} cfs" if status['flow_cfs'] else "N/A"
                label = f"{description:<40} [Flow: {flow}]"
                choices.append(questionary.Choice(title=label, value=station_id))
            else:
                label = f"{description:<40} [No data available]"
                choices.append(questionary.Choice(title=label, value=station_id, disabled="No data"))

    # Check if any choices are available (not all disabled)
    available_choices = [choice for choice in choices if not hasattr(choice, 'disabled') or not choice.disabled]

    if not available_choices:
        console.print("[red]No stations with current data available for this river.[/red]")
        console.print("[yellow]All monitoring stations appear to be offline or not reporting data.[/yellow]")
        return None

    # Use questionary to create interactive menu
    try:
        selected = questionary.select(
            "Use arrow keys to navigate, Enter to select:",
            choices=choices,
            style=questionary.Style([
                ('question', 'fg:#5F819D bold'),
                ('pointer', 'fg:#FF9D00 bold'),
                ('highlighted', 'fg:#FF9D00 bold'),
                ('selected', 'fg:#5F819D'),
                ('separator', 'fg:#6C6C6C'),
                ('instruction', 'fg:#6C6C6C'),
                ('text', ''),
                ('disabled', 'fg:#858585 italic'),
            ])
        ).ask()

        return selected

    except (KeyboardInterrupt, EOFError):
        return None
    except Exception as e:
        console.print(f"[red]Error with station selection menu: {e}[/red]")
        console.print("[yellow]Try specifying a station with --station <station_id>[/yellow]")
        return None


@cli.command()
@click.argument('latitude', type=float)
@click.argument('longitude', type=float)
@click.option('--json-output', is_flag=True, help='Output as JSON')
def weather(latitude: float, longitude: float, json_output: bool):
    """Get weather forecast for specific coordinates.
    
    LATITUDE: Location latitude
    LONGITUDE: Location longitude
    """
    noaa = NOAAFetcher()
    
    with console.status(f"Fetching weather for {latitude}, {longitude}..."):
        forecast = noaa.get_forecast(latitude, longitude)
    
    if not forecast:
        console.print("[red]Error: Could not fetch weather data[/red]")
        return
    
    if json_output:
        console.print(json.dumps(forecast, indent=2))
    else:
        # Display weather
        current = forecast.get("current", {})
        console.print(Panel(
            f"[bold]{current.get('short_forecast', 'N/A')}[/bold]\n"
            f"Temperature: {current.get('temperature', 'N/A')}°{current.get('temperature_unit', 'F')}\n"
            f"Wind: {current.get('wind_speed', 'N/A')} {current.get('wind_direction', '')}\n"
            f"Precipitation: {current.get('precipitation_chance', 0)}%",
            title=f"📍 Weather at {latitude:.4f}, {longitude:.4f}",
            box=box.ROUNDED
        ))
        
        if forecast.get("48h_summary"):
            summary = forecast["48h_summary"]
            console.print(f"\n48-Hour Summary:")
            console.print(f"  Temperature: {summary['min_temp']}°-{summary['max_temp']}°{summary['temp_unit']}")
            console.print(f"  Conditions: {', '.join(summary['conditions'][:3])}")


if __name__ == "__main__":
    cli()