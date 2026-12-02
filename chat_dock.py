"""Doctor-avatar chat dock (bottom-right on every page). The ONLY place Gemini is used.
Safety stack, in order: crisis/emergency rules (fixed, never AI) -> reviewed guidance -> Gemini only if configured AND the user switched AI on;
Gemini output is JSON-validated and scrubbed of medicine names/doses it was not given (see llm.py)."""
import streamlit as st
import guide as G, llm
from ui import guide_card, _esc

DOCTOR_SVG = """<svg viewBox="0 0 120 190" xmlns="http://www.w3.org/2000/svg" aria-label="Doctor">
<ellipse cx="60" cy="184" rx="34" ry="5" fill="#0b2a3a" opacity=".15"/>
<path d="M38 170v-70c0-10 8-18 18-18h8c10 0 18 8 18 18v70z" fill="#fff" stroke="#c7d6de" stroke-width="2"/>
<rect x="44" y="168" width="12" height="14" rx="3" fill="#1f3b4d"/><rect x="64" y="168" width="12" height="14" rx="3" fill="#1f3b4d"/>
<path d="M52 82l8 22 8-22" fill="#1f7ea8"/><path d="M60 104v66" stroke="#c7d6de" stroke-width="2"/>
<path d="M46 90c-2 14 2 24 12 26" fill="none" stroke="#2b2b2b" stroke-width="3" stroke-linecap="round"/><circle cx="59" cy="119" r="4.5" fill="#9aa9b3" stroke="#2b2b2b" stroke-width="2"/>
<path d="M82 92l22 18" stroke="#fff" stroke-width="13" stroke-linecap="round"/><path d="M82 92l22 18" stroke="#c7d6de" stroke-width="2" stroke-linecap="round" opacity=".7"/><circle cx="106" cy="112" r="7" fill="#f2c9a5"/>
<path d="M38 100l-14 40" stroke="#fff" stroke-width="13" stroke-linecap="round"/><circle cx="23" cy="143" r="7" fill="#f2c9a5"/>
<circle cx="60" cy="52" r="24" fill="#f2c9a5"/><path d="M36 50c0-18 12-28 26-27 14 1 22 12 22 26-6-8-14-12-24-12-9 0-17 4-24 13z" fill="#2b2118"/>
<circle cx="51" cy="54" r="2.6" fill="#2b2118"/><circle cx="69" cy="54" r="2.6" fill="#2b2118"/><path d="M52 65q8 7 16 0" fill="none" stroke="#a5532f" stroke-width="2.4" stroke-linecap="round"/>
<rect x="53" y="24" width="14" height="5" rx="2" fill="#fff" opacity="0"/><path d="M54 14h12M60 8v12" stroke="#d1495b" stroke-width="0"/></svg>"""

CSS = """<style>
.dock-doc{position:fixed;right:22px;bottom:78px;z-index:998;width:104px;pointer-events:none;filter:drop-shadow(0 6px 10px rgba(11,42,58,.25))}
.dock-bubble{position:fixed;right:122px;bottom:150px;z-index:998;max-width:190px;background:#fff;color:#0b2a3a;border:1px solid #c7d6de;border-radius:14px 14px 2px 14px;padding:.5rem .7rem;font-size:.82rem;box-shadow:0 4px 14px rgba(11,42,58,.15);pointer-events:none}
div[data-testid="stPopover"]{position:fixed;right:18px;bottom:18px;z-index:999;width:auto}
div[data-testid="stPopover"]>div>button{border-radius:999px;background:#0A6CD1;color:#fff;border:0;padding:.55rem 1.1rem;font-weight:600;box-shadow:0 6px 16px rgba(22,94,131,.4)}
div[data-testid="stPopoverBody"]{width:min(430px,92vw);max-height:70vh;overflow:auto}
@media (max-width:700px){.dock-doc,.dock-bubble{display:none}}
</style>"""
WELCOME = "Hello, I am Dr. Mediscreen's assistant. Ask me about a symptom, a report or a medicine. I give general guidance, never a diagnosis, and I always point you to a real doctor when it matters."

def render(profile, ai_enabled, save_cb=None):
    st.markdown(CSS + f'<div class="dock-bubble">Questions? Ask me here.</div><div class="dock-doc">{DOCTOR_SVG}</div>', unsafe_allow_html=True)
    msgs = st.session_state.setdefault("dock_msgs", [])
    with st.popover("💬 Ask Dr. Mediscreen"):
        st.markdown("**Dr. Mediscreen's assistant**")
        st.caption("Emergencies are always checked by fixed safety rules first." + (" Questions outside the reviewed topics are answered with AI help." if ai_enabled else ""))
        with st.chat_message("assistant", avatar="🩺"): st.write(WELCOME)
        for m in msgs:
            with st.chat_message(m["role"], avatar="🩺" if m["role"] == "assistant" else None):
                if m["role"] == "user": st.write(m["text"])
                else: st.markdown(m["html"], unsafe_allow_html=True)
        with st.form("dock_form", clear_on_submit=True):
            q = st.text_input("Your question", placeholder="e.g. I have had a fever for 2 days", label_visibility="collapsed", max_chars=600)
            go = st.form_submit_button("Send")
        if go and q.strip():
            q = q.strip(); msgs.append(dict(role="user", text=q))
            try:
                resp = G.respond(q, profile, ai=(llm.health_answer if ai_enabled else None), ai_hint="")
                html = guide_card(resp, lambda s: s)
                if save_cb: save_cb(resp, q, html)
            except Exception:
                html = '<div class="fine2">Sorry, something went wrong. If this is urgent, call 112 or 108.</div>'
            msgs.append(dict(role="assistant", html=html)); st.rerun()
        if msgs and st.button("Clear chat", key="dock_clear"): st.session_state["dock_msgs"] = []; st.rerun()
