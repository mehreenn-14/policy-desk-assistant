"""Initial Streamlit frontend foundation for Policy Desk Assistant."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import httpx
import streamlit as st

# Ensure project root is importable when launched via `streamlit run app/frontend/streamlit_app.py`
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings


CUSTOM_CSS = """
<style>
    :root {
        --bg-midnight: #0B132B;
        --surface-navy: #131F3D;
        --surface-elevated: #1A294B;
        --border-subtle: #26385E;
        --accent-gold: #C8A96A;
        --text-primary: #F1F4F8;
        --text-muted: #9FB0CC;
    }

    .stApp {
        background-color: var(--bg-midnight);
        color: var(--text-primary);
        font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
    }

    section[data-testid="stSidebar"] {
        background-color: var(--surface-navy);
        border-right: 1px solid var(--border-subtle);
    }

    .ni-header {
        padding: 1.5rem 1.75rem;
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-left: 3px solid var(--accent-gold);
        border-radius: 10px;
        margin-bottom: 1.5rem;
    }

    .ni-eyebrow {
        font-size: 0.78rem;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--accent-gold);
        font-weight: 600;
        margin-bottom: 0.35rem;
    }

    .ni-title {
        font-size: 1.85rem;
        font-weight: 600;
        color: var(--text-primary);
        margin: 0 0 0.35rem 0;
        line-height: 1.25;
    }

    .ni-subtitle {
        font-size: 0.96rem;
        color: var(--text-muted);
        margin: 0;
    }

    .ni-panel {
        background-color: var(--surface-navy);
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        padding: 1.5rem 1.75rem;
        margin-bottom: 1.25rem;
    }

    .ni-panel-title {
        font-size: 1.05rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0.5rem;
    }

    .ni-panel-text {
        font-size: 0.94rem;
        color: var(--text-muted);
        line-height: 1.6;
        margin: 0;
    }

    .ni-disclaimer {
        background-color: var(--surface-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 8px;
        padding: 0.9rem 1.15rem;
        font-size: 0.86rem;
        color: var(--text-muted);
        line-height: 1.5;
    }

    .ni-status-ok {
        color: #7FD1AE;
        font-weight: 600;
    }

    .ni-status-off {
        color: #E3A07C;
        font-weight: 600;
    }

    div.stButton > button {
        background-color: var(--surface-elevated);
        color: var(--text-primary);
        border: 1px solid var(--accent-gold);
        border-radius: 6px;
        padding: 0.45rem 1rem;
        font-weight: 500;
        width: 100%;
    }

    div.stButton > button:hover {
        background-color: #22355E;
        color: var(--text-primary);
        border-color: #DEC185;
    }
</style>
"""


def fetch_backend_health(backend_url: str) -> dict[str, Any] | None:
    """Query the FastAPI /health endpoint to verify backend connectivity."""
    url = f"{backend_url.rstrip('/')}/health"
    try:
        response = httpx.get(url, timeout=2.0)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        return None


def init_session_state() -> None:
    """Initialize session-only conversation state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []


def reset_conversation() -> None:
    """Clear the active session conversation state."""
    st.session_state.messages = []


def render_app() -> None:
    """Render the Phase 1 Policy Desk Assistant interface."""
    settings = get_settings()
    backend_url = os.getenv("BACKEND_URL", settings.backend_url)

    st.set_page_config(
        page_title="Policy Desk Assistant | Northfield Institute",
        page_icon="🏛️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    init_session_state()

    with st.sidebar:
        st.markdown(
            """
            <div class="ni-eyebrow">Northfield Institute</div>
            <div style="font-size: 1.15rem; font-weight: 600; color: #F1F4F8; margin-bottom: 1rem;">
                Policy Desk Assistant
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("New Conversation", key="new_conversation_btn"):
            reset_conversation()
            st.toast("Conversation session cleared.")

        st.markdown("---")

        health = fetch_backend_health(backend_url)
        if health and health.get("status") == "ok":
            st.markdown(
                f"""
                <div style="font-size: 0.85rem; color: #9FB0CC; margin-bottom: 0.25rem;">
                    Backend Status
                </div>
                <div class="ni-status-ok">Connected (Healthy)</div>
                <div style="font-size: 0.8rem; color: #9FB0CC; margin-top: 0.35rem;">
                    Endpoint: <code>{backend_url}</code>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div style="font-size: 0.85rem; color: #9FB0CC; margin-bottom: 0.25rem;">
                    Backend Status
                </div>
                <div class="ni-status-off">Unavailable</div>
                <div style="font-size: 0.8rem; color: #9FB0CC; margin-top: 0.35rem;">
                    Expected at: <code>{backend_url}</code>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("---")
        st.markdown(
            """
            <div style="font-size: 0.82rem; color: #9FB0CC; line-height: 1.5;">
                <strong>Session Privacy</strong><br/>
                Conversation history is session-only and is not permanently stored.
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <div class="ni-header">
            <div class="ni-eyebrow">Northfield Institute &bull; Student Policy Services</div>
            <h1 class="ni-title">Policy Desk Assistant</h1>
            <p class="ni-subtitle">
                Evidence-grounded institutional policy guidance with structured citations and human escalation support.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="ni-panel">
            <div class="ni-panel-title">Chat Workspace (Foundation Placeholder)</div>
            <p class="ni-panel-text">
                This is the Phase 1 visual and structural foundation for the Policy Desk Assistant.
                Policy document retrieval, Gemini answer generation, structured source citations,
                confidence indicators, and security layers will be connected in subsequent phases.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.chat_input(
        "Policy Q&A will be enabled in a later phase...",
        disabled=True,
    )

    st.markdown(
        """
        <div class="ni-disclaimer">
            <strong>Academic Demonstration Disclaimer:</strong>
            Policy Desk Assistant is an academic capstone demonstration built for the fictional
            <strong>Northfield Institute</strong> using fictional institutional policies.
            It is not an official institutional advisory service.
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_app()
