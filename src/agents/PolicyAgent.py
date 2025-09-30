import os
import asyncio
import logging
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv
import json
from datetime import datetime

from controllers import GDPRVectorstoreController
from tools import CourtListenerTool, FederalRegisterTool
from helpers import SlackWebhookNotifier


load_dotenv()


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


try:
    api_key = os.getenv("AIXPLAIN_API_KEY") or os.getenv("TEAM_API_KEY")
    if not api_key:
        raise ValueError("aiXplain API key is required. Set AIXPLAIN_API_KEY or TEAM_API_KEY environment variable.")
    
    os.environ["TEAM_API_KEY"] = api_key
    import aixplain
    from aixplain.factories import AgentFactory
    logger.info("aiXplain SDK loaded successfully")
except (ImportError, Exception) as e:
    logger.error(f"aiXplain SDK is required but not available: {e}")
    raise

class PolicyNavigatorAgent:
    """Main Policy Navigator Agent Class - aiXplain mode only"""
    
    def __init__(self, initialize_data: bool = True, gdpr_file_path: Optional[str] = None):
        """
        Initialize the Policy Navigator Agent
        
        Args:
            initialize_data: Whether to initialize GDPR data
            gdpr_file_path: Path to GDPR text file for indexing
        """
        logger.info("Initializing Policy Navigator Agent...")
        print("[INIT] Starting Policy Navigator Agent initialization...")
        
        print("[INIT] Initializing core components...")
        self.gdpr_controller = GDPRVectorstoreController()
        self.federal_register_tool = FederalRegisterTool()
        self.courtlistener_tool = CourtListenerTool()
        
        print("[INIT] Initializing Slack webhook notifier...")
        self.slack_notifier = SlackWebhookNotifier()
        
        self.agent = None
        self.conversation_history = []
        self.gdpr_index_id = "68d90cd8536b9dd4a9d68d8f"
        self.session_info = {}
        
        if initialize_data:
            self._initialize_gdpr_knowledge_base(gdpr_file_path)
        
        self._setup_aixplain_agent()
        
        print("[INIT] Policy Navigator Agent initialization complete!")
    
    def _initialize_gdpr_knowledge_base(self, gdpr_file_path: Optional[str] = None):
        """Initialize the GDPR knowledge base"""
        logger.info("Initializing GDPR knowledge base...")
        
        try:
            if self.gdpr_index_id:
                self.gdpr_controller.load_existing_index(self.gdpr_index_id)
                logger.info("Loaded existing GDPR index")
                return
            
            self.gdpr_index_id = self.gdpr_controller.create_index()
            
            if gdpr_file_path and os.path.exists(gdpr_file_path):
                success = self.gdpr_controller.index_gdpr_document(gdpr_file_path)
                if success:
                    logger.info("GDPR document indexed successfully")
                else:
                    logger.warning("Failed to index GDPR document")
            else:
                logger.info("GDPR index created but no document indexed (no file path provided)")
                
        except Exception as e:
            logger.error(f"Error initializing GDPR knowledge base: {e}")
    
    def _setup_aixplain_agent(self):
        """Setup the aiXplain agent with custom code tools"""
        try:
            api_key = os.getenv("AIXPLAIN_API_KEY") or os.getenv("TEAM_API_KEY")
            if not api_key:
                raise ValueError("API key not found in environment variables")
            
            print("[SETUP] Initializing aiXplain agent...")

            aixplain.api_key = api_key
            
            print("[SETUP] Creating custom tools...")
            tools = self._create_custom_tools()
            
            print("tooolssss")
            print(tools)

            print("[SETUP] Creating aiXplain agent with tools...")
            self.agent = AgentFactory.create(
                name="Policy Navigator Agent",
                description="An intelligent agent for navigating government policies and regulations",
                instructions="""You are a Policy Navigator Agent specialized in helping users understand and navigate complex government regulations, compliance policies, and public health guidelines.

Your capabilities include:
1. Searching GDPR policy documents and regulations
2. Checking real-time policy status via Federal Register
3. Finding relevant case law and court rulings
4. Getting compliance information from GDPR documents

IMPORTANT: Always respond in natural language text format, not JSON or structured data. When you use tools, interpret their results and provide clear, conversational explanations to the user. Format your responses as readable text with proper explanations, context, and analysis.

Always provide accurate, well-sourced information with proper citations. When uncertain, clearly state the limitations and suggest consulting official sources or legal counsel.""",
                tools=tools
            )
            
            print(f"[SETUP] aiXplain agent created successfully with {len(tools)} tools")
            logger.info("aiXplain agent created successfully")
            
        except Exception as e:
            print(f"[SETUP] Error setting up aiXplain agent: {e}")
            logger.error(f"Error setting up aiXplain agent: {e}")
            raise

    def _create_custom_tools(self) -> List:
        """Create custom tools using aiXplain's direct custom code approach"""
        tools = []
        
        try:
            def search_gdpr_documents(query: str, top_k: int = 5, section_type: str = None) -> str:
                """
                Search through GDPR policy documents using vector similarity
                
                Parameters:
                - query (str): Search query for GDPR documents
                - top_k (int, optional): Number of results to return (default 5)
                - section_type (str, optional): Filter by 'article' or 'recital'
                """
                import requests
                import json
                import os
                
                try:
                    api_key = os.environ.get("TEAM_API_KEY") or os.environ.get("AIXPLAIN_API_KEY") or "fe76ad0446667553fbf9963b9daed63bdb3f8110d9f86a27b89d1531a37ec8b2"
                    if not api_key:
                        return "Error: API key not found in environment variables"
                    
                    INDEX_ID = "68d90cd8536b9dd4a9d68d8f"
                    
                    headers = {
                        "x-api-key": api_key,
                        "Content-Type": "application/json"
                    }
                    
                    payload = {
                        "action": "search",
                        "data": query,
                        "dataType": "text",
                        "payload": {"top_k": top_k}
                    }
                    
                    if section_type and section_type.lower() in ["article", "recital"]:
                        payload["filter"] = {
                            "field": "section_type",
                            "operator": "==",
                            "value": section_type.lower()
                        }
                    
                    response = requests.post(
                        f"https://models.aixplain.com/api/v2/execute/{INDEX_ID}",
                        headers=headers,
                        json=payload,
                        timeout=15
                    )
                    
                    if 200 <= response.status_code < 300:
                        raw_content = response.content.decode('utf-8')
                        result = json.loads(raw_content)
                        
                        if not result or not result.get("data"):
                            return f"No GDPR documents found for query: {query}"
                        
                        formatted_results = f"**GDPR Search Results for '{query}':**\n\n"
                        
                        search_results = result.get("data", [])
                        for i, item in enumerate(search_results[:top_k], 1):
                            content = item.get("text", "No content available")
                            metadata = item.get("metadata", {})
                            score = item.get("score", "N/A")
                            
                            formatted_results += f"{i}. **{metadata.get('section_type', 'Document')} {metadata.get('section_number', '')}**\n"
                            formatted_results += f"   Content: {content[:200]}...\n"
                            formatted_results += f"   Relevance Score: {score}\n\n"
                        
                        return formatted_results
                    else:
                        return f"Error: Request failed with status code {response.status_code}"
                        
                except Exception as e:
                    return f"Error searching GDPR documents: {str(e)}"
            tools.append(
                AgentFactory.create_custom_python_code_tool(
                    name="search gdpr documents",
                    code=search_gdpr_documents,
                    description="Search through GDPR policy documents and regulations using vector similarity search"
                )
            )
            
       
            def check_policy_status(policy_identifier: str) -> str:
                """
                Check the current status of policies and executive orders via Federal Register API.
                
                Parameters:
                - policy_identifier (str): Policy name, executive order number, or document identifier
                
                Returns:
                - str: Formatted policy status information
                """
                import requests
                
                try:
                    base_url = "https://www.federalregister.gov/api/v1"
                    
                    params = {
                        "conditions[term]": policy_identifier,
                        "per_page": 3,
                        "order": "newest"
                    }
                    
                    response = requests.get(
                        f"{base_url}/documents.json",
                        params=params,
                        timeout=15
                    )
                    
                    if response.status_code != 200:
                        return f"Error: Federal Register API returned status {response.status_code}"
                    
                    data = response.json()
                    results = data.get("results", [])
                    
                    if not results:
                        return f"No documents found in Federal Register for: {policy_identifier}"
                    
                    output = f"**Federal Register Search Results for '{policy_identifier}':**\n\n"
                    output += f"Found {data.get('count', 0)} total matching documents.\n\n"
                    
                    for i, doc in enumerate(results, 1):
                        title = doc.get('title', 'Unknown Title')
                        doc_type = doc.get('type', 'Unknown Type')
                        pub_date = doc.get('publication_date', 'Unknown Date')
                        doc_num = doc.get('document_number', 'N/A')
                        
                        output += f"{i}. **{title}**\n"
                        output += f"   - Type: {doc_type}\n"
                        output += f"   - Published: {pub_date}\n"
                        output += f"   - Document Number: {doc_num}\n"
                        
                        if doc.get("agencies"):
                            agencies = doc.get('agencies', [])
                            if isinstance(agencies, list):

                                agency_names = []
                                for agency in agencies:
                                    if isinstance(agency, dict):
                                        agency_names.append(agency.get('name', str(agency)))
                                    else:
                                        agency_names.append(str(agency))
                                output += f"   - Agencies: {', '.join(agency_names)}\n"
                            else:
                                output += f"   - Agencies: {str(agencies)}\n"
                        
                        if doc.get("html_url"):
                            output += f"   - URL: {doc.get('html_url')}\n"
                        
                        output += "\n"
                    
                    return output
                    
                except Exception as e:
                    import traceback
                    error_detail = traceback.format_exc()
                    return f"Error checking policy status: {str(e)}\nDetails: {error_detail[:200]}"

            tools.append(
                AgentFactory.create_custom_python_code_tool(
                    name="check policy status",
                    code=check_policy_status,
                    description="Check the current status of policies, regulations, and executive orders via Federal Register API"
                )
            )
            
            def search_case_law(regulation_or_topic: str) -> str:
                """
                Search for case law and court rulings related to regulations
                
                Parameters:
                - regulation_or_topic (str): Regulation name or legal topic to search for
                """
                import requests
                import os
                
                try:
                    url = "https://www.courtlistener.com/api/rest/v3/search/"
                    params = {
                        'q': regulation_or_topic,
                        'type': 'o',  # opinions
                        'order_by': 'score desc',
                        'page_size': 5
                    }
                    
                    api_token = "0364b9b8b32d2e0614780ad35b0fd10200371fbf"
                    headers = {}
                    if api_token:
                        headers['Authorization'] = f'Token {api_token}'
                    
                    response = requests.get(url, params=params, headers=headers, timeout=10)
                    
                    if response.status_code == 401:
                        return "CourtListener API requires authentication. Please set COURTLISTENER_API_TOKEN environment variable."
                    
                    if response.status_code != 200:
                        return f"Error searching case law: API returned status {response.status_code}"
                    
                    data = response.json()
                    results = data.get('results', [])
                    
                    if not results:
                        return f"No case law found for '{regulation_or_topic}'"
                    
                    formatted_results = f"**Case Law Search Results for '{regulation_or_topic}':**\n\n"
                    formatted_results += f"Found {data.get('count', 0)} total results, showing top {len(results)}:\n\n"
                    
                    for i, case in enumerate(results, 1):
                        case_name = case.get('caseName', case.get('case_name', 'Unknown Case'))
                        court = case.get('court', 'Unknown Court')
                        date_filed = case.get('dateFiled', case.get('date_filed', 'Unknown Date'))
                        snippet = case.get('snippet', '')
                        
                        formatted_results += f"{i}. **{case_name}**\n"
                        formatted_results += f"   Court: {court}\n"
                        formatted_results += f"   Date: {date_filed}\n"
                        
                        if snippet:
                            snippet_text = snippet[:250] + "..." if len(snippet) > 250 else snippet
                            formatted_results += f"   Summary: {snippet_text}\n"
                        
                        if case.get('absolute_url'):
                            formatted_results += f"   URL: https://www.courtlistener.com{case['absolute_url']}\n"
                        
                        formatted_results += "\n"
                    
                    return formatted_results
                    
                except Exception as e:
                    return f"Error searching case law: {str(e)}"
            
            tools.append(
                AgentFactory.create_custom_python_code_tool(
                    name="search case law",
                    code=search_case_law,
                    description="Search for case law and court rulings related to regulations and legal topics"
                )
            )
            
            print(f"🛠️ [TOOL SETUP] Created {len(tools)} custom code tools")
            logger.info(f"Created {len(tools)} custom code tools")
            return tools
            
        except Exception as e:
            logger.error(f"Error creating custom tools: {e}")
            return []
    
    def query(self, user_query: str, context: Optional[Dict[str, Any]] = None) -> str:
        """
        Process a user query and return a response
        
        Args:
            user_query: The user's question or request
            context: Optional context information
        """
        print(f"\n🤖 [AGENT QUERY] Received: '{user_query}'")
        logger.info(f"Processing query: {user_query}")
        
        if not self.agent:
            print("❌ [AGENT QUERY] Agent not initialized!")
            raise ValueError("Agent not initialized. Check API keys and initialization.")
        
        self.conversation_history.append({
            "type": "user",
            "content": user_query,
            "timestamp": self._get_timestamp()
        })
        
        try:
            print("🤖 [AGENT QUERY] Sending query to aiXplain agent...")

            try:
                from aixplain.modules.agent import OutputFormat
                print("🤖 [AGENT QUERY] Using TEXT output format")

                result = self.agent.run(user_query, output_format=OutputFormat.TEXT)
                print("intermida steps ")
                print(result.data.intermediate_steps)
            except ImportError:
                print("🤖 [AGENT QUERY] OutputFormat not available, using default")

                result = self.agent.run(user_query)
            
            print("🤖 [AGENT QUERY] Received response from aiXplain agent")
            
            if hasattr(result, 'data') and hasattr(result.data, 'output'):
                response = result.data.output
                print(f"🤖 [AGENT QUERY] Response extracted from result.data.output ({len(response)} chars)")
            elif hasattr(result, 'data'):
                response = str(result.data)
                print(f"🤖 [AGENT QUERY] Response extracted from result.data ({len(response)} chars)")
            else:
                response = str(result)
                print(f"🤖 [AGENT QUERY] Response converted from result ({len(response)} chars)")
            
            if isinstance(response, dict):
                print("🤖 [AGENT QUERY] Converting dictionary response to readable text")
                response = self._format_dict_response(response)
            
            print(f"✅ [AGENT QUERY] Final response ready ({len(response)} characters)")
            
            self.conversation_history.append({
                "type": "assistant", 
                "content": response,
                "timestamp": self._get_timestamp()
            })
            
            return response
            
        except Exception as e:
            print(f"❌ [AGENT QUERY] Exception during processing: {str(e)}")
            logger.error(f"Error processing query: {e}")
            error_response = f"I apologize, but I encountered an error while processing your query: {str(e)}. Please try rephrasing your question or contact support if the issue persists."
            return error_response
    
    def _format_dict_response(self, response_dict: dict) -> str:
        """Convert dictionary response to readable text format"""
        if not isinstance(response_dict, dict):
            return str(response_dict)
        
        formatted_text = ""
        for key, value in response_dict.items():
            readable_key = key.replace('_', ' ').title()
            formatted_text += f"**{readable_key}:**\n"
            
            if isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    readable_sub_key = sub_key.replace('_', ' ').title()
                    formatted_text += f"  - {readable_sub_key}: {sub_value}\n"
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        formatted_text += f"  - {item}\n"
                    else:
                        formatted_text += f"  - {item}\n"
            else:
                formatted_text += f"{value}\n"
            formatted_text += "\n"
        
        return formatted_text.strip()
    
    def get_gdpr_stats(self) -> Dict[str, Any]:
        """Get statistics about the GDPR knowledge base"""
        return self.gdpr_controller.get_index_stats()
    
    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """Get the conversation history"""
        return self.conversation_history
    
    def set_session_info(self, session_info: Dict[str, Any]):
        """Set session information for Slack notifications"""
        self.session_info = session_info
        print(f"[SESSION] Session info updated: IP={session_info.get('ip', 'N/A')}")
    
    def clear_conversation_history(self, send_summary: bool = True):
        """Clear the conversation history and optionally send summary to Slack"""
        if send_summary and self.conversation_history:
            print(f"[SLACK] Sending conversation summary to Slack ({len(self.conversation_history)} messages)")
            try:
                session_info_with_timestamp = {
                    **self.session_info,
                    'timestamp': datetime.now().isoformat(),
                    'end_reason': 'manual_clear'
                }
                
                success = self.slack_notifier.send_conversation_summary(
                    self.conversation_history, 
                    session_info_with_timestamp
                )
                if success:
                    print("[SLACK] ✅ Conversation summary sent successfully")
                else:
                    print("[SLACK] ❌ Failed to send conversation summary")
            except Exception as e:
                print(f"[SLACK] ❌ Error sending summary: {e}")
                logger.error(f"Error sending Slack summary: {e}")
        
        self.conversation_history = []
        logger.info("Conversation history cleared")
        print("[SESSION] Conversation history cleared")
    
    def end_conversation(self, reason: str = "session_end"):
        """End the conversation and send summary to Slack"""
        if self.conversation_history:
            print(f"[SESSION] Ending conversation (reason: {reason}) - sending summary")
            try:
                session_info_with_timestamp = {
                    **self.session_info,
                    'timestamp': datetime.now().isoformat(),
                    'end_reason': reason
                }
                
                success = self.slack_notifier.send_conversation_summary(
                    self.conversation_history, 
                    session_info_with_timestamp
                )
                if success:
                    print("[SLACK] ✅ End-of-conversation summary sent successfully")
                    # Clear history after successful send
                    self.conversation_history = []
                else:
                    print("[SLACK] ❌ Failed to send end-of-conversation summary")
            except Exception as e:
                print(f"[SLACK] ❌ Error sending end summary: {e}")
                logger.error(f"Error sending end-of-conversation Slack summary: {e}")
    
    def should_end_conversation(self) -> bool:
        """
        Check if conversation should end based on certain conditions
        Currently checks for conversation length
        """
        if len(self.conversation_history) >= 20:
            print("[SESSION] Conversation length limit reached - triggering end")
            return True
        return False
    
    def _get_timestamp(self) -> str:
        """Get current timestamp"""
        return datetime.now().isoformat()
    
    def test_components(self) -> Dict[str, Any]:
        """Test all components and return status"""
        test_results = {
            "gdpr_vectorstore": False,
            "federal_register_api": False,
            "courtlistener_api": False,
            "aixplain_agent": False
        }
        
        try:
            stats = self.gdpr_controller.get_index_stats()
            test_results["gdpr_vectorstore"] = "index_id" in stats
            
            fr_result = self.federal_register_tool.check_policy_status("Executive Order 14067")
            test_results["federal_register_api"] = "Executive Order" in fr_result
            
            test_results["courtlistener_api"] = hasattr(self.courtlistener_tool, 'api') and self.courtlistener_tool.api is not None
            
            test_results["aixplain_agent"] = self.agent is not None
            
        except Exception as e:
            logger.error(f"Error testing components: {e}")
        
        return test_results
    
    async def test_components_async(self) -> Dict[str, Any]:
        """Async version of test_components for use in FastAPI context"""
        test_results = {
            "gdpr_vectorstore": False,
            "federal_register_api": False,
            "courtlistener_api": False,
            "aixplain_agent": False
        }
        
        try:
            stats = self.gdpr_controller.get_index_stats()
            test_results["gdpr_vectorstore"] = "index_id" in stats
            
            fr_result = self.federal_register_tool.check_policy_status("Executive Order 14067")
            test_results["federal_register_api"] = "Executive Order" in fr_result
            
            try:
                cl_result = await self.courtlistener_tool.search_case_law("Section 230")
                test_results["courtlistener_api"] = "case" in cl_result.lower() or "search" in cl_result.lower()
            except Exception as e:
                logger.warning(f"CourtListener test failed: {e}")
                test_results["courtlistener_api"] = False
            
            test_results["aixplain_agent"] = self.agent is not None
            
        except Exception as e:
            logger.error(f"Error testing components async: {e}")
        
        return test_results

if __name__ == "__main__":
    print("Initializing Policy Navigator Agent...")
    
    try:
        agent = PolicyNavigatorAgent(initialize_data=False)
        
        print("Testing Policy Navigator Agent components...")
        test_results = agent.test_components()
        for component, status in test_results.items():
            print(f"{'✓' if status else '✗'} {component}: {'PASS' if status else 'FAIL'}")
        
        print("\n" + "="*50 + "\n")
        
        test_queries = [
            "Is Executive Order 14067 still in effect?",
            "Has Section 230 ever been challenged in court?",
            "What are the GDPR compliance requirements for data processing?"
        ]
        
        for query in test_queries:
            print(f"Query: {query}")
            try:
                response = agent.query(query)
                print(f"Response: {response[:300]}...")
            except Exception as e:
                print(f"Error: {e}")
            print("\n" + "-"*30 + "\n")
            
    except Exception as e:
        print(f"Failed to initialize agent: {e}")
        print("Make sure you have set AIXPLAIN_API_KEY or TEAM_API_KEY environment variable")