# Harley-Davidson AI Commerce Platform - Phase 1

This repository contains Phase 1 of the Harley-Davidson AI Commerce Proof of Concept.

## Architecture

*   **Frontend**: Next.js App Router (React), Tailwind CSS. Provides a chat-based UI and horizontally scrollable Product Cards.
*   **Backend**: Python FastAPI, Playwright. Provides a singleton headless Chromium browser to intercept live site Bloomreach APIs for dynamic search integration.
*   *Note: AI LLM synthesis has been deferred to Phase 2; the current backend operates as a dynamic interception bridge.*

---

## 🛠️ Setup & Run Instructions

### 1. Backend (FastAPI / Playwright)

1. Open a new terminal and navigate to the backend folder:
   ```bash
   cd backend
   ```
2. Create and activate a Virtual Environment (Optional but recommended):
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On Mac/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Install Playwright browser binaries:
   ```bash
   playwright install chromium
   ```
5. Run the local backend server (Port 8000):
   ```bash
   uvicorn main:app --reload
   ```

### 2. Frontend (Next.js)

1. Open a new terminal and navigate to the frontend folder:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   npm install lucide-react
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```

### 3. Usage

1. Open your browser and navigate to `http://localhost:3000`.
2. Ensure the backend server is running on `http://localhost:8000`.
3. Enter queries like "black leather jackets" or "half helmets" into the chat interface.
4. The backend state machine will trigger a headless Playwright search to intercept the raw Bloomreach API results from Harley-Davidson without scraping the DOM. These results are returned securely to the Next.js frontend UI where they are displayed inline.
