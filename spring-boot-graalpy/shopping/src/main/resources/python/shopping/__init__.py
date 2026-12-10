"""Shopping: a product catalog (items) and per-owner baskets (basket).

Each subdomain has the same layered layout (models/, repositories/, services/, controllers/, and ports/
when it needs something from outside the module) and its own wiring.py; module.py only combines them.
Subdomains of one module may use each other's services directly; other modules are reached through ports.
"""
