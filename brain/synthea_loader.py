import os
import csv
import json
from logger import logger

class SyntheaLoader:
    def __init__(self, data_directory: str):
        self.data_directory = data_directory
        # Include only the clinically relevant CSV files
        self.relevant_files = [
            'patients.csv', 'allergies.csv', 'careplans.csv', 'conditions.csv', 
            'devices.csv', 'encounters.csv', 'imaging_studies.csv', 
            'immunizations.csv', 'medications.csv', 'observations.csv', 
            'procedures.csv', 'supplies.csv'
        ]

    def load_patient_history(self, patient_id: str) -> str:
        """
        Scans all clinically relevant Synthea CSVs and extracts rows 
        that match the given patient_id (or Id/PATIENT columns).
        Returns a JSON-formatted string of the aggregated historical data.
        """
        logger.info(f"SyntheaLoader extracting clinical history for Patient ID: {patient_id}")
        
        patient_data = {
            "patient_id": patient_id,
            "clinical_records": {}
        }

        if not os.path.exists(self.data_directory):
            logger.error(f"Synthea data directory not found at {self.data_directory}")
            return json.dumps(patient_data)

        for filename in self.relevant_files:
            filepath = os.path.join(self.data_directory, filename)
            dataset_name = filename.replace('.csv', '')
            matched_rows = []

            if not os.path.exists(filepath):
                logger.warning(f"File {filename} not found in {self.data_directory}. Skipping.")
                continue

            try:
                with open(filepath, mode='r', encoding='utf-8') as file:
                    reader = csv.DictReader(file)
                    for row in reader:
                        # Patients.csv uses 'Id', all others use 'PATIENT'
                        row_patient_id = row.get('Id') or row.get('PATIENT')
                        if row_patient_id == patient_id:
                            matched_rows.append(row)
                
                patient_data["clinical_records"][dataset_name] = matched_rows
                logger.debug(f"Loaded {len(matched_rows)} records from {filename}")

            except Exception as e:
                logger.error(f"Error reading {filename}: {str(e)}")

        aggregated_string = json.dumps(patient_data, indent=2)
        logger.info(f"SyntheaLoader complete. Total context size: {len(aggregated_string)} bytes.")
        return aggregated_string
