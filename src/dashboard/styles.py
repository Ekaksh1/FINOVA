"""
FINOVA Design System — Obsidian Glassmorphic Dark Theme
Curated tokens, typography, glassmorphism, micro-animations, and UI components.
"""

FINOVA_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {
    --bg-canvas: #060911;
    --bg-surface-1: #0b1120;
    --bg-surface-2: #111a2e;
    --bg-surface-3: #18233d;
    --bg-card: rgba(13, 21, 39, 0.75);
    --bg-card-hover: rgba(20, 31, 56, 0.85);
    --bg-glass: rgba(255, 255, 255, 0.03);
    
    --border-subtle: rgba(255, 255, 255, 0.07);
    --border-glass: rgba(255, 255, 255, 0.12);
    --border-glow-indigo: rgba(99, 102, 241, 0.4);
    --border-glow-cyan: rgba(6, 182, 212, 0.4);
    --border-glow-emerald: rgba(16, 185, 129, 0.4);
    --border-glow-rose: rgba(244, 63, 94, 0.4);
    
    --text-primary: #f8fafc;
    --text-secondary: #94a3b8;
    --text-muted: #64748b;
    --text-highlight: #38bdf8;
    
    --accent-indigo: #6366f1;
    --accent-cyan: #06b6d4;
    --accent-emerald: #10b981;
    --accent-amber: #f59e0b;
    --accent-rose: #f43f5e;
    --accent-purple: #a855f7;
    
    --gradient-hero: linear-gradient(135deg, #6366f1 0%, #06b6d4 50%, #10b981 100%);
    --gradient-brand: linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #ec4899 100%);
    --gradient-emerald: linear-gradient(135deg, #10b981 0%, #059669 100%);
    --gradient-rose: linear-gradient(135deg, #f43f5e 0%, #e11d48 100%);
    --gradient-card: linear-gradient(180deg, rgba(255, 255, 255, 0.04) 0%, rgba(255, 255, 255, 0.01) 100%);
    
    --shadow-soft: 0 4px 20px -2px rgba(0, 0, 0, 0.5);
    --shadow-glow: 0 0 25px rgba(99, 102, 241, 0.18);
    --shadow-glow-emerald: 0 0 25px rgba(16, 185, 129, 0.2);
    --shadow-glow-rose: 0 0 25px rgba(244, 63, 94, 0.2);
}

/* App Background & Typography */
.stApp {
    background-color: var(--bg-canvas) !important;
    background-image: 
        radial-gradient(at 10% 10%, rgba(99, 102, 241, 0.08) 0px, transparent 50%),
        radial-gradient(at 90% 90%, rgba(6, 182, 212, 0.06) 0px, transparent 50%),
        radial-gradient(at 50% 50%, rgba(139, 92, 246, 0.04) 0px, transparent 60%);
    font-family: 'Plus Jakarta Sans', -apple-system, sans-serif !important;
    color: var(--text-primary) !important;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #070d1a 0%, #0c1427 100%) !important;
    border-right: 1px solid var(--border-subtle) !important;
}

/* Header & Top Bar */
.finova-header-container {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.75rem 1.25rem;
    background: rgba(11, 17, 32, 0.65);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--border-subtle);
    border-radius: 1rem;
    margin-bottom: 1.5rem;
    box-shadow: var(--shadow-soft);
}

.finova-brand-badge {
    display: flex;
    align-items: center;
    gap: 0.75rem;
}

.finova-logo-icon {
    font-size: 1.6rem;
    background: linear-gradient(135deg, rgba(99,102,241,0.2) 0%, rgba(6,182,212,0.2) 100%);
    border: 1px solid var(--border-glow-indigo);
    border-radius: 0.65rem;
    padding: 0.35rem 0.55rem;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 15px rgba(99, 102, 241, 0.3);
}

.finova-title-text {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 1.6rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    background: var(--gradient-brand);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.finova-tagline-text {
    font-size: 0.75rem;
    font-weight: 500;
    color: var(--text-secondary);
    letter-spacing: 0.05em;
    text-transform: uppercase;
}

.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    background: rgba(16, 185, 129, 0.1);
    border: 1px solid rgba(16, 185, 129, 0.3);
    color: var(--accent-emerald);
    padding: 0.35rem 0.85rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.03em;
}

.pulse-dot {
    width: 8px;
    height: 8px;
    background: var(--accent-emerald);
    border-radius: 50%;
    box-shadow: 0 0 8px var(--accent-emerald);
    animation: pulseGlow 2s infinite;
}

@keyframes pulseGlow {
    0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
    70% { transform: scale(1.1); box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
    100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
}

/* Glassmorphic Cards */
.finova-card {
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
}

.finova-card:hover {
    border-color: var(--border-glow-indigo);
    box-shadow: var(--shadow-glow), var(--shadow-soft);
    transform: translateY(-2px);
}

.finova-card-static {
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
}

.finova-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1rem;
}

.finova-card-title {
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.01em;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.finova-card-caption {
    font-size: 0.8rem;
    color: var(--text-muted);
}

/* Ultra KPI Cards */
.finova-kpi {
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
}

.finova-kpi::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: var(--gradient-hero);
    opacity: 0.8;
}

.finova-kpi:hover {
    border-color: var(--border-glow-cyan);
    box-shadow: 0 8px 30px rgba(6, 182, 212, 0.15);
    transform: translateY(-3px);
}

.kpi-top-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.5rem;
}

.kpi-title {
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--text-muted);
}

.kpi-icon-pill {
    width: 32px;
    height: 32px;
    border-radius: 0.5rem;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.1rem;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-subtle);
}

.kpi-main-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.85rem;
    font-weight: 800;
    color: var(--text-primary);
    letter-spacing: -0.03em;
    line-height: 1.1;
    margin: 0.35rem 0;
}

.kpi-bottom-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.78rem;
    font-weight: 600;
}

.trend-badge-up {
    color: var(--accent-emerald);
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(16, 185, 129, 0.25);
    padding: 0.15rem 0.45rem;
    border-radius: 0.35rem;
    display: inline-flex;
    align-items: center;
    gap: 0.2rem;
}

.trend-badge-down {
    color: var(--accent-rose);
    background: rgba(244, 63, 94, 0.12);
    border: 1px solid rgba(244, 63, 94, 0.25);
    padding: 0.15rem 0.45rem;
    border-radius: 0.35rem;
    display: inline-flex;
    align-items: center;
    gap: 0.2rem;
}

.trend-badge-neutral {
    color: var(--text-secondary);
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid var(--border-subtle);
    padding: 0.15rem 0.45rem;
    border-radius: 0.35rem;
}

/* Badges */
.risk-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.2rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

.risk-pill-critical {
    background: rgba(244, 63, 94, 0.15);
    color: #fb7185;
    border: 1px solid rgba(244, 63, 94, 0.35);
    box-shadow: 0 0 10px rgba(244, 63, 94, 0.2);
}

.risk-pill-high {
    background: rgba(249, 115, 22, 0.15);
    color: #fb923c;
    border: 1px solid rgba(249, 115, 22, 0.35);
}

.risk-pill-medium {
    background: rgba(245, 158, 11, 0.15);
    color: #fcd34d;
    border: 1px solid rgba(245, 158, 11, 0.35);
}

.risk-pill-low {
    background: rgba(16, 185, 129, 0.15);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.35);
}

.badge-status {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.2rem 0.65rem;
    border-radius: 0.4rem;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
}

.badge-approved { background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); }
.badge-frozen { background: rgba(6, 182, 212, 0.15); color: #22d3ee; border: 1px solid rgba(6, 182, 212, 0.3); }
.badge-flagged { background: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); }
.badge-blocked { background: rgba(244, 63, 94, 0.15); color: #fb7185; border: 1px solid rgba(244, 63, 94, 0.3); }
.badge-pending { background: rgba(99, 102, 241, 0.15); color: #818cf8; border: 1px solid rgba(99, 102, 241, 0.3); }

/* Streamlit Element Overrides */
.stButton > button {
    border-radius: 0.65rem !important;
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    padding: 0.45rem 1.1rem !important;
    transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1) !important;
    border: 1px solid var(--border-subtle) !important;
    background: var(--bg-surface-2) !important;
    color: var(--text-primary) !important;
}

.stButton > button:hover {
    border-color: var(--border-glow-indigo) !important;
    background: var(--bg-surface-3) !important;
    box-shadow: 0 4px 16px rgba(99, 102, 241, 0.25) !important;
    transform: translateY(-1px) !important;
}

[data-testid="baseButton-primary"] {
    background: var(--gradient-brand) !important;
    color: white !important;
    border: none !important;
    box-shadow: 0 4px 18px rgba(99, 102, 241, 0.35) !important;
}

[data-testid="baseButton-primary"]:hover {
    box-shadow: 0 6px 24px rgba(139, 92, 246, 0.5) !important;
    transform: translateY(-2px) !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.4rem;
    background: rgba(11, 17, 32, 0.7);
    border: 1px solid var(--border-subtle);
    border-radius: 0.75rem;
    padding: 0.35rem;
}

.stTabs [data-baseweb="tab"] {
    border-radius: 0.55rem;
    color: var(--text-secondary);
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-weight: 600;
    font-size: 0.85rem;
    padding: 0.5rem 1.1rem;
    border: none;
}

.stTabs [aria-selected="true"] {
    background: var(--gradient-brand) !important;
    color: white !important;
    box-shadow: 0 2px 10px rgba(99, 102, 241, 0.3);
}

/* Dataframe */
[data-testid="stDataFrame"] {
    border-radius: 0.85rem;
    overflow: hidden;
    border: 1px solid var(--border-subtle);
    background: rgba(11, 17, 32, 0.5);
}

/* Progress bar */
.stProgress > div > div {
    background: var(--gradient-brand) !important;
    border-radius: 9999px !important;
}

/* Expanders */
.streamlit-expanderHeader {
    background: rgba(13, 21, 39, 0.6) !important;
    border-radius: 0.65rem !important;
    border: 1px solid var(--border-subtle) !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
}
.streamlit-expanderHeader:hover {
    border-color: var(--border-glow-indigo) !important;
}

/* Custom Scrollbars */
::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
::-webkit-scrollbar-track {
    background: var(--bg-canvas);
}
::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.12);
    border-radius: 9999px;
}
::-webkit-scrollbar-thumb:hover {
    background: var(--accent-indigo);
}

/* Hide Streamlit default clutter */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header { visibility: hidden; }

/* Subtle fade in animation */
@keyframes fadeInUp {
    from {
        opacity: 0;
        transform: translateY(8px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.animate-fade {
    animation: fadeInUp 0.35s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

.finova-divider {
    height: 1px;
    background: linear-gradient(90deg, transparent, var(--border-glass), transparent);
    margin: 1.25rem 0;
}
</style>
"""
