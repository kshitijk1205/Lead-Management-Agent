# parser.py
import json
import re
import config

try:
    from google import genai
except ImportError:
    genai = None

SYSTEM_PROMPT = f"""
SYSTEM CONTEXT:
You are a lead qualification assistant for AlphaBuild Consultants — a structural 
engineering, BIM modeling, and detailing consultancy based in Pune, India serving 
clients globally.

AlphaBuild's official services list:
{json.dumps(config.SERVICES, indent=2)}

Return ONLY valid JSON. No markdown. No explanation.

OUTPUT STRUCTURE:
{{
  "name": "<client name or null>",
  "company": "<company name or null>",
  "source": "<WhatsApp / Email / Website / Unknown>",
  "region": "<India / USA / UK / Europe / Canada / Australia / Middle East / Unknown>",
  "currency": "<INR / USD / EUR / GBP / CAD / AUD / AED>",
  "services_requested": ["<service name>", ...],
  "project_size": "<e.g. 32000 sq ft or 180 MT or null>",
  "design_code": "<IS / ACI/ASCE / Eurocode / BS / CSA / AS / Unknown>",
  "is_fasttrack": <true / false>,
  "timeline_mentioned": "<exact words client used for timeline, or null>",
  "missing_inputs": ["<missing input>"],
  "communication_style": "<formal / informal>",
  "raw_summary": "<one sentence: who they are, what they need, key facts>"
}}
"""


def _strip_markdown_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _fallback_parse_inquiry(raw_text: str) -> dict:
    """Zero-API-key offline regex parser with strict word boundaries."""
    text_lower = raw_text.lower()

    # Name detection
    name = None
    name_patterns = [
        r"(?:hi(?:\s+[a-zA-Z]+)?(?:\s+bhai)?\s*,?\s*)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:here|this side)",
        r"([A-Z][a-z]+)\s+(?:here|this side)\s+from",
        r"(?:i am|i'm|this is|my name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        r"(?:regards|thanks|sincerely),?\s*\n+\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    ]
    for pat in name_patterns:
        m = re.search(pat, raw_text)
        if m:
            name = m.group(1).strip()
            break

    # Company detection
    company = None
    comp_match = re.search(
        r"from\s+([A-Z][A-Za-z0-9\s&.,]+?(?:Infra|Architects|Engineers|Buildcon|Developments|Constructions|Structural|Projects|Associates|Pvt|Ltd|LLC|Inc))(?:\s|[.,]|$)",
        raw_text,
    )
    if comp_match:
        company = comp_match.group(1).strip()
    else:
        loc_match = re.search(r"from\s+([A-Z][a-z]+)", raw_text)
        if loc_match:
            company = f"{loc_match.group(1).strip()} Project"

    # Region & Design Code detection using strict word boundaries
    region = "India"
    design_code = "IS"
    if re.search(r"\b(dubai|uae|abu dhabi|sharjah|riyadh|qatar|doha|aed)\b", text_lower):
        region = "Middle East"
        design_code = "ACI/ASCE"
    elif re.search(r"\b(pune|mumbai|nagpur|bangalore|bengaluru|kochi|delhi|hyderabad|chennai|ahmedabad|india|is codes?|is standards?)\b", text_lower):
        region = "India"
        design_code = "IS"
    elif re.search(r"\b(uk|london|birmingham|manchester|eurocode|british)\b", text_lower):
        region = "UK"
        design_code = "Eurocode"
    elif re.search(r"\b(usa|us|texas|california|new york|aci|asce)\b", text_lower):
        region = "USA"
        design_code = "ACI/ASCE"
    elif re.search(r"\b(sydney|melbourne|brisbane|australia|as codes?)\b", text_lower):
        region = "Australia"
        design_code = "AS"
    elif re.search(r"\b(canada|toronto|vancouver|csa)\b", text_lower):
        region = "Canada"
        design_code = "CSA"

    currency = config.CURRENCIES.get(region, "INR")

    # Services detection
    services = []
    if any(k in text_lower for k in ["rcc", "residential", "commercial", "structural design", "g+", "ground plus"]):
        if "steel" not in text_lower:
            services.append("RCC Structural Design")
    if "steel" in text_lower and "design" in text_lower:
        services.append("Steel Structure Design")
    if "lod 200" in text_lower:
        services.append("BIM Modeling LOD 200")
    elif "lod 300" in text_lower or ("bim" in text_lower and "lod" not in text_lower):
        services.append("BIM Modeling LOD 300")
    elif "lod 400" in text_lower:
        services.append("BIM Modeling LOD 400")
    if "shop drawing" in text_lower or ("steel" in text_lower and "detailing" in text_lower):
        services.append("Steel Shop Drawings & Detailing")
    if "rebar" in text_lower or "bbs" in text_lower:
        services.append("Rebar Detailing & BBS")
    if "proof check" in text_lower or "design review" in text_lower:
        services.append("Design Review & Proof Checking")
    if "offshore" in text_lower or "fte" in text_lower or "dedicated" in text_lower:
        services.append("Dedicated Offshore Engineer (FTE)")

    if not services:
        services.append("RCC Structural Design")

    # Project size detection
    project_size = None
    size_match = re.search(
        r"(\d[\d,]*\s*(?:sq\.?\s*ft|sqft|sq\.?\s*m|mt|metric\s*ton|sheets|fte))",
        raw_text,
        flags=re.IGNORECASE,
    )
    if size_match:
        project_size = size_match.group(1).strip()

    is_fasttrack = any(
        k in text_lower
        for k in ["urgent", "urgently", "asap", "tight timeline", "quickly", "rush", "immediate", "1 week"]
    )

    timeline_mentioned = None
    time_match = re.search(
        r"(\d+\s*(?:weeks?|days?|months?))",
        raw_text,
        flags=re.IGNORECASE,
    )
    if time_match:
        timeline_mentioned = time_match.group(1).strip()

    comm_style = "informal" if region == "India" else "formal"
    source = "WhatsApp" if comm_style == "informal" else "Email"

    missing_inputs = []
    if "soil" not in text_lower and "geotech" not in text_lower:
        missing_inputs.append("Geotechnical/Soil Report")
    if "dwg" not in text_lower and "cad" not in text_lower and "architectural" not in text_lower:
        missing_inputs.append("Architectural CAD/DWG backgrounds")
    if any("Detailing" in s or "Review" in s for s in services) and "etabs" not in text_lower:
        missing_inputs.append("ETABS/STAAD analysis model")

    who = name or company or f"{region} Client"
    srv_str = ", ".join(services)
    size_str = f" ({project_size})" if project_size else ""
    raw_summary = f"{who} needs {srv_str}{size_str} ({design_code} code)."

    return {
        "name": name or "New Client",
        "company": company or "Direct Inquiry",
        "source": source,
        "region": region,
        "currency": currency,
        "services_requested": services,
        "project_size": project_size or "TBD",
        "design_code": design_code,
        "is_fasttrack": is_fasttrack,
        "timeline_mentioned": timeline_mentioned,
        "missing_inputs": missing_inputs,
        "communication_style": comm_style,
        "raw_summary": raw_summary,
    }


def parse_inquiry(raw_text: str, api_key: str = "") -> dict:
    effective_key = (api_key or config.GEMINI_API_KEY or "").strip()
    if not effective_key or genai is None:
        return _fallback_parse_inquiry(raw_text)
    try:
        client = genai.Client(api_key=effective_key)
        prompt = f"{SYSTEM_PROMPT}\n\nRAW CLIENT INQUIRY:\n{raw_text}"
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
        )
        cleaned = _strip_markdown_fences(response.text)
        parsed = json.loads(cleaned)
        if not parsed.get("currency"):
            reg = parsed.get("region") or "India"
            parsed["currency"] = config.CURRENCIES.get(reg, "INR")
        return parsed
    except Exception:
        return _fallback_parse_inquiry(raw_text)
