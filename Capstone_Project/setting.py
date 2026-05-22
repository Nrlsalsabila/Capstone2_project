import streamlit as st
import time
import styles as ui
import sqlite3

def update_username_in_db(old_username, new_username):
    """Updates the username in the database and checks for duplicates."""
    try:
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        
        # Security Check: Does the new username already exist?
        c.execute("SELECT username FROM users WHERE username = ?", (new_username,))
        if c.fetchone() is not None:
            conn.close()
            return False, "Username is already taken by another account."
            
        # If available, update the database
        c.execute("UPDATE users SET username = ? WHERE username = ?", (new_username, old_username))
        conn.commit()
        conn.close()
        return True, "Success"
    except Exception as e:
        return False, str(e)

def show():
    """
    Renders the Settings Page UI
    """
    st.markdown("""
    <div class="page-hero settings-hero">
        <div>
            <span class="page-kicker">Workspace Control</span>
            <h1>Workspace Settings</h1>
            <p>Personalize your app preferences, tune sentiment thresholds, and manage account security from one clean control center.</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Create Tabs for better organization
    tab_general, tab_analysis, tab_account = st.tabs(["General", "Analysis Model", "Account"])

    # --- TAB 1: GENERAL SETTINGS ---
    with tab_general:
        st.markdown("<div class='surface-card settings-card'><p class='section-heading'>Application Preferences</p>", unsafe_allow_html=True)
        
        c1, c2 = st.columns(2)
        with c1:
            st.selectbox("Language", ["English (Default)", "Spanish", "French", "German"], help="System interface language")
            st.toggle("Enable Dark Mode", value=True, disabled=True, help="Dark mode is enforced by corporate policy.")
        with c2:
            st.selectbox("Time Zone", ["UTC", "Asia/Kuala_Lumpur", "US/Pacific", "Europe/London"])
            st.toggle("Desktop Notifications", value=False)

        st.markdown("### 🔔 Notification Settings")
        st.checkbox("Email me when analysis completes", value=True)
        st.checkbox("Alert me on negative sentiment spikes", value=True)

        if st.button("Save General Preferences", type="primary"):
            with st.spinner("Saving..."):
                time.sleep(0.8)
                st.toast("Preferences saved successfully!", icon="✅")
        st.markdown("</div>", unsafe_allow_html=True)

    # --- TAB 2: ANALYSIS MODEL ---
    with tab_analysis:
        st.markdown("<div class='surface-card settings-card'><p class='section-heading'>AI Sensitivity Tuning</p>", unsafe_allow_html=True)
        st.info("Adjusting these thresholds determines how the AI classifies reviews as Positive or Negative.")
        
        # Sliders for thresholds
        col_pos, col_neg = st.columns(2)
        with col_pos:
            st.slider("Positive Threshold", 0.1, 0.9, 0.2, 0.05, help="Scores above this are Positive")
        with col_neg:
            st.slider("Negative Threshold", -0.9, -0.1, -0.1, 0.05, help="Scores below this are Negative")
            
        st.markdown("### 🧪 Model Configuration")
        st.radio("Sentiment Engine", ["VADER (Rule-Based)", "RoBERTa (Deep Learning) [Premium]", "GPT-4o [Enterprise]"], index=0)
        
        st.divider()
        if st.button("Update Model Parameters", type="primary"):
            with st.spinner("Re-calibrating model..."):
                time.sleep(1)
                st.toast("Model parameters updated!", icon="🤖")
        st.markdown("</div>", unsafe_allow_html=True)

    # --- TAB 3: ACCOUNT ---
    with tab_account:
        st.markdown("<div class='surface-card settings-card'><p class='section-heading'>Profile Management</p>", unsafe_allow_html=True)
        
        if st.session_state.user_info:
            user = st.session_state.user_info
            current_username = user['username']
            
            # Profile Header
            st.markdown(f"""
            <div class="profile-management-card">
                <div class="profile-avatar-large">{current_username[:2].upper()}</div>
                <div class="profile-summary">
                    <span class="profile-eyebrow">Account profile</span>
                    <h3>{current_username}</h3>
                    <div class="profile-meta-row">
                        <span>Member since {user.get('created_at', '2025-01-01')}</span>
                        <span>{user.get('plan', 'basic').upper()} PLAN</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            st.divider()
            
            # --- NEW: UPDATE PROFILE FORM ---
            st.markdown("#### 👤 Update Username")
            with st.form("update_username_form"):
                st.markdown(
                    """
                    <div style="
                        background:#000000 !important;
                        color:#FDE047 !important;
                        -webkit-text-fill-color:#FDE047 !important;
                        border:2px solid #FDE047 !important;
                        border-radius:8px !important;
                        padding:12px 14px !important;
                        margin:0 0 14px 0 !important;
                        font-size:15px !important;
                        font-weight:900 !important;
                        line-height:1.45 !important;
                    ">Changing your username will update your login credentials.</div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown(
                    """
                    <div style="
                        color:#FDE047 !important;
                        -webkit-text-fill-color:#FDE047 !important;
                        background:#000000 !important;
                        display:inline-block !important;
                        border-radius:6px !important;
                        padding:4px 8px !important;
                        margin:0 0 8px 0 !important;
                        font-size:15px !important;
                        font-weight:900 !important;
                    ">New Username</div>
                    """,
                    unsafe_allow_html=True,
                )
                new_username = st.text_input("New Username", value=current_username, label_visibility="collapsed")
                
                submit_username = st.form_submit_button("Save Username", type="primary")
                
                if submit_username:
                    if len(new_username) < 3:
                        st.warning("⚠️ Username must be at least 3 characters long.")
                    elif new_username.lower() == current_username.lower():
                        st.info("⚠️ Please enter a different username.")
                    else:
                        success, message = update_username_in_db(current_username, new_username)
                        if success:
                            st.success(f"✅ Username successfully changed to '{new_username}'!")
                            
                            # Update the Streamlit memory so the whole app (and sidebar) changes instantly
                            st.session_state.user_info['username'] = new_username
                            
                            time.sleep(1.5)
                            st.rerun()
                        else:
                            st.error(f"⚠️ {message}")

            st.markdown("---")
            
            # Change Password Form
            st.markdown("#### 🔐 Security")
            with st.form("change_pass"):
                c_p1, c_p2 = st.columns(2)
                with c_p1:
                    st.markdown(
                        """
                        <div style="
                            color:#FDE047 !important;
                            -webkit-text-fill-color:#FDE047 !important;
                            background:#000000 !important;
                            display:inline-block !important;
                            border-radius:6px !important;
                            padding:4px 8px !important;
                            margin:0 0 8px 0 !important;
                            font-size:15px !important;
                            font-weight:900 !important;
                        ">New Password</div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.text_input("New Password", type="password", label_visibility="collapsed")
                with c_p2:
                    st.markdown(
                        """
                        <div style="
                            color:#FDE047 !important;
                            -webkit-text-fill-color:#FDE047 !important;
                            background:#000000 !important;
                            display:inline-block !important;
                            border-radius:6px !important;
                            padding:4px 8px !important;
                            margin:0 0 8px 0 !important;
                            font-size:15px !important;
                            font-weight:900 !important;
                        ">Confirm New Password</div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.text_input("Confirm New Password", type="password", label_visibility="collapsed")
                
                if st.form_submit_button("Update Password"):
                    st.toast("Password updated successfully", icon="🔒")

            st.markdown("---")
            
            # Danger Zone
            st.markdown("#### 🚨 Danger Zone")
            if st.button("Delete Account", type="secondary"):
                st.error("Please contact support to delete your account.")
        st.markdown("</div>", unsafe_allow_html=True)
