"""PRISM PM Design System: CSS theme, SVG prism logo, and Lucide-style icons."""

import html
import streamlit as st

PRISM_LOGO_SVG = (
    '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<defs><linearGradient id="prismGrad" x1="4" y1="4" x2="32" y2="32" gradientUnits="userSpaceOnUse">'
    '<stop offset="0%" stop-color="#4F46E5"/><stop offset="100%" stop-color="#2563EB"/>'
    '</linearGradient></defs>'
    '<rect width="36" height="36" rx="10" fill="url(#prismGrad)"/>'
    '<path d="M18 7L28 25H8L18 7Z" stroke="white" stroke-width="2.1" stroke-linejoin="round"/>'
    '<path d="M18 7V25" stroke="white" stroke-width="1.6" stroke-opacity="0.75"/>'
    '<path d="M18 16L25.5 25" stroke="#A5B4FC" stroke-width="1.5"/>'
    '</svg>'
).strip()

_ICONS = {
    "home": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
    "bar-chart": '<line x1="12" y1="20" x2="12" y2="10"/><line x1="18" y1="20" x2="18" y2="4"/><line x1="6" y1="20" x2="6" y2="16"/>',
    "alert-circle": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
    "sparkles": '<path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3z"/>',
    "sliders": '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>',
    "file-text": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
    "check-square": '<polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "message-square": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "pie-chart": '<path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "thumbs-up": '<path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/>',
    "thumbs-down": '<path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"/>',
    "bell": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
}


def lucide_icon(name: str, color: str = "#4F46E5", size: int = 18) -> str:
    paths = _ICONS.get(name, _ICONS["sparkles"])
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'style="vertical-align:middle;flex-shrink:0;">{paths}</svg>'
    )


def escape_html(text: str) -> str:
    return html.escape(str(text or ""))


def render_html(markup: str) -> None:
    """Render HTML safely in Streamlit without triggering Markdown indented code blocks."""
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def inject_global_styles():
    """Inject the PRISM PM SaaS CSS design system into Streamlit."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: #0F172A;
        }

        /* Light grey SaaS background */
        .stApp, [data-testid="stAppViewContainer"] {
            background-color: #F8FAFC;
        }

        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            padding-left: 2rem;
            padding-right: 2rem;
            max-width: 1440px;
        }

        /* Hide default Streamlit footer & menu clutter */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        /* Fixed crisp white sidebar */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
            width: 265px !important;
        }
        section[data-testid="stSidebar"] > div {
            padding-top: 1rem;
        }

        /* Sidebar navigation buttons */
        section[data-testid="stSidebar"] .stButton > button {
            width: 100%;
            text-align: left;
            justify-content: flex-start;
            background-color: transparent;
            color: #475569;
            border: 1px solid transparent;
            border-radius: 10px;
            padding: 0.52rem 0.85rem;
            font-size: 0.88rem;
            font-weight: 500;
            transition: all 0.16s ease;
            margin-bottom: 2px;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background-color: #F1F5F9;
            color: #0F172A;
            border-color: #E2E8F0;
            transform: translateX(2px);
        }

        /* Primary CTA buttons */
        .stButton > button {
            border-radius: 10px;
            font-weight: 600;
            font-size: 0.875rem;
            padding: 0.5rem 1rem;
            border: 1px solid #E2E8F0;
            transition: all 0.16s ease;
        }
        .stButton > button:hover {
            border-color: #4F46E5;
            color: #4F46E5;
            box-shadow: 0 2px 8px rgba(79, 70, 229, 0.12);
        }

        /* Form submit buttons (Auth & HITL forms) */
        [data-testid="stFormSubmitButton"] > button {
            width: 100%;
            background: linear-gradient(135deg, #4F46E5, #2563EB);
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            font-weight: 600;
            font-size: 0.9rem;
            padding: 0.58rem 1.1rem;
            transition: all 0.16s ease;
        }
        [data-testid="stFormSubmitButton"] > button:hover {
            opacity: 0.94;
            color: #FFFFFF;
            box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25);
        }

        /* Tabs accent override (replace default Streamlit red) */
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #4F46E5 !important;
            border-bottom-color: #4F46E5 !important;
        }
        [data-baseweb="tab-highlight"] {
            background-color: #4F46E5 !important;
        }
        [data-testid="stForm"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.25rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }

        /* File uploader dropzone */
        [data-testid="stFileUploader"] section {
            background-color: #FFFFFF;
            border: 2px dashed #CBD5E1;
            border-radius: 14px;
            padding: 1.25rem;
            transition: border-color 0.2s ease, background-color 0.2s ease;
        }
        [data-testid="stFileUploader"] section:hover {
            border-color: #4F46E5;
            background-color: #EEF2FF;
        }

        /* Cards */
        .prism-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            transition: box-shadow 0.2s ease, transform 0.2s ease, border-color 0.2s ease;
            margin-bottom: 0.9rem;
        }
        .prism-card:hover {
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
            border-color: #CBD5E1;
            transform: translateY(-1px);
        }

        .prism-header-bar {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 1.25rem 1.5rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            margin-bottom: 1.25rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 1rem;
        }

        .prism-badge {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background: #EEF2FF;
            color: #4338CA;
            border: 1px solid #C7D2FE;
        }
        .prism-badge-green { background: #ECFDF5; color: #047857; border-color: #A7F3D0; }
        .prism-badge-amber { background: #FFFBEB; color: #B45309; border-color: #FDE68A; }
        .prism-badge-red   { background: #FEF2F2; color: #B91C1C; border-color: #FECACA; }
        .prism-badge-slate { background: #F1F5F9; color: #475569; border-color: #E2E8F0; }

        .prism-progress-track {
            width: 100%;
            height: 6px;
            background: #E2E8F0;
            border-radius: 999px;
            overflow: hidden;
            margin-top: 0.6rem;
        }
        .prism-progress-fill {
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #4F46E5, #2563EB);
        }

        .prism-chat-user {
            background: #EEF2FF;
            border: 1px solid #C7D2FE;
            color: #1E1B4B;
            border-radius: 14px 14px 4px 14px;
            padding: 0.85rem 1.1rem;
            margin: 0.5rem 0 0.5rem auto;
            max-width: 82%;
        }
        .prism-chat-ai {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            color: #0F172A;
            border-radius: 14px 14px 14px 4px;
            padding: 0.95rem 1.15rem;
            margin: 0.5rem auto 0.5rem 0;
            max-width: 90%;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }

        .prism-divider {
            border: none;
            border-top: 1px solid #E2E8F0;
            margin: 1.2rem 0;
        }

        .prism-sidebar-active {
            background: #EEF2FF;
            border: 1px solid #C7D2FE;
            border-left: 3px solid #4F46E5;
            color: #3730A3;
            border-radius: 10px;
            padding: 0.52rem 0.85rem;
            font-size: 0.88rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 9px;
            margin-bottom: 4px;
        }

        .prism-user-card {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.75rem;
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 0.75rem;
        }
        .prism-avatar {
            width: 34px;
            height: 34px;
            border-radius: 999px;
            background: linear-gradient(135deg, #4F46E5, #2563EB);
            color: white;
            font-weight: 700;
            font-size: 0.85rem;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }

        @media (max-width: 768px) {
            .main .block-container {
                padding-left: 0.85rem;
                padding-right: 0.85rem;
            }
            .prism-header-bar {
                padding: 1rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
