import sys
import argparse
import json
try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine
except ImportError:
    print("Please install presidio-analyzer and presidio-anonymizer: pip install presidio-analyzer presidio-anonymizer")
    sys.exit(1)

def scrub_pii(text: str) -> str:
    """Scrubs Names, SSNs, and Birthdates using Microsoft Presidio."""
    analyzer = AnalyzerEngine()
    anonymizer = AnonymizerEngine()
    
    # Define entities to scrub: Names (PERSON), SSNs (US_SSN), and Birthdates/Dates (DATE_TIME)
    entities = ["PERSON", "US_SSN", "DATE_TIME"]
    
    # Analyze text
    results = analyzer.analyze(text=text, entities=entities, language='en')
    
    # Anonymize text
    anonymized_result = anonymizer.anonymize(text=text, analyzer_results=results)
    
    return anonymized_result.text

def main():
    parser = argparse.ArgumentParser(description="Scrub PII from text (Names, SSNs, Birthdates)")
    parser.add_argument("text", type=str, nargs='?', help="Text to scrub. If omitted, it will read from stdin.")
    args = parser.parse_args()
    
    if args.text:
        text = args.text
    else:
        text = sys.stdin.read()
        
    if not text.strip():
        print("No input text provided.")
        sys.exit(1)
        
    scrubbed = scrub_pii(text)
    print(scrubbed)

if __name__ == "__main__":
    main()
