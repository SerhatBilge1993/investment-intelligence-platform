"""The platform is decision support only: no route may place orders, trade or log in to a broker.

See the non-negotiables in CLAUDE.md. The check looks at the words in every route path, so a
route such as `/api/v1/orders` or `/api/v1/place-trade` fails the build.
"""

import re

from fastapi import FastAPI
from fastapi.routing import APIRoute

from iip.api.app import create_app

FORBIDDEN_WORDS = frozenset(
    {
        "bankid",
        "broker",
        "brokers",
        "execute",
        "execution",
        "order",
        "orders",
        "trade",
        "trades",
        "trading",
    }
)


def trading_routes(app: FastAPI) -> list[str]:
    """Return the API routes whose path contains a word that belongs to trading or broker access."""
    offenders = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        words = set(re.split(r"[^a-z]+", route.path.lower())) - {""}
        if words & FORBIDDEN_WORDS:
            offenders.append(f"{','.join(sorted(route.methods or ()))} {route.path}")
    return offenders


def test_the_api_has_no_trading_routes() -> None:
    assert trading_routes(create_app()) == []


def test_the_check_catches_trading_routes() -> None:
    app = FastAPI()

    @app.post("/api/v1/orders")
    def place_order() -> None:
        """A route the platform must never have."""

    @app.post("/api/v1/broker-login")
    def broker_login() -> None:
        """A route the platform must never have."""

    @app.get("/api/v1/watchlist/reorder")
    def reorder_watchlist() -> None:
        """Contains "order" inside a longer word, which is allowed."""

    assert trading_routes(app) == ["POST /api/v1/orders", "POST /api/v1/broker-login"]
