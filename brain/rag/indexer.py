import os
import sys

# Ensure brain/ root is in path before importing local modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pypdf
import psycopg2
import google.generativeai as genai
from logger import setup_logger
from config import settings

logger = setup_logger(__name__)

class PolicyIndexer:
    def __init__(self):
        # Configure Gemini
        api_key = settings.gemini_api_key
        if not api_key or api_key == "your_api_key_here":
            raise ValueError("GEMINI_API_KEY environment variable not valid.")
        genai.configure(api_key=api_key)
        
        # Connect to Postgres
        try:
            self.conn = psycopg2.connect(
                host=os.getenv("DB_HOST", "localhost"),
                database=os.getenv("DB_NAME", "healthtech_mvp"),
                user=os.getenv("DB_USER", "devuser"),
                password=os.getenv("DB_PASSWORD", "devpassword"),
                port=os.getenv("DB_PORT", "9002") # Using 9002 per docker-compose
            )
            self.cursor = self.conn.cursor()
            logger.info("Connected to PostgreSQL for indexing.")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise

    def get_embedding(self, text: str) -> list[float]:
        """Call Gemini text-embedding-004 to vectorize the chunk."""
        try:
            result = genai.embed_content(
                model="models/gemini-embedding-001",
                content=text,
                task_type="retrieval_document",
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"Embedding failed: {e}")
            raise

    def chunk_text(self, text: str, chunk_size: int = 1500, overlap: int = 200) -> list[str]:
        """Splits a large string into smaller overlapping chunks."""
        chunks = []
        start = 0
        text_length = len(text)
        
        while start < text_length:
            end = start + chunk_size
            chunks.append(text[start:end])
            start = end - overlap
            
        return chunks

    def index_pdf(self, pdf_path: str):
        """Extract text, chunk it, embed it, and save to Postgres."""
        if not os.path.exists(pdf_path):
            logger.error(f"File not found: {pdf_path}")
            return

        policy_name = os.path.basename(pdf_path)
        logger.info(f"Starting indexing for {policy_name}")

        try:
            # 1. Extract Full Text
            full_text = ""
            with open(pdf_path, "rb") as file:
                reader = pypdf.PdfReader(file)
                for page in reader.pages:
                    full_text += page.extract_text() + "\n"
                    
            logger.info(f"Extracted {len(full_text)} characters from {policy_name}")

            # 2. Chunk Text
            chunks = self.chunk_text(full_text)
            logger.info(f"Created {len(chunks)} chunks.")

            # 3. Clean existing embeddings for this policy to prevent duplicates
            self.cursor.execute("DELETE FROM policy_embeddings WHERE policy_name = %s", (policy_name,))
            self.conn.commit()

            # 4. Embed and Insert
            for i, chunk in enumerate(chunks):
                if not chunk.strip():
                    continue
                    
                logger.info(f"Embedding chunk {i+1}/{len(chunks)}...")
                embedding = self.get_embedding(chunk)
                
                # Convert list to string format required by pgvector '[0.1, 0.2, ...]'
                embedding_str = '[' + ','.join(map(str, embedding)) + ']'
                
                self.cursor.execute(
                    "INSERT INTO policy_embeddings (policy_name, chunk_text, embedding) VALUES (%s, %s, %s)",
                    (policy_name, chunk, embedding_str)
                )
                
            self.conn.commit()
            logger.info(f"Successfully indexed {policy_name} to PostgreSQL!")
            
        except Exception as e:
            logger.error(f"Error during indexing: {e}")
            self.conn.rollback()
        finally:
            self.cursor.close()
            self.conn.close()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Index a Medical Policy PDF into pgvector.")
    parser.add_argument("--pdf", type=str, required=True, help="Path to the PDF file")
    args = parser.parse_args()
    
    indexer = PolicyIndexer()
    indexer.index_pdf(args.pdf)
