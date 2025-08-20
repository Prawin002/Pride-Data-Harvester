
import streamlit as st
import hashlib
from typing import Optional, Dict, Any

class CustomAuth:
    """Custom authentication handler with developer-controlled users"""
    
    def __init__(self):
        # Developer-defined users (you can add more users here)
        self.users_db = {
            "admin": {
                "password_hash": self._hash_password("admin123"),
                "name": "Administrator",
                "email": "admin@company.com",
                "role": "admin"
            },
            "user1": {
                "password_hash": self._hash_password("user123"),
                "name": "User One",
                "email": "user1@company.com",
                "role": "user"
            },
            "manager": {
                "password_hash": self._hash_password("manager123"),
                "name": "Manager",
                "email": "manager@company.com",
                "role": "manager"
            }
        }
        
        # Initialize session state for authentication
        if 'authenticated' not in st.session_state:
            st.session_state.authenticated = False
        if 'current_user' not in st.session_state:
            st.session_state.current_user = None
    
    def _hash_password(self, password: str) -> str:
        """Hash password using SHA256"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def authenticate(self, username: str, password: str) -> bool:
        """Authenticate user with username and password"""
        if username in self.users_db:
            user = self.users_db[username]
            if user["password_hash"] == self._hash_password(password):
                st.session_state.authenticated = True
                st.session_state.current_user = {
                    'username': username,
                    'name': user['name'],
                    'email': user['email'],
                    'role': user['role'],
                    'authenticated': True
                }
                return True
        return False
    
    def is_authenticated(self) -> bool:
        """Check if user is authenticated"""
        return st.session_state.get('authenticated', False)
    
    def get_user_info(self) -> Optional[Dict[str, Any]]:
        """Get authenticated user information"""
        if self.is_authenticated():
            return st.session_state.get('current_user')
        return None
    
    def show_login_form(self) -> None:
        """Display login form"""
        st.markdown("### 🔐 Login Required")
        st.markdown("Please enter your credentials to access the ERP Data Processor")
        
        with st.form("login_form"):
            col1, col2 = st.columns([1, 1])
            
            with col1:
                username = st.text_input("Username", placeholder="Enter username")
            
            with col2:
                password = st.text_input("Password", type="password", placeholder="Enter password")
            
            login_button = st.form_submit_button("Login", use_container_width=True)
            
            if login_button:
                if username and password:
                    if self.authenticate(username, password):
                        st.success("✅ Login successful!")
                        st.rerun()
                    else:
                        st.error("❌ Invalid username or password")
                else:
                    st.error("Please enter both username and password")
        
        # Show available demo credentials
        with st.expander("🔍 Demo Credentials", expanded=False):
            st.markdown("""
            **Available demo accounts:**
            - **admin** / admin123 (Administrator)
            - **user1** / user123 (Regular User)  
            - **manager** / manager123 (Manager)
            """)
    
    def require_auth(self) -> bool:
        """Require authentication to continue. Returns True if authenticated."""
        if not self.is_authenticated():
            self.show_login_form()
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
                    st.write(f"**Username:** {user['username']}")
                    st.write(f"**Email:** {user['email']}")
                    st.write(f"**Role:** {user['role'].title()}")
                    st.write(f"**Status:** ✅ Authenticated")
                    
                    # Logout button
                    if st.button("🚪 Logout", key="logout_btn", use_container_width=True):
                        self.logout()
        else:
            with st.sidebar:
                st.markdown("---")
                st.markdown("👤 **User Info**")
                st.write("**Status:** ❌ Not Authenticated")
    
    def logout(self) -> None:
        """Logout user"""
        st.session_state.authenticated = False
        st.session_state.current_user = None
        st.success("Successfully logged out!")
        st.rerun()
    
    def add_user(self, username: str, password: str, name: str, email: str, role: str = "user") -> bool:
        """Add new user (for developer use)"""
        if username not in self.users_db:
            self.users_db[username] = {
                "password_hash": self._hash_password(password),
                "name": name,
                "email": email,
                "role": role
            }
            return True
        return False

def init_auth() -> CustomAuth:
    """Initialize authentication system"""
    if 'auth' not in st.session_state:
        st.session_state.auth = CustomAuth()
    return st.session_state.auth
