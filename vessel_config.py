import json
import os
import streamlit as st
from typing import Dict, List, Any

class VesselConfigManager:
    """Manages vessel type configurations and column mappings"""
    
    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            else:
                # Return default configuration if file doesn't exist
                return {"vessel_types": {}}
        except Exception as e:
            st.error(f"Error loading configuration: {e}")
            return {"vessel_types": {}}
    
    def save_config(self) -> bool:
        """Save configuration to JSON file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
            return True
        except Exception as e:
            st.error(f"Error saving configuration: {e}")
            return False
    
    def get_vessel_types(self) -> List[str]:
        """Get list of configured vessel types"""
        return list(self.config.get("vessel_types", {}).keys())
    
    def get_vessel_columns(self, vessel_type: str) -> List[str]:
        """Get column mapping for a specific vessel type"""
        return self.config.get("vessel_types", {}).get(vessel_type, {}).get("columns", [])
    
    def add_vessel_type(self, vessel_type: str, columns: List[str]) -> bool:
        """Add a new vessel type with its column mapping"""
        if "vessel_types" not in self.config:
            self.config["vessel_types"] = {}
        
        self.config["vessel_types"][vessel_type] = {"columns": columns}
        return self.save_config()
    
    def update_vessel_columns(self, vessel_type: str, columns: List[str]) -> bool:
        """Update column mapping for existing vessel type"""
        if vessel_type in self.config.get("vessel_types", {}):
            self.config["vessel_types"][vessel_type]["columns"] = columns
            return self.save_config()
        return False
    
    def delete_vessel_type(self, vessel_type: str) -> bool:
        """Delete a vessel type configuration"""
        if vessel_type in self.config.get("vessel_types", {}):
            del self.config["vessel_types"][vessel_type]
            return self.save_config()
        return False
    
    def get_unmapped_columns(self, uploaded_columns: List[str], vessel_type: str) -> List[str]:
        """Get columns from uploaded file that are not mapped for the vessel type"""
        mapped_columns = self.get_vessel_columns(vessel_type)
        return [col for col in uploaded_columns if col not in mapped_columns]
    
    def get_missing_columns(self, uploaded_columns: List[str], vessel_type: str) -> List[str]:
        """Get required columns that are missing from uploaded file"""
        required_columns = self.get_vessel_columns(vessel_type)
        return [col for col in required_columns if col not in uploaded_columns]
