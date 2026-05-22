import streamlit as st
from streamlit_option_menu import option_menu
import styles as ui
import logging
from html import escape

# Setup logger
logger = logging.getLogger("app")

def show_sidebar():
    """
    Renders the sidebar and returns the selected menu option.
    """
    with st.sidebar:
        # 1. Header (Logo/Title)
        ui.show_sidebar_header()
        
        # 2. Enhanced Profile Card
        if st.session_state.user_info:
            plan = st.session_state.user_info.get('plan', 'free').upper()
            username = st.session_state.user_info.get('username', 'User')
            safe_username = escape(str(username))
            safe_initials = escape(str(username)[:2].upper())
            
            # Dynamic Colors based on Plan
            if plan == 'PREMIUM':
                avatar_bg = "linear-gradient(135deg, #F59E0B 0%, #D97706 100%)"
                badge_class = "badge-premium"
            elif plan == 'BASIC':
                avatar_bg = "linear-gradient(135deg, #1E293B 0%, #F59E0B 100%)"
                badge_class = "badge-basic"
            else:
                avatar_bg = "#1E293B"
                badge_class = "badge-free"
            
            # Render Profile Card
            st.markdown(f"""
            <div class="profile-card">
                <div class="avatar" style="background: {avatar_bg};">
                    {safe_initials}
                </div>
                <div class="user-info">
                    <span class="user-label">Signed in as</span>
                    <h4>{safe_username}</h4>
                    <p class="{badge_class}">{plan} PLAN</p>
                </div>
            </div>
            """, unsafe_allow_html=True)

        # --- ADMIN LOGIC INTEGRATION ---
        # We define the default lists first
        menu_options = ["Dashboard", "API Connect", "Subscription", "Settings"]
        menu_icons = ["speedometer2", "cloud-download", "credit-card", "gear"]

        # Check if the logged-in user is the Admin, then add the Admin tab to the lists
        if st.session_state.user_info:
            current_user = st.session_state.user_info.get('username')
            if current_user == "admin" or current_user == "johnny":
                menu_options.append("Customer")
                menu_icons.append("shield-lock-fill")

        # Finally, add the Logout button at the very bottom
        menu_options.append("Logout")
        menu_icons.append("box-arrow-right")
        # -------------------------------

        # 3. Navigation Menu (Keeping YOUR nice custom styles!)
        selected = option_menu(
            menu_title=None,
            options=menu_options, 
            icons=menu_icons, 
            menu_icon="cast", 
            default_index=0,
            styles={
                "container": {
                    "padding": "10px 8px!important",
                    "background": "linear-gradient(180deg, rgba(22,27,38,0.96), rgba(14,20,32,0.98))",
                    "border": "1px solid rgba(245,158,11,0.18)",
                    "border-radius": "8px",
                    "box-shadow": "0 18px 30px rgba(0,0,0,0.22)"
                },
                "icon": {"color": "#FDE68A", "font-size": "18px"}, 
                "nav-link": {
                    "font-size": "15px", 
                    "text-align": "left", 
                    "margin": "6px 0", 
                    "padding": "12px 14px",
                    "border-radius": "8px",
                    "color": "#E8F1FF",
                    "font-weight": "700",
                    "background-color": "transparent",
                    "--hover-color": "rgba(245, 158, 11, 0.14)"
                },
                "nav-link-selected": {
                    "background": "linear-gradient(135deg, #F59E0B 0%, #D97706 100%)", 
                    "color": "#111827",
                    "font-weight": "800",
                    "box-shadow": "0 10px 20px rgba(245, 158, 11, 0.28)"
                }
            }
        )

        # 4. Handle Logout Logic
        if selected == "Logout":
            st.session_state.logged_in = False
            st.session_state.user_info = None
            logger.info("User logged out")
            st.rerun()
            
        return selected
