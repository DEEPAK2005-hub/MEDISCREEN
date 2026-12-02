# Demo guide (read tonight, 15 minutes)

## Before the demo (tonight, with internet)
1. `pip install -r requirements.txt`, add your Gemini key in `.streamlit/secrets.toml` (AI_SETUP.md), run `streamlit run app.py`.
2. Create your account, then **Account > Set up two-step verification**: scan the QR with Google Authenticator, type the code, save the backup codes.
3. Press **Turn on AI assistance**.
4. Run every demo step below once, in English AND once in Hindi/Kannada. Translations are saved on your computer, so they replay even if the internet is slow.
5. Optional, 5 minutes: `python warm_translations.py hi kn` saves translations of all built-in health text.
6. Record a 2-minute screen video of the full flow as a backup.

## Tomorrow
Use your phone's hotspot if the college Wi-Fi blocks Google. AI answers always need internet (the AI runs on Google's servers). If the internet fails the app says so plainly and still shows its built-in reviewed guidance, and emergency detection keeps working offline.

## Demo order (about 8 minutes)
1. Welcome page: "patient-first platform, not limited to any organ".
2. Sign in: password, then the 6-digit authenticator code (two-step verification). Mention Google sign-in (needs your own Google credentials, GOOGLE_LOGIN_SETUP.md).
3. Symptoms: "I have a cold and sore throat", then an unusual question ("My knee hurts after running", "What foods help low haemoglobin?"), then "chest pain and breathless" to show the emergency rule fires before AI. Then a non-health question to show it politely declines.
4. Reports: upload `sample_reports/ultrasound_report_sample.pdf`: plain-language summary, findings, questions for the doctor, care plan PDF. Switch language to Kannada/Hindi.
5. Prescription: upload `sample_reports/sample_prescription_printed.png` (or a handwritten one), check what was read, correct a word, see the day-at-a-glance table and per-medicine explanation. AI-written explanations are labelled.
6. My health: log a blood pressure reading, show the chart. Account: export/delete data.

## Questions the guide may ask (honest answers)
- Does it diagnose? No. It explains and signposts. Emergency words are matched by fixed rules before any AI.
- Can the AI be wrong? Yes. That is why outputs are labelled, filtered for medicines and doses, cannot lower a rule-based warning, and the patient confirms handwriting.
- Accuracy numbers? Not claimed. Test with several documents and report what you observe, do not quote figures you did not measure.
- Privacy? History is per account; Google's free tier may use submitted content, so use sample data. This is a student prototype and not a medical device.
