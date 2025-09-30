"""
CourtListener API Tool
Integrates with CourtListener API to get case law summaries and court rulings
"""

import aiohttp
import logging
from typing import Dict, Any, Optional, List
import json
from datetime import datetime
import asyncio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CourtListenerAPI:
    """Tool for accessing CourtListener legal data"""
    
    def __init__(self, api_token: Optional[str] = None):
        self.base_url = "https://www.courtlistener.com/api/rest/v3"
        self.headers = {
            "User-Agent": "PolicyNavigatorAgent/1.0",
            "Content-Type": "application/json"
        }
        
        if api_token:
            self.headers["Authorization"] = f"Token {api_token}"
    
    async def search_opinions(self, query: str, limit: int = 10) -> Dict[str, Any]:
        """
        Search for court opinions
        
        Args:
            query: Search query
            limit: Maximum number of results
        """
        logger.info(f"Searching CourtListener for opinions: {query}")
        
        try:
            params = {
                "q": query,
                "order_by": "-date_filed",
                "page_size": limit
            }
            
            async with aiohttp.ClientSession(headers=self.headers) as session:
                async with session.get(f"{self.base_url}/search/", params=params) as response:
                    if response.status == 429:
                        return {
                            "success": False,
                            "error": "Rate limited. Please try again later.",
                            "query": query,
                            "results": []
                        }
                    elif response.status == 401:
                        return {
                            "success": False,
                            "error": "Authentication required for CourtListener API.",
                            "query": query,
                            "results": []
                        }
                    
                    if response.status == 200:
                        data = await response.json()
                        return {
                            "success": True,
                            "query": query,
                            "total_results": data.get("count", 0),
                            "results": data.get("results", [])
                        }
                    else:
                        error_text = await response.text()
                        return {
                            "success": False,
                            "error": f"HTTP {response.status}: {error_text}",
                            "query": query,
                            "results": []
                        }
                
        except aiohttp.ClientError as e:
            logger.error(f"Error searching CourtListener: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query,
                "results": []
            }
    
    async def get_case_details(self, case_id: str) -> Dict[str, Any]:
        """
        Get detailed information about a specific case
        
        Args:
            case_id: CourtListener case ID
        """
        logger.info(f"Getting case details for: {case_id}")
        
        try:
            async with aiohttp.ClientSession(headers=self.headers) as session:
                async with session.get(f"{self.base_url}/opinions/{case_id}/") as response:
                    if response.status == 200:
                        data = await response.json()
                        return {
                            "success": True,
                            "case": data
                        }
                    else:
                        error_text = await response.text()
                        return {
                            "success": False,
                            "error": f"HTTP {response.status}: {error_text}",
                            "case_id": case_id
                        }
                
        except aiohttp.ClientError as e:
            logger.error(f"Error getting case details: {e}")
            return {
                "success": False,
                "error": str(e),
                "case_id": case_id
            }

class CourtListenerTool:
    """aiXplain-compatible tool for CourtListener API"""
    
    def __init__(self, api_token: Optional[str] = None):
        self.api = CourtListenerAPI(api_token)
    
    async def search_case_law(self, regulation_or_topic: str) -> str:
        """
        Search for case law related to a regulation or legal topic
        
        Args:
            regulation_or_topic: The regulation name or legal topic to search for
        """
        logger.info(f"Searching case law for: {regulation_or_topic}")
        
        api_results = await self.api.search_opinions(regulation_or_topic, limit=10)
        
        if not api_results["success"]:
            return f"Error searching case law for '{regulation_or_topic}': {api_results['error']}"
        
        return self._format_api_results(regulation_or_topic, api_results["results"], api_results["total_results"])
    
    def _format_api_results(self, query: str, results: List[Dict], total_results: int) -> str:
        """Format real API results"""
        if not results:
            return f"No case law found for '{query}' in CourtListener database."
        
        output = f"**Case Law Search Results for '{query}':**\n\n"
        output += f"Found {total_results} total results, showing top {len(results)} cases:\n\n"
        
        for i, case in enumerate(results, 1):
            case_name = case.get("caseName", case.get("case_name", "Unknown Case"))
            court = case.get("court", "Unknown Court")
            date_filed = case.get("dateFiled", case.get("date_filed", "Unknown Date"))
            citation = case.get("citation", "No citation available")
            
            output += f"{i}. **{case_name}**\n"
            output += f"   Court: {court}\n"
            output += f"   Date Filed: {date_filed}\n"
            output += f"   Citation: {citation}\n"
            
            snippet = case.get("snippet", case.get("text", ""))
            if snippet:
                snippet = snippet[:300] + "..." if len(snippet) > 300 else snippet
                output += f"   Summary: {snippet}\n"
            
            if case.get("absolute_url"):
                output += f"   URL: https://www.courtlistener.com{case['absolute_url']}\n"
            
            output += "\n"
        
        return output
    
    async def get_case_summary(self, case_id: str) -> str:
        """
        Get a detailed summary of a specific case by ID
        
        Args:
            case_id: CourtListener case ID
        """
        logger.info(f"Getting case summary for ID: {case_id}")
        
        result = await self.api.get_case_details(case_id)
        
        if not result["success"]:
            return f"Error retrieving case details for ID '{case_id}': {result['error']}"
        
        case = result["case"]
        
        output = f"**Case Summary: {case.get('case_name', 'Unknown Case')}**\n\n"
        output += f"**Court:** {case.get('court', 'Unknown Court')}\n"
        output += f"**Date Filed:** {case.get('date_filed', 'Unknown Date')}\n"
        output += f"**Citation:** {case.get('citation', 'No citation available')}\n"
        
        if case.get('judges'):
            output += f"**Judges:** {', '.join(case['judges'])}\n"
        
        if case.get('author'):
            output += f"**Author:** {case['author']}\n"
        
        output += f"**Type:** {case.get('type', 'Unknown')}\n"
        
        if case.get('absolute_url'):
            output += f"**URL:** https://www.courtlistener.com{case['absolute_url']}\n"
        
        output += "\n"
        
        # Add case text/summary if available
        if case.get('html_with_citations'):
            # Extract a reasonable summary from HTML content
            html_content = case['html_with_citations']
            # Simple text extraction (in production, you might want to use BeautifulSoup)
            import re
            text_content = re.sub('<[^<]+?>', '', html_content)
            text_content = text_content[:1000] + "..." if len(text_content) > 1000 else text_content
            output += f"**Case Content:**\n{text_content}\n\n"
        elif case.get('plain_text'):
            plain_text = case['plain_text']
            plain_text = plain_text[:1000] + "..." if len(plain_text) > 1000 else plain_text
            output += f"**Case Content:**\n{plain_text}\n\n"
        
        return output

async def main():
    """Test the CourtListener tool"""
    tool = CourtListenerTool("0364b9b8b32d2e0614780ad35b0fd10200371fbf")
    
    print("Testing case law search:")
    result = await tool.search_case_law("Section 230")
    print(result)
    
    print("\n" + "="*50 + "\n")
    
    print("Testing case details lookup:")
    case_details = await tool.get_case_summary("12345")
    print(case_details)

if __name__ == "__main__":
    asyncio.run(main())