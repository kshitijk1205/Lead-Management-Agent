# sheets.py
from datetime import datetime, timedelta
import gspread
from google.oauth2.service_account import Credentials
import config

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def _parse_date(date_str: str) -> datetime | None:
    """Safely parses a DD-Mon-YYYY string into a date-normalized datetime object."""
    if not date_str or not str(date_str).strip():
        return None
    try:
        dt = datetime.strptime(str(date_str).strip(), config.DATE_FORMAT)
        return dt.replace(hour=0, minute=0, second=0, microsecond=0)
    except ValueError:
        return None


def get_sheet():
    """Authenticates and returns the first worksheet object. Ensures headers exist."""
    creds = Credentials.from_service_account_file(
        config.CREDENTIALS_FILE, scopes=SCOPES
    )
    gc = gspread.authorize(creds)

    placeholder_ids = {"", "YOUR_SHEET_ID_HERE", None}
    if config.SHEET_ID not in placeholder_ids:
        try:
            sh = gc.open_by_key(config.SHEET_ID.strip())
        except Exception:
            sh = gc.open(config.SHEET_NAME)
    else:
        sh = gc.open(config.SHEET_NAME)

    ws = sh.get_worksheet(0)

    # Ensure Row 1 has the exact expected headers if the sheet is completely empty
    existing_values = ws.get_all_values()
    if not existing_values:
        ws.append_row(config.SHEET_HEADERS, value_input_option="USER_ENTERED")

    return ws


def get_all_leads() -> list[dict]:
    """Returns all leads as a list of dicts keyed by column header."""
    ws = get_sheet()
    records = ws.get_all_records(default_blank="")
    return records if records else []


def add_lead(lead: dict) -> str:
    """
    Adds a new lead row to the sheet.
    Auto-generates Lead ID as AB-{n+1:03d}.
    Returns the generated Lead ID.
    """
    ws = get_sheet()
    records = ws.get_all_records(default_blank="")

    max_num = 0
    for r in records:
        lid = str(r.get("Lead ID", "")).strip()
        if lid.startswith("AB-"):
            try:
                num = int(lid.split("-")[1])
                if num > max_num:
                    max_num = num
            except ValueError:
                pass
    lead_id = f"AB-{max(max_num, len(records)) + 1:03d}"

    today = datetime.today()
    today_str = today.strftime(config.DATE_FORMAT)

    stage = lead.get("Stage") or lead.get("stage") or "New Inquiry"
    days_offset = config.FOLLOWUP_RULES.get(stage, config.FOLLOWUP_RULES["New Inquiry"])
    default_due_str = (today + timedelta(days=days_offset)).strftime(config.DATE_FORMAT)

    last_contact = (
        lead.get("Last Contact Date")
        or lead.get("last_contact")
        or today_str
    )
    followup_due = (
        lead.get("Follow-up Due Date")
        or lead.get("followup_due")
        or default_due_str
    )
    followup_count = (
        lead.get("Follow-up Count")
        if lead.get("Follow-up Count") is not None
        else (lead.get("followup_count") if lead.get("followup_count") is not None else 0)
    )

    services = lead.get("Services Requested") or lead.get("services_requested") or ""
    if isinstance(services, list):
        services = ", ".join(services)

    missing = lead.get("Missing Inputs") or lead.get("missing_inputs") or ""
    if isinstance(missing, list):
        missing = ", ".join(missing)

    is_fasttrack = lead.get("Is Fasttrack") if lead.get("Is Fasttrack") is not None else lead.get("is_fasttrack", "No")
    if isinstance(is_fasttrack, bool):
        is_fasttrack = "Yes" if is_fasttrack else "No"

    region = lead.get("Region") or lead.get("region") or "India"
    currency = (
        lead.get("Currency")
        or lead.get("currency")
        or config.CURRENCIES.get(region, "INR")
    )

    row_map = {
        "Lead ID": lead_id,
        "Name": lead.get("Name") or lead.get("name") or "",
        "Company": lead.get("Company") or lead.get("company") or "",
        "Source": lead.get("Source") or lead.get("source") or "WhatsApp",
        "Region": region,
        "Currency": currency,
        "Services Requested": services,
        "Project Size": lead.get("Project Size") or lead.get("project_size") or "",
        "Design Code": lead.get("Design Code") or lead.get("design_code") or "",
        "Is Fasttrack": str(is_fasttrack),
        "Timeline Mentioned": lead.get("Timeline Mentioned") or lead.get("timeline_mentioned") or "",
        "Stage": stage,
        "Last Contact Date": last_contact,
        "Follow-up Due Date": followup_due,
        "Follow-up Count": int(followup_count),
        "Missing Inputs": missing,
        "Raw Inquiry Text": lead.get("Raw Inquiry Text") or lead.get("raw_inquiry") or "",
        "Internal Notes": lead.get("Internal Notes") or lead.get("internal_notes") or "",
        "Draft Message": lead.get("Draft Message") or lead.get("draft_message") or "",
    }

    row_values = [row_map[col] for col in config.SHEET_HEADERS]
    ws.append_row(row_values, value_input_option="USER_ENTERED")
    return lead_id


def update_lead(lead_id: str, updates: dict):
    """
    Finds the row with matching Lead ID and updates specific columns.
    updates is a dict of {column_name: new_value}.
    """
    ws = get_sheet()
    all_values = ws.get_all_values()
    if not all_values:
        raise ValueError("Sheet is empty.")

    headers = all_values[0]
    col_index_map = {h.strip(): idx + 1 for idx, h in enumerate(headers)}

    target_row_idx = None
    for row_idx, row in enumerate(all_values[1:], start=2):
        if row and str(row[0]).strip() == str(lead_id).strip():
            target_row_idx = row_idx
            break

    if target_row_idx is None:
        raise ValueError(f"Lead ID '{lead_id}' not found in sheet.")

    cells_to_update = []
    for col_name, new_val in updates.items():
        if col_name in col_index_map:
            col_idx = col_index_map[col_name]
            cells_to_update.append(gspread.Cell(target_row_idx, col_idx, new_val))

    if cells_to_update:
        ws.update_cells(cells_to_update, value_input_option="USER_ENTERED")


def get_leads_needing_followup() -> list[dict]:
    """
    Returns leads where:
    - Follow-up Due Date <= today (strictly parsed via %d-%b-%Y)
    - Stage is NOT in ["NDA Signed", "Lost", "Dormant", "New Inquiry"]
    - Follow-up Count < 3
    Sorted by Follow-up Due Date ascending (most overdue first).
    """
    leads = get_all_leads()
    today = datetime.today().replace(hour=0, minute=0, second=0, microsecond=0)
    excluded_stages = {"NDA Signed", "Lost", "Dormant", "New Inquiry"}

    due_leads = []
    for lead in leads:
        stage = str(lead.get("Stage", "")).strip()
        if stage in excluded_stages:
            continue

        try:
            count = int(lead.get("Follow-up Count", 0) or 0)
        except ValueError:
            count = 0
        if count >= 3:
            continue

        due_dt = _parse_date(str(lead.get("Follow-up Due Date", "")))
        if due_dt and due_dt <= today:
            due_leads.append((due_dt, lead))

    due_leads.sort(key=lambda item: item[0])
    return [item[1] for item in due_leads]


def get_lead_by_id(lead_id: str) -> dict | None:
    """Returns a single lead dict by Lead ID, or None if not found."""
    leads = get_all_leads()
    for lead in leads:
        if str(lead.get("Lead ID", "")).strip() == str(lead_id).strip():
            return lead
    return None


def update_stage(lead_id: str, new_stage: str):
    """Convenience function — updates only the Stage column."""
    update_lead(lead_id, {"Stage": new_stage})


def save_draft(lead_id: str, draft_text: str):
    """Saves a drafted follow-up message to the Draft Message column."""
    update_lead(lead_id, {"Draft Message": draft_text})


if __name__ == "__main__":
    try:
        leads = get_all_leads()
        print(f"Connected. Sheet has {len(leads)} rows.")
    except Exception as e:
        print(f"Connection test failed: {e}")
