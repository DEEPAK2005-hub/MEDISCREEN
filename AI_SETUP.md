# Turn on AI assistance (about 3 minutes, free)

Without AI, MediScreen still works with built-in reviewed guidance (13 common symptoms, text PDFs of lab reports, typed medicines, the sample prescription).
With AI it can: answer ANY health question, explain ANY report (lab, scan, discharge summary, photo), read handwritten prescriptions, explain medicines that are not in the built-in list, and translate into 20 languages.

## Option A: Google Gemini (free key, needs internet)
1. Go to https://aistudio.google.com and sign in with a Google account. Choose "Get API key" and create a key.
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste the key as `gemini_api_key` under `[ai]`.
3. Restart:  `streamlit run app.py`. Inside the app press **Turn on AI assistance** (on the Symptoms, Reports or Prescription page, or the switch in the left menu).

If a model fails, MediScreen automatically tries other Gemini models. If you see "model not found", pick a current Flash model in AI Studio and put its name in `gemini_model`.
Free tier limits are small and change; "daily limit reached" means wait or use another key.
PRIVACY: on Google's free tier, submitted content may be used to improve Google's products. Use only your own papers or sample/fake data, never other people's.

## Option B: Ollama (private, on your own computer)
Install Ollama, run `ollama pull llama3.2-vision`, set `ollama_model = "llama3.2-vision"` in `[ai]` and remove the gemini lines. Nothing leaves your computer; it is slower and reads handwriting less well.

## How it stays safe
- Emergency and crisis words are checked by fixed rules BEFORE any AI is used.
- The AI is told never to diagnose or give doses; replies are checked and any sentence naming a medicine or dose it was not given is removed.
- The AI can raise a report's urgency but can never lower what the fixed rules found.
- Everything the AI writes is labelled "AI-written", escaped before display, and ends with "see a doctor".
- Handwriting: MediScreen shows what it read, marks unclear words, lets the patient correct them and asks them to confirm.
