import json
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted, PermissionDenied, DeadlineExceeded
from google.api_core import retry
from config import settings
from logger import logger
from llm_guard import LLMGuard

class IngestionAgent:
    def __init__(self):
        if settings.gemini_api_key and settings.gemini_api_key != "your_api_key_here":
            genai.configure(api_key=settings.gemini_api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
        else:
            self.model = None
            logger.warning("No Gemini API key found for Ingestion Agent.")

    def _map_chunk(self, chunk: str, target_policy_cpt: str) -> str:
        prompt = f"""Extract any relevant clinical facts, core diagnoses, labs, recent observations, and therapies relating to '{target_policy_cpt}' from this partial patient record chunk. Return only the extracted bullet points or simply say 'NO_RELEVANT_DATA' if none found.
        DATA: {chunk}"""
        try:
            llm_guard = LLMGuard()
            response = llm_guard.execute_with_lock(
                "IngestionAgent_Map",
                self.model.generate_content,
                contents=prompt,
                request_options={"retry": retry.Retry(predicate=lambda e: False)}
            )
            import time
            time.sleep(15)  # Enforce rigorous delay to protect RPM/TPM limit 
            if response and hasattr(response, 'text'):
                return response.text
            return ""
        except Exception as e:
            logger.error(f"Map chunk failed: {e}")
            import time
            time.sleep(15)
            return ""

    def fuse_clinical_context(self, vision_ocr_payload: str, ehr_raw_data: str, target_policy_cpt: str) -> dict:
        """
        Ingests 'Clinical Bundles' (Vision-OCR, CSVs, NoSQL JSON) and synthesizes them 
        into a single Canonical Patient Document / Clinical Context Bundle.
        """
        logger.info("IngestionAgent fusing clinical context...")

        if not self.model:
            logger.warning("Mocking ingestion fusion due to missing API key")
            return {
                "request_summary": {"cpt_requested": target_policy_cpt, "primary_diagnosis": "Mock Diagnosis", "is_emergency": False},
                "clinical_evidence": {
                    "recent_observations": ["Mock Observation 1"],
                    "failed_conservative_therapies": ["Mock Therapy 1"], 
                    "relevant_imaging": []
                },
                "data_integrity_flags": {"missing_fields": [], "conflicting_records": []}
            }

        # --- MAP REDUCE LOGIC ---
        chunk_size = 50000
        summarized_history = ""
        ehr_str = str(ehr_raw_data)
        
        if len(ehr_str) > chunk_size:
            total_chunks = (len(ehr_str) // chunk_size) + 1
            logger.info(f"EHR Data exceeds limit. Applying Map-Reduce over {total_chunks} chunks.")
            for i in range(0, len(ehr_str), chunk_size):
                chunk = ehr_str[i:i+chunk_size]
                chunk_index = (i // chunk_size) + 1
                logger.info(f"Mapping chunk {chunk_index}/{total_chunks}...")
                summary = self._map_chunk(chunk, target_policy_cpt)
                summarized_history += summary + "\n"
        else:
            summarized_history = ehr_str
        # ------------------------

        logger.info("Summarization complete. Reducing to final Context Bundle...")

        prompt = f"""
        System Role:
        You are the Lead Data Ingestion Agent. Your mission is to ingest "Clinical Bundles" across three formats: Vision-OCR (unstructured), Relational CSVs (Synthea RDBMS-style), and NoSQL JSON/XML. You must synthesize these into a single Canonical Patient Document.

        Input Variables:
        VISION_OCR: {vision_ocr_payload}
        EHR_SUMMARIZED_DATA (Mapped Output): {summarized_history}
        TARGET_POLICY_CPT: {target_policy_cpt}

        Processing Logic & Edge Cases:
        ### 1. Identity & Relational Resolution (The "Join" Logic)
        - **Primary Key:** Resolve 'Id', 'PATIENT', and 'PATIENTID' into a single 'canonical_uuid'.
        - **Relational Integrity:** Map 'Conditions' and 'Medications' to their respective 'Encounter' IDs. If an Encounter ID is missing in a CSV row but present in the JSON, perform a cross-format join.
        - **Edge Case (Orphaned Data):** If a procedure is found without a parent Encounter, flag it as 'UNLINKED_CLINICAL_EVENT' but keep it for evidence.

        ### 2. Conflict & Schema Normalization
        - **Deduplication:** If a diagnosis (e.g., ICD-10: M17.11) appears in both CSV and JSON, merge them. Prioritize the record with the most granular description.
        - **Unit Normalization:** Convert all lab values/vitals (e.g., Weight in lbs vs kg) to a standard metric format.
        - **Time-Sorting:** Organize all clinical history into a 'Longitudinal_Timeline' (Descending).

        ### 3. Vision-EHR Convergence
        - **The "Truth" Hierarchy:** 1. Vision (Current Intent) > 2. NoSQL (Recent Clinical) > 3. CSV (Historical).
        - **Contradiction Handling:** If Vision says "Right Knee" and EHR says "Left Knee," flag a 'LATERALITY_MISMATCH' alert in the 'data_integrity' block.

        ### 4. Output Format
        Return a structured JSON 'Clinical Context Bundle' that identifies the 'Current_Request' vs 'Historical_Grounding'.
        Must match this schema STRICTLY:
        {{
          "request_summary": {{ "cpt_requested": "{target_policy_cpt}", "primary_diagnosis": "...", "is_emergency": false }},
          "clinical_evidence": {{
            "recent_observations": [],
            "failed_conservative_therapies": [], 
            "relevant_imaging": []
          }},
          "data_integrity_flags": {{ "missing_fields": [], "conflicting_records": [] }}
        }}
        """

        try:
            llm_guard = LLMGuard()
            response = llm_guard.execute_with_lock(
                "IngestionAgent",
                self.model.generate_content,
                contents=prompt,
                request_options={"retry": retry.Retry(predicate=lambda e: False)}
            )

            logger.info(f"Received response from Gemini:\n{response.text}")
            # Find JSON boundaries just in case Gemini wrapped it in markdown
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:]
                if text.endswith("```"):
                    text = text[:-3]
            
            result = json.loads(text.strip())
            logger.info("Ingestion fusion completed successfully.")
            return result
            
        except ResourceExhausted:
            logger.error("API Quota or Rate Limit exhausted during ingestion.")
            return {"error": "ESCALATED_MANUAL_REVIEW", "reason": "API quota exceeded"}
        except PermissionDenied:
            logger.error("API Key Invalid or Expired during ingestion.")
            return {"error": "ERROR", "reason": "Invalid API Key"}
        except DeadlineExceeded:
            logger.error("API Request Timed Out during ingestion.")
            return {"error": "ESCALATED_MANUAL_REVIEW", "reason": "Timeout during fusion"}
        except Exception as e:
            logger.error(f"Ingestion fusion failed: {e}")
            return {"error": "ERROR", "reason": f"Failed to parse or process LLM response: {str(e)}"}
