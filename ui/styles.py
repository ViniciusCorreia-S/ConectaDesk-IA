"""CSS central. Os seletores data-testid foram escritos para o Streamlit 1.68.0."""
import streamlit as st

CSS = """<style>
.block-container{max-width:1100px;padding-top:4rem}
h1{font-size:1.9rem!important} h2,h3{font-size:1.3rem!important}
[data-testid="stForm"],[data-testid="stMetric"],[data-testid="stExpander"] details{
 background:#fff;border:1px solid #D8E0EA;border-radius:12px;box-shadow:0 1px 3px #17324d0f}
[data-testid="stMetric"]{padding:16px;height:100%}
[data-testid="stMetricLabel"] p{white-space:normal}
.cd-head{border-bottom:1px solid #D8E0EA;margin-bottom:8px}
.cd-head h2{margin:0;padding:0} .cd-head p{color:#475569}
.cd-hero{background:#17324D;border-radius:14px;padding:40px 32px;border-bottom:6px solid #0F766E}
.cd-hero h1,.cd-hero p,.cd-hero li{color:#fff}
[class*="st-key-msg_user"] [data-testid="stChatMessage"]{flex-direction:row-reverse;background:#DBEAFE;margin-left:auto;width:85%}
[class*="st-key-msg_bot"] [data-testid="stChatMessage"]{background:#fff;border:1px solid #D8E0EA;border-left:4px solid #0F766E;width:92%}
button:focus-visible,input:focus-visible,textarea:focus-visible,[role="tab"]:focus-visible{outline:3px solid #0F766E!important;outline-offset:2px}
section[data-testid="stSidebar"] button:focus-visible{outline-color:#fff!important}
@media(max-width:640px){.cd-hero{padding:24px}[class*="st-key-msg_"] [data-testid="stChatMessage"]{width:100%}}
</style>"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
