"""Streamlit page renderers for Andaaz Se."""

from ui.pages.analyze import render_analyze_page
from ui.pages.cookbook import render_cookbook_page
from ui.pages.home import render_home_page
from ui.pages.recipe_view import render_recipe_view_page
from ui.pages.system_status import render_system_status_page

__all__ = [
    "render_analyze_page",
    "render_cookbook_page",
    "render_home_page",
    "render_recipe_view_page",
    "render_system_status_page",
]
