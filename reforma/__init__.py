"""Calculadora da Reforma — assistente da Reforma Tributária (CBS, IBS e IS) para contadores."""
import os
import sys

__version__ = "1.0.1"
APP_NAME = "Calculadora da Reforma"
APP_ID = "Calculadora da Reforma"
AUTHOR = "Lohan Lilson S. Lopes"
EMAIL = "lohanlilson@gmail.com"
COPYRIGHT = f"© 2026 {AUTHOR}"
UPDATE_REPO = "lohanlilson/calculadora-da-reforma"


def resource(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)


def pasta_programa():
    """Pasta onde estão o executável (ou a raiz do projeto, em desenvolvimento)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pasta_motores():
    return os.environ.get("REFORMA_MOTORES") or os.path.join(pasta_programa(), "motores")


def pasta_dados(*partes):
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~/.local/share")
    p = os.path.join(base, APP_NAME, *partes)
    os.makedirs(p, exist_ok=True)
    return p
