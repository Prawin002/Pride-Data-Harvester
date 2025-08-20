import streamlit as st
import os
from typing import Optional, Dict, Any

class ReplitAuth:
    """Authentication handler for Replit environment"""
    
    def __init__(self, dev_mode: bool = False):
        self.dev_mode = dev_mode
        self.user_info = self._get_replit_user_info()
    
    def _get_replit_user_info(self) -> Optional[Dict[str, Any]]:
        """Extract user information from Replit environment variables"""
        try:
            # Development mode bypass
            if self.dev_mode:
                return {
                    'id': 'dev-user',
                    'name': 'Development User',
                    'email': 'dev@example.com',
                    'authenticated': True
                }
            
            # Check for Replit environment variables
            replit_user_id = os.environ.get('REPLIT_AUTHORIZED_USER_ID')
            replit_user_name = os.environ.get('REPLIT_AUTHORIZED_USER_NAME') 
            replit_user_email = os.environ.get('REPLIT_AUTHORIZED_USER_EMAIL')
            
            if replit_user_id:
                return {
                    'id': replit_user_id,
                    'name': replit_user_name or 'Replit User',
                    'email': replit_user_email or '',
                    'authenticated': True
                }
            return None
        except Exception:
            return None
    
    def is_authenticated(self) -> bool:
        """Check if user is authenticated"""
        return self.user_info is not None and self.user_info.get('authenticated', False)
    
    def get_user_info(self) -> Optional[Dict[str, Any]]:
        """Get authenticated user information"""
        return self.user_info
    
    def require_auth(self) -> bool:
        """Require authentication to continue. Returns True if authenticated."""
        if not self.is_authenticated():
            st.error("🔒 Authentication Required")
            st.info("This application requires authentication. Please ensure you're logged into Replit.")
            
            # Option to enable development mode
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown("""
                **To use this application:**
                1. Make sure you're signed into your Replit account
                2. Run the application from your Replit workspace
                3. The app will automatically detect your authentication
                """)
            
            with col2:
                if st.button("Enable Dev Mode", help="Bypass authentication for development"):
                    st.session_state.auth = ReplitAuth(dev_mode=True)
                    st.rerun()
            
            st.stop()
        return True
    
    def show_user_info(self) -> None:
        """Display authenticated user information in sidebar"""
        if self.is_authenticated():
            user = self.get_user_info()
            if user:
                with st.sidebar:
                    st.markdown("---")
                    st.markdown("👤 **User Info**")
                    st.write(f"**Name:** {user['name']}")
                    if user.get('email'):
                        st.write(f"**Email:** {user['email']}")
                    
                    status_text = "✅ Authenticated"
                    if self.dev_mode:
                        status_text += " (Dev Mode)"
                    st.write(f"**Status:** {status_text}")
                    
                    # Add logout option for dev mode
                    if self.dev_mode:
                        if st.button("Logout", key="logout_btn"):
                            self.logout()
        else:
            with st.sidebar:
                st.markdown("---")
                st.markdown("👤 **User Info**")
                st.write("**Status:** ❌ Not Authenticated")
    
    def logout(self) -> None:
        """Logout user (mainly for dev mode)"""
        if 'auth' in st.session_state:
            del st.session_state.auth
        st.rerun()

def init_auth() -> ReplitAuth:
    """Initialize authentication system"""
    if 'auth' not in st.session_state:
        st.session_state.auth = ReplitAuth()
    return st.session_state.auth