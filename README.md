<p align="center">
  <img src="docs/logo.jpg" alt="F1 Chatbot Logo" width="760" />
</p>

# F1 Knowledge Chatbot

A ChatGPT-style Formula 1 Knowledge Chatbot built with **React + Vite + Tailwind CSS**, **FastAPI**, **FastF1**, and **Gemini API**. It answers strictly using **real FastF1 telemetry/timing data** and a curated **FIA Formula 1 knowledge base** (`backend/data/f1_knowledge.json`) — never guessing stats.

## System Flow & Architecture

<p align="center">
  <img src="docs/system-flow.jpg" alt="F1 Chatbot System Flow" width="820" />
</p>

1. **Step 1 — Classify & Fetch**:
   - **STATS**: Fetches real qualifying/race lap times, tire stints, pit stops, and lap-by-lap race control events from **FastF1** (cached locally in `data/cache`, or `/tmp/f1_cache` on Vercel).
   - **KNOWLEDGE**: Searches `backend/data/f1_knowledge.json` for F1 rules (DRS, Safety Car, VSC, Red/Yellow/Blue flags, Track Limits, Parc Ferme, Cost Cap), formats, points, tires, strategy terms, drivers, teams, champions, and 24 circuits.
   - **COMPARISON**: Fetches real driver race pace or season stats from FastF1 and pairs them with driver profiles.
2. **Step 2 — Grounded Phrasing**:
   - Sends only verified data to the **Gemini API** (`GEMINI_API_KEY` in `.env`, with `OPENAI_API_KEY` or deterministic grounded formatting fallback) so numbers and facts are never hallucinated.

## Project Structure

```text
f1-knowledge-chatbot/
  backend/
    main.py              # FastAPI server & chat/stats/knowledge endpoints
    chat_engine.py       # Question classifier + 2-step RAG + LLM phrasing
    f1_data.py           # FastF1 session loading, caching, stints, lap events
    knowledge.py         # Search over f1_knowledge.json
    data/
      f1_knowledge.json  # F1 rules, formats, tires, champions, drivers, 24 tracks
  frontend/
    src/
      App.jsx
      components/
        ChatSidebar.jsx
        ChatMessage.jsx
        ChatInput.jsx
        StatsTable.jsx
        StatsChart.jsx
  data/
    cache/               # Local FastF1 cache (gitignored)
  docs/
    logo.jpg             # Project banner logo
    system-flow.jpg      # System flow architecture diagram
  vercel.json            # Vercel Services config (app + frontend)
  .python-version        # Pins Python 3.12 (Vercel default runtime)
  requirements.txt
  .env.example
  .gitignore
  README.md
```

## Local Setup & Run

### 1. Configure Environment Variables
Copy `.env.example` to `.env` and add your Gemini API key:
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=your_key_here
```

### 2. Install & Start Backend (`http://localhost:8000`)
From `f1-knowledge-chatbot/`:
```bash
pip install -r requirements.txt
python -m backend.main
```

### 3. Install & Start Frontend (`http://localhost:5173`)
In a separate terminal from `f1-knowledge-chatbot/`:
```bash
cd frontend && npm install && npm run dev
```

## Push to GitHub

From `f1-knowledge-chatbot/`:
```bash
git add .
git commit -m "Initial commit: F1 Knowledge Chatbot"
git branch -M main
git remote add origin https://github.com/<your-username>/f1-knowledge-chatbot.git
git push -u origin main
```
*(`.env`, `data/cache/`, `data/chats.json`, `frontend/node_modules/`, and `frontend/dist/` are excluded via `.gitignore`.)*

## Deploy to Vercel (Multi-Service Project)

1. Push this repository to GitHub.
2. Go to [vercel.com/new](https://vercel.com/new) and import the repository (keep Root Directory as `./`).
3. Add Environment Variables in **Project Settings → Environment Variables**:
   - `GEMINI_API_KEY` = your Gemini API key
4. Deploy! `vercel.json` configures two services:
   - `app` (`root: "."`, `framework: "fastapi"`, `entrypoint: "backend/main.py"`) exposed at `/api/*`
   - `frontend` (`root: "frontend"`, `framework: "vite"`) exposed at `/*`
5. To test all services locally with Vercel routing, run `vercel dev`.

> **Note on FastF1 Bundle Size (Optional Split Deploy):** `fastf1` depends on `pandas`, `numpy`, `scipy`, and `matplotlib`. If Vercel's serverless Python bundle exceeds the 250 MB limit on your plan, deploy the **backend** (`pip install -r requirements.txt` / `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`) on Render or Railway, and set `VITE_API_URL=https://your-backend-url` in Vercel for the `frontend/` directory.

## API Endpoints

- `POST /api/chat` — `{ "message": "...", "chat_id": "123", "year": 2023 }`
- `GET /api/chats` — List all chat sessions
- `GET /api/chat/{chat_id}` — Get full chat history
- `POST /api/chat/new` — Create a new chat session
- `DELETE /api/chat/{chat_id}` — Delete a chat session
- `GET /api/stats/fastest?year=2023&event=Austrian GP&session=Q&limit=5`
- `GET /api/stats/laps?year=2023&event=Austrian GP&session=R&driver=VER`
- `GET /api/knowledge?query=DRS`
