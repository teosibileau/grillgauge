import asyncio

import click
from textual_serve.server import Server

from .dashboard.app import run_dashboard
from .dashboard.config import DashboardConfig
from .server import serve_server

HOST_DEFAULT = "127.0.0.1"


@click.group()
def main():
    """GrillGauge CLI tool for BLE meat probe monitoring."""


@main.command()
@click.option(
    "--host",
    default=HOST_DEFAULT,
    help="Web server host (127.0.0.1 for localhost, 0.0.0.0 for network access).",
)
@click.option("--port", default=8000, type=int, help="HTTP server port.")
def serve(host: str, port: int):
    """Start Prometheus metrics server with automatic device discovery."""
    asyncio.run(serve_server(host=host, port=port))


@main.command()
@click.option(
    "--prometheus-url",
    envvar="PROMETHEUS_URL",
    help="Prometheus API URL (auto-detected if not specified).",
)
def dashboard(prometheus_url: str | None):
    """Launch interactive temperature monitoring dashboard.

    The dashboard displays:
    - Live weather data (auto-location)
    - Service resource usage (grillgauge, prometheus)
    - Meat temperature sparkline (0-300°C fixed Y-axis)
    - Grill temperature sparkline (0-300°C fixed Y-axis)

    Keyboard shortcuts:
    - q: Quit
    - r: Manual refresh
    - ctrl+c: Quit

    Configuration is auto-detected based on hostname:
    - Running on Pi: Uses localhost:9090
    - Running remotely: Uses grillgauge:9090

    Override with --prometheus-url or PROMETHEUS_URL environment variable.
    """
    # Create config with optional override
    if prometheus_url:
        # Parse base URL from full API URL if needed
        base_url = prometheus_url.replace("/api/v1/query", "")
        config = DashboardConfig.auto_detect()
        config.prometheus_url = base_url
    else:
        config = DashboardConfig.auto_detect()

    # Run the dashboard
    run_dashboard(config=config)


@main.command()
@click.option(
    "--host",
    default=HOST_DEFAULT,
    help="Web server host (127.0.0.1 for localhost, 0.0.0.0 for network access).",
)
@click.option("--port", default=8001, type=int, help="Web server port.")
@click.option(
    "--public-url",
    default=None,
    help="Public URL for dashboard (auto-detected if not specified).",
)
@click.option("--title", default="GrillGauge Dashboard", help="Browser tab title.")
def serve_dashboard(host: str, port: int, public_url: str | None, title: str):
    """Serve dashboard via web browser using textual-serve.

    Launches the GrillGauge dashboard in a web browser at http://{host}:{port}
    with identical functionality to the terminal version.
    """
    d = {
        "command": "grillgauge dashboard",
        "host": host,
        "port": port,
        "title": title,
    }
    if public_url:
        d["public_url"] = public_url

    server = Server(**d)
    server.serve()


if __name__ == "__main__":
    main()
