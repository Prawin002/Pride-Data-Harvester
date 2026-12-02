"""Session-only vessel configurations used by the public demo sandbox.

Demo mode never touches the master config.json: everything lives in the
browser session (st.session_state) and disappears when the session ends, so
visitors can add, edit, delete and process freely without seeing or changing
the real configurations.
"""

import copy
from typing import Any, Dict, List

import streamlit as st

DEFAULT_DEMO_CONFIG: Dict[str, Any] = {
    "vessel_types": {
        "Demo Bulk Carrier A": {
            "columns": [
                "Report Date",
                "Voyage No",
                "Port",
                "Distance (NM)",
                "Fuel HFO (MT)",
                "Fuel MGO (MT)",
                "Cargo (MT)",
            ]
        },
        "Demo Container B": {
            "columns": [
                "Report Date",
                "Voyage No",
                "Port",
                "Distance (NM)",
                "TEU Loaded",
                "Fuel HFO (MT)",
                "Fuel LFO (MT)",
            ]
        },
    }
}

STATE_KEY = "demo_vessel_config"


class SessionConfigManager:
    """Same interface as VesselConfigManager, backed only by the browser session."""

    def __init__(self, state_key: str = STATE_KEY):
        self.state_key = state_key
        if self.state_key not in st.session_state:
            st.session_state[self.state_key] = copy.deepcopy(DEFAULT_DEMO_CONFIG)

    @property
    def config(self) -> Dict[str, Any]:
        return st.session_state[self.state_key]

    def save_config(self) -> bool:
        """Session state persists on its own; nothing is written to disk."""
        return True

    def get_vessel_types(self) -> List[str]:
        """Get list of configured vessel types"""
        return list(self.config.get("vessel_types", {}).keys())

    def get_vessel_columns(self, vessel_type: str) -> List[str]:
        """Get column mapping for a specific vessel type"""
        return self.config.get("vessel_types", {}).get(vessel_type, {}).get("columns", [])

    def add_vessel_type(self, vessel_type: str, columns: List[str]) -> bool:
        """Add a new vessel type with its column mapping"""
        self.config.setdefault("vessel_types", {})[vessel_type] = {"columns": columns}
        return True

    def update_vessel_columns(self, vessel_type: str, columns: List[str]) -> bool:
        """Update column mapping for existing vessel type"""
        if vessel_type in self.config.get("vessel_types", {}):
            self.config["vessel_types"][vessel_type]["columns"] = columns
            return True
        return False

    def delete_vessel_type(self, vessel_type: str) -> bool:
        """Delete a vessel type configuration"""
        if vessel_type in self.config.get("vessel_types", {}):
            del self.config["vessel_types"][vessel_type]
            return True
        return False

    def get_unmapped_columns(self, uploaded_columns: List[str], vessel_type: str) -> List[str]:
        """Get columns from uploaded file that are not mapped for the vessel type"""
        mapped_columns = self.get_vessel_columns(vessel_type)
        return [col for col in uploaded_columns if col not in mapped_columns]

    def get_missing_columns(self, uploaded_columns: List[str], vessel_type: str) -> List[str]:
        """Get required columns that are missing from uploaded file"""
        required_columns = self.get_vessel_columns(vessel_type)
        return [col for col in required_columns if col not in uploaded_columns]
