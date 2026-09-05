"""
FINOVA Design System — Theme-Aware Obsidian Glassmorphic Dark Theme
Curated tokens, typography, glassmorphism, micro-animations, and UI components.
"""
from __future__ import annotations

from src.dashboard.theme_config import get_current_theme, generate_css

FINOVA_CSS = generate_css(get_current_theme())

