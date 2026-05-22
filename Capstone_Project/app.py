import streamlit as st
import pandas as pd
import backend as bk
import styles as ui
import auth
import monitoring
import sidebar      # Module 1
import setting      # Module 2
import subscription # Module 3 
import api_connect  # Module 4 
import translation
from config import AppConfig
import logger as log_setup
import logging
import urllib.request
import urllib.error
import urllib.parse
import re
import gzip
from html import unescape
import admin 

# 1. SETUP
cfg = AppConfig.load()
log_setup.setup_logging()
system_logger = logging.getLogger("app")
st.set_page_config(page_title=cfg.APP_TITLE, page_icon="📊", layout="wide")
ui.apply_custom_css()

# Helper functions for URL-based review extraction
def _normalize_link_url(raw_url: str):
    url = (raw_url or "").strip()
    if not url:
        return None

    parsed = urllib.parse.urlparse(url)
    if not parsed.scheme:
        url = f"https://{url}"
        parsed = urllib.parse.urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    return url

def _extract_page_text_from_url(url: str):
    try:
        request = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.5',
            'Accept-Encoding': 'identity'
        })
        with urllib.request.urlopen(request, timeout=15) as response:
            content_type = response.headers.get('Content-Type', '')
            encoding = response.headers.get_content_charset()
            lower_content_type = content_type.lower()
            readable_types = ("text/", "html", "xml", "json")

            if lower_content_type and not any(t in lower_content_type for t in readable_types):
                return None

            raw_bytes = response.read(250000)

        if raw_bytes.startswith(b'\x1f\x8b'):
            raw_bytes = gzip.decompress(raw_bytes)

        if not encoding:
            match = re.search(r'charset=["\']?([^;"\']+)', content_type, flags=re.I)
            encoding = match.group(1).strip() if match else None

        decode_candidates = [encoding, 'utf-8', 'utf-8-sig', 'cp1252', 'latin-1']
        raw_html = None
        for candidate in [c for c in decode_candidates if c]:
            try:
                decoded = raw_bytes.decode(candidate, errors='replace')
                if raw_html is None or decoded.count('\ufffd') < raw_html.count('\ufffd'):
                    raw_html = decoded
            except LookupError:
                continue

        if raw_html is None or raw_html.count('\ufffd') > max(5, len(raw_html) * 0.02):
            return None

        # Remove scripts/styles and HTML tags
        text = re.sub(r'(?is)<(script|style).*?>.*?</\1>', ' ', raw_html)
        text = re.sub(r'(?s)<[^>]+>', ' ', text)
        text = unescape(text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:20000]
    except urllib.error.HTTPError as e:
        return None
    except urllib.error.URLError as e:
        return None
    except Exception:
        return None

def _looks_readable_text(text: str):
    if not text:
        return False
    if '\ufffd' in text:
        return False
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', text):
        return False

    chars = [c for c in text if not c.isspace()]
    if not chars:
        return False

    alpha_num_ratio = sum(c.isalnum() for c in chars) / len(chars)
    punctuation_ratio = sum(not c.isalnum() for c in chars) / len(chars)
    return alpha_num_ratio >= 0.45 and punctuation_ratio <= 0.45

def _build_review_snippets_from_text(text: str, max_snippets: int = 20):
    if not text:
        return []

    sentences = [
        s.strip()
        for s in re.split(r'(?<=[.!?])\s+', text)
        if 40 < len(s.strip()) <= 600 and _looks_readable_text(s.strip())
    ]
    if not sentences:
        fallback = text[:500].strip()
        return [fallback] if _looks_readable_text(fallback) else []
    return sentences[:max_snippets]

def _run_link_sentiment_analysis(snippets):
    df = pd.DataFrame({'Review': snippets})
    scores, labels = bk.analyze_sentiment_batch(
        df['Review'].astype(str).tolist(),
        cfg.DEFAULT_POSITIVE_THRESHOLD,
        cfg.DEFAULT_NEGATIVE_THRESHOLD
    )
    df['Sentiment Score'] = scores
    df['Sentiment Label'] = labels
    st.session_state.df = df
    st.session_state.analysis_done = True
    st.session_state.data_source = "link"
    if len(scores) > 0:
        st.session_state.monitor.update(sum(scores) / len(scores))

# 2. STATE MANAGEMENT
if 'df' not in st.session_state: st.session_state.df = None
if 'analysis_done' not in st.session_state: st.session_state.analysis_done = False
if 'logged_in' not in st.session_state: st.session_state.logged_in = False
if 'user_info' not in st.session_state: st.session_state.user_info = None
if 'monitor' not in st.session_state: st.session_state.monitor = monitoring.RealTimeMonitor()
if 'analysis_in_progress' not in st.session_state: st.session_state.analysis_in_progress = False
if 'last_uploaded_filename' not in st.session_state: st.session_state.last_uploaded_filename = None
if 'data_source' not in st.session_state: st.session_state.data_source = "upload"

auth_sys = auth.AuthSystem()

# 3. AUTH (LOGIN SCREEN)
if not st.session_state.logged_in:
    # Apply auth-only colors (does not affect dashboard/sidebar)
    ui.apply_auth_only_css()

    # Initialize the memory state to show the login form first
    if 'auth_view' not in st.session_state:
        st.session_state.auth_view = 'login'

    left, right = st.columns([0.92, 1.08], gap="large")
    with left:
        # --- VIEW: LOGIN FORM ---
        if st.session_state.auth_view == 'login':
            st.markdown("""
            <div class="auth-shell">
                <div class="auth-copy">
                    <div class="auth-brand-chip">AI Evaluator Pro</div>
                    <div class="auth-title">Welcome Back</div>
                    <div class="auth-subtitle">Secure sign-in for your AI product intelligence workspace.</div>
                    <div class="auth-description">Enter your work email and password to continue. Your data is protected with advanced AI access controls.</div>
                    <div class="auth-trust-row">
                        <span>Sentiment AI</span>
                        <span>Secure access</span>
                        <span>Live insights</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            with st.form("login_form"):
                u = st.text_input("Work Email")
                p = st.text_input("Password", type="password")
                if st.form_submit_button("Sign In with AI-Auth", use_container_width=True):
                    success, user = auth_sys.login(u, p)
                    if success:
                        st.session_state.logged_in = True
                        st.session_state.user_info = user
                        st.rerun()
                    else: 
                        st.error("Invalid credentials")
            
            if st.button("Don't have an account? Register here", use_container_width=True):
                st.session_state.auth_view = 'register'
                st.rerun()

        # --- VIEW: REGISTER FORM ---
        elif st.session_state.auth_view == 'register':
            st.markdown("""
            <div class="auth-shell">
                <div class="auth-copy">
                    <div class="auth-brand-chip">AI Evaluator Pro</div>
                    <div class="auth-title">Create Account</div>
                    <div class="auth-subtitle">Start analyzing reviews with your AI-powered dashboard.</div>
                    <div class="auth-note">Create your workspace access with a secure username and password.</div>
                    <div class="auth-trust-row">
                        <span>Fast setup</span>
                        <span>Review intelligence</span>
                        <span>Private workspace</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            with st.form("reg_form"):
                e = st.text_input("Work Email")
                u = st.text_input("Username")
                p = st.text_input("Password", type="password")
                p2 = st.text_input("Retype Password", type="password")
                
                if st.form_submit_button("Create Account", use_container_width=True):
                    if p != p2:
                        st.error("⚠️ Passwords do not match! Please try again.")
                    elif len(p) == 0:
                        st.warning("⚠️ Password cannot be empty.")
                    else:
                        s, m = auth_sys.register(e, u, p)
                        if s: 
                            st.success("🎉 Created! Redirecting to Login...")
                            system_logger.info(f"New user: {u}")
                            
                            # THE REDIRECT LOGIC
                            import time
                            time.sleep(1.5) # Wait 1.5 seconds so they can read the success message
                            st.session_state.auth_view = 'login' # Flip the view back to Login
                            st.rerun() # Refresh the page instantly
                        else: 
                            st.error(m)
            
            if st.button("Already have an account? Log In", use_container_width=True):
                st.session_state.auth_view = 'login'
                st.rerun()

    with right:
        st.markdown("""
        <div class="auth-visual">
            <div class="auth-orbit auth-orbit-one"></div>
            <div class="auth-orbit auth-orbit-two"></div>
            <div class="auth-device">
                <div class="auth-device-bar">
                    <span></span><span></span><span></span>
                </div>
                <div class="auth-login-card">
                    <div class="auth-avatar"></div>
                    <div class="auth-password-line"></div>
                    <div class="auth-password-line short"></div>
                </div>
            </div>
            <div class="auth-shield">
                <div class="auth-shield-lock"></div>
            </div>
            <div class="auth-leaf-group">
                <span></span><span></span><span></span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    st.stop()

# 4. RENDER SIDEBAR
selected = sidebar.show_sidebar()

# --- ROUTING LOGIC (Clean & Modular) ---
if selected == "Admin":
    # Double security check to prevent people from forcing their way in
    current_user = st.session_state.user_info.get('username')
    if current_user == "admin" or current_user == "johnny":
        admin.show()
    else:
        st.error("🔒 Access Denied. Administrator privileges required.")
    st.stop()

if selected == "Customer":
    # Double security check
    current_user = st.session_state.user_info.get('username')
    if current_user == "admin" or current_user == "johnny":
        admin.show()  # Still calls admin.py, but the tab is named Customer!
    else:
        st.error("🔒 Access Denied. Administrator privileges required.")
    st.stop()

if selected == "Settings":
    setting.show()
    st.stop()

if selected == "Subscription":
    subscription.show()
    st.stop()

if selected == "API Connect":
    api_connect.show()
    # If analysis finishes in the API module, we fall through to the dashboard results below.
    if not st.session_state.analysis_done:
        st.stop()

# 5. DASHBOARD (Main View)
if selected == "Dashboard":
    st.markdown("""
    <div class="dashboard-hero">
        <div>
            <span class="dashboard-kicker">Review Intelligence</span>
            <h1>Product Insights Dashboard</h1>
            <p>Analyze customer reviews from a product link or CSV upload, then turn sentiment into clear product decisions.</p>
        </div>
        <div class="dashboard-hero-panel">
            <div class="hero-panel-number">AI</div>
            <div>
                <strong>Sentiment Engine</strong>
                <span>Positive, negative, and neutral trends</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # --- Link-based AI review feature ---
    st.markdown("<div class='dashboard-control-panel'>", unsafe_allow_html=True)
    st.markdown("<p class='section-heading'>🔗 Analyze a Product Link</p>", unsafe_allow_html=True)
    link_url = st.text_input("Paste the product or review page URL below", placeholder="https://example.com/product-reviews")
    analyze_link_btn = st.button("Analyze Link", type="primary")

    if analyze_link_btn:
        if not link_url:
            st.warning("Please enter a link to analyze.")
        else:
            normalized_url = _normalize_link_url(link_url)
            if not normalized_url:
                st.warning("That does not look like a usable web link. Try pasting the full page URL.")
            else:
                with st.spinner("Fetching and analyzing page content..."):
                    page_text = _extract_page_text_from_url(normalized_url)
                    if not page_text:
                        st.warning("I could not read that page. It may be private, blocked, or not a normal web page.")
                    else:
                        snippets = _build_review_snippets_from_text(page_text)
                        if not snippets:
                            st.warning("I found the page, but there was not enough readable text to analyze.")
                        else:
                            try:
                                _run_link_sentiment_analysis(snippets)
                                st.success("Link analysis complete! Scroll down to view the results.")
                            except Exception:
                                system_logger.exception("Link analysis failed")
                                st.warning("I could not finish analyzing this link. Please try another page with readable reviews.")

    st.markdown("<hr style='margin: 1.5rem 0;'>", unsafe_allow_html=True)
    
    # --- Main CSV uploader ---
    st.markdown("<p class='section-heading'>📂 Load Data</p>", unsafe_allow_html=True)
    uploaded_file = st.file_uploader("Upload CSV File", type="csv", help="Limit 200MB per file")
    st.markdown("</div>", unsafe_allow_html=True)

    analyze_btn = False
    
    if uploaded_file:
        try:
            if st.session_state.last_uploaded_filename != uploaded_file.name:
                st.session_state.analysis_done = False
                st.session_state.df = None
                st.session_state.last_uploaded_filename = uploaded_file.name
                st.session_state.data_source = "upload"
            
            if st.session_state.df is None or st.session_state.data_source != "upload":
                df = bk.load_data(uploaded_file)
                if df is not None:
                    plan = st.session_state.user_info.get('plan', 'free')
                    row_limit = 10 if plan == 'free' else 500 if plan == 'basic' else 1000000
                    if len(df) > row_limit:
                        st.toast(f"Limit Reached: Truncating to {row_limit} rows", icon="⚠️")
                        df = df.head(row_limit)
                    df.index += 1
                    st.session_state.df = df
                    st.session_state.data_source = "upload"
            
            analyze_btn = st.button("🚀 Run Analysis", type="primary")
            
        except Exception as e:
            st.error(f"Error: {e}")
    else:
        if st.session_state.data_source != 'api':
            st.markdown("""
            <div class="dashboard-empty-state">
                <div class="empty-icon">CSV</div>
                <div>
                    <h3>Upload a CSV file above to begin analysis.</h3>
                    <p>Your file should include a <strong>Review</strong> column. After upload, run analysis to generate sentiment charts, metrics, and exportable reports.</p>
                    <div class="empty-steps">
                        <span>1. Upload CSV</span>
                        <span>2. Run Analysis</span>
                        <span>3. Review Insights</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

    # Run Analysis
    if analyze_btn:
        with st.spinner("Analyzing..."):
            df = st.session_state.df
            # Calls backend which uses translation automatically
            scores, labels = bk.analyze_sentiment_batch(
                df['Review'].astype(str).tolist(), 
                cfg.DEFAULT_POSITIVE_THRESHOLD, 
                cfg.DEFAULT_NEGATIVE_THRESHOLD
            )
            st.session_state.df['Sentiment Score'] = scores
            st.session_state.df['Sentiment Label'] = labels
            if len(scores) > 0: st.session_state.monitor.update(sum(scores)/len(scores))
            st.session_state.analysis_done = True
            st.rerun()

# 6. RESULTS DISPLAY
if st.session_state.analysis_done and st.session_state.df is not None:
    df = st.session_state.df
    metrics = bk.calculate_metrics(df)
    
    st.markdown("---")
    c1, c2 = st.columns([1, 2])
    with c1:
        pct = metrics['positive_percentage']
        bg, msg = ("#16A34A", "Excellent") if pct > 70 else ("#F97316", "Average") if pct > 50 else ("#DC2626", "Poor")
        st.markdown(f"<div class='verdict-box' style='background-color:{bg}'><h3>{msg}</h3></div>", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
        <div class="metrics-row">
            <div class="custom-metric positive">
                <div class="metric-title">Positive</div>
                <div class="metric-value">{metrics['positive_percentage']:.1f}%</div>
            </div>
            <div class="custom-metric negative">
                <div class="metric-title">Negative</div>
                <div class="metric-value">{metrics['negative_percentage']:.1f}%</div>
            </div>
            <div class="custom-metric neutral">
                <div class="metric-title">Neutral</div>
                <div class="metric-value">{metrics['neutral_percentage']:.1f}%</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    t1, t2, t3 = st.tabs(["Charts", "Monitor", "Data"])
    with t1:
        c1, c2 = st.columns(2)
        with c1: st.plotly_chart(bk.plot_sentiment_distribution(df), use_container_width=True)
        with c2: st.plotly_chart(bk.plot_score_histogram(df, cfg.DEFAULT_POSITIVE_THRESHOLD, cfg.DEFAULT_NEGATIVE_THRESHOLD), use_container_width=True)
    with t2:
        if st.session_state.user_info.get('plan') == 'premium':
            st.plotly_chart(st.session_state.monitor.create_live_chart(), use_container_width=True)
        else:
            st.warning("🔒 Monitor is Premium only."); st.markdown("[Upgrade](#subscription)")
    with t3:
        st.dataframe(df)
        plan = st.session_state.user_info.get('plan', 'free')
        if plan == 'free': st.error("🔒 Export locked.")
        else:
            r_gen = bk.ReportGenerator()
            c_x1, c_x2 = st.columns(2)
            with c_x1: st.download_button("PDF Report", r_gen.generate_pdf_report(df, metrics), "report.pdf")
            with c_x2:
                if plan == 'premium': st.download_button("Excel Report", r_gen.generate_excel_report(df, metrics), "report.xlsx")
                else: st.button("Excel (Premium)", disabled=True)

ui.show_footer()

