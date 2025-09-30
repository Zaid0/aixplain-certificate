from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import uvicorn
import logging
from pathlib import Path

from routes.agent import router as agent_router

from agents import PolicyNavigatorAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

agent_instance = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler"""
    global agent_instance
    try:
        logger.info("Initializing Policy Navigator Agent...")
        agent_instance = PolicyNavigatorAgent(initialize_data=True)
        logger.info("Policy Navigator Agent initialized successfully")
        yield
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        yield
    finally:
        logger.info("Shutting down application")

app = FastAPI(
    title="Policy Navigator API",
    description="API for navigating government policies and regulations using AI",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(agent_router, prefix="/api", tags=["agent"])

static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def serve_index():
    """Serve the main HTML page"""
    static_path = Path(__file__).parent / "static" / "index.html"
    if static_path.exists():
        return FileResponse(static_path)
    else:
        return {"message": "Policy Navigator API", "docs": "/docs"}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    global agent_instance
    return {
        "status": "healthy",
        "agent_initialized": agent_instance is not None,
        "message": "Policy Navigator API is running"
    }

@app.get("/agent/status")
async def agent_status():
    """Get agent status and statistics"""
    global agent_instance
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        # Test components
        test_results = agent_instance.test_components()
        gdpr_stats = agent_instance.get_gdpr_stats()
        
        return {
            "status": "ready",
            "component_tests": test_results,
            "gdpr_stats": gdpr_stats,
            "conversation_count": len(agent_instance.get_conversation_history())
        }
    except Exception as e:
        logger.error(f"Error getting agent status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

def get_agent():
    """Get the global agent instance"""
    global agent_instance
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    return agent_instance

if __name__ == "__main__":
    print("Starting Policy Navigator API...")
    print("Visit http://localhost:8000 for the web interface")
    print("Visit http://localhost:8000/docs for API documentation")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )