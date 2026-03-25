import os
import psycopg2
import google.generativeai as genai
from logger import setup_logger
from config import settings

logger = setup_logger(__name__)

class PolicyRetriever:
    def __init__(self):
        api_key = settings.gemini_api_key
        if not api_key or api_key == "your_api_key_here":
            raise ValueError("GEMINI_API_KEY environment variable not valid.")
        genai.configure(api_key=api_key)
        
        pass

    def get_embedding(self, text: str) -> list[float]:
        try:
            result = genai.embed_content(
                model="models/gemini-embedding-001",
                content=text,
                task_type="retrieval_query",
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"Query embedding failed: {e}")
            raise

    def retrieve(self, query: str, policy_name: str, top_k: int = 4) -> str:
        """Embed the query and find the Top-K closest policy chunks using cosine distance (<=>)."""
        logger.info(f"Retrieving top {top_k} policy chunks for query...")
        
        try:
            conn = psycopg2.connect(
                host=os.getenv("DB_HOST", "127.0.0.1"),
                database=os.getenv("DB_NAME", "healthtech_mvp"),
                user=os.getenv("DB_USER", "devuser"),
                password=os.getenv("DB_PASSWORD", "devpassword"),
                port=os.getenv("DB_PORT", "9002")
            )
            cursor = conn.cursor()
            
            query_embedding = self.get_embedding(query)
            embedding_str = '[' + ','.join(map(str, query_embedding)) + ']'
            
            # Use pgvector cosine distance operator <=>
            # The smaller the distance, the more similar the vectors.
            sql = """
                SELECT chunk_text, 1 - (embedding <=> %s::vector) as similarity
                FROM policy_embeddings
                WHERE policy_name = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s;
            """
            cursor.execute(sql, (embedding_str, policy_name, embedding_str, top_k))
            results = cursor.fetchall()
            
            if not results:
                logger.warning(f"No relevant policy chunks found for {policy_name}")
                return "No medical necessity rules found."
                
            combined_context = "\n--- RELEVANT POLICY SECTION ---\n".join([row[0] for row in results])
            logger.info(f"Successfully retrieved semantic chunks.")
            
            return combined_context
            
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return f"ERROR: Semantic search failed - {e}"
        finally:
            if 'cursor' in locals() and cursor:
                cursor.close()
            if 'conn' in locals() and conn:
                conn.close()
