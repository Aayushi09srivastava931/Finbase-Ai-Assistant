# Deployment

The backend runs on Render and the frontend on Vercel, both on free plans. Push the repository to GitHub first.

## 1. Backend on Render

1. Sign in at [render.com](https://render.com) with GitHub.
2. Choose **New**, then **Blueprint**, and select this repository. Render reads `render.yaml`.
3. When asked, enter:
   - `LLM_API_KEY`: your Gemini API key
   - `FRONTEND_URL`: leave `http://localhost:5173` for now
4. Wait for the build. It installs the dependencies, downloads the embedding model and indexes the PDFs.
5. Open `https://YOUR-SERVICE.onrender.com/api/health`. It should report `"status": "ok"`.

## 2. Frontend on Vercel

1. Sign in at [vercel.com](https://vercel.com) with GitHub and import the repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `VITE_API_URL` with your Render URL, without a trailing slash.
4. Deploy and copy the public URL.

## 3. Connect them

In Render, set `FRONTEND_URL` to the Vercel URL (no trailing slash) and save. Render redeploys.

## 4. Check the public app

Use a private browser window:

- Ask one question from each of the six categories and open a cited source.
- Ask a follow-up, such as "What about senior citizens?" after a fixed deposit rate question.
- Ask "Does FinBase offer a 30-year home loan?" and confirm it says the information was not found.
- Restart the Render service and ask again.

## Free plan limits

- Render stops the service after 15 minutes without traffic. The next request takes about a minute, so open the app before you record or share it.
- Render gives 512 MB of memory, so the hosted backend uses `EMBEDDING_BACKEND=onnx` (same model, no PyTorch).
- Gemini's free tier limits requests per minute and per day. Check your limits in [Google AI Studio](https://aistudio.google.com). Follow-up questions use two requests each.

## Docker (optional)

```bash
docker compose up --build
```

This serves the app at `http://localhost:5173` and reads the key from `backend/.env`.
