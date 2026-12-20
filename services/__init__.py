"""Isolated Microservices Fleet for AEGIS City.

Each functional domain runs as its own independent backend process & container
so a failure or crash in ONE backend (e.g., search-service) stays isolated and
never brings down login/auth-service, simulator, guard, investigator, or resilience.
"""
