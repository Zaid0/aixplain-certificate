import os
import re
os.environ["TEAM_API_KEY"] = "fe76ad0446667553fbf9963b9daed63bdb3f8110d9f86a27b89d1531a37ec8b2"

from typing import List, Dict, Optional
from aixplain.factories import IndexFactory
from aixplain.modules.model.record import Record
from aixplain.modules.model.index_model import IndexFilter, IndexFilterOperator

class GDPRVectorstoreController:
    """
    Vectorstore controller for GDPR document management using aiXplain indexing service.
    Handles document processing, chunking, indexing, and search operations.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the GDPR vectorstore controller.
        
        Args:
            api_key: aiXplain API key (if not provided, will use environment variable)
        """
        self.api_key = api_key or os.getenv('AIXPLAIN_API_KEY')

        os.environ["TEAM_API_KEY"] = "fe76ad0446667553fbf9963b9daed63bdb3f8110d9f86a27b89d1531a37ec8b2"

        self.index = None
        self.index_id = None
        
    def create_index(self) -> str:
        """
        Create a new aiXplain index for GDPR documents.
        
        Returns:
            str: Index ID
        """
        try:
            self.index = IndexFactory.create(
                name="GDPR Policy Index",
                description="European General Data Protection Regulation (GDPR) document index for policy navigation and compliance analysis"
            )
            self.index_id = self.index.id
            print(f"Created GDPR index with ID: {self.index_id}")
            return self.index_id
        except Exception as e:
            print(f"Error creating index: {e}")
            raise
    
    def load_existing_index(self, index_id: str):
        """
        Load an existing aiXplain index.
        
        Args:
            index_id: ID of the existing index
        """
        try:
            self.index = IndexFactory.get(index_id)
            self.index_id = index_id
            print(f"Loaded existing index: {index_id}")
        except Exception as e:
            print(f"Error loading index {index_id}: {e}")
            raise
    
    def process_gdpr_document(self, gdpr_text: str) -> List[Record]:
        """
        Process GDPR document into structured records with metadata.
        Chunks the document by articles and recitals for better retrieval.
        
        Args:
            gdpr_text: Full GDPR document text
            
        Returns:
            List[Record]: Processed records ready for indexing
        """
        records = []
        
        # Extract recitals (preamble sections)
        recitals = self._extract_recitals(gdpr_text)
        for i, recital in enumerate(recitals, 1):
            if recital.strip():
                record = Record(
                    id=f"gdpr_recital_{i}",
                    value=recital.strip(),
                    attributes={
                        "document": "GDPR",
                        "section_type": "recital",
                        "section_number": i,
                        "regulation": "EU 2016/679",
                        "category": "data_protection",
                        "jurisdiction": "European Union",
                        "effective_date": "2018-05-25"
                    }
                )
                records.append(record)
        
        # Extract articles (main regulatory text)
        articles = self._extract_articles(gdpr_text)
        for article_num, article_content in articles.items():
            if article_content.strip():
                record = Record(
                    id=f"gdpr_article_{article_num}",
                    value=article_content.strip(),
                    attributes={
                        "document": "GDPR",
                        "section_type": "article", 
                        "section_number": article_num,
                        "regulation": "EU 2016/679",
                        "category": "data_protection",
                        "jurisdiction": "European Union",
                        "effective_date": "2018-05-25"
                    }
                )
                records.append(record)
        
        print(f"Processed GDPR into {len(records)} records ({len(recitals)} recitals, {len(articles)} articles)")
        return records
    
    def _extract_recitals(self, text: str) -> List[str]:
        """Extract numbered recitals from GDPR text."""
        recitals = []
        recital_pattern = r'\((\d+)\)\s*(.*?)(?=\(\d+\)|Whereas:|HAVE ADOPTED|$)'
        matches = re.findall(recital_pattern, text, re.DOTALL | re.IGNORECASE)
        
        for match in matches:
            recital_num, recital_text = match
            if recital_text.strip():
                recitals.append(f"Recital ({recital_num}): {recital_text.strip()}")
        
        return recitals
    
    def _extract_articles(self, text: str) -> Dict[int, str]:
        """Extract articles from GDPR text."""
        articles = {}
        
        articles_start = re.search(r'Article\s+1\s*\n', text, re.IGNORECASE)
        if not articles_start:
            return articles
        
        articles_text = text[articles_start.start():]
        
        article_pattern = r'Article\s+(\d+)\s*\n\s*(.*?)(?=Article\s+\d+|\n\s*CHAPTER|\Z)'
        matches = re.findall(article_pattern, articles_text, re.DOTALL | re.IGNORECASE)
        
        for match in matches:
            article_num, article_content = match
            articles[int(article_num)] = f"Article {article_num}\n{article_content.strip()}"
        
        return articles
    
    def index_gdpr_document(self, gdpr_file_path: str) -> bool:
        """
        Read and index the GDPR document from file.
        
        Args:
            gdpr_file_path: Path to GDPR text file
            
        Returns:
            bool: True if successful
        """
        try:
            with open(gdpr_file_path, 'r', encoding='utf-8') as file:
                gdpr_text = file.read()
            
            records = self.process_gdpr_document(gdpr_text)
            
            if self.index:
                self.index.upsert(records)
                print(f"Successfully indexed {len(records)} GDPR records")
                return True
            else:
                print("No index available. Create an index first.")
                return False
                
        except Exception as e:
            print(f"Error indexing GDPR document: {e}")
            return False
    
    def search_gdpr(self, query: str, top_k: int = 5, section_type: Optional[str] = None) -> Dict:
        """
        Search through the GDPR index.
        
        Args:
            query: Natural language search query
            top_k: Number of results to return
            section_type: Filter by 'article' or 'recital' (optional)
            
        Returns:
            Dict: Search results with scores and metadata
        """
        if not self.index:
            raise ValueError("No index loaded. Create or load an index first.")
        
        try:
            filters = []
            if section_type:
                filters.append(
                    IndexFilter(
                        field="section_type", 
                        value=section_type, 
                        operator=IndexFilterOperator.EQUALS
                    )
                )
            
            response = self.index.search(
                query=query,
                top_k=top_k,
                filters=filters if filters else None
            )
            
            return {
                "status": response.status,
                "top_result": response.data,
                "all_results": response.details,
                "query": query
            }
            
        except Exception as e:
            print(f"Error searching GDPR index: {e}")
            return {"error": str(e)}
    
    def get_gdpr_article(self, article_number: int) -> Dict:
        """
        Retrieve a specific GDPR article.
        
        Args:
            article_number: Article number to retrieve
            
        Returns:
            Dict: Article content and metadata
        """
        try:
            record = self.index.get_record(f"gdpr_article_{article_number}")
            return {
                "article_number": article_number,
                "content": record.details,
                "status": "found"
            }
        except Exception as e:
            return {
                "article_number": article_number,
                "error": str(e),
                "status": "not_found"
            }
    
    def get_compliance_info(self, query: str) -> Dict:
        """
        Search for compliance-related information in GDPR.
        
        Args:
            query: Compliance-related question
            
        Returns:
            Dict: Relevant compliance information
        """
        article_results = self.search_gdpr(query, top_k=3, section_type="article")
        recital_results = self.search_gdpr(query, top_k=2, section_type="recital")
        
        return {
            "query": query,
            "articles": article_results.get("all_results", []),
            "recitals": recital_results.get("all_results", []),
            "summary": f"Found {len(article_results.get('all_results', []))} relevant articles and {len(recital_results.get('all_results', []))} recitals"
        }
    
    def get_index_stats(self) -> Dict:
        """
        Get statistics about the indexed GDPR content.
        
        Returns:
            Dict: Index statistics
        """
        if not self.index:
            return {"error": "No index loaded"}
        
        try:
            count = self.index.count()
            return {
                "index_id": self.index_id,
                "total_records": count,
                "document": "GDPR (EU 2016/679)",
                "status": "active"
            }
        except Exception as e:
            return {"error": str(e)}

if __name__ == "__main__":
    controller = GDPRVectorstoreController()
    
    index_id = controller.load_existing_index("68d90cd8536b9dd4a9d68d8f")
    

    results = controller.search_gdpr("data subject rights")
    print(results)
    article_6 = controller.get_gdpr_article(6)
    print(article_6)
    compliance = controller.get_compliance_info("consent requirements")
    print(compliance)
    stats = controller.get_index_stats()
    print(stats)