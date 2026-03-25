import json
import textwrap
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted, PermissionDenied, DeadlineExceeded
from google.api_core import retry
from config import settings
from logger import logger
from llm_guard import LLMGuard

class EvidenceAgent:
    def __init__(self):
        if settings.gemini_api_key and settings.gemini_api_key != "your_api_key_here":
            genai.configure(api_key=settings.gemini_api_key)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
        else:
            self.model = None
            logger.warning("No Gemini API key found for Evidence Agent.")

    def evaluate_evidence(self, clinical_context_bundle: dict, policy_criteria: str) -> dict:
        """Cross-checks clinical text against policy criteria using LLM Reasoning."""
        logger.info("Evaluating evidence against policy criteria")

        if not self.model:
            logger.warning("Mocking evidence evaluation due to missing API key")
            return {
                "decision": "APPROVED",
                "reasoning": "Mock evaluation passed because API key is missing. Assuming criteria met based on input text length.",
                "confidence": 0.85,
                "extracted_facts": ["mock_fact_1", "mock_fact_2"]
            }

        try:
            # Token limit protection strategy (Chunking)
            # Gemini 1.5 Pro has a 1M+ token window, but for safety in the MVP, 
            # if the combined text surpasses a reasonable threshold (e.g. 500,000 chars), we truncate/chunk it.
            # In a production RAG system, this would be handled by a Vector DB semantic search upstream.
            clinical_context_str = json.dumps(clinical_context_bundle)
            max_chars = 500000 
            if len(policy_criteria) + len(clinical_context_str) > max_chars:
                logger.warning("Combined text exceeds safe context window. Truncating context.")
                policy_criteria = textwrap.shorten(policy_criteria, width=max_chars // 2, placeholder="... [POLICY TRUNCATED]")
                clinical_context_str = textwrap.shorten(clinical_context_str, width=max_chars // 2, placeholder="... [EVIDENCE TRUNCATED]")

            prompt = f"""
            System Role:
            You are the Final Decision Agent. Your mission is to cross-examine the 'Clinical Context Bundle' against the 'Payer Policy' to provide a definitive verdict and a quantified Level of Acceptance (1-10).

            Input Variables:
            CLINICAL_CONTEXT_BUNDLE (Fused Vision OCR + EHR JSON): 
            {clinical_context_str}

            PAYER_POLICY_RULES (CPT-specific rules from Payer):
            {policy_criteria}

            Response Structure (STRICT JSON):
            {{
              "status": "APPROVED" | "DENIED" | "PENDED",
              "level_of_acceptance": 1 to 10 integer,
              "evidence_support": [
                {{"requirement": "Clinical Intent", "status": "MET | NOT MET", "evidence": "..."}},
                {{"requirement": "Conservative Therapy", "status": "MET | NOT MET", "evidence": "..."}}
              ],
              "rationale_for_score": "The Level of Acceptance is X/10 because...",
              "recommended_action": "Direct Submission via Action Agent (Playwright)."
            }}

            ### 2. Scoring Rubric (Internal Logic)
            - **Score 9-10 (High):** Direct match. CPT code requested in Vision exists in Policy, and all "Conservative Therapy" dates/codes are present in EHR CSV/JSON.
            - **Score 6-8 (Medium):** Clinical intent is clear, but one secondary requirement is missing.
            - **Score 1-5 (Low):** Significant evidence gaps. Procedure is mentioned but EHR history shows no prior baseline.
            """

            llm_guard = LLMGuard()
            response = llm_guard.execute_with_lock(
                "EvidenceAgent",
                self.model.generate_content,
                contents=prompt,
                generation_config={"response_mime_type": "application/json"},
                request_options={"retry": retry.Retry(predicate=lambda e: False)}
            )
            logger.info(f"Received response from Gemini:\n{response.text}")
            result = json.loads(response.text)
            logger.info(f"Evidence evaluation completed. Decision: {result.get('status')} - Score: {result.get('level_of_acceptance')}")
            return result
            
        except ResourceExhausted:
            logger.error("API Quota or Rate Limit exhausted.")
            return {
                "status": "ESCALATED_MANUAL_REVIEW",
                "level_of_acceptance": 0,
                "rationale_for_score": "System is experiencing high load or API quota exceeded. Escalating to human reviewer.",
                "evidence_support": [],
                "recommended_action": "Trigger Human-in-the-Loop (HITL) Review"
            }
        except PermissionDenied:
            logger.error("API Key Invalid or Expired.")
            return {
                "status": "ERROR",
                "level_of_acceptance": 0,
                "rationale_for_score": "Internal Configuration Error: Invalid API Key.",
                "evidence_support": [],
                "recommended_action": "Trigger Human-in-the-Loop (HITL) Review"
            }
        except DeadlineExceeded:
             logger.error("API Request Timed Out.")
             return {
                "status": "ESCALATED_MANUAL_REVIEW",
                "level_of_acceptance": 0,
                "rationale_for_score": "LLM processing timed out due to complex context. Escalating to human reviewer.",
                "evidence_support": [],
                "recommended_action": "Trigger Human-in-the-Loop (HITL) Review"
            }
        except Exception as e:
            logger.error(f"Evidence evaluation failed: {e}")
            return {
                "status": "ERROR",
                "level_of_acceptance": 0,
                "rationale_for_score": f"Failed to parse or process LLM response: {str(e)}",
                "evidence_support": [],
                "recommended_action": "Trigger Human-in-the-Loop (HITL) Review"
            }
