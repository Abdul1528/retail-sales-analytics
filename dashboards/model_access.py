"""The dashboard only opens a release matching the data it just read."""
from datetime import datetime
import json
import subprocess

import streamlit as st

import model_store as store


@st.cache_resource(max_entries=12, show_spinner=False)
def _open(entry, modified):
    return store.read(entry)


@st.cache_data(ttl=300, max_entries=2, show_spinner=False)
def request_check(code):
    # Fixed task only. Windows and the trainer both prevent overlapping runs.
    try:
        return subprocess.run(["schtasks.exe", "/Run", "/TN", "RetailSalesAnalytics-DailyModels"],
                              capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def saved(kind, frame):
    try:
        entry = store.manifest().get("entries", {}).get(kind, {})
        code = store.signature()
        if entry.get("code") == code and entry.get("data") == store.fingerprint(kind, frame):
            path = store.ROOT / entry["file"]
            result, models = _open(entry, path.stat().st_mtime_ns)
            st.sidebar.caption(f"Saved model · {entry['version']}")
            return models["index"] if kind == "recommendations" else result
    except (OSError, ValueError, TypeError, KeyError, EOFError):
        st.sidebar.warning("The saved model could not be verified.")
    queued = request_check(store.signature())
    st.sidebar.caption("Live calculation · " + ("Training check requested" if queued else "Daily check pending"))
    return None


def use_saved(kind, frame, fallback):
    hit = saved(kind, frame)
    return hit if hit is not None else fallback(frame)


def model_status():
    with st.sidebar.expander("Model versions", icon=":material/history:"):
        try:
            release = store.manifest()
            if not release:
                st.info("No published models yet.")
                return
            check = json.loads((store.ROOT / "last_check.json").read_bytes())
            local = datetime.fromisoformat(check["checked"]).astimezone()
            st.caption(f"Last check · {local:%d %b %Y, %H:%M} · {check['status']}")
            st.caption("Daily at 09:00 local time while signed in. Refresh this page after a training run.")
            st.text("Active release\n" + release["release"])
            for name, entry in release["entries"].items():
                st.caption(f"{name.title()} · {entry['version']}")
            recent = sorted(store.ROOT.glob("20*T*Z-*.json"), reverse=True)[:5]
            if len(recent) > 1:
                st.text("Recent releases\n" + "\n".join(p.stem for p in recent))
        except (OSError, ValueError, KeyError, TypeError):
            st.caption("Model status is temporarily unavailable.")
