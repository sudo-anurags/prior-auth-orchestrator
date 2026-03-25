from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

def create_sample_policy(filename):
    c = canvas.Canvas(filename, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, "Aetna Clinical Policy Bulletin: MRI of the Lumbar Spine")
    
    # Body
    c.setFont("Helvetica", 12)
    text = c.beginText(50, height - 100)
    
    policy_content = [
        "Policy Number: 0105",
        "Effective Date: January 1, 2024",
        "",
        "I. Medical Necessity Criteria:",
        "Aetna considers Magnetic Resonance Imaging (MRI) of the lumbar spine medically ",
        "necessary when the member has persistent severe lower back pain and meets ",
        "at least ONE of the following criteria:",
        "",
        "    1. Neurological Deficit:",
        "       Documentation of a severe progressive neurological deficit (e.g., saddle ",
        "       anesthesia, new onset bowel/bladder incontinence) requiring immediate ",
        "       surgical evaluation.",
        "",
        "    2. Conservative Therapy Failure:",
        "       Documentation of at least 6 weeks of physician-supervised conservative ",
        "       therapy (e.g., physical therapy, chiropractic care, NSAID use) failing ",
        "       to provide symptom relief.",
        "",
        "II. Exclusions:",
        "MRI of the lumbar spine is considered experimental and investigational for ",
        "routine screening of asymptomatic individuals."
    ]
    
    for line in policy_content:
        text.textLine(line)
        
    c.drawText(text)
    c.save()

if __name__ == "__main__":
    create_sample_policy("sample_policy.pdf")
    print("Created sample_policy.pdf")
