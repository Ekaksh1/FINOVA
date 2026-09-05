"""
FINOVA Theme Configuration System
Supports dynamic theme switching for the dashboard.
"""
from __future__ import annotations

import os
from typing import Dict, Any


THEME_NAME = os.getenv("FINOVA_THEME", "Obsidian")

THEMES: Dict[str, Dict[str, Any]] = {
    "Obsidian": {
        "name": "Obsidian",
        "bg_canvas": "#060911",
        "bg_surface_1": "#0b1120",
        "bg_surface_2": "#111a2e",
        "bg_surface_3": "#18233d",
        "bg_card": "rgba(13, 21, 39, 0.75)",
        "bg_card_hover": "rgba(20, 31, 56, 0.85)",
        "bg_glass": "rgba(255, 255, 255, 0.03)",
        "border_subtle": "rgba(255, 255, 255, 0.07)",
        "border_glass": "rgba(255, 255, 255, 0.12)",
        "border_glow_indigo": "rgba(99, 102, 241, 0.4)",
        "border_glow_cyan": "rgba(6, 182, 212, 0.4)",
        "border_glow_emerald": "rgba(16, 185, 129, 0.4)",
        "border_glow_rose": "rgba(244, 63, 94, 0.4)",
        "text_primary": "#f8fafc",
        "text_secondary": "#94a3b8",
        "text_muted": "#64748b",
        "text_highlight": "#38bdf8",
        "accent_indigo": "#6366f1",
        "accent_cyan": "#06b6d4",
        "accent_emerald": "#10b981",
        "accent_amber": "#f59e0b",
        "accent_rose": "#f43f5e",
        "accent_purple": "#a855f7",
        "gradient_hero": "linear-gradient(135deg, #6366f1 0%, #06b6d4 50%, #10b981 100%)",
        "gradient_brand": "linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #ec4899 100%)",
        "gradient_emerald": "linear-gradient(135deg, #10b981 0%, #059669 100%)",
        "gradient_rose": "linear-gradient(135deg, #f43f5e 0%, #e11d48 100%)",
        "gradient_card": "linear-gradient(180deg, rgba(255, 255, 255, 0.04) 0%, rgba(255, 255, 255, 0.01) 100%)",
        "shadow_soft": "0 4px 20px -2px rgba(0, 0, 0, 0.5)",
        "shadow_glow": "0 0 25px rgba(99, 102, 241, 0.18)",
        "shadow_glow_emerald": "0 0 25px rgba(16, 185, 129, 0.2)",
        "shadow_glow_rose": "0 0 25px rgba(244, 63, 94, 0.2)",
        "plotly_template": "plotly_dark",
        "sidebar_bg": "linear-gradient(180deg, #070d1a 0%, #0c1427 100%)",
    },
    "Midnight": {
        "name": "Midnight",
        "bg_canvas": "#020617",
        "bg_surface_1": "#0f172a",
        "bg_surface_2": "#1e293b",
        "bg_surface_3": "#334155",
        "bg_card": "rgba(15, 23, 42, 0.8)",
        "bg_card_hover": "rgba(30, 41, 59, 0.9)",
        "bg_glass": "rgba(255, 255, 255, 0.02)",
        "border_subtle": "rgba(255, 255, 255, 0.06)",
        "border_glass": "rgba(255, 255, 255, 0.1)",
        "border_glow_indigo": "rgba(99, 102, 241, 0.5)",
        "border_glow_cyan": "rgba(6, 182, 212, 0.5)",
        "border_glow_emerald": "rgba(16, 185, 129, 0.5)",
        "border_glow_rose": "rgba(244, 63, 94, 0.5)",
        "text_primary": "#f1f5f9",
        "text_secondary": "#cbd5e1",
        "text_muted": "#64748b",
        "text_highlight": "#38bdf8",
        "accent_indigo": "#818cf8",
        "accent_cyan": "#22d3ee",
        "accent_emerald": "#34d399",
        "accent_amber": "#fbbf24",
        "accent_rose": "#fb7185",
        "accent_purple": "#c084fc",
        "gradient_hero": "linear-gradient(135deg, #818cf8 0%, #22d3ee 50%, #34d399 100%)",
        "gradient_brand": "linear-gradient(135deg, #818cf8 0%, #c084fc 50%, #f472b6 100%)",
        "gradient_emerald": "linear-gradient(135deg, #34d399 0%, #10b981 100%)",
        "gradient_rose": "linear-gradient(135deg, #fb7185 0%, #f43f5e 100%)",
        "gradient_card": "linear-gradient(180deg, rgba(255, 255, 255, 0.03) 0%, rgba(255, 255, 255, 0.01) 100%)",
        "shadow_soft": "0 4px 20px -2px rgba(0, 0, 0, 0.6)",
        "shadow_glow": "0 0 25px rgba(129, 140, 248, 0.2)",
        "shadow_glow_emerald": "0 0 25px rgba(52, 211, 153, 0.25)",
        "shadow_glow_rose": "0 0 25px rgba(251, 113, 133, 0.25)",
        "plotly_template": "plotly_dark",
        "sidebar_bg": "linear-gradient(180deg, #020617 0%, #0f172a 100%)",
    },
    "Light": {
        "name": "Light",
        "bg_canvas": "#f8fafc",
        "bg_surface_1": "#ffffff",
        "bg_surface_2": "#f1f5f9",
        "bg_surface_3": "#e2e8f0",
        "bg_card": "rgba(255, 255, 255, 0.9)",
        "bg_card_hover": "rgba(248, 250, 252, 0.95)",
        "bg_glass": "rgba(255, 255, 255, 0.6)",
        "border_subtle": "rgba(0, 0, 0, 0.08)",
        "border_glass": "rgba(0, 0, 0, 0.12)",
        "border_glow_indigo": "rgba(99, 102, 241, 0.3)",
        "border_glow_cyan": "rgba(6, 182, 212, 0.3)",
        "border_glow_emerald": "rgba(16, 185, 129, 0.3)",
        "border_glow_rose": "rgba(244, 63, 94, 0.3)",
        "text_primary": "#0f172a",
        "text_secondary": "#475569",
        "text_muted": "#94a3b8",
        "text_highlight": "#2563eb",
        "accent_indigo": "#4f46e5",
        "accent_cyan": "#0891b2",
        "accent_emerald": "#059669",
        "accent_amber": "#d97706",
        "accent_rose": "#e11d48",
        "accent_purple": "#7c3aed",
        "gradient_hero": "linear-gradient(135deg, #4f46e5 0%, #0891b2 50%, #059669 100%)",
        "gradient_brand": "linear-gradient(135deg, #4f46e5 0%, #7c3aed 50%, #db2777 100%)",
        "gradient_emerald": "linear-gradient(135deg, #059669 0%, #047857 100%)",
        "gradient_rose": "linear-gradient(135deg, #e11d48 0%, #be123c 100%)",
        "gradient_card": "linear-gradient(180deg, rgba(255, 255, 255, 0.9) 0%, rgba(255, 255, 255, 0.7) 100%)",
        "shadow_soft": "0 4px 20px -2px rgba(0, 0, 0, 0.08)",
        "shadow_glow": "0 0 25px rgba(79, 70, 229, 0.12)",
        "shadow_glow_emerald": "0 0 25px rgba(5, 150, 105, 0.15)",
        "shadow_glow_rose": "0 0 25px rgba(225, 29, 72, 0.15)",
        "plotly_template": "plotly_white",
        "sidebar_bg": "linear-gradient(180deg, #ffffff 0%, #f1f5f9 100%)",
    },
}


def get_current_theme() -> Dict[str, Any]:
    """Return the active theme token dictionary."""
    if THEME_NAME not in THEMES:
        return THEMES["Obsidian"]
    return THEMES[THEME_NAME]


def get_theme_names() -> list[str]:
    """Return available theme names."""
    return list(THEMES.keys())


def generate_css(theme: Dict[str, Any]) -> str:
    """Generate the full CSS string for a given theme token dictionary."""
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {{
    --bg-canvas: {theme['bg_canvas']};
    --bg-surface-1: {theme['bg_surface_1']};
    --bg-surface-2: {theme['bg_surface_2']};
    --bg-surface-3: {theme['bg_surface_3']};
    --bg-card: {theme['bg_card']};
    --bg-card-hover: {theme['bg_card_hover']};
    --bg-glass: {theme['bg_glass']};
    
    --border-subtle: {theme['border_subtle']};
    --border-glass: {theme['border_glass']};
    --border-glow-indigo: {theme['border_glow_indigo']};
    --border-glow-cyan: {theme['border_glow_cyan']};
    --border-glow-emerald: {theme['border_glow_emerald']};
    --border-glow-rose: {theme['border_glow_rose']};
    
    --text-primary: {theme['text_primary']};
    --text-secondary: {theme['text_secondary']};
    --text-muted: {theme['text_muted']};
    --text-highlight: {theme['text_highlight']};
    
    --accent-indigo: {theme['accent_indigo']};
    --accent-cyan: {theme['accent_cyan']};
    --accent-emerald: {theme['accent_emerald']};
    --accent-amber: {theme['accent_amber']};
    --accent-rose: {theme['accent_rose']};
    --accent-purple: {theme['accent_purple']};
    
    --gradient-hero: {theme['gradient_hero']};
    --gradient-brand: {theme['gradient_brand']};
    --gradient-emerald: {theme['gradient_emerald']};
    --gradient-rose: {theme['gradient_rose']};
    --gradient-card: {theme['gradient_card']};
    
    --shadow-soft: {theme['shadow_soft']};
    --shadow-glow: {theme['shadow_glow']};
    --shadow-glow-emerald: {theme['shadow_glow_emerald']};
    --shadow-glow-rose: {theme['shadow_glow_rose']};
}}

/* App Background & Typography */
.stApp {{
    background-color: var(--bg-canvas) !important;
    background-image: 
        radial-gradient(at 10% 10%, {theme['border_glow_indigo']} 0px, transparent 50%),
        radial-gradient(at 90% 90%, {theme['border_glow_cyan']} 0px, transparent 50%),
        radial-gradient(at 50% 50%, {theme['border_glow_indigo']} 0px, transparent 60%);
    font-family: 'Plus Jakarta Sans', -apple-system, sans-serif !important;
    color: var(--text-primary) !important;
}}

[data-testid="stSidebar"] {{
    background: {theme['sidebar_bg']} !important;
    border-right: 1px solid var(--border-subtle) !important;
}}

/* Header & Top Bar */
.finova-header-container {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.75rem 1.25rem;
    background: {theme['bg_surface_1']}cc;
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--border-subtle);
    border-radius: 1rem;
    margin-bottom: 1.5rem;
    box-shadow: var(--shadow-soft);
}}

.finova-brand-badge {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
}}

.finova-logo-icon {{
    font-size: 1.6rem;
    background: {theme['border_glow_indigo']};
    border: 1px solid {theme['border_glow_indigo']};
    border-radius: 0.65rem;
    padding: 0.35rem 0.55rem;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 15px {theme['shadow_glow']};
}}

.finova-title-text {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 1.6rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    background: var(--gradient-brand);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}

.finova-tagline-text {{
    font-size: 0.75rem;
    font-weight: 500;
    color: var(--text-secondary);
    letter-spacing: 0.05em;
    text-transform: uppercase;
}}

.status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    background: {theme['border_glow_emerald']};
    border: 1px solid {theme['border_glow_emerald']};
    color: {theme['accent_emerald']};
    padding: 0.35rem 0.85rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.03em;
}}

.pulse-dot {{
    width: 8px;
    height: 8px;
    background: {theme['accent_emerald']};
    border-radius: 50%;
    box-shadow: 0 0 8px {theme['accent_emerald']};
    animation: pulseGlow 2s infinite;
}}

@keyframes pulseGlow {{
    0% {{ transform: scale(0.95); box-shadow: 0 0 0 0 {theme['border_glow_emerald']}; }}
    70% {{ transform: scale(1.1); box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }}
    100% {{ transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }}
}}

/* Glassmorphic Cards */
.finova-card {{
    background: var(--bg-card);
    background-image: var(--gradient-card);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid var(--border-subtle);
    border-radius: 1.1rem;
    padding: 1.4rem;
    box-shadow: var(--shadow-soft);
    transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    position: relative;
    overflow: hidden;
    margin-bottom: 1rem;
}}

.finova-card:hover {{
    border-color: var(--border-glow-indigo);
    box-shadow: var(--shadow-glow), var(--shadow-soft);
    transform: translateY(-2px);
}}

.finova-card-static {{
    background: var(--bg-card);
    background-image: var(--gradient-card);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid var(--border-subtle);
    border-radius: 1.1rem;
    padding: 1.4rem;
    box-shadow: var(--shadow-soft);
    position: relative;
    overflow: hidden;
    margin-bottom: 1rem;
}}

.finova-card-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1rem;
}}

.finova-card-title {{
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.01em;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}}

.finova-card-caption {{
    font-size: 0.8rem;
    color: var(--text-muted);
}}

/* Ultra KPI Cards */
.finova-kpi {{
    background: var(--bg-card);
    background-image: var(--gradient-card);
    backdrop-filter: blur(16px);
    border: 1px solid var(--border-subtle);
    border-radius: 1rem;
    padding: 1.25rem 1.4rem;
    position: relative;
    overflow: hidden;
    transition: all 0.3s ease;
    height: 100%;
}}

.finova-kpi::before {{
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: var(--gradient-hero);
    opacity: 0.8;
}}

.finova-kpi:hover {{
    border-color: var(--border-glow-cyan);
    box-shadow: 0 8px 30px {theme['border_glow_cyan']};
    transform: translateY(-3px);
}}

.kpi-top-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.5rem;
}}

.kpi-title {{
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--text-muted);
}}

.kpi-icon-pill {{
    width: 32px;
    height: 32px;
    border-radius: 0.5rem;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.1rem;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-subtle);
}}

.kpi-main-val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.85rem;
    font-weight: 800;
    color: var(--text-primary);
    letter-spacing: -0.03em;
    line-height: 1.1;
    margin: 0.35rem 0;
}}

.kpi-bottom-row {{
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.78rem;
    font-weight: 600;
}}

.trend-badge-up {{
    color: var(--accent-emerald);
    background: {theme['border_glow_emerald']};
    border: 1px solid {theme['border_glow_emerald']};
    padding: 0.15rem 0.45rem;
    border-radius: 0.35rem;
    display: inline-flex;
    align-items: center;
    gap: 0.2rem;
}}

.trend-badge-down {{
    color: var(--accent-rose);
    background: {theme['border_glow_rose']};
    border: 1px solid {theme['border_glow_rose']};
    padding: 0.15rem 0.45rem;
    border-radius: 0.35rem;
    display: inline-flex;
    align-items: center;
    gap: 0.2rem;
}}

.trend-badge-neutral {{
    color: var(--text-secondary);
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-subtle);
    padding: 0.15rem 0.45rem;
    border-radius: 0.35rem;
}}

/* Badges */
.risk-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.2rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}}

.risk-pill-critical {{
    background: {theme['border_glow_rose']};
    color: {theme['accent_rose']};
    border: 1px solid {theme['border_glow_rose']};
    box-shadow: 0 0 10px {theme['shadow_glow_rose']};
}}

.risk-pill-high {{
    background: {theme['border_glow_rose']};
    color: {theme['accent_amber']};
    border: 1px solid {theme['border_glow_rose']};
}}

.risk-pill-medium {{
    background: {theme['border_glow_rose']};
    color: {theme['accent_amber']};
    border: 1px solid {theme['border_glow_rose']};
}}

.risk-pill-low {{
    background: {theme['border_glow_emerald']};
    color: {theme['accent_emerald']};
    border: 1px solid {theme['border_glow_emerald']};
}}

.badge-status {{
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.2rem 0.65rem;
    border-radius: 0.4rem;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
}}

.badge-approved {{ background: {theme['border_glow_emerald']}; color: {theme['accent_emerald']}; border: 1px solid {theme['border_glow_emerald']}; }}
.badge-frozen {{ background: {theme['border_glow_cyan']}; color: {theme['accent_cyan']}; border: 1px solid {theme['border_glow_cyan']}; }}
.badge-flagged {{ background: {theme['border_glow_rose']}; color: {theme['accent_amber']}; border: 1px solid {theme['border_glow_rose']}; }}
.badge-blocked {{ background: {theme['border_glow_rose']}; color: {theme['accent_rose']}; border: 1px solid {theme['border_glow_rose']}; }}
.badge-pending {{ background: {theme['border_glow_indigo']}; color: {theme['accent_indigo']}; border: 1px solid {theme['border_glow_indigo']}; }}

/* Streamlit Element Overrides */
.stButton > button {{
    border-radius: 0.65rem !important;
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    padding: 0.45rem 1.1rem !important;
    transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1) !important;
    border: 1px solid var(--border-subtle) !important;
    background: var(--bg-surface-2) !important;
    color: var(--text-primary) !important;
}}

.stButton > button:hover {{
    border-color: var(--border-glow-indigo) !important;
    background: var(--bg-surface-3) !important;
    box-shadow: 0 4px 16px {theme['shadow_glow']} !important;
    transform: translateY(-1px) !important;
}}

[data-testid="baseButton-primary"] {{
    background: var(--gradient-brand) !important;
    color: white !important;
    border: none !important;
    box-shadow: 0 4px 18px {theme['shadow_glow']} !important;
}}

[data-testid="baseButton-primary"]:hover {{
    box-shadow: 0 6px 24px {theme['shadow_glow']} !important;
    transform: translateY(-2px) !important;
}}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{
    gap: 0.4rem;
    background: {theme['bg_surface_1']}cc;
    border: 1px solid var(--border-subtle);
    border-radius: 0.75rem;
    padding: 0.35rem;
}}

.stTabs [data-baseweb="tab"] {{
    border-radius: 0.55rem;
    color: var(--text-secondary);
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-weight: 600;
    font-size: 0.85rem;
    padding: 0.5rem 1.1rem;
    border: none;
}}

.stTabs [aria-selected="true"] {{
    background: var(--gradient-brand) !important;
    color: white !important;
    box-shadow: 0 2px 10px {theme['shadow_glow']};
}}

/* Dataframe */
[data-testid="stDataFrame"] {{
    border-radius: 0.85rem;
    overflow: hidden;
    border: 1px solid var(--border-subtle);
    background: {theme['bg_surface_1']}99;
}}

/* Progress bar */
.stProgress > div > div {{
    background: var(--gradient-brand) !important;
    border-radius: 9999px !important;
}}

/* Expanders */
.streamlit-expanderHeader {{
    background: {theme['bg_card']} !important;
    border-radius: 0.65rem !important;
    border: 1px solid var(--border-subtle) !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
}}
.streamlit-expanderHeader:hover {{
    border-color: var(--border-glow-indigo) !important;
}}

/* Custom Scrollbars */
::-webkit-scrollbar {{
    width: 6px;
    height: 6px;
}}
::-webkit-scrollbar-track {{
    background: var(--bg-canvas);
}}
::-webkit-scrollbar-thumb {{
    background: rgba(255, 255, 255, 0.12);
    border-radius: 9999px;
}}
::-webkit-scrollbar-thumb:hover {{
    background: var(--accent-indigo);
}}

/* Hide Streamlit default clutter */
#MainMenu {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
header {{ visibility: hidden; }}

/* Subtle fade in animation */
@keyframes fadeInUp {{
    from {{
        opacity: 0;
        transform: translateY(8px);
    }}
    to {{
        opacity: 1;
        transform: translateY(0);
    }}
}}

.animate-fade {{
    animation: fadeInUp 0.35s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}}

.finova-divider {{
    height: 1px;
    background: linear-gradient(90deg, transparent, var(--border-glass), transparent);
    margin: 1.25rem 0;
}}

/* Scenario pill */
.scenario-pill {{
    display: inline-flex;
    align-items: center;
    background: {theme['border_glow_indigo']};
    color: {theme['accent_indigo']};
    padding: 0.3rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.72rem;
    font-weight: 700;
    border: 1px solid {theme['border_glow_indigo']};
}}
</style>
"""
