"""A „mai nap” egyetlen forrása.

A program minden része innen kérdezi le a mai dátumot, így a tesztek egy helyen
rögzíthetik (a határidőktől függő elvárt eredmények ne változzanak a naptárral).
"""
from datetime import date


def ma() -> date:
    """A mai dátum."""
    return date.today()
