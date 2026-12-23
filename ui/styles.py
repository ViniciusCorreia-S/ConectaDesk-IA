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
/* tamanhos */
.block-container{max-width:1240px}
.stButton button,[data-testid="stFormSubmitButton"] button{min-height:46px}
[data-testid="stTextInput"] div[data-baseweb="input"],[data-testid="stTextInput"] input{min-height:46px}
/* filtros com a mesma aparência das abas do login */
.st-key-admin_section [data-testid="stRadioGroup"],.st-key-support_filter [data-testid="stRadioGroup"]{gap:24px;flex-wrap:wrap;width:100%;border-bottom:2px solid #D8E0EA}
.st-key-admin_section [data-testid="stRadioGroup"] [data-testid="stRadioOption"],.st-key-support_filter [data-testid="stRadioGroup"] [data-testid="stRadioOption"]{margin:0 0 -2px;padding:8px 0;border-bottom:2px solid transparent;cursor:pointer}
.st-key-admin_section [data-testid="stRadioGroup"] [data-testid="stRadioOption"] div:has(+[data-testid="stMarkdownContainer"]),.st-key-support_filter [data-testid="stRadioGroup"] [data-testid="stRadioOption"] div:has(+[data-testid="stMarkdownContainer"]){display:none}
.st-key-admin_section [data-testid="stRadioGroup"] [data-testid="stRadioOption"]:has(input:checked),.st-key-support_filter [data-testid="stRadioGroup"] [data-testid="stRadioOption"]:has(input:checked){border-bottom-color:#2563A6}
.st-key-admin_section [data-testid="stRadioGroup"] [data-testid="stRadioOption"]:has(input:checked) p,.st-key-support_filter [data-testid="stRadioGroup"] [data-testid="stRadioOption"]:has(input:checked) p,.st-key-admin_section [data-testid="stRadioGroup"] [data-testid="stRadioOption"]:hover p,.st-key-support_filter [data-testid="stRadioGroup"] [data-testid="stRadioOption"]:hover p{color:#2563A6}
[data-testid="stRadioOption"]:has(input:focus-visible){outline:3px solid #0F766E;outline-offset:2px}
/* fundo */
[data-testid="stApp"]{background:linear-gradient(180deg,#E8F0FA 0,#F3F6FA 320px)}
[data-testid="stApp"]:has(.cd-hero){background:radial-gradient(circle at 8% 90%,#0F766E24,transparent 42%),radial-gradient(circle at 92% 8%,#2563A62E,transparent 45%),radial-gradient(#17324D17 1px,transparent 1.5px) 0 0/24px 24px,#F3F6FA}
[data-testid="stApp"]:has(.cd-hero) [data-testid="stHeader"]{background:transparent}
/* login */
.cd-hero{min-height:540px;display:flex;flex-direction:column;justify-content:center;padding:56px 48px}
.cd-hero h1{font-size:2.8rem!important}
.cd-hero p,.cd-hero li{font-size:1.2rem}
@media(max-width:640px){.cd-hero{min-height:0;padding:24px}.cd-hero h1{font-size:2rem!important}}
</style>"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
