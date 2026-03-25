import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

print("Testing database connection...")
try:
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        database=os.getenv("DB_NAME", "healthtech_mvp"),
        user=os.getenv("DB_USER", "devuser"),
        password=os.getenv("DB_PASSWORD", "devpassword"),
        port=os.getenv("DB_PORT", "9002")
    )
    cursor = conn.cursor()
    cursor.execute("SELECT count(*) FROM policy_embeddings;")
    count = cursor.fetchone()[0]
    print(f"Connection successful! Database is Online.")
    print(f"Total Policy Embeddings / RAG Chunks Indexed: {count}")
    
    # Get a sample
    if count > 0:
        cursor.execute("SELECT policy_name, substring(chunk_text from 1 for 100) as snippet FROM policy_embeddings LIMIT 1;")
        sample = cursor.fetchone()
        print(f"\nSample Chunk Indexed correctly from [{sample[0]}]:\n{sample[1]}...")
    
    cursor.close()
    conn.close()
    
except psycopg2.OperationalError as e:
    print(f"Database connection failed - usually means Docker container is down or port is wrong:\n{e}")
except Exception as e:
    print(f"Database error: {e}")
