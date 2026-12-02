
# MediScreen: patient health companion
A platform where patients check and understand their health. It explains, it does not diagnose, and it never replaces a doctor.
Ask any health question | understand ANY medical report (lab, scan, discharge summary, photo) | read handwritten prescriptions and explain each medicine | 20 languages | health log | private accounts with two-step verification and Google sign-in.

## Run
    pip install -r requirements.txt
    streamlit run app.py
Then copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and add your Gemini key (AI_SETUP.md). Optional: Google sign-in (GOOGLE_LOGIN_SETUP.md).

## Files
app.py, ui.py, views.py (screens) | db.py (accounts, two-step verification, private storage) | guide.py (symptom safety rules + reviewed guidance) | llm.py (AI layer + safety filters) | report_reader.py, care.py (report reading, severity, care plans) | meds.py (medicine knowledge, timings) | docs.py (PDF/HTML documents) | warm_translations.py (saves translations for offline use)
legacy_organ_models/ holds the earlier kidney/heart/diabetes prediction code and results. The app no longer uses it.
Keep data/ and .streamlit/secrets.toml private.

## Demo without surprises
See DEMO_GUIDE.md.

# MEDISCREEN
AN INTELLIGENT MEDICAL ASSISTENCE PLATFORM

