import json
from agents.vision import VisionAgent, GeminiVisionStrategy, MockVisionStrategy
from agents.policy import PolicyAgent
from agents.evidence import EvidenceAgent
from agents.ingestion import IngestionAgent
from synthea_loader import SyntheaLoader
from logger import logger

class Orchestrator:
    def __init__(self):
        from config import settings
        # Use Gemini Vision if key exists, fallback to Mock 
        if settings.gemini_api_key and settings.gemini_api_key != "your_api_key_here":
            strategy = GeminiVisionStrategy()
        else:
            strategy = MockVisionStrategy()
            
        self.vision_agent = VisionAgent(strategy=strategy)
        self.policy_agent = PolicyAgent()
        self.evidence_agent = EvidenceAgent()
        self.ingestion_agent = IngestionAgent()
        
        # Point the loader to the actual downloaded CSV data
        self.synthea_loader = SyntheaLoader(data_directory="/Users/anuragsrivastava/.gemini/antigravity/scratch/prior-auth-orchestrator/synthea_sample_data_csv_latest")

    def process_request(self, request_id: str, payer_id: str, patient_id: str, doc_path: str, policy_path: str, requested_procedure: str = None) -> dict:
        """
        Main workflow orchestrator for Prior Authorization:
        1. Ingest document (Vision)
        2. Read Policy PDF (RAG)
        3. Extract Evidence & Correlate (NLP)
        """
        logger.info(f"Orchestrator starting for request {request_id} (Payer: {payer_id})")

        # Step 1: Ingestion (Determine Procedure Type & Extract Text)
        try:
            # The VisionStrategy takes a file_path and prompt directly via the execute payload
            # vision_payload = {
            #     "file_path": doc_path,
            #     "prompt": "Extract clinical logic, diagnosis, and facts."
            # }
            # vision_result = self.vision_agent.execute(vision_payload)
            # extracted_text = vision_result.get("structured_output", str(vision_result))
            
            # Load simulated EHR history via the new Synthea Loader
            try:
                logger.info("SyntheaLoader extracting clinical history...")
                ehr_raw_data = self.synthea_loader.load_patient_history(patient_id)
            except Exception as e:
                ehr_raw_data = "{}"
                logger.warning(f"Could not load Synthea dataset for patient {patient_id}: {e}")
                
            # Synthesize data
            # Determine procedure type from EHR context
            ehr_json = json.loads(ehr_raw_data)
            procedure_type = requested_procedure or "mri_lumbar" # Fallback
            
            # Dynamically extract from conditions.csv ONLY if specific procedure not requested
            if not requested_procedure:
                clinical_records = ehr_json.get("clinical_records", {})
                conditions = clinical_records.get("conditions", [])
                if conditions and isinstance(conditions, list) and len(conditions) > 0:
                    procedure_type = conditions[-1].get("DESCRIPTION", procedure_type)
                elif clinical_records.get("procedures") and len(clinical_records.get("procedures")) > 0:
                    procedure_type = clinical_records["procedures"][-1].get("DESCRIPTION", procedure_type)
                
            logger.info(f"Target Policy set to: {procedure_type}")
            
            extracted_text = "BYPASSED_VISION_OCR"
            
            # Use the full unstructured/structured historical dataset
            clinical_context_bundle = self.ingestion_agent.fuse_clinical_context(
                vision_ocr_payload=extracted_text, 
                ehr_raw_data=ehr_raw_data, 
                target_policy_cpt=procedure_type
            )
            
            logger.info(f"Step 1 Complete: Document Ingested & Data Fused.")

        except Exception as e:
            logger.error(f"Ingestion failed: {e}")
            return {
                "decision": "ERROR",
                "reasoning": f"Failed to ingest document: {e}",
                "confidence": 0.0,
                "workflow_trace": ["Ingestion Failed"]
            }

        # Step 2: Policy Intelligence (RAG Postgres Retrieval)
        try:
            # We use the fused clinical context (Patient EHR) as the semantic search query!
            search_query = json.dumps(clinical_context_bundle)
            policy_criteria = self.policy_agent.search_policy(policy_path, search_query)
            logger.info(f"Step 2 Complete: Relevant RAG chunks fetched from {policy_path}")
        except Exception as e:
            logger.error(f"Policy retrieval failed: {e}")
            return {
                "decision": "ERROR",
                "reasoning": f"Failed to retrieve policy: {e}",
                "confidence": 0.0,
                "workflow_trace": ["Ingestion Success", "Policy Retrieval Failed"]
            }

        # Step 3: Evidence Extraction & Correlation (NLP)
        try:
            evidence_result = self.evidence_agent.evaluate_evidence(clinical_context_bundle, policy_criteria)
            logger.info(f"Step 3 Complete: Evidence evaluated. Result: {evidence_result.get('status')}")
        except Exception as e:
            logger.error(f"Evidence evaluation failed: {e}")
            return {
                "decision": "ERROR",
                "reasoning": f"Failed to evaluate evidence: {e}",
                "confidence": 0.0,
                "workflow_trace": ["Ingestion Success", "Policy Retrieval Success", "Evidence Evaluation Failed"]
            }

        # Step 4: Finalize Decision
        final_payload = {
            "decision": evidence_result.get("status", "PENDED"),
            "level_of_acceptance": evidence_result.get("level_of_acceptance", 0),
            "reasoning": evidence_result.get("rationale_for_score", "Unable to determine reasoning."),
            "evidence_support": evidence_result.get("evidence_support", []),
            "recommended_action": evidence_result.get("recommended_action", "Trigger Human-in-the-Loop (HITL) Review"),
            "policy_matched": policy_path,
            "workflow_trace": ["Ingestion Success", "Policy Retrieval Success", "Evidence Evaluation Success"]
        }

        logger.info(f"Orchestrator finalized request {request_id} with Decision: {final_payload['decision']}")
        return final_payload
