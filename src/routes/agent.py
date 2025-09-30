from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging

logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

# Pydantic models for request/response
class QueryRequest(BaseModel):
    query: str
    context: Optional[Dict[str, Any]] = None

class QueryResponse(BaseModel):
    response: str
    timestamp: str
    query: str

class ConversationHistory(BaseModel):
    history: List[Dict[str, Any]]

class ComponentStatus(BaseModel):
    component_tests: Dict[str, bool]
    gdpr_stats: Dict[str, Any]
    conversation_count: int

class SlackTestRequest(BaseModel):
    message: str
    title: Optional[str] = None

# Dependency to get agent instance
def get_agent():
    """Get the agent instance from main.py"""
    from main import get_agent as main_get_agent
    return main_get_agent()

def extract_session_info(request: Request) -> Dict[str, Any]:
    """Extract session information from the request"""
    client_ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")
    
    # Try to get real IP if behind proxy
    real_ip = request.headers.get("x-forwarded-for") or \
              request.headers.get("x-real-ip") or \
              client_ip
    
    return {
        "ip": real_ip,
        "user_agent": user_agent,
        "timestamp": None  # Will be set when needed
    }

@router.post("/query", response_model=QueryResponse)
async def query_agent(request: QueryRequest, http_request: Request, agent = Depends(get_agent)):
    """
    Send a query to the Policy Navigator Agent
    
    - **query**: The question or request to send to the agent
    - **context**: Optional context information (currently not used)
    """
    try:
        logger.info(f"Received query: {request.query}")
        
        # Extract and set session information
        session_info = extract_session_info(http_request)
        agent.set_session_info(session_info)
        
        # Query the agent
        response = agent.query(request.query, request.context)
        
        return QueryResponse(
            response=response,
            timestamp=agent._get_timestamp(),
            query=request.query
        )
        
    except Exception as e:
        logger.error(f"Error processing query: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing query: {str(e)}")

@router.get("/history", response_model=ConversationHistory)
async def get_conversation_history(agent = Depends(get_agent)):
    """Get the conversation history"""
    try:
        history = agent.get_conversation_history()
        return ConversationHistory(history=history)
    except Exception as e:
        logger.error(f"Error getting conversation history: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting history: {str(e)}")

@router.delete("/history")
async def clear_conversation_history(send_summary: bool = True, agent = Depends(get_agent)):
    """Clear the conversation history and optionally send summary to Slack"""
    try:
        agent.clear_conversation_history(send_summary=send_summary)
        return {"message": "Conversation history cleared successfully", "summary_sent": send_summary}
    except Exception as e:
        logger.error(f"Error clearing conversation history: {e}")
        raise HTTPException(status_code=500, detail=f"Error clearing history: {str(e)}")

@router.post("/conversation/end")
async def end_conversation(reason: str = "manual", agent = Depends(get_agent)):
    """End the current conversation and send summary to Slack"""
    try:
        agent.end_conversation(reason=reason)
        return {"message": "Conversation ended and summary sent", "reason": reason}
    except Exception as e:
        logger.error(f"Error ending conversation: {e}")
        raise HTTPException(status_code=500, detail=f"Error ending conversation: {str(e)}")

@router.post("/slack/test")
async def test_slack_webhook(request: SlackTestRequest, agent = Depends(get_agent)):
    """Test the Slack webhook with a simple message"""
    try:
        success = agent.slack_notifier.send_simple_notification(
            request.message, 
            request.title or "Test Message"
        )
        
        if success:
            return {"message": "Test message sent to Slack successfully", "success": True}
        else:
            return {"message": "Failed to send test message to Slack", "success": False}
    except Exception as e:
        logger.error(f"Error testing Slack webhook: {e}")
        raise HTTPException(status_code=500, detail=f"Error testing Slack webhook: {str(e)}")

@router.post("/slack/summary")
async def send_manual_summary(http_request: Request, agent = Depends(get_agent)):
    """Manually send conversation summary to Slack"""
    try:
        if not agent.get_conversation_history():
            raise HTTPException(status_code=400, detail="No conversation history to summarize")
        
        session_info = extract_session_info(http_request)
        session_info['timestamp'] = agent._get_timestamp()
        session_info['end_reason'] = 'manual_summary'
        
        success = agent.slack_notifier.send_conversation_summary(
            agent.get_conversation_history(), 
            session_info
        )
        
        if success:
            return {"message": "Conversation summary sent to Slack successfully", "success": True}
        else:
            return {"message": "Failed to send conversation summary to Slack", "success": False}
    except Exception as e:
        logger.error(f"Error sending manual summary: {e}")
        raise HTTPException(status_code=500, detail=f"Error sending manual summary: {str(e)}")

@router.get("/slack/status")
async def get_slack_status(agent = Depends(get_agent)):
    """Get Slack webhook configuration status"""
    try:
        return {
            "enabled": agent.slack_notifier.enabled,
            "webhook_configured": agent.slack_notifier.webhook_url is not None,
            "webhook_url_preview": agent.slack_notifier.webhook_url[:50] + "..." if agent.slack_notifier.webhook_url else None
        }
    except Exception as e:
        logger.error(f"Error getting Slack status: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting Slack status: {str(e)}")

@router.get("/components", response_model=ComponentStatus)
async def test_components(agent = Depends(get_agent)):
    """Test all agent components and return status"""
    try:
        # Use the async version to avoid event loop conflicts
        test_results = await agent.test_components_async()
        gdpr_stats = agent.get_gdpr_stats()
        conversation_count = len(agent.get_conversation_history())
        
        return ComponentStatus(
            component_tests=test_results,
            gdpr_stats=gdpr_stats,
            conversation_count=conversation_count
        )
    except Exception as e:
        logger.error(f"Error testing components: {e}")
        raise HTTPException(status_code=500, detail=f"Error testing components: {str(e)}")

@router.get("/gdpr/stats")
async def get_gdpr_stats(agent = Depends(get_agent)):
    """Get GDPR knowledge base statistics"""
    try:
        stats = agent.get_gdpr_stats()
        return stats
    except Exception as e:
        logger.error(f"Error getting GDPR stats: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting GDPR stats: {str(e)}")

# Additional specialized endpoints
@router.post("/search/gdpr")
async def search_gdpr_direct(request: QueryRequest, agent = Depends(get_agent)):
    """
    Direct GDPR search endpoint
    """
    try:
        # This would use the agent's GDPR search tool directly
        response = agent.query(f"Search GDPR documents for: {request.query}")
        
        return QueryResponse(
            response=response,
            timestamp=agent._get_timestamp(),
            query=request.query
        )
    except Exception as e:
        logger.error(f"Error in GDPR search: {e}")
        raise HTTPException(status_code=500, detail=f"Error in GDPR search: {str(e)}")

@router.post("/check/policy")
async def check_policy_status_direct(request: QueryRequest, agent = Depends(get_agent)):
    """
    Direct policy status check endpoint
    """
    try:
        response = agent.query(f"Check the status of: {request.query}")
        
        return QueryResponse(
            response=response,
            timestamp=agent._get_timestamp(),
            query=request.query
        )
    except Exception as e:
        logger.error(f"Error checking policy status: {e}")
        raise HTTPException(status_code=500, detail=f"Error checking policy status: {str(e)}")

@router.post("/search/cases")
async def search_case_law_direct(request: QueryRequest, agent = Depends(get_agent)):
    """
    Direct case law search endpoint
    """
    try:
        response = agent.query(f"Search for case law related to: {request.query}")
        
        return QueryResponse(
            response=response,
            timestamp=agent._get_timestamp(),
            query=request.query
        )
    except Exception as e:
        logger.error(f"Error searching case law: {e}")
        raise HTTPException(status_code=500, detail=f"Error searching case law: {str(e)}")

# Utility endpoints
@router.get("/ping")
async def ping():
    """Simple ping endpoint"""
    return {"message": "Agent router is alive", "status": "ok"}