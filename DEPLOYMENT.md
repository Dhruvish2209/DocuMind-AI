# Deploying DocuMind AI

Your app is ready for public users:
- **Private by default**: each visitor gets an isolated session — nobody can see another person's files or chats.
- **Technical details hidden**: clean interface, friendly error messages, and server-side logging only.
- **Upload protection**: 25 MB max per file, 10 files per upload, and Streamlit error details turned off via `.streamlit/config.toml`.

> **Important Security Note:** Never upload `.env`, `.streamlit/secrets.toml`, or `data/` to GitHub. They are already ignored in `.gitignore`.

---

## Option 1: Streamlit Community Cloud (Free & Easiest — ~5 minutes)

1. **Push your code to GitHub**
   ```powershell
   cd "D:\AI ML\Projects\DocuMindAI"
   git add .
   git commit -m "Prepare DocuMind AI for deployment"
   git push origin main
   ```

2. **Deploy on Streamlit Cloud**
   - Go to [https://share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
   - Click **Create app** → pick your **DocuMindAI** repo, branch `main`, and main file `Home.py`.
   - Click **Advanced settings** → **Secrets** and paste:
     ```toml
     GOOGLE_API_KEY = "your_gemini_api_key_here"
     ```
   - Click **Deploy**. Your public URL will be live in 2–4 minutes!

---

## Option 2: Docker (Render / Railway / Fly.io / Hugging Face Spaces)

Build and run locally or on any Docker host:

```powershell
docker build -t documind-ai .
docker run -p 8501:8501 -e GOOGLE_API_KEY=your_gemini_api_key_here documind-ai
```

On **Render / Railway / Hugging Face Spaces (Docker)**:
1. Connect your GitHub repo.
2. Select **Dockerfile** as the build method.
3. Add environment variable `GOOGLE_API_KEY`.
4. Deploy on port `8501` (for Hugging Face Spaces, set `app_port: 8501` in the Space README YAML).

---

## Local Single-User Mode (Optional)

By default every browser session is private and isolated. If you want your own local computer to keep the same notebooks across browser refreshes, add this line to your `.env`:

```env
DOCUMIND_SINGLE_USER=1
```

Do **not** set `DOCUMIND_SINGLE_USER=1` on a public deployment.
