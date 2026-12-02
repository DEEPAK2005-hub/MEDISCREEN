"""Health Guide: safety-first symptom guidance. Order of checks: crisis -> emergency -> medicine/dose request -> topic -> fallback.
Rule-based on a curated knowledge base (no live AI model), so it cannot invent advice. General information only; never a diagnosis."""
import re
try:
    import knowledge_ml as KM
except Exception: KM = None
try:
    import symptoms_ml as SML
except Exception: SML = None
from urllib.parse import quote_plus

NUMBERS = "Call 112 (national emergency number) or 108 (ambulance), or go to the nearest emergency department now."
CRISIS = re.compile(r"suicid|kill myself|end my life|want to die|self[- ]?harm|hurt myself|don'?t want to live", re.I)
EMERGENCY = [
 ("chest pain or pressure", r"chest (pain|pressure|tightness)|pain in (my )?chest|heart attack"),
 ("severe breathing difficulty", r"can'?t breathe|cannot breathe|difficulty breathing|trouble breathing|shortness of breath|short of breath|gasping"),
 ("possible stroke", r"face (is )?droop|slurred speech|can'?t speak|sudden(ly)? (weak|numb)|weakness (on|in) one side|paralys|stroke"),
 ("heavy bleeding", r"heavy bleeding|bleeding (a lot|heavily|won'?t stop)|vomit(ing)? blood|blood in (my )?vomit|cough(ing)? (up )?blood"),
 ("loss of consciousness or seizure", r"unconscious|passed out|unresponsive|not responding|seizure|convulsion|\bfits\b"),
 ("poisoning or overdose", r"poison|overdose|swallowed (a lot|too many)|drank (phenyl|acid|pesticide|bleach)"),
 ("severe allergic reaction", r"(swelling|swollen) (of )?(my )?(face|lips|tongue|throat)|throat (is )?(closing|swelling)|anaphyla"),
 ("sudden severe headache", r"worst headache|sudden severe headache|thunderclap"),
 ("sudden severe testicle or groin pain (possible twisted testicle)", r"(sudden|suddenly|severe|excruciating|unbearable).{0,40}(testicl|testes|testis|scrot)|(testicl|testes|testis|scrot).{0,40}(sudden|suddenly|excruciating|unbearable)"),
 ("sudden loss of vision", r"sudden(ly)? (lost|loss of|blind|went blind)|lost (my )?vision suddenly"),
 ("serious injury", r"severe burn|head injury|bone (is )?(sticking|exposed)|serious accident"),
 ("back pain with loss of bladder or bowel control", r"(lost|loss of|can'?t control) (bladder|bowel)"),
 ("pregnancy with bleeding or severe pain", r"pregnan\w*.{0,40}(bleeding|severe pain)|(bleeding|severe pain).{0,40}pregnan"),
 ("unwell newborn or infant", r"(baby|infant|newborn).{0,40}(fever|not feeding|breathing|unresponsive)"),
]
EMERGENCY = [(n, re.compile(r, re.I)) for n, r in EMERGENCY]
MEDREQ = re.compile(r"\bdos(e|age)\b|how many (mg|tablets?|pills?)|\d+\s?mg\b|which (medicine|tablet|antibiotic|drug)|\bprescribe|\bantibiotics?\b|what (medicine|tablet) (should|can) i", re.I)

def yt(q): return "https://www.youtube.com/results?search_query=" + quote_plus(q)

# kind: lifestyle (always shown) | home | ayurveda (hidden when restricted)
T = lambda **k: k
TOPICS = {
 "fever": T(title="Fever", level="GREEN", kw=r"fever|temperature|feverish|chills|bukhar", doctor="General physician",
   intro="Fever is the body's response to infection or inflammation. Many fevers settle within a few days, but only a doctor can say what is causing yours.",
   steps=["Rest and drink fluids regularly, unless a doctor has told you to limit fluids.", "Wear light clothing and keep the room comfortably cool.", "Note the temperature twice a day and how many days it has lasted.", "Ask a pharmacist or doctor before taking any fever medicine, and about the right dose."],
   warn=["Fever for more than 3 days, or above 39.4 C (103 F)", "Stiff neck, rash, confusion, severe headache or breathlessness", "Fever in a baby under 3 months, in pregnancy, or in someone with kidney, heart or diabetes problems", "Very little urine, or you cannot keep fluids down"],
   remedies=[("lifestyle", "Rest and regular sips of water, oral rehydration solution or soup.", ""), ("ayurveda", "Tulsi (holy basil) and ginger tea.", "Traditional use; limited scientific evidence. It does not treat the cause of fever.")],
   video="fever home care when to see a doctor"),
 "cold_cough": T(title="Cold, cough or congestion", level="GREEN", kw=r"\bcold\b|cough|runny nose|blocked nose|congestion|sneez|khansi", doctor="General physician",
   intro="Most colds are caused by viruses and improve in about a week. Antibiotics do not help viral colds.",
   steps=["Rest and drink warm fluids.", "Keep away from smoke and dust, and cover coughs and sneezes.", "Wash hands often to avoid passing it on.", "See a doctor if a cough lasts more than 2 to 3 weeks."],
   warn=["Breathlessness, wheeze or chest pain", "Fever for more than 3 days", "Coughing blood or thick green-yellow phlegm with fever", "Symptoms in a baby, an older adult, or someone with lung, heart, kidney or diabetes problems"],
   remedies=[("lifestyle", "Rest, and warm fluids such as water or clear soup.", ""), ("home", "Steam inhalation for 5 to 10 minutes, keeping the water away from children to avoid burns.", ""), ("home", "Honey in warm water can soothe a cough. Not for children under 1 year; count the sugar if you have diabetes.", ""), ("ayurveda", "Tulsi and ginger tea, or turmeric milk (haldi doodh) at night.", "Traditional use; limited scientific evidence.")],
   video="common cold cough home care doctor explains"),
 "sore_throat": T(title="Sore throat", level="GREEN", kw=r"sore throat|throat pain|throat (is )?(hurts|painful|itchy)|swallow(ing)? (hurts|pain)", doctor="General physician or ENT doctor",
   intro="Sore throats are usually viral and settle in a few days. Some are caused by bacteria and need a doctor's check.",
   steps=["Sip warm fluids and rest your voice.", "Gargle with warm salt water a few times a day.", "Avoid smoking, very cold drinks and spicy food while it hurts.", "See a doctor if it lasts more than a week."],
   warn=["Difficulty swallowing saliva, drooling or trouble breathing", "High fever with white patches on the tonsils", "Swelling of the neck or a muffled voice", "Repeated sore throats"],
   remedies=[("lifestyle", "Warm fluids and rest.", ""), ("home", "Warm salt-water gargle.", ""), ("ayurveda", "Ginger-honey in warm water. Mulethi (licorice) tea is also used traditionally.", "Traditional use; limited evidence. Avoid licorice with high blood pressure or kidney disease.")],
   video="sore throat home care when to see a doctor"),
 "headache": T(title="Headache", level="GREEN", kw=r"headache|head ache|head pain|migraine|sir dard", doctor="General physician (neurologist if it keeps returning)",
   intro="Most headaches are tension-type or related to sleep, hydration, stress or eye strain, and are not serious.",
   steps=["Rest in a quiet, dim room and drink water.", "Keep regular meals and sleep, and take screen breaks.", "A cool or warm compress and a gentle neck stretch can help.", "Avoid taking painkillers on most days; if you need them often, see a doctor."],
   warn=["Sudden, severe 'worst ever' headache", "Headache with fever and stiff neck, or after a head injury", "Weakness, vision changes, confusion or trouble speaking", "A headache pattern that is getting worse over days or weeks"],
   remedies=[("lifestyle", "Water, regular sleep, regular meals and short breaks from screens.", ""), ("ayurveda", "Gentle head and neck massage and slow breathing (pranayama).", "Traditional use; evidence is limited but the risk is low.")],
   video="tension headache relief doctor explains"),
 "acidity": T(title="Acidity or indigestion", level="GREEN", kw=r"acidity|heartburn|indigestion|acid reflux|gas problem|bloating|stomach burn|gastric", doctor="General physician or gastroenterologist",
   intro="Acidity and indigestion are common and often linked to meal size, timing and food choices.",
   steps=["Eat smaller meals and avoid lying down for 2 to 3 hours after eating.", "Cut back on very spicy, fried or oily food, caffeine and alcohol.", "Raise the head end of your bed a little if symptoms are worse at night.", "See a doctor if it lasts more than 2 weeks."],
   warn=["Black stools or vomiting blood", "Trouble swallowing or food getting stuck", "Unplanned weight loss", "Chest pain or pain spreading to the arm or jaw (treat as an emergency)"],
   remedies=[("lifestyle", "Smaller, earlier dinners and fewer trigger foods.", ""), ("ayurveda", "Jeera (cumin) or saunf (fennel) water after meals.", "Traditional use; limited scientific evidence.")],
   video="acidity heartburn lifestyle tips doctor"),
 "diarrhea": T(title="Diarrhoea or loose motions", level="YELLOW", kw=r"diarrh|loose motion|loose stool|watery stool|stomach upset|vomiting|vomit", doctor="General physician",
   intro="Diarrhoea is often caused by a stomach infection or food. The main danger is losing too much water and salts.",
   steps=["Sip oral rehydration solution (ORS) often, in small amounts.", "Keep eating light foods such as rice, banana and curd as you tolerate them.", "Wash hands and keep food and water clean.", "See a doctor if it lasts more than 2 days, or sooner for children and older adults."],
   warn=["Blood in the stool or severe stomach pain", "Signs of dehydration: very dry mouth, dizziness, very little urine", "High fever, or vomiting that does not stop", "Any diarrhoea in a baby, young child, pregnant woman or older adult"],
   remedies=[("lifestyle", "ORS in frequent small sips; it matters more than any other measure.", ""), ("home", "Salted buttermilk, rice water or coconut water to help with fluids.", "")],
   video="diarrhea ORS rehydration how to prepare"),
 "constipation": T(title="Constipation", level="GREEN", kw=r"constipat|hard stool|not passing stool|difficulty passing stool", doctor="General physician",
   intro="Constipation is usually related to low fibre, low fluids or low activity.",
   steps=["Eat more fruit, vegetables, pulses and whole grains.", "Drink water through the day, unless a doctor has told you to limit fluids.", "Stay active and keep a regular toilet routine.", "See a doctor if it lasts more than 3 weeks."],
   warn=["Blood in the stool", "Severe stomach pain or swelling", "Unplanned weight loss", "A sudden change in bowel habit after age 50"],
   remedies=[("lifestyle", "More fibre, water and a daily walk.", ""), ("home", "Isabgol (psyllium husk) in water is a fibre supplement with good evidence.", ""), ("ayurveda", "Triphala is used traditionally.", "Limited evidence; ask a doctor first if you take regular medicines.")],
   video="constipation relief diet and habits doctor"),
 "fatigue": T(title="Tiredness or weakness", level="GREEN", kw=r"tired|fatigue|weakness|weak\b|no energy|low energy|exhaust", doctor="General physician",
   intro="Tiredness is very common and often related to sleep, stress or diet, but it can also point to anaemia, diabetes or thyroid problems.",
   steps=["Keep regular sleep and wake times.", "Eat balanced meals with protein and iron-rich foods such as pulses and leafy vegetables.", "Walk daily and drink enough water.", "If it lasts more than 2 weeks, ask for basic blood tests (blood sugar, haemoglobin, thyroid)."],
   warn=["Tiredness with breathlessness, pale skin or swelling", "Unplanned weight loss, fever or night sweats", "Very high thirst and frequent urination", "Low mood that lasts more than 2 weeks"],
   remedies=[("lifestyle", "Regular sleep, balanced meals and a daily walk.", ""), ("ayurveda", "Yoga and pranayama.", "Traditional practice; moderate evidence for stress and wellbeing.")],
   video="always tired causes and when to see a doctor"),
 "back_pain": T(title="Back pain", level="GREEN", kw=r"back pain|backache|lower back|spine pain|neck pain|kamar dard", doctor="General physician, orthopaedic doctor or physiotherapist",
   intro="Most back pain is muscular and improves within a few weeks. Staying gently active usually helps more than bed rest.",
   steps=["Keep moving with short, gentle walks; avoid long bed rest.", "A hot or cold pack for 15 minutes can ease pain.", "Check your sitting posture and take breaks from long sitting.", "See a doctor if it lasts more than 4 to 6 weeks."],
   warn=["Numbness or weakness in the legs", "Loss of bladder or bowel control (emergency)", "Pain after a fall or injury", "Fever, or pain that is worst at night and does not ease"],
   remedies=[("lifestyle", "Gentle walking and regular position changes.", ""), ("ayurveda", "Gentle yoga such as cat-cow, only if pain-free; stop if it hurts more.", "Traditional practice; some evidence for chronic low back pain.")],
   video="lower back pain exercises physiotherapist"),
 "stress_sleep": T(title="Stress, anxiety or poor sleep", level="GREEN", kw=r"stress|anxi|can'?t sleep|cannot sleep|insomnia|sleep problem|panic|worried|overthink|low mood|feeling down", doctor="General physician, counsellor or psychiatrist",
   intro="Stress and sleep problems are common and often improve with routine and support. Talking to someone you trust helps.",
   steps=["Keep fixed sleep and wake times and avoid caffeine after noon.", "Switch screens off an hour before bed.", "Walk or exercise daily, and talk to a friend or family member.", "If low mood or worry lasts more than 2 weeks, speak to a doctor or counsellor."],
   warn=["Low mood or worry that stops you from daily life", "Panic attacks that keep returning", "Using alcohol or substances to cope", "Any thought of harming yourself: call Tele-MANAS 14416 or 112 now"],
   remedies=[("lifestyle", "Fixed sleep routine, daily walk and time with people you trust.", ""), ("ayurveda", "Slow breathing (pranayama), yoga nidra or meditation.", "Traditional practices; moderate evidence for stress.")],
   video="stress relief breathing exercise guided"),
 "diabetes_concern": T(title="Blood sugar or diabetes", level="YELLOW", kw=r"diabet|\bsugar\b|blood sugar|sugar level|high sugar|hba1c|prediabet|glucose", doctor="General physician or diabetologist", lifestyle_only=True,
   intro="Blood sugar can only be judged with a test. A single reading or a symptom is not enough to say whether someone has diabetes.",
   steps=["Get a fasting glucose or HbA1c test at a lab to confirm.", "If you already take diabetes medicines, do not change or stop them without your doctor.", "Aim for about 30 minutes of walking on most days and cut back on sugary drinks and sweets.", "Choose whole grains, pulses and vegetables for most meals."],
   warn=["Extreme thirst, frequent urination and unexplained weight loss", "Vomiting, drowsiness or confusion with high sugar", "Very low sugar: shaking, sweating, confusion", "Foot wounds that are not healing"],
   remedies=[("lifestyle", "Daily walking, whole grains, pulses, vegetables and fewer sugary drinks.", ""), ("lifestyle", "Regular sleep and gradual weight loss if you are overweight.", "")],
   video="type 2 diabetes lifestyle changes doctor explains"),
 "bp_concern": T(title="Blood pressure", level="YELLOW", kw=r"blood pressure|\bbp\b|hypertens|high pressure|low pressure", doctor="General physician or cardiologist", lifestyle_only=True,
   intro="Blood pressure needs repeated, correctly taken readings. One high reading does not confirm hypertension.",
   steps=["Sit quietly for 5 minutes, then measure twice and note the readings.", "Cut down on salt and packaged food, and eat more fruit and vegetables.", "Walk regularly, avoid tobacco and limit alcohol.", "Take repeated readings to your doctor; do not stop BP medicines on your own."],
   warn=["Reading of 180/120 or higher, or high BP with chest pain, vision changes or breathlessness (emergency)", "Persistent readings of 140/90 or higher", "Severe headache with high BP", "Dizziness or fainting"],
   remedies=[("lifestyle", "Less salt, more fruit and vegetables, daily walking, no tobacco.", ""), ("lifestyle", "Slow breathing and relaxation can help you stay calm.", "")],
   video="how to lower blood pressure naturally doctor"),
 "urinary": T(title="Burning or frequent urination", level="YELLOW", kw=r"burning (while|when|during)? ?(urinat|urine|peeing|pee)|urine infection|\buti\b|frequent urinat|painful urinat|burning urine|burning sensation.{0,20}urin", doctor="General physician, urologist or gynaecologist",
   intro="Burning or frequent urination is often a urinary infection, but it needs a urine test to be sure.",
   steps=["Drink water regularly, unless a doctor has told you to limit fluids.", "Do not hold urine for long.", "Get a urine test; do not use leftover antibiotics.", "See a doctor within a day or two."],
   warn=["Fever, chills or back and side pain", "Blood in the urine", "Symptoms in pregnancy, in children, or in men", "If you have diabetes or kidney disease"],
   remedies=[("lifestyle", "Regular water intake and not holding urine.", "")],
   video="urinary tract infection symptoms and treatment doctor explains"),
 "scrotal_pain": T(title="Testicle or scrotal pain or swelling", level="YELLOW", kw=r"testicl|testes|testis|scrot|\\bballs?\\b.{0,15}(pain|hurt|swoll)", doctor="Urologist (or a general physician first)",
   intro="Pain, heaviness, swelling or a lump in the testicle can come from infection, a fluid collection, a hernia, an injury or, less often, a twisted testicle or a growth. Pain that has lasted weeks or months needs a proper examination, and often an ultrasound, to find the cause. It is common, and most causes can be treated.",
   steps=["See a doctor, ideally a urologist, within the next few days. Ask whether you need an examination of the area, a urine test and a scrotal ultrasound.", "Before the visit, note how long it has lasted, which side it is on, whether there is swelling or a lump, and whether you have fever, burning urine or discharge.", "Wear snug, supportive underwear and avoid heavy lifting and hard exercise until you have been examined.", "Do not squeeze or massage the area, and do not start any medicine on your own."],
   warn=["Sudden, severe pain, especially with nausea or vomiting. A twisted testicle needs emergency care within a few hours", "Swelling, redness or warmth together with fever or chills", "A hard lump, or a testicle that feels bigger, heavier or different", "Pain after an injury, or pain with blood in the urine"],
   remedies=[("lifestyle", "Supportive underwear and rest from heavy lifting until you have been examined.", "")],
   video="testicular pain causes and when to see a doctor"),
 "joint_pain": T(title="Joint, knee or muscle pain", level="GREEN", kw=r"knee|joint|ankle|wrist|elbow|muscle pain|arthritis|ghutne", doctor="General physician or orthopaedic doctor",
   intro="Joint and muscle pain is common and often follows overuse, a minor strain, or wear and tear. Pain that lasts more than a couple of weeks, keeps returning or comes with swelling should be examined.",
   steps=["Rest the painful joint and avoid the movement that hurts, but keep gently moving it so it does not stiffen.", "Note when it hurts (morning, after walking, at night), whether it swells, and any recent fall or injury.", "Maintain a healthy weight and wear comfortable footwear, which reduces strain on the knees and ankles.", "See a doctor if it lasts more than 2 weeks or keeps coming back."],
   warn=["A hot, red, very swollen joint, especially with fever", "You cannot put weight on the leg, or the joint looks out of shape after an injury", "Pain at night that wakes you, or pain with unexplained weight loss", "Numbness, weakness or tingling in the limb"],
   remedies=[("lifestyle", "Gentle movement and rest in turns; a warm or cool pack for 15 minutes can ease it.", "")],
   video="knee pain causes and exercises doctor explains"),
 "skin_rash": T(title="Skin rash or itching", level="GREEN", kw=r"rash|itch|hives|pimple|acne|ringworm|khujli|skin allergy|fungal", doctor="General physician or dermatologist",
   intro="Rashes and itching have many causes, such as allergy, heat, fungal infection, insect bites or skin conditions. The look of a rash alone cannot tell the cause, so a doctor should see it if it does not settle.",
   steps=["Keep the area clean and dry and try not to scratch.", "Stop any new soap, cream, cosmetic or detergent you started just before it began.", "Wear loose cotton clothes and note anything that makes it better or worse.", "Do not apply steroid or leftover creams without a doctor's advice. See a doctor if it lasts more than a week."],
   warn=["Rash with fever, or one that spreads quickly", "Blisters, open sores, or pain in the rash", "Swelling of the face, lips or tongue, or trouble breathing (emergency)", "A rash that began after a new medicine"],
   remedies=[("lifestyle", "Loose cotton clothing and keeping the skin clean and dry.", "")],
   video="skin rash causes when to see a dermatologist"),
 "toothache": T(title="Toothache or gum problem", level="YELLOW", kw=r"tooth|teeth|gum|dental|daant|jaw", doctor="Dentist",
   intro="Tooth and gum pain usually comes from decay, infection or gum disease. It rarely goes away on its own, so a dentist should check it.",
   steps=["Rinse your mouth gently with lukewarm salt water and brush softly.", "Avoid very hot, cold or sugary food on that side.", "Book a dentist visit in the next few days.", "Do not put any tablet or substance on the gum or tooth."],
   warn=["Swelling of the face or jaw", "Fever, or trouble swallowing or opening the mouth", "Pus or a bad taste with severe pain", "Pain after an injury to the tooth or jaw"],
   remedies=[("lifestyle", "Warm salt-water rinses and gentle brushing.", "")],
   video="toothache causes and dentist advice"),
 "eye_problem": T(title="Eye pain, redness or watering", level="YELLOW", kw=r"eyes?\\b|vision|aankh|conjunctiv", doctor="Eye doctor (ophthalmologist)",
   intro="Red, watery or painful eyes may be an infection, an allergy, dryness or strain. Eyes can be harmed quickly, so a doctor should look at anything that is painful or affects sight.",
   steps=["Wash your hands often, do not rub the eye, and remove contact lenses until it settles.", "Do not share towels or make-up, and do not use leftover eye drops.", "See an eye doctor within a day or two if it is painful, sticky or not improving."],
   warn=["Sudden loss of vision or blurring, or seeing flashes", "Severe pain, or sensitivity to light", "A chemical splash (rinse with clean water for 15 minutes and go to emergency care) or an injury to the eye", "Swelling around the eye with fever"],
   remedies=[("lifestyle", "Clean hands, no eye rubbing, and a clean cool cloth over closed eyes.", "")],
   video="red eye causes when to see a doctor"),
 "ear_problem": T(title="Ear pain or blocked ear", level="YELLOW", kw=r"\\bear\\b|earache|kaan|ears\\b", doctor="ENT doctor",
   intro="Ear pain or a blocked ear often comes with a cold or infection, or from wax. Putting things in the ear can make it worse.",
   steps=["Keep the ear dry and do not put oil, drops, cotton buds or anything else inside it.", "See a doctor within a day or two if the pain continues or hearing is reduced."],
   warn=["Discharge, blood or pus from the ear", "Sudden hearing loss, or dizziness", "Swelling or redness behind the ear", "High fever with ear pain"],
   remedies=[("lifestyle", "Keep the ear dry and avoid inserting anything.", "")],
   video="ear pain causes and when to see an ENT doctor"),
 "menstrual": T(title="Period pain or irregular periods", level="YELLOW", kw=r"period|menstru|cramps|menses", doctor="Gynaecologist",
   intro="Period pain and irregular cycles are common and have many causes, including hormones, stress and thyroid problems. A missed period can also mean pregnancy.",
   steps=["Track the dates of your periods and how heavy they are for a few months.", "If a period is late and pregnancy is possible, a home pregnancy test is a sensible first step.", "A warm pack and rest can ease cramps.", "See a gynaecologist if cycles stay irregular for three months, or the pain interferes with daily life."],
   warn=["Soaking a pad every hour, or passing large clots", "Severe pain, fainting or dizziness", "Bleeding or severe pain when pregnant (emergency)", "No period for three months or more"],
   remedies=[("lifestyle", "A warm pack, rest, and keeping a simple period diary.", "")],
   video="period pain and irregular periods doctor explains"),
}
for k, v in TOPICS.items(): v["rx"] = re.compile(v["kw"], re.I)

def _videos(topic_key):
    q = TOPICS[topic_key]["video"]; return [("Doctor explanations on YouTube", yt(q + " AIIMS OR Mayo Clinic OR NHS")), ("More videos on this topic", yt(q))]

def profile_context(profile):
    """-> (lines to show, restricted). Restricted = stated conditions or an elevated screening result: basic self-care only."""
    if not profile: return [], False
    lines, chronic = [], False
    conds = [c for c in profile.get("conditions", []) if c]
    if conds:
        chronic = True
        lines.append("You told us you have: " + ", ".join(c.lower() for c in conds) + ". Because of this, only basic self-care is shown, and herbal or home preparations should be checked with your doctor first.")
    if profile.get("band") in ("HIGH", "ELEVATED"):
        chronic = True
        lines.append(f"Your {profile['organ'].lower()} screening estimate was {profile['band'].lower()} risk, so please raise any new symptom with your doctor sooner.")
        lab = [l for l in profile.get("labels", []) if l][:2]
        qs = ["What could be causing my result, and do I need confirmatory tests?", "Is any home remedy or herbal product unsafe for me?"]
        if lab: qs.insert(1, "Why were my " + " and ".join(x.lower() for x in lab) + " important in this result?")
        lines.append("Questions to ask your doctor: " + " | ".join(qs))
    return lines, chronic

AI_NOTE = "Written by AI (Google Gemini) using safety rules, so it can make mistakes and is not a diagnosis. Emergencies are checked first by fixed rules."
LEVEL_OF = {"self_care": "GREEN", "see_doctor_soon": "YELLOW", "see_doctor_today": "YELLOW", "emergency": "RED"}

def _from_ai(d, restricted, ctx, notes):
    if not d["in_scope"]:
        return dict(level="INFO", title="That is outside what I can help with", intro="I can only help with health and medical questions. Try asking about a symptom, a report, a medicine you were prescribed, or a health habit.",
                    steps=["Describe the symptom or question, and how long it has been going on."], warn=[], doctor=None, remedies=[], remedy_note="", videos=[], context=ctx, notes=notes)
    level = LEVEL_OF[d["urgency"]]
    if restricted and level == "GREEN": level = "YELLOW"
    steps = list(d["steps"])
    if level == "RED": steps = [NUMBERS] + steps
    elif d["urgency"] == "see_doctor_today": steps = ["Please see a doctor today."] + steps
    rem = [("lifestyle" if restricted else "home", x, "") for x in d["home"]] + [("ayurveda", re.sub(r"^traditional use, limited evidence:\s*", "", x, flags=re.I), "Traditional use; limited scientific evidence.") for x in (d["traditional"] if not restricted else [])]
    q = d["video"]; vids = [("Doctor explanations on YouTube", yt(q + " AIIMS OR Mayo Clinic OR NHS")), ("More videos on this topic", yt(q))] if (q and level != "RED") else []
    rnote = ("Because of your health details, only basic self-care is shown. Ask your doctor before any herbal or home preparation." if restricted else
             "Home and traditional items have limited scientific evidence and do not replace medical care. Avoid them in pregnancy, in young children, or if you take regular medicines, unless your doctor agrees.") if rem else ""
    extra = [AI_NOTE] + ([("A question that would help me: " + d["follow_up"])] if d["follow_up"] else [])
    return dict(level=level, title=d["title"], intro=d["summary"] or "Here is what I can tell you.", steps=steps, warn=d["warn"], doctor=d["doctor"] or None, remedies=rem, remedy_note=rnote, videos=vids, context=ctx, notes=extra + notes)

def _analysis(t):
    """Run the local symptom model. -> (analysis dict for display, ranked topic keys, other) or (None, [], None) if the model file is missing."""
    if SML is None or not SML.available(): return None, [], None
    try: a = SML.analyze(t)
    except Exception: return None, [], None
    names = lambda k: TOPICS[k]["title"] if k in TOPICS else {"not_covered": "Not covered yet", "non_health": "Not a health question", "unsure": "Unsure"}.get(k, k)
    rows = [dict(text=r["text"], negated=r["negated"], label=("severity or timing note" if (r["top"] == "non_health" and SML.SEVERE.search(r["text"]) or SML.WORSE.search(r["text"]) or SML.DURATION.search(r["text"]) and r["p"] < .9) else (names(r["top"]) if r["top"] else "")), p=r["p"]) for r in a["clauses"]]
    info = dict(uncertain=a.get("uncertain", False), torn=[(c, names(x), names(y)) for c, x, y in a.get("torn", [])], found=[(names(k), p) for k, p in a["topics"]], other=a["other"], rows=rows, duration=a["duration"], severe=a["severe"], worse=a["worse"])
    return info, [k for k, _ in a["topics"]], a["other"]

CUE = re.compile(r"\b(what|how|why|which|who|is|are|can|could|does|do|will|should)\b", re.I)
ROUTE_INTENTS = {"inheritance", "risk", "tests", "outlook", "causes", "prevention", "treatment"}

import difflib
_NAMES = {}
def _covered(K, i0, t, raw=None):
    """True if some name of topic i0 appears in the question: every word of the name matches a question word (typos allowed)."""
    if not _NAMES:
        for n, o in zip(K["names"], K["owner"]): _NAMES.setdefault(int(o), []).append(n)
    qw = [w for w in KM.tokens(t)]
    for n in _NAMES.get(i0, []):
        nw = [w for w in n.split() if w not in KM.STOP]
        if len(n.replace(" ", "")) <= 4 and not re.search(r"\b" + re.escape(n.upper()) + r"\b", raw or ""): continue     # short abbreviations (ARMS, MS) only count when typed in capitals
        if nw and all(any(difflib.SequenceMatcher(None, w, x).ratio() >= .85 for x in qw) for w in nw): return True
    return False

def _knowledge(t, ctx, notes, info, force=False):
    """NIH knowledge engine (MedQuAD). Returns a response dict or None when it should not answer."""
    if KM is None or not KM.available(): return None
    try:
        K = KM.load(); its = KM.intents_of(t, K); a = KM.answer(t, k=3, K=K); name, body, fused = KM.topic_scores(t, K)
    except Exception: return None
    docs = K["kb"]["docs"]; top = a["topics"]
    if not top: return None
    i0 = next((i for i, *_ in top if float(name[i]) >= 0.6 and _covered(K, i, t, t)), top[0][0]); strong = float(name[i0]) >= 0.6 and _covered(K, i0, t, t)
    if not force and not (strong and CUE.search(t) and its[0] in ROUTE_INTENTS): return None
    if not strong: return None                       # only answer when the topic's own name is in the question; never guess a disease from a vague description
    # pick the stored answer matching the asked intent (several if the person asked two things)
    pairs = K["kb"]["pairs"]; shown = []
    for it in its:
        j = next((j for j in K["by_doc"].get(i0, []) if KM.INTENT_OF.get(pairs[j]["qtype"], "information") == it), None)
        if j is not None and j not in shown: shown.append(j)
    asked_missing = False
    if not shown:
        asked_missing = True
        j = next((j for j in K["by_doc"].get(i0, []) if pairs[j]["qtype"] == "information"), (K["by_doc"].get(i0) or [None])[0])
        if j is None: return None
        shown = [j]
    d = docs[i0]
    kb = dict(topic=d["focus"], url=d["url"], source={"GARD": "NIH Genetic and Rare Diseases Information Center", "GHR": "NIH MedlinePlus Genetics", "MPlusHealthTopics": "NIH MedlinePlus", "NINDS": "NIH National Institute of Neurological Disorders and Stroke", "NIDDK": "NIH National Institute of Diabetes and Digestive and Kidney Diseases",
                    "CancerGov": "National Cancer Institute", "NHLBI": "NIH National Heart, Lung, and Blood Institute", "CDC": "US Centers for Disease Control and Prevention", "NIHSeniorHealth": "NIH SeniorHealth"}.get(d["source"], "NIH"),
              items=[(KM.INTENT_LABEL.get(KM.INTENT_OF.get(pairs[j]["qtype"], "information"), "Overview"), pairs[j]["q"], pairs[j]["a"]) for j in shown],
              alt=[(docs[i]["focus"], docs[i]["url"]) for i, *_ in top[:3] if float(name[i]) >= 0.6 and i != i0 and docs[i]["focus"].lower() != d["focus"].lower()], strong=strong,
              also=[(KM.INTENT_LABEL.get(KM.INTENT_OF.get(pairs[j]["qtype"], "information"), "Overview"), pairs[j]["q"]) for j in K["by_doc"].get(i0, []) if j not in shown][:6])
    return dict(level="INFO", title=d["focus"], intro="Here is what NIH health pages say about this. Please check it is the topic you meant.", steps=[], warn=[], doctor=None, remedies=[], remedy_note="", videos=[], context=ctx,
                notes=notes + (["NIH has no separate page for that exact question on this topic, so the overview is shown."] if asked_missing else []) + ["General information from public health sources, not a diagnosis or advice for you personally. A doctor should interpret it for your situation."], analysis=info, kb=kb)

def respond(text, profile=None, ai=None, ai_hint=""):
    """ai: optional function (question, profile_dict, restricted) -> dict (llm.health_answer). Emergency and crisis checks always run first and never use AI."""
    t = (text or "").strip()
    if not t: return None
    ctx, chronic = profile_context(profile)
    if CRISIS.search(t):
        return dict(level="RED", title="You are not alone, and help is available now", intro="I am really sorry you are going through this. Please reach out to someone right now.",
                    steps=["Call Tele-MANAS on 14416 (free mental health helpline in India) or 112 for emergencies.", "Tell a family member or friend near you what you are feeling and ask them to stay with you.", "If you are in immediate danger, go to the nearest emergency department."],
                    warn=[], doctor=None, remedies=[], remedy_note="", videos=[], context=[], notes=["Please confirm helpline numbers on the official Tele-MANAS or government site."])
    hits = [n for n, rx in EMERGENCY if rx.search(t)]
    if hits:
        return dict(level="RED", title="This may be an emergency", intro="What you describe (" + ", ".join(hits) + ") can be life-threatening and needs urgent care in person.",
                    steps=[NUMBERS, "Do not wait for this guide or drive yourself if you feel unwell.", "Tell the people around you and unlock your phone for the paramedics."],
                    warn=[], doctor="Emergency medical care", remedies=[], remedy_note="", videos=[], context=ctx, notes=[])
    med = bool(MEDREQ.search(t)); notes = ["General information only, not a diagnosis."]
    if med: notes.insert(0, "I cannot recommend medicines or doses. Please ask a doctor or pharmacist, who can check your age, weight, allergies and other medicines.")
    if chronic or re.search(r"kidney|heart", t, re.I): notes.append("Advice about drinking more fluids may not suit people with kidney or heart conditions. Ask your doctor how much fluid is right for you.")
    info, ml_ranked, ml_other = _analysis(t)
    ai_err = ""
    kr = _knowledge(t, ctx, notes, info, force=(not ml_ranked))          # a disease named in the question is looked up even if the symptom model calls it 'not a health question'
    if kr is not None: return kr
    if ai is not None and not ml_ranked and ml_other != "non_health":   # AI switches itself on only for what the reviewed topics and NIH pages cannot answer
        prof = {k: v for k, v in (profile or {}).items() if k in ("conditions", "age", "sex") and v}
        try: d = ai(SML.clean(t) if SML else t, prof, chronic)
        except Exception as e: ai_err = str(e)
        else:
            r = _from_ai(d, chronic, ctx, notes); r["analysis"] = info; return r
    if ai_err: notes.insert(0, "AI assistance was not available (" + ai_err.rstrip(".") + "), so this is reviewed guidance only.")
    if ml_ranked: ranked = ml_ranked                                  # the trained model decides which topics apply
    elif info is not None and ml_other == "non_health":
        return dict(level="INFO", title="That is outside what I can help with", intro="I can only help with health questions. Describe a symptom, a report, or a prescription.", steps=["Tell me what you feel, where, and for how long."], warn=[], doctor=None, remedies=[], remedy_note="", videos=[], context=ctx, notes=notes, analysis=info)
    elif info is not None and ml_other == "not_covered":
        return dict(level="INFO", title="I do not have reviewed guidance for that symptom yet", intro="I understood that you are describing a health problem, but it is outside the topics I have reviewed guidance for (fever, cold and cough, sore throat, headache, acidity, loose motions, constipation, tiredness, back pain, joint pain, skin rash, toothache, eye and ear problems, period problems, testicle pain, stress and sleep, blood sugar, blood pressure, urinary symptoms). I will not guess.",
                    steps=["Please see a doctor, or a pharmacist for minor problems, and describe how long you have had it and how bad it is.", "If it is severe, sudden or getting worse, go to a doctor the same day."], warn=[], doctor="General physician", remedies=[], remedy_note="", videos=[], context=ctx, notes=notes, analysis=info)
    else:
        scores = {k: len(v["rx"].findall(t)) for k, v in TOPICS.items()}; ranked = sorted([k for k in scores if scores[k]], key=lambda k: -scores[k])
    if not ranked:
        why = ("I could not reach the AI service (" + ai_err.rstrip(".") + "). ") if ai_err else (ai_hint + " " if ai_hint else "")
        return dict(level="INFO", title="I am not sure what you mean yet", intro=why + "I could not match that to a topic I have reviewed guidance for. Could you say what you feel, where, and for how long? For example: \"burning in my stomach after meals for 3 days\". If it is worrying you, a doctor is the right person to examine it.",
                    steps=["Describe the main symptom, how long you have had it and how bad it is.", "If it is severe, sudden or getting worse, see a doctor rather than waiting.", "For medicines or doses, speak to a doctor or pharmacist."],
                    warn=[], doctor=None, remedies=[], remedy_note="", videos=[], context=ctx, notes=notes, analysis=info)
    k = ranked[0]; tp = TOPICS[k]; level = tp["level"]
    if chronic and level == "GREEN": level = "YELLOW"
    restricted = chronic or tp.get("lifestyle_only", False)
    rem = [(kind, txt, note) for kind, txt, note in tp["remedies"] if not restricted or kind == "lifestyle"]
    rnote = ("Because of your health details or this topic, only basic self-care is shown. Ask your doctor before any herbal or home preparation." if restricted else
             "Home and Ayurvedic items are traditional, have limited scientific evidence, and do not replace medical care. Avoid them in pregnancy, in young children, or if you take regular medicines, unless your doctor agrees.")
    if len(ranked) > 1: notes.append("You also mentioned: " + ", ".join(TOPICS[x]["title"].lower() for x in ranked[1:3]) + ". Ask about each one separately for the best answer.")
    steps, warn, title, intro = list(tp["steps"]), list(tp["warn"]), tp["title"], tp["intro"]
    for k2 in ranked[1:3]:                                   # symptoms together: add the other topics' first steps and warning signs
        t2 = TOPICS[k2]; title += " + " + t2["title"].split(",")[0].lower()
        steps += [s for s in t2["steps"][:2] if s not in steps]; warn += [w for w in t2["warn"][:2] if w not in warn]
        if t2["level"] == "YELLOW": level = "YELLOW"
    if info and info.get("uncertain"):                        # the model is torn between two topics: say so and ask, do not over-commit
        c, x, y = info["torn"][0]
        notes.append(f"I am not certain: what you wrote could fit \"{x}\" or \"{y}\". The guidance below follows the closest match.")
        steps.append(f"To help me be sure: is your main problem closer to {x.lower()} or {y.lower()}? Tell me where you feel it, since when, and anything that makes it better or worse.")
    if info:
        if info["severe"] or info["worse"]:
            if level == "GREEN": level = "YELLOW"
            steps.insert(0, "You said this is severe or getting worse, so please see a doctor soon rather than waiting.")
        if re.search(r"(\d+|two|three|four|five|six|seven|several|few)\s*(week|weeks|month|months|year|years)", info["duration"] or "", re.I): 
            if level == "GREEN": level = "YELLOW"
            notes.append("Symptoms lasting weeks need a doctor's check.")
    return dict(level=level, title=title, intro=intro, steps=steps, warn=warn, doctor=tp["doctor"], remedies=rem, remedy_note=rnote, videos=_videos(k), context=ctx, notes=notes, analysis=info)
