# Turn on "Continue with Google" (about 10 minutes, free)

Email + password accounts work out of the box. Google sign-in needs YOUR Google credentials, which nobody else can create for you.

1. Go to https://console.cloud.google.com and create a project (any name).
2. APIs & Services > OAuth consent screen: choose External, enter an app name and your email, save.
   While the app is in "Testing", add the Gmail addresses that should be allowed to sign in under "Test users".
3. APIs & Services > Credentials > Create credentials > OAuth client ID > Application type: Web application.
   Under "Authorized redirect URIs" add exactly:  http://localhost:8501/oauth2callback
   Copy the Client ID and Client secret.
4. In your project folder copy  .streamlit/secrets.toml.example  to  .streamlit/secrets.toml  and paste the values.
   Make a cookie secret with:  python -c "import secrets; print(secrets.token_urlsafe(32))"
5. Install the one extra library:  pip install Authlib
6. Restart the app:  streamlit run app.py   -> a "Continue with Google" button now appears.

Notes
- If the button does not appear, secrets.toml is missing or client_id is empty.
- When you deploy online, add your https address + /oauth2callback as another redirect URI and use it in secrets.toml.
- Never put secrets.toml in a zip, a GitHub repo or a screenshot.
- A Google account and an email/password account with the same email are kept as two separate accounts on purpose (so nobody can claim someone else's email).
