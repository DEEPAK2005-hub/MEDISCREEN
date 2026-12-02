"""Entry experience: animated loader, portal chooser, and the split-screen sign-in layout. Original artwork (inline SVG), no photos."""
import streamlit as st
from ui import PULSE

CSS = """<style>
[data-testid="stHeader"],[data-testid="stToolbar"],footer{display:none!important}
.block-container{padding:0!important;max-width:100%!important}
[data-testid="stHorizontalBlock"]{gap:0!important}
.hero{position:relative;min-height:100vh;overflow:hidden;background:linear-gradient(160deg,#083F78 0%,#009FC2 55%,#0FB5A6 100%)}
.hero svg.scene{position:absolute;inset:0;width:100%;height:100%}
.hero:after{content:"";position:absolute;left:0;right:0;bottom:0;height:46%;background:linear-gradient(to top,rgba(6,44,66,.96) 15%,rgba(6,44,66,.75) 55%,rgba(6,44,66,0));pointer-events:none}
.hero .cap{z-index:2;position:absolute;left:2.2rem;right:2rem;bottom:2.2rem;color:#fff}
.hero .cap h2{color:#fff;font-size:clamp(1.6rem,2.8vw,2.5rem);margin:0 0 .35rem;line-height:1.1}.hero .cap p{margin:0;color:#DDF6F1;font-size:1.02rem;max-width:34ch}
.hero .tags{display:flex;gap:.5rem;flex-wrap:wrap;margin-top:.8rem}.hero .tags span{background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);backdrop-filter:blur(6px);border-radius:999px;padding:.2rem .7rem;font-size:.8rem;color:#fff}
.fl{transform-box:fill-box;transform-origin:center;animation:flt 6s ease-in-out infinite}.fl.b{animation-delay:1.5s}.fl.c{animation-delay:3s}
@keyframes flt{0%,100%{transform:translateY(0)}50%{transform:translateY(-14px)}}
.cl{animation:drift 40s linear infinite}@keyframes drift{from{transform:translateX(-40px)}to{transform:translateX(60px)}}
[data-testid="stColumn"]:has(.rpmark){padding:clamp(1.4rem,4vw,3.2rem) clamp(1.2rem,5vw,3.8rem)!important;min-height:100vh;display:flex;flex-direction:column;justify-content:center;background:#fff}
.rp{display:block}
.rp .lg{display:flex;align-items:center;gap:.6rem;font-family:'Bricolage Grotesque',sans-serif;font-weight:700;font-size:1.7rem;color:#083F78;margin-bottom:1.4rem}
.rp h1{font-size:clamp(1.8rem,3vw,2.4rem);margin:.1rem 0 .3rem;color:#0A2A4A}.rp p.sub{color:#4A6272;margin:0 0 1.3rem}
[class*="st-key-pt_"] button,[class*="st-key-dc_"] button{height:92px!important;border-radius:16px!important;font-size:1.45rem!important;justify-content:flex-start!important;padding-left:1.6rem!important;border:1px solid #D2E3E8!important;background:#fff!important;color:#0A2A4A!important;box-shadow:0 4px 14px rgba(11,60,93,.07);transition:all .2s}
[class*="st-key-pt_"] button{border-left:8px solid #009FC2!important}[class*="st-key-dc_"] button{border-left:8px solid #1B6FD1!important}
[class*="st-key-pt_"] button:hover,[class*="st-key-dc_"] button:hover{transform:translateY(-3px);box-shadow:0 12px 28px rgba(11,60,93,.16)}
.chip2{display:inline-block;font-size:.75rem;font-weight:700;padding:.1rem .6rem;border-radius:999px;background:#E3F6F1;color:#0857A8;margin-bottom:.4rem}
.ld{position:fixed;inset:0;z-index:999999;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1rem;background:linear-gradient(160deg,#083F78,#009FC2 60%,#0FB5A6);animation:ldout .6s ease 2s forwards}
@keyframes ldout{to{opacity:0;visibility:hidden}}
.ld .mk{width:92px;height:92px;border-radius:26px;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.4);display:flex;align-items:center;justify-content:center;animation:ldp 1.2s ease-in-out infinite}
@keyframes ldp{0%,100%{transform:scale(1);box-shadow:0 0 0 0 rgba(255,255,255,.35)}50%{transform:scale(1.07);box-shadow:0 0 0 22px rgba(255,255,255,0)}}
.ld .mk svg{width:52px;height:52px}.ld b{color:#fff;font-family:'Bricolage Grotesque',sans-serif;font-size:2rem;letter-spacing:-.01em}.ld small{color:#DDF6F1}
.ld .pg{width:min(260px,60vw);height:6px;border-radius:99px;background:rgba(255,255,255,.25);overflow:hidden}.ld .pg i{display:block;height:100%;width:0;background:#fff;border-radius:99px;animation:ldbar 1.9s ease-out forwards}
@keyframes ldbar{to{width:100%}}
.ld svg.ec{width:min(320px,70vw);height:36px}.ld svg.ec path{stroke-dasharray:420;animation:ecd 1.6s linear infinite}@keyframes ecd{from{stroke-dashoffset:420}to{stroke-dashoffset:0}}
@media(max-width:900px){.hero{display:none}[data-testid="stColumn"]:has(.rpmark){min-height:auto}}
</style>"""

def scene(role="patient"):
    acc = "#1B6FD1" if role == "doctor" else "#009FC2"
    return f'''<div class="hero"><svg class="scene" viewBox="0 0 800 1000" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
<defs><linearGradient id="sk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#083F78"/><stop offset=".55" stop-color="#009FC2"/><stop offset="1" stop-color="#7BD3B8"/></linearGradient>
<linearGradient id="bd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#DDF0F2"/></linearGradient></defs>
<rect width="800" height="1000" fill="url(#sk)"/>
<circle cx="610" cy="210" r="86" fill="#FFF3BF" opacity=".92"/><circle cx="610" cy="210" r="130" fill="#FFF3BF" opacity=".14"/>
<g class="cl" fill="#fff" opacity=".85"><ellipse cx="170" cy="150" rx="90" ry="26"/><ellipse cx="230" cy="130" rx="60" ry="26"/><ellipse cx="480" cy="300" rx="80" ry="22"/><ellipse cx="540" cy="282" rx="50" ry="22"/></g>
<g opacity=".16" fill="#fff"><circle cx="90" cy="520" r="3"/><circle cx="700" cy="420" r="3"/><circle cx="400" cy="90" r="3"/></g>
<path d="M0 760 Q200 700 400 745 T800 720 V1000 H0Z" fill="#0A6B7A" opacity=".55"/>
<g transform="translate(0,-90)"><rect x="150" y="440" width="500" height="340" rx="10" fill="url(#bd)"/><rect x="300" y="380" width="200" height="400" rx="10" fill="#fff"/>
<rect x="330" y="300" width="140" height="90" rx="16" fill="{acc}"/><rect x="392" y="318" width="16" height="54" rx="3" fill="#fff"/><rect x="373" y="337" width="54" height="16" rx="3" fill="#fff"/>
<g fill="#BFE3EA">{"".join(f'<rect x="{x}" y="{y}" width="34" height="46" rx="5"/>' for x in (180, 232, 284 + 0, 530, 582) for y in (480, 560, 640) if not (300 <= x <= 500))}</g>
<g fill="#BFE3EA">{"".join(f'<rect x="{x}" y="{y}" width="30" height="40" rx="5"/>' for x in (322, 360, 398, 436, 474 - 0) for y in (420, 490, 560))}</g>
<rect x="360" y="660" width="80" height="120" rx="8" fill="{acc}" opacity=".9"/><rect x="396" y="660" width="8" height="120" fill="#fff" opacity=".7"/>
</g><rect x="0" y="780" width="800" height="220" fill="#0A5565"/><rect x="0" y="780" width="800" height="14" fill="#0FB5A6" opacity=".7"/>
<g fill="#1E8F6B"><circle cx="90" cy="740" r="46"/><rect x="84" y="740" width="12" height="52" fill="#0F5E4A"/><circle cx="720" cy="735" r="52"/><rect x="714" y="735" width="12" height="55" fill="#0F5E4A"/><circle cx="650" cy="760" r="32"/></g>
<g class="fl"><circle cx="150" cy="330" r="34" fill="#fff" opacity=".95"/><path d="M150 348 C128 330 130 312 142 310 C148 309 150 314 150 314 C150 314 152 309 158 310 C170 312 172 330 150 348Z" fill="#E5484D"/></g>
<g class="fl b"><circle cx="680" cy="470" r="30" fill="#fff" opacity=".95"/><rect x="662" y="462" width="36" height="16" rx="8" fill="{acc}"/><rect x="680" y="462" width="18" height="16" rx="8" fill="#F5B83D"/></g>
<g class="fl c"><circle cx="100" cy="560" r="28" fill="#fff" opacity=".95"/><path d="M90 548 v14 a10 10 0 0 0 20 0 v-14" fill="none" stroke="{acc}" stroke-width="4" stroke-linecap="round"/><circle cx="100" cy="578" r="5" fill="{acc}"/></g>
<path d="M0 640 H210 L228 640 L242 612 L258 668 L274 626 L288 640 H800" fill="none" stroke="#fff" stroke-width="3" opacity=".35"/></svg>
<div class="cap"><h2>Care you can understand</h2><p>Your symptoms, reports and prescriptions explained simply, with safety checks you can trust.</p><div class="tags"><span>Runs locally</span><span>Rule-based safety</span><span>Doctor review</span></div></div></div>'''

def loader():
    return f'''<div class="ld"><div class="mk">{PULSE}</div><b>MediScreen</b>
<svg class="ec" viewBox="0 0 320 36"><path d="M0 20 H90 L102 20 L112 4 L124 34 L134 12 L144 20 H320" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
<div class="pg"><i></i></div><small>Preparing a secure space for you</small></div>'''

def chooser(to_auth, as_guest):
    st.markdown(CSS, unsafe_allow_html=True)
    if not st.session_state.get("_ld_done"):
        st.markdown(loader(), unsafe_allow_html=True); st.session_state["_ld_done"] = True
    L, R = st.columns([1.15, 1])
    with L: st.markdown(scene("patient"), unsafe_allow_html=True)
    with R:
        st.markdown(f'<div class="rpmark"></div><div class="rp"><div class="lg">{PULSE} MediScreen</div><span class="chip2">Welcome</span><h1>Who is visiting?</h1><p class="sub">Choose your portal to continue to sign in.</p></div>', unsafe_allow_html=True)
        pad = st.container()
        with pad:
            a, b, c = st.columns([0.08, 0.84, 0.08])
            with b:
                st.button("Patient  Login", key="pt_login", on_click=to_auth, args=("signin", "patient"), width="stretch")
                st.write(""); st.button("Doctor  Login", key="dc_login", on_click=to_auth, args=("signin", "doctor"), width="stretch")
                st.write(""); st.button("Try without an account", key="w_guest2", on_click=as_guest, width="stretch")
                st.markdown('<p class="fine" style="margin-top:1rem">New here? Choose a portal, then select Create account. MediScreen is a student research prototype and does not diagnose. Emergency: 112 or 108.</p>', unsafe_allow_html=True)

def auth_layout(role):
    """Returns the right-hand column for the sign-in form; the left shows artwork."""
    st.markdown(CSS, unsafe_allow_html=True)
    L, R = st.columns([1.15, 1]); 
    with L: st.markdown(scene(role), unsafe_allow_html=True)
    with R: st.markdown('<div class="rpmark"></div>', unsafe_allow_html=True)
    return R
