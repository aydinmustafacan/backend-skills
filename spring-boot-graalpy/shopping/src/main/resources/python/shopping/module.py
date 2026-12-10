"""The shopping module = its subdomains. Add a subdomain by creating shopping/<name>/ with the same layout
and a wiring.py, then listing it in SUBDOMAINS."""
from shopping.basket import wiring as basket
from shopping.items import wiring as items

DEPENDS = ("core", "security")

SUBDOMAINS = (items, basket)


def configure(container):
    for subdomain in SUBDOMAINS:
        subdomain.configure(container)


CONTROLLERS = tuple(c for s in SUBDOMAINS for c in s.CONTROLLERS)
INDEXES = tuple(i for s in SUBDOMAINS for i in s.INDEXES)
WARMUP = tuple(w for s in SUBDOMAINS for w in s.WARMUP)
