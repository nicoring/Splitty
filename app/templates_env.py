import os

from fastapi.templating import Jinja2Templates

from app.money import currency_symbol

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

templates = Jinja2Templates(directory=TEMPLATES_DIR)
templates.env.filters["currency_symbol"] = currency_symbol
