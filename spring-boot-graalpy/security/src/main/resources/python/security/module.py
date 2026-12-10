"""security: no routes of its own; it replaces core's open RoutePolicy with JwtRoutePolicy."""
from core import RoutePolicy
from security.policy import JwtRoutePolicy

DEPENDS = ("core",)


def configure(container):
    container.bind(RoutePolicy, JwtRoutePolicy)
