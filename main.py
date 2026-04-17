import os
import warnings
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from google.genai import types
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

# Suppress noisy warnings
warnings.filterwarnings("ignore", message="Your application has authenticated using end user credentials")
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

# Load environment variables
load_dotenv(Path(__file__).parent / ".env")

# Import your root agent
from workflow_agents.agent import root_agent

APP_NAME = "shopzen-support"

# 1. Initialize FastAPI (Exactly like your working app)
app = FastAPI()

# 2. Mount Static Files using robust Path resolution
static_dir = Path(__file__).parent / "frontend"
os.makedirs(static_dir, exist_ok=True)
app.mount("/frontend", StaticFiles(directory=static_dir), name="frontend")

# 3. Setup Runner and Session Service
session_service = InMemorySessionService()
runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=session_service)

# 4. Serve the HTML Interface
@app.get("/")
async def root():
    return FileResponse(Path(__file__).parent / "frontend" / "index.html")

# 5. Define Request Model
class ChatRequest(BaseModel):
    message: str
    session_id: str = "demo_session"

# 6. Chat API Endpoint
@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    user_id = "demo_user"
    
    try:
        # Await the session methods just like your working example
        session = await session_service.get_session(
            app_name=APP_NAME, user_id=user_id, session_id=request.session_id
        )
        if not session:
            await session_service.create_session(
                app_name=APP_NAME, user_id=user_id, session_id=request.session_id
            )

        content = types.Content(role="user", parts=[types.Part(text=request.message)])
        reply_text = ""
        
        # Stream events asynchronously using run_async (since we are doing HTTP, not WebSockets)
        async for event in runner.run_async(
            user_id=user_id,
            session_id=request.session_id,
            new_message=content
        ):
            if event.is_final_response():
                if event.content and getattr(event.content, "parts", None):
                    reply_text = event.content.parts[0].text
                break
        
        return {"reply": reply_text or "No text response generated."}
        
    except Exception as e:
        print(f"[Error] {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"\n✅ ShopZen App running at: http://localhost:{port}\n")
    uvicorn.run(app, host="0.0.0.0", port=port)