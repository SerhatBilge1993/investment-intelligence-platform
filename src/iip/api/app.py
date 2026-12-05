"""FastAPI application for the Investment Intelligence Platform.

The API is decision support only. It has no endpoints for orders, trading or
broker logins, and `tests/test_no_trading_routes.py` keeps it that way.
"""

from fastapi import FastAPI

from iip import __version__

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    """Build the application with its routes."""
    app = FastAPI(
        title="Investment Intelligence Platform",
        version=__version__,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )

    @app.get(f"{API_PREFIX}/health", tags=["operations"])
    def health() -> dict[str, str]:
        """Liveness: the process is running."""
        return {"status": "ok"}

    @app.get(f"{API_PREFIX}/ready", tags=["operations"])
    def ready() -> dict[str, str]:
        """Readiness: the API can serve requests. Database checks are added with the database."""
        return {"status": "ok"}

    return app


app = create_app()
