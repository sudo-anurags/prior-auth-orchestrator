# Prior Authorization Orchestrator
**A GenAI-Native HealthTech MVP**

## Architecture Overview
The Prior Authorization Orchestrator is a hybrid microservices platform designed to fully automate the prior authorization lifecycle. By leveraging Large Language Models (LLMs), Computer Vision, and Browser Automation, it dramatically reduces the manual overhead required for clinical staff to submit, track, and appeal medical procedures.

### Core Architecture Components

The platform strictly follows an **Agentic Workflow** driven by a central **Orchestrator**.

1. **API Gateway & Auth (Go)**:
   - Built on Gin, providing a high-performance REST boundary.
   - Holds the `Unified Audit Log` layer using PostgreSQL, storing immutable, HIPAA-traceable records of every single LLM and Browser decision payload before taking an external action.
   - Decides whether a routed Payer supports direct FHIR R4 APIs or requires the legacy `Browser Agent` fallback.

2. **Specialized Agents (Python Brain)**:
   - **Ingestion Agent (Vision)**: Uses Gemini 1.5 Pro multimodal capabilities to "read" physician notes and unstructured EHR images, extracting clinical facts and procedure intent.
   - **Policy Intelligence Agent (RAG)**: A module that ingests arbitrarily large PDF manuals (using `pypdf`) specific to each payer/procedure. The Orchestrator forwards this payload to dynamically ground decisions rather than relying on a hardcoded dictionary.
   - **Evidence Extraction Agent (Clinical NLP)**: An LLM reasoning engine that acts as the cross-checker. It accepts the extracted logic from *Ingestion* and the rules from *Policy*, returning a structured JSON decision on whether the criteria is met.

3. **Multi-Agent Orchestrator (Python Brain)**:
   - The central nervous system. Rather than ad-hoc scripts, the Orchestrator linearly sequences the Specialized Agents mentioned above and returns a holistic `Decision` mapping back to the Gateway.

4. **Action Agent (Playwright-Go)**:
   - If the Orchestrator rules an `APPROVED` stance, and the Payer lacks an API, the Gateway instantiates a headless Chromium browser instance.
   - Equipped with a `UIHealer`, if a UI selector changes on the Payer's website, an image of the DOM is pushed asynchronously to Gemini to logically deduce the new X/Y coordinates to click, preventing brittle RPA failures.

### Workflow Diagram

```mermaid
graph TB
    subgraph "External Systems"
        EHR[Electronic Health Record - Epic/Cerner]
        Payer[Insurance Payer Portals]
    end

    subgraph "Core Agentic Platform"
        Gateway[API Gateway & Auth - RBAC]
        Orchestrator[Multi-Agent Orchestrator]
        
        subgraph "Specialized Agents"
            Ingestion[Ingestion Agent - Vision/OCR]
            Policy[Policy Intelligence Agent - RAG]
            Evidence[Evidence Extraction Agent - Clinical NLP]
            Submission[Action Agent - Browser/Portal]
        end
        
        Log[Audit & HIPAA Traceability Log]
    end

    EHR -->|Procedure Order| Gateway
    Gateway --> Orchestrator
    Orchestrator --> Ingestion
    Ingestion --> Policy
    Policy --> Evidence
    Evidence --> Submission
    Submission -->|Auto-fill| Payer
    Submission -->|Status Update| Log
```

## Running the MVP for VC Pitch metrics
To demonstrate the end-to-end automation capability and stability of the platform, follow these steps:

1. Bring up PostgreSQL via Docker: `cd infra && docker-compose up -d`
2. Start the Python Brain: `cd brain && source .venv/bin/activate && python3 main.py`
3. Start the Go Gateway: `cd gateway && go run main.go`
4. Run the Synthetic Stability Test: `cd gateway/cmd/stress_test && go run main.go`

Observing the logs outputted by step 4 (and checking the unified `audit_logs` table via `psql`) will yield exact processing times, success rates, and the reasoning used by the AI engine. You can plot these speeds against manual processing averages to demonstrate the SaaS MVP ROI.
