# config.py
import os

SHEET_NAME = "AlphaBuild Leads"
# Paste your Google Sheet ID below (from https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit)
SHEET_ID = os.getenv("ALPHABUILD_SHEET_ID", "")

# Optional: set GEMINI_API_KEY here or via environment variable, or enter in Streamlit sidebar
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"

CREDENTIALS_FILE = "credentials.json"
DATE_FORMAT = "%d-%b-%Y"

SHEET_HEADERS = [
    "Lead ID",
    "Name",
    "Company",
    "Source",
    "Region",
    "Currency",
    "Services Requested",
    "Project Size",
    "Design Code",
    "Is Fasttrack",
    "Timeline Mentioned",
    "Stage",
    "Last Contact Date",
    "Follow-up Due Date",
    "Follow-up Count",
    "Missing Inputs",
    "Raw Inquiry Text",
    "Internal Notes",
    "Draft Message",
]

PIPELINE_STAGES = [
    "New Inquiry",
    "Qualified",
    "Quotation Sent",
    "Follow-up 1",
    "Follow-up 2",
    "Negotiation",
    "NDA Signed",
    "Lost",
    "Dormant",
]

SERVICES = [
    "RCC Structural Design",
    "Steel Structure Design",
    "Composite Structure Design",
    "BIM Modeling LOD 200",
    "BIM Modeling LOD 300",
    "BIM Modeling LOD 400",
    "BIM Modeling LOD 500",
    "Steel Shop Drawings & Detailing",
    "Rebar Detailing & BBS",
    "Precast Shop Drawings",
    "Connection Design",
    "Design Review & Proof Checking",
    "RFI Support",
    "Structural Inspection & Audit",
    "Dedicated Offshore Engineer (FTE)",
    "Dedicated BIM Modeler (FTE)",
]

REGIONS = ["India", "USA", "UK", "Europe", "Canada", "Australia", "Middle East"]

CURRENCIES = {
    "India": "INR",
    "USA": "USD",
    "UK": "GBP",
    "Europe": "EUR",
    "Canada": "CAD",
    "Australia": "AUD",
    "Middle East": "AED",
}

# Follow-up timing rules (days after last contact)
FOLLOWUP_RULES = {
    "New Inquiry":    2,
    "Qualified":      2,
    "Quotation Sent": 3,
    "Follow-up 1":    7,
    "Follow-up 2":    14,
    "Negotiation":    5,
    "Dormant":        30,
}