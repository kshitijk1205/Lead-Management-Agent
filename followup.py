# followup.py
import json
import re
import config

try:
    from google import genai
except ImportError:
    genai = None

FOLLOWUP_SYSTEM_PROMPT = """
SYSTEM CONTEXT:
You are a follow-up message assistant for Ajinkya Deshmukh, founder of AlphaBuild 
Consultants — a structural engineering consultancy in Pune, India. You draft 
follow-up messages that Ajinkya will review and send himself. You never send 
anything automatically.

TONE RULES (follow strictly):
- Indian clients (Region = India) + informal style (or Source = WhatsApp): 
  → Conversational WhatsApp tone. Short. Friendly. No "Dear Sir/Ma'am". 
  → Max 4 lines. Use first name. End with a simple question.
  → Example style: "Hi Rahul, following up on the structural design for your 
    Pune project. Happy to adjust the scope if needed — should we jump on a 
    quick call this week?"

- International clients (Region = USA/UK/Europe/Canada/Australia/Middle East) 
  OR formal communication style (Source = Email):
  → Professional email tone. Structured. Respectful but not stiff.
  → 3–4 short paragraphs. Subject line included.
  → Reference their specific project details.
  → End with a clear, low-friction call to action.

CONTENT RULES:
- Always reference something specific from their inquiry (project type, location, 
  size, design code) — never generic
- If missing inputs were flagged, politely ask for one of them (not all at once)
- If this is Follow-up 2 or beyond, acknowledge the previous message briefly
- Never mention competitors
- Never discuss pricing in follow-up messages — that is handled by the quotation tool
- Never make commitments Ajinkya hasn't approved
- Keep it human — do not sound like a bot or template

OUTPUT FORMAT:
Return JSON only:
{
  "subject": "<email subject line, or null for WhatsApp>",
  "message": "<the full follow-up message text>",
  "suggested_action": "<what Ajinkya should do next — e.g. 'Offer a 15-min call', 'Send revised scope', 'Ask for soil report'>",
  "internal_note": "<one line: why this follow-up is being triggered and what the goal is>"
}
"""


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _extract_first_missing_input(lead: dict) -> str | None:
    missing = lead.get("Missing Inputs") or lead.get("missing_inputs") or ""
    if isinstance(missing, list):
        return missing[0] if missing else None
    if isinstance(missing, str) and missing.strip():
        return missing.split(",")[0].strip()
    return None


def _fallback_draft_followup(lead: dict, is_initial: bool = False) -> dict:
    """Zero-API-key fallback generator that strictly honors India WhatsApp vs International Email tone rules."""
    full_name = str(lead.get("Name") or lead.get("name") or "there").strip()
    first_name = full_name.split()[0] if full_name and full_name != "there" else "there"
    company = str(lead.get("Company") or lead.get("company") or "").strip()
    region = str(lead.get("Region") or lead.get("region") or "India").strip()
    source = str(lead.get("Source") or lead.get("source") or "WhatsApp").strip()
    services = lead.get("Services Requested") or lead.get("services_requested") or "structural engineering services"
    if isinstance(services, list):
        services = ", ".join(services)
    size = str(lead.get("Project Size") or lead.get("project_size") or "").strip()
    code = str(lead.get("Design Code") or lead.get("design_code") or "IS").strip()
    stage = str(lead.get("Stage") or lead.get("stage") or "Quotation Sent").strip()
    f_count = int(lead.get("Follow-up Count") or lead.get("followup_count") or 0)
    first_missing = _extract_first_missing_input(lead)

    size_phrase = f" ({size})" if size else ""
    missing_ask_wa = (
        f" Could you also share the {first_missing} when convenient?"
        if first_missing
        else ""
    )
    missing_ask_email = (
        f"\n\nTo help our engineering team finalize the technical deliverables, could you please share the {first_missing} at your convenience?"
        if first_missing
        else ""
    )

    is_whatsapp_style = region == "India" and source.lower() != "email"

    if is_initial:
        if is_whatsapp_style:
            msg = (
                f"Hi {first_name}, thanks for reaching out to AlphaBuild regarding the {services}{size_phrase} ({code} codes).\n"
                f"We've reviewed your initial requirements and would love to support this project.{missing_ask_wa}\n"
                f"Are you free for a quick 10-min call today to align on the scope and timeline?"
            )
            return {
                "subject": None,
                "message": msg,
                "suggested_action": f"Ask for {first_missing}" if first_missing else "Schedule 10-min discovery call",
                "internal_note": "Initial warm response to new WhatsApp inquiry + request primary missing technical input.",
            }
        else:
            subj = f"AlphaBuild Consultants — Inquiry for {services}{size_phrase}"
            msg = (
                f"Hi {first_name},\n\n"
                f"Thank you for contacting AlphaBuild Consultants regarding your upcoming project requiring {services}{size_phrase} to {code} standards.\n\n"
                f"Our structural and BIM engineering team has reviewed your inquiry and has immediate capacity to support your schedule.{missing_ask_email}\n\n"
                f"Would you be open to a brief 15-minute introductory call this week to walk through the drawings and deliverable milestones?\n\n"
                f"Best regards,\n"
                f"Ajinkya Deshmukh\n"
                f"Principal Structural Engineer | AlphaBuild Consultants"
            )
            return {
                "subject": subj,
                "message": msg,
                "suggested_action": f"Request {first_missing} & book intro call" if first_missing else "Book 15-min technical call",
                "internal_note": "Initial formal email response acknowledging project specs and requesting key input.",
            }

    # Follow-up messages
    if is_whatsapp_style:
        prev_ack = "Just circling back on my earlier message — " if f_count >= 1 or stage == "Follow-up 2" else ""
        msg = (
            f"Hi {first_name}, {prev_ack}following up on our proposal for the {services}{size_phrase} ({code} codes).\n"
            f"We're happy to fine-tune the scope or schedule if needed.{missing_ask_wa}\n"
            f"Should we jump on a quick call this week to take this forward?"
        )
        return {
            "subject": None,
            "message": msg,
            "suggested_action": f"Follow up on quote & ask for {first_missing}" if first_missing else "Offer a 10-min scope alignment call",
            "internal_note": f"Stage '{stage}' WhatsApp follow-up tailored for Indian client.",
        }
    else:
        comp_tag = f" ({company})" if company else ""
        subj = f"Follow-up: {services}{size_phrase} — AlphaBuild Consultants"
        prev_line = (
            "I wanted to briefly follow up on my previous note regarding our proposal for your project."
            if (f_count >= 1 or stage == "Follow-up 2")
            else "I hope your week is going well. I am following up on the proposal we shared for your project."
        )
        msg = (
            f"Hi {first_name},\n\n"
            f"{prev_line} Specifically, I wanted to check in on the {services}{size_phrase} designed to {code} standards{comp_tag}.\n\n"
            f"Our team is ready to mobilize according to your timeline, and we are happy to adjust the deliverable milestones or revision structure to fit your workflow.{missing_ask_email}\n\n"
            f"Do you have 15 minutes this week for a quick technical review call?\n\n"
            f"Best regards,\n"
            f"Ajinkya Deshmukh\n"
            f"Principal Structural Engineer | AlphaBuild Consultants"
        )
        return {
            "subject": subj,
            "message": msg,
            "suggested_action": "Offer 15-min technical call" if not first_missing else f"Request {first_missing}",
            "internal_note": f"Stage '{stage}' formal email follow-up (#{f_count + 1}) for {region} client.",
        }


def draft_followup(lead: dict, api_key: str = "") -> dict:
    """
    Takes a lead dict and returns a dict with:
    subject, message, suggested_action, internal_note.
    """
    effective_key = (api_key or config.GEMINI_API_KEY or "").strip()
    if not effective_key or genai is None:
        return _fallback_draft_followup(lead, is_initial=False)

    try:
        client = genai.Client(api_key=effective_key)
        prompt = (
            f"{FOLLOWUP_SYSTEM_PROMPT}\n\n"
            f"TASK: Draft the next follow-up message for this lead.\n"
            f"LEAD PROFILE JSON:\n{json.dumps(lead, indent=2)}"
        )
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
        )
        cleaned = _strip_fences(response.text)
        return json.loads(cleaned)
    except Exception:
        return _fallback_draft_followup(lead, is_initial=False)


def draft_initial_response(lead: dict, api_key: str = "") -> dict:
    """
    Drafts the very first response to a new inquiry.
    Tone: warm acknowledgment + ask for the most critical missing input.
    Returns same dict structure as draft_followup.
    """
    effective_key = (api_key or config.GEMINI_API_KEY or "").strip()
    if not effective_key or genai is None:
        return _fallback_draft_followup(lead, is_initial=True)

    try:
        client = genai.Client(api_key=effective_key)
        prompt = (
            f"{FOLLOWUP_SYSTEM_PROMPT}\n\n"
            f"TASK: Draft the VERY FIRST initial response to this new inquiry. "
            f"Warmly acknowledge their specific project details and politely ask for the SINGLE most critical missing input.\n"
            f"LEAD PROFILE JSON:\n{json.dumps(lead, indent=2)}"
        )
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
        )
        cleaned = _strip_fences(response.text)
        return json.loads(cleaned)
    except Exception:
        return _fallback_draft_followup(lead, is_initial=True)


if __name__ == "__main__":
    sample_india = {
        "Name": "Rahul Mehta",
        "Company": "Mehta Buildcon Pvt. Ltd.",
        "Source": "WhatsApp",
        "Region": "India",
        "Services Requested": "RCC Structural Design, BIM Modeling LOD 300",
        "Project Size": "32,000 sq ft",
        "Design Code": "IS",
        "Stage": "Quotation Sent",
        "Follow-up Count": 0,
        "Missing Inputs": "Geotechnical/Soil Report",
    }
    sample_intl = {
        "Name": "Ahmed Al Rashid",
        "Company": "Al Rashid Developments LLC",
        "Source": "Email",
        "Region": "Middle East",
        "Services Requested": "RCC Structural Design, BIM Modeling LOD 300",
        "Project Size": "40,000 sq ft",
        "Design Code": "ACI/ASCE",
        "Stage": "Follow-up 1",
        "Follow-up Count": 1,
        "Missing Inputs": "Geotechnical/Soil Report, Architectural CAD/DWG backgrounds",
    }

    print("--- INDIAN CLIENT (WHATSAPP) ---")
    print(json.dumps(draft_followup(sample_india, config.GEMINI_API_KEY), indent=2))
    print("\n--- INTERNATIONAL CLIENT (EMAIL) ---")
    print(json.dumps(draft_followup(sample_intl, config.GEMINI_API_KEY), indent=2))