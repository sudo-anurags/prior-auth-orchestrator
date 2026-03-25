import os
from logger import logger
from rag.retriever import PolicyRetriever

class PolicyAgent:
    def __init__(self):
        try:
            self.retriever = PolicyRetriever()
        except Exception as e:
            logger.error(f"Failed to initialize PolicyRetriever: {e}")
            self.retriever = None

    def search_policy(self, policy_path: str, query: str) -> str:
        """Retrieves semantically relevant policy chunks for a given query."""
        if not self.retriever:
            return "ERROR: RAG Retriever not initialized."
            
        policy_name = os.path.basename(policy_path)
        logger.info(f"Searching policy {policy_name} for relevant criteria...")
        
        try:
            # Fetch the top 4 chunks (approx 6000 chars total limit)
            policy_chunks = self.retriever.retrieve(query=query, policy_name=policy_name, top_k=4)
            return policy_chunks
            
        except Exception as e:
            logger.error(f"Failed to search policy: {e}")
            return f"ERROR: Failed to search policy document: {e}"
