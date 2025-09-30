import requests
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import os

logger = logging.getLogger(__name__)

class SlackWebhookNotifier:
    """Slack webhook integration for sending conversation summaries"""
    
    def __init__(self, webhook_url: Optional[str] = None):
        """
        Initialize Slack webhook notifier
        
        Args:
            webhook_url: Slack webhook URL (if not provided, will use environment variable)
        """
        self.webhook_url = webhook_url or os.getenv('SLACK_WEBHOOK_URL')
        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured. Set SLACK_WEBHOOK_URL environment variable.")
            self.enabled = False
        else:
            self.enabled = True
            logger.info("Slack webhook notifier initialized successfully")
    
    def send_conversation_summary(self, conversation_history: List[Dict[str, Any]], 
                                session_info: Optional[Dict[str, Any]] = None) -> bool:
        """
        Send a conversation summary to Slack
        
        Args:
            conversation_history: List of conversation messages
            session_info: Optional session information (IP, user agent, etc.)
            
        Returns:
            bool: True if sent successfully, False otherwise
        """
        if not self.enabled:
            logger.warning("Slack webhook not enabled - summary not sent")
            return False
        
        if not conversation_history:
            logger.info("No conversation history to summarize")
            return False
        
        try:
            summary = self._generate_conversation_summary(conversation_history)
            message = self._format_slack_message(summary, session_info)
            
            response = requests.post(
                self.webhook_url,
                json=message,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully sent conversation summary to Slack ({len(conversation_history)} messages)")
                return True
            else:
                logger.error(f"Failed to send Slack message: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending Slack webhook: {e}")
            return False
    
    def _generate_conversation_summary(self, conversation_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate a summary of the conversation"""
        if not conversation_history:
            return {
                "total_messages": 0,
                "user_queries": [],
                "topics": [],
                "duration": "N/A",
                "tools_used": []
            }
        
        user_messages = [msg for msg in conversation_history if msg.get('type') == 'user']
        agent_messages = [msg for msg in conversation_history if msg.get('type') == 'assistant']
        
        # Extract user queries
        user_queries = [msg.get('content', '')[:100] + ('...' if len(msg.get('content', '')) > 100 else '') 
                       for msg in user_messages]
        
        # Calculate duration
        start_time = conversation_history[0].get('timestamp') if conversation_history else None
        end_time = conversation_history[-1].get('timestamp') if conversation_history else None
        duration = "N/A"
        
        if start_time and end_time:
            try:
                start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                duration_seconds = (end_dt - start_dt).total_seconds()
                if duration_seconds < 60:
                    duration = f"{int(duration_seconds)}s"
                elif duration_seconds < 3600:
                    duration = f"{int(duration_seconds/60)}m {int(duration_seconds%60)}s"
                else:
                    hours = int(duration_seconds/3600)
                    minutes = int((duration_seconds%3600)/60)
                    duration = f"{hours}h {minutes}m"
            except Exception:
                duration = "N/A"
        
        # Identify topics and tools used (basic keyword analysis)
        all_content = ' '.join([msg.get('content', '') for msg in conversation_history]).lower()
        
        topics = []
        if 'gdpr' in all_content or 'data protection' in all_content:
            topics.append('GDPR/Data Protection')
        if 'executive order' in all_content or 'policy status' in all_content:
            topics.append('Policy Status')
        if 'case law' in all_content or 'court' in all_content:
            topics.append('Case Law')
        if 'compliance' in all_content:
            topics.append('Compliance')
        if 'federal register' in all_content:
            topics.append('Federal Register')
        
        # Identify tools used (look for tool indicators in responses)
        tools_used = []
        for msg in agent_messages:
            content = msg.get('content', '').lower()
            if 'gdpr search results' in content:
                tools_used.append('GDPR Search')
            if 'federal register' in content or 'executive order' in content:
                tools_used.append('Federal Register API')
            if 'case law' in content or 'courtlistener' in content:
                tools_used.append('CourtListener API')
            if 'compliance information' in content:
                tools_used.append('GDPR Compliance')
        
        tools_used = list(set(tools_used))  # Remove duplicates
        
        return {
            "total_messages": len(conversation_history),
            "user_queries": len(user_messages),
            "agent_responses": len(agent_messages),
            "sample_queries": user_queries[:3],  # First 3 queries
            "topics": topics,
            "duration": duration,
            "tools_used": tools_used,
            "start_time": start_time,
            "end_time": end_time
        }
    
    def _format_slack_message(self, summary: Dict[str, Any], session_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Format the summary as a Slack message"""
        
        summary_text = f"*Policy Navigator Conversation Summary*\n\n"
        summary_text += f"• Total Messages: {summary['total_messages']}\n"
        summary_text += f"• User Queries: {summary['user_queries']}\n"
        summary_text += f"• Agent Responses: {summary['agent_responses']}\n"
        summary_text += f"• Duration: {summary['duration']}\n"
        
        if summary['topics']:
            summary_text += f"• Topics: {', '.join(summary['topics'])}\n"
        
        if summary['tools_used']:
            summary_text += f"• Tools Used: {', '.join(summary['tools_used'])}\n"
        
        if session_info:
            summary_text += f"\n*Session Info:*\n"
            if session_info.get('ip'):
                summary_text += f"• IP: {session_info['ip']}\n"
            if session_info.get('user_agent'):
                user_agent = session_info['user_agent'][:50] + ('...' if len(session_info['user_agent']) > 50 else '')
                summary_text += f"• User Agent: {user_agent}\n"
            if session_info.get('timestamp'):
                summary_text += f"• Session End: {session_info['timestamp']}\n"
        
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": summary_text
                }
            }
        ]
        
        # Add sample queries if available
        if summary['sample_queries']:
            query_text = "*Sample Queries:*\n"
            for i, query in enumerate(summary['sample_queries'], 1):
                query_text += f"{i}. {query}\n"
            
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": query_text
                }
            })
        
        # Add timestamp footer
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Policy Navigator Agent • {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                }
            ]
        })
        
        return {
            "text": "Policy Navigator Conversation Summary",
            "blocks": blocks,
            "username": "Policy Navigator",
            "icon_emoji": ":robot_face:"
        }
    
    def send_simple_notification(self, message: str, title: Optional[str] = None) -> bool:
        """
        Send a simple notification to Slack
        
        Args:
            message: Message to send
            title: Optional title
            
        Returns:
            bool: True if sent successfully
        """
        if not self.enabled:
            return False
        
        try:
            slack_message = {
                "text": title or "Policy Navigator Notification",
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"*{title or 'Notification'}*\n{message}"
                        }
                    }
                ],
                "username": "Policy Navigator",
                "icon_emoji": ":information_source:"
            }
            
            response = requests.post(
                self.webhook_url,
                json=slack_message,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"Error sending simple Slack notification: {e}")
            return False

# Test function
def test_slack_webhook():
    """Test the Slack webhook functionality"""
    notifier = SlackWebhookNotifier()
    
    # Test conversation data
    test_conversation = [
        {
            "type": "user",
            "content": "Is Executive Order 14067 still in effect?",
            "timestamp": "2024-01-01T10:00:00"
        },
        {
            "type": "assistant",
            "content": "Based on my search of the Federal Register, Executive Order 14067 is still in effect...",
            "timestamp": "2024-01-01T10:00:30"
        },
        {
            "type": "user", 
            "content": "What are the GDPR compliance requirements?",
            "timestamp": "2024-01-01T10:01:00"
        },
        {
            "type": "assistant",
            "content": "According to the GDPR search results, the main compliance requirements include...",
            "timestamp": "2024-01-01T10:01:45"
        }
    ]
    
    session_info = {
        "ip": "127.0.0.1",
        "user_agent": "Mozilla/5.0 (Test Browser)",
        "timestamp": datetime.now().isoformat()
    }
    
    success = notifier.send_conversation_summary(test_conversation, session_info)
    print(f"Test webhook sent: {success}")
    
    return success

if __name__ == "__main__":
    test_slack_webhook()