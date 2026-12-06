"""Memuat model aktif (default: model versi paper; bisa diganti model hasil upload selama sesi)."""
from __future__ import annotations
from pathlib import Path
import joblib
import streamlit as st
from .pipeline import null_stack

ROOT = Path(__file__).resolve().parent.parent
PAPER_MODEL = ROOT / "models" / "model_paper.joblib"


@st.cache_resource(show_spinner="Memuat model…")
def _load_paper():
    return joblib.load(PAPER_MODEL)


@st.cache_resource(show_spinner=False, max_entries=3)
def _stack(key: str, _model):
    return null_stack(_model)


def model():
    m = st.session_state.get("model_upload")
    return m if m is not None else _load_paper()


def is_paper() -> bool:
    return st.session_state.get("model_upload") is None


def stack():
    m = model()
    return _stack(m["md5"] + m["dibuat"], m)


def model_key() -> str:
    m = model(); return m["md5"] + m["dibuat"]


def model_label() -> str:
    m = model()
    return "Model versi paper" if is_paper() else f"Model upload ({m['sumber']})"
