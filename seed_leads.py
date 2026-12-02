# seed_leads.py
from datetime import datetime, timedelta
import config
import sheets


def _fmt_offset(days_offset: int) -> str:
    """Returns a date string (DD-Mon-YYYY) offset from today."""
    dt = datetime.today() + timedelta(days=days_offset)
    return dt.strftime(config.DATE_FORMAT)


SAMPLE_LEADS = [
    {
        "name": "Rahul Mehta",
        "company": "Mehta Buildcon Pvt. Ltd.",
        "source": "WhatsApp",
        "region": "India",
        "currency": "INR",
        "services_requested": "RCC Structural Design, BIM Modeling LOD 300",
        "project_size": "32,000 sq ft",
        "design_code": "IS",
        "is_fasttrack": "No",
        "timeline_mentioned": "around 8 weeks",
        "stage": "Quotation Sent",
        "last_contact": _fmt_offset(-6),
        "followup_due": _fmt_offset(-3),   # 3 days overdue — shows up top in Tab 3
        "followup_count": "0",
        "missing_inputs": "Geotechnical/Soil Report",
        "raw_inquiry": "Hi AlphaBuild, we need RCC structural design for G+7 residential 32000 sqft in Pune. IS codes. Also Revit BIM LOD 300. Timeline 8 weeks.",
        "internal_notes": "Warm lead. Met at a builders event in Pune.",
        "draft_message": "",
    },
    {
        "name": "Ahmed Al Rashid",
        "company": "Al Rashid Developments LLC",
        "source": "Email",
        "region": "Middle East",
        "currency": "AED",
        "services_requested": "RCC Structural Design, BIM Modeling LOD 300",
        "project_size": "40,000 sq ft",
        "design_code": "ACI/ASCE",
        "is_fasttrack": "Yes",
        "timeline_mentioned": "need urgently, 3 weeks",
        "stage": "Follow-up 1",
        "last_contact": _fmt_offset(-9),
        "followup_due": _fmt_offset(-2),   # 2 days overdue — shows up in Tab 3
        "followup_count": "1",
        "missing_inputs": "Geotechnical/Soil Report, Architectural CAD/DWG backgrounds",
        "raw_inquiry": "Hi AlphaBuild, G+8 tower Dubai 40000 sqft ACI codes. Need structural design and BIM LOD 300. Very urgent.",
        "internal_notes": "High value lead. Dubai developer. Sent quote AED 68,000.",
        "draft_message": "",
    },
    {
        "name": "James Whitfield",
        "company": "Whitfield Structural Ltd.",
        "source": "Email",
        "region": "UK",
        "currency": "GBP",
        "services_requested": "Steel Shop Drawings & Detailing, Rebar Detailing & BBS",
        "project_size": "240 MT",
        "design_code": "Eurocode",
        "is_fasttrack": "No",
        "timeline_mentioned": "12 weeks from kickoff",
        "stage": "Negotiation",
        "last_contact": _fmt_offset(-6),
        "followup_due": _fmt_offset(-1),   # 1 day overdue — shows up in Tab 3
        "followup_count": "1",
        "missing_inputs": "ETABS/STAAD analysis model",
        "raw_inquiry": "We have a steel frame commercial project in Birmingham, 240 MT approx. Need shop drawings and rebar detailing to Eurocode. 12 week programme.",
        "internal_notes": "Negotiating on revision cycles. They want 3 revisions included.",
        "draft_message": "",
    },
    {
        "name": "Priya Nair",
        "company": "Nair Architects",
        "source": "WhatsApp",
        "region": "India",
        "currency": "INR",
        "services_requested": "Design Review & Proof Checking",
        "project_size": "45 sheets",
        "design_code": "IS",
        "is_fasttrack": "Yes",
        "timeline_mentioned": "need review in 1 week",
        "stage": "New Inquiry",
        "last_contact": _fmt_offset(0),
        "followup_due": _fmt_offset(2),
        "followup_count": "0",
        "missing_inputs": "Architectural CAD/DWG backgrounds, ETABS/STAAD analysis model",
        "raw_inquiry": "Hi, Priya this side from Nair Architects Kochi. Need proof checking for a residential project, around 45 drawing sheets, IS codes. Very urgent need in 1 week.",
        "internal_notes": "Fresh inquiry today. Need to respond fast.",
        "draft_message": "",
    },
    {
        "name": "Michael Chen",
        "company": "Pacific Structural Engineers",
        "source": "Email",
        "region": "Australia",
        "currency": "AUD",
        "services_requested": "Dedicated Offshore Engineer (FTE)",
        "project_size": "1 FTE engineer",
        "design_code": "AS",
        "is_fasttrack": "No",
        "timeline_mentioned": "looking to start next month",
        "stage": "Qualified",
        "last_contact": _fmt_offset(-2),
        "followup_due": _fmt_offset(0),    # Due today — shows up in Tab 3
        "followup_count": "0",
        "missing_inputs": "",
        "raw_inquiry": "Hi AlphaBuild, we are a structural consultancy in Sydney looking for a dedicated offshore structural engineer familiar with AS codes. Looking to start next month on a trial basis.",
        "internal_notes": "High potential — recurring FTE revenue if trial goes well.",
        "draft_message": "",
    },
    {
        "name": "Suresh Iyer",
        "company": "Iyer Constructions",
        "source": "WhatsApp",
        "region": "India",
        "currency": "INR",
        "services_requested": "RCC Structural Design",
        "project_size": "8,500 sq ft",
        "design_code": "IS",
        "is_fasttrack": "No",
        "timeline_mentioned": None,
        "stage": "Dormant",
        "last_contact": _fmt_offset(-30),
        "followup_due": _fmt_offset(0),
        "followup_count": "2",
        "missing_inputs": "Geotechnical/Soil Report, Architectural CAD/DWG backgrounds",
        "raw_inquiry": "Hi need structural design for villa project 8500 sqft Bangalore IS codes",
        "internal_notes": "Went cold after quote. Small project. Try one more time.",
        "draft_message": "",
    },
]


def main():
    confirm = input("This will clear all existing leads. Continue? (y/n): ").strip().lower()
    if confirm != "y":
        print("Aborted.")
        return

    ws = sheets.get_sheet()
    ws.clear()
    ws.append_row(config.SHEET_HEADERS, value_input_option="USER_ENTERED")
    print("Cleared existing rows and initialized headers.")

    for lead in SAMPLE_LEADS:
        lead_id = sheets.add_lead(lead)
        print(f"Added {lead_id}: {lead['name']} ({lead['company']}) — Stage: {lead['stage']}")

    print("\nSeeding complete! 6 sample leads added.")


if __name__ == "__main__":
    main()