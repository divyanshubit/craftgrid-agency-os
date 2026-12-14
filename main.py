import os
import sqlite3
import re
import csv
import io
import json
import html
import smtplib
import imaplib
import email
from email.header import decode_header
import time
import random
import threading
from datetime import datetime, timedelta
from email.utils import formataddr, formatdate, make_msgid
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse, Response
from pydantic import BaseModel
import requests
from duckduckgo_search import DDGS
from fpdf import FPDF
def build_quote_invoice_pdf_bytes(req: QuoteInvoiceRequest) -> bytes:
    inv_no = f"CG-{datetime.now().strftime('%y%m%d-%H%M')}"
    issue_date = datetime.now().strftime("%d %b %Y")
    valid_till = (datetime.now() + timedelta(days=7)).strftime("%d %b %Y")
    balance_amount = max(0, req.total_amount - req.advance_amount)

    qr_html = ""
    if req.upi_id.strip():
        upi_uri = f"upi://pay?pa={req.upi_id.strip()}&pn={requests.utils.quote(req.agency_name)}&am={req.advance_amount}&cu=INR"
        qr_api = f"https://api.qrserver.com/v1/create-qr-code/?size=130x130&data={requests.utils.quote(upi_uri)}"
        try:
            qr_res = requests.get(qr_api, timeout=6)
            if qr_res.status_code == 200:
                b64_qr = base64.b64encode(qr_res.content).decode("utf-8")
                qr_html = f'<img src="data:image/png;base64,{b64_qr}" width="115" height="115" style="border:1px solid #d6d3d1; padding:4px; background:#ffffff;" />'
        except Exception:
            qr_html = ""

    deliverable_items = "".join(
        f"<tr><td style='padding:6px 8px; border-bottom:1px solid #e7e5e4; font-size:11px;'>• {html.escape(line.strip())}</td></tr>"
        for line in req.deliverables.splitlines() if line.strip()
    )

    pay_link_row = (
        f"<p style='margin:6px 0 0 0; font-size:11px;'><strong>Online Payment Link:</strong> <a href='{html.escape(req.payment_link)}' style='color:#059669;'>{html.escape(req.payment_link)}</a></p>"
        if req.payment_link.strip() else ""
    )

    upi_row = (
        f"<p style='margin:4px 0; font-size:12px;'><strong>UPI ID:</strong> <span style='color:#b45309;'>{html.escape(req.upi_id)}</span></p>"
        if req.upi_id.strip() else "<p style='margin:4px 0; font-size:11px; color:#78716c;'>UPI ID not set (add in Company Setup)</p>"
    )

    html_doc = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <style>
        body {{ font-family: Helvetica, Arial, sans-serif; color: #1c1917; margin: 0; padding: 20px; }}
        .header-box {{ background-color: #1c1917; color: #ffffff; padding: 18px 22px; }}
        .badge {{ background-color: #d97706; color: #ffffff; padding: 3px 8px; font-size: 10px; font-weight: bold; }}
        .section-title {{ font-size: 11px; font-weight: bold; color: #78716c; text-transform: uppercase; margin-bottom: 4px; }}
        .summary-table {{ width: 100%; border-collapse: collapse; margin-top: 14px; }}
        .summary-table th {{ background-color: #fef3c7; color: #78350f; text-align: left; padding: 8px 10px; font-size: 11px; border: 1px solid #fde68a; }}
        .summary-table td {{ padding: 9px 10px; font-size: 11px; border: 1px solid #e7e5e4; }}
        .pay-box {{ background-color: #f0fdf4; border: 1px solid #bbf7d0; padding: 14px; margin-top: 16px; }}
      </style>
    </head>
    <body>
      <table width="100%" cellpadding="0" cellspacing="0" class="header-box">
        <tr>
          <td>
            <span class="badge">PROJECT QUOTATION & ADVANCE INVOICE</span>
            <h1 style="margin:8px 0 2px 0; font-size:20px;">{html.escape(req.agency_name)}</h1>
            <p style="margin:0; font-size:11px; color:#d6d3d1;">{html.escape(req.agency_tagline)} | Founder: {html.escape(req.sender_name)}</p>
          </td>
          <td align="right" valign="top" style="font-size:11px; color:#e7e5e4;">
            <p style="margin:0;"><strong>Quote #:</strong> {inv_no}</p>
            <p style="margin:3px 0;"><strong>Date:</strong> {issue_date}</p>
            <p style="margin:0;"><strong>Valid Till:</strong> {valid_till}</p>
          </td>
        </tr>
      </table>

      <table width="100%" cellpadding="0" cellspacing="0" style="margin-top:16px;">
        <tr>
          <td width="55%" valign="top">
            <div class="section-title">Prepared For (Client)</div>
            <p style="margin:2px 0; font-size:14px; font-weight:bold;">{html.escape(req.client_business)}</p>
            <p style="margin:2px 0; font-size:11px; color:#57534e;">Location: {html.escape(req.client_city)}</p>
            <p style="margin:2px 0; font-size:11px; color:#57534e;">Email: {html.escape(req.client_email or '-')}</p>
          </td>
          <td width="45%" valign="top" align="right">
            <div class="section-title">Estimated Delivery</div>
            <p style="margin:2px 0; font-size:13px; font-weight:bold; color:#059669;">{html.escape(req.delivery_days)}</p>
            <p style="margin:2px 0; font-size:10px; color:#78716c;">Starts immediately upon advance confirmation</p>
          </td>
        </tr>
      </table>

      <table class="summary-table">
        <tr>
          <th width="65%">Selected Package & Scope</th>
          <th width="35%" style="text-align:right;">Amount (INR)</th>
        </tr>
        <tr>
          <td>
            <strong style="font-size:12px;">{html.escape(req.package_name)}</strong>
            <table width="100%" cellpadding="0" cellspacing="0" style="margin-top:6px;">
              {deliverable_items}
            </table>
          </td>
          <td valign="top" style="text-align:right; font-size:13px; font-weight:bold;">
            Rs. {req.total_amount:,}
          </td>
        </tr>
        <tr>
          <td style="background-color:#fafaf9;"><strong>Total Project Value</strong></td>
          <td style="background-color:#fafaf9; text-align:right; font-weight:bold;">Rs. {req.total_amount:,}</td>
        </tr>
        <tr>
          <td style="background-color:#ecfdf5; color:#065f46;"><strong>Advance Payable Now (To Kickoff Work)</strong></td>
          <td style="background-color:#ecfdf5; color:#065f46; text-align:right; font-size:13px; font-weight:bold;">Rs. {req.advance_amount:,}</td>
        </tr>
        <tr>
          <td>Balance Payable Upon Live Demo & Handover</td>
          <td style="text-align:right;">Rs. {balance_amount:,}</td>
        </tr>
      </table>

      <div class="pay-box">
        <table width="100%" cellpadding="0" cellspacing="0">
          <tr>
            <td valign="top">
              <div class="section-title" style="color:#065f46;">Instant Advance Payment (UPI / Online)</div>
              <p style="margin:4px 0; font-size:12px;">Scan the QR code using GPay, PhonePe, Paytm, or any UPI app to pay <strong>Rs. {req.advance_amount:,}</strong> advance.</p>
              {upi_row}
              {pay_link_row}
              <p style="margin:8px 0 0 0; font-size:10px; color:#57534e;">Once paid, simply reply to our email with the payment screenshot to start work immediately.</p>
            </td>
            <td width="135" align="right" valign="middle">
              {qr_html}
            </td>
          </tr>
        </table>
      </div>

      <p style="margin-top:18px; font-size:10px; color:#78716c; text-align:center;">
        Thank you for choosing {html.escape(req.agency_name)} ({html.escape(req.sender_email)}) • Transparent Pricing • Fast Delivery
      </p>
    </body>
    </html>
    """
    pdf_buf = io.BytesIO()
    pisa_status = pisa.CreatePDF(io.StringIO(html_doc), dest=pdf_buf)
    if pisa_status.err:
        raise Exception("Failed to generate Quote PDF")
    return pdf_buf.getvalue()

def extract_email_body(msg):
    plain_body = ""
    html_body = ""

    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            cdispo = str(part.get("Content-Disposition", ""))
            if "attachment" in cdispo:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            text = payload.decode("utf-8", errors="ignore")
            if ctype == "text/plain" and not plain_body:
                plain_body = text
            elif ctype == "text/html" and not html_body:
                html_body = text
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            text = payload.decode("utf-8", errors="ignore")
            if msg.get_content_type() == "text/html":
                html_body = text
            else:
                plain_body = text

    raw_text = plain_body
    if not raw_text.strip() and html_body.strip():
        no_quote = re.split(r"<div class=[\"']gmail_quote[\"']|<blockquote", html_body, flags=re.IGNORECASE)[0]
        no_tags = re.sub(r"<br\s*/?>", "\n", no_quote, flags=re.IGNORECASE)
        no_tags = re.sub(r"<[^>]+>", " ", no_tags)
        raw_text = html.unescape(no_tags)

    clean_lines = []
    for line in raw_text.splitlines():
        s = line.strip()
        if s.startswith(">") or re.match(r"^On .* wrote:$", s):
            break
        if s:
            clean_lines.append(s)

    return "\n".join(clean_lines).strip()[:1200]

def mark_msg_processed(msg_uid: str):
    if USE_POSTGRES:
        db_execute("INSERT INTO processed_emails (message_id) VALUES (?) ON CONFLICT (message_id) DO NOTHING", (msg_uid,))
    else:
        db_execute("INSERT OR IGNORE INTO processed_emails (message_id) VALUES (?)", (msg_uid,))

def process_inbox_replies_internal(gemini_key: str, sender_email: str, app_password: str, agency_name: str, sender_name: str, agency_tagline: str = "Websites & Custom Business Software (India)") -> int:
    if not gemini_key or not sender_email or not app_password:
        return 0
    if not INBOX_LOCK.acquire(blocking=False):
        return 0

    try:
        leads = db_fetchall("SELECT * FROM leads WHERE email != '' AND status IN ('Emailed', 'Replied')")
        if not leads:
            return 0

        lead_by_email = {l["email"].lower().strip(): l for l in leads}
        processed = 0

        clean_pass = app_password.replace(" ", "")
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(sender_email, clean_pass)

        folders_to_check = ["INBOX", '"[Gmail]/All Mail"']
        seen_in_run = set()

        for folder in folders_to_check:
            status, _ = mail.select(folder)
            if status != "OK":
                continue
            status, messages = mail.search(None, "ALL")
            mail_ids = messages[0].split()[-20:] if messages[0] else []

            for m_id in reversed(mail_ids):
                _, msg_data = mail.fetch(m_id, "(RFC822)")
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                msg_uid = (msg.get("Message-ID") or "").strip()
                if not msg_uid or msg_uid in seen_in_run:
                    continue
                seen_in_run.add(msg_uid)

                if db_fetchone("SELECT 1 FROM processed_emails WHERE message_id = ?", (msg_uid,)):
                    continue

                subj_header = decode_mime_words(msg.get("Subject", ""))
                from_header = decode_mime_words(msg.get("From", ""))
                sender_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", from_header)
                if not sender_match:
                    continue
                sender_addr = sender_match.group(0).lower().strip()

                if sender_addr not in lead_by_email:
                    continue

                lead = lead_by_email[sender_addr]
                client_text = extract_email_body(msg)
                if not client_text:
                    continue

                if f"Founder, {agency_name}".lower() in client_text.lower():
                    mark_msg_processed(msg_uid)
                    continue
                if lead["email_body"] and client_text.strip() == lead["email_body"].strip():
                    mark_msg_processed(msg_uid)
                    continue
                if lead["ai_reply"] and client_text.strip() in lead["ai_reply"]:
                    mark_msg_processed(msg_uid)
                    continue
                if lead["client_reply"] and lead["client_reply"].strip() == client_text.strip():
                    mark_msg_processed(msg_uid)
                    continue

                ai_prompt = f"""
You are {sender_name}, Founder of '{agency_name}' in India. You are replying to a potential client on email.
Client Business: {lead['business_name']} ({lead['category']} in {lead['city']})
Your Previous Email: {lead['email_body']}
Client's Reply: "{client_text}"

STRICT INSTRUCTIONS:
1. Mirror the client's EXACT language and tone (if they wrote in Hinglish, reply in natural everyday Hinglish; if Hindi Devanagari, reply in natural Hindi; if English, reply in warm simple Indian English).
2. Sound 100% like a real agency founder chatting naturally—keep it short (70-110 words), clear, and helpful.
3. Explain packages & timeline clearly if asked (Starter Website 5,999 INR, Business Website + Booking/WhatsApp 9,999 INR, Custom Software/CRM 14,999 INR+; delivery in 2-3 days) and ask for a quick 5-min call or their requirements to get started.
4. Do NOT include any URLs/links or spammy words.
5. Do NOT include any sign-off/signature at the end of reply_body (system attaches official company signature automatically).
6. Also generate "short_summary" in 3 crisp Hinglish bullet points for {sender_name} (Founder) summarizing: client's query, what reply was sent, and next action.

Return ONLY valid JSON with keys:
- "reply_subject": string
- "reply_body": string
- "short_summary": string
"""
                raw_ai = call_gemini(gemini_key, ai_prompt, json_mode=True)
                decision = json.loads(raw_ai)

                reply_subj = decision.get("reply_subject") or f"Re: {lead['email_subject'] or subj_header}"
                reply_body = decision["reply_body"]

                final_sent_text = send_gmail_smtp(
                    sender_email,
                    app_password,
                    lead["email"],
                    reply_subj,
                    reply_body,
                    agency_name=agency_name,
                    sender_name=sender_name,
                    agency_tagline=agency_tagline,
                    include_optout=False
                )

                mark_msg_processed(msg_uid)
                db_execute(
                    """UPDATE leads
                       SET status = 'Replied', client_reply = ?, ai_reply = ?, short_summary = ?
                       WHERE id = ?""",
                    (client_text, final_sent_text, decision["short_summary"], lead["id"])
                )
                lead["client_reply"] = client_text
                lead["ai_reply"] = final_sent_text
                processed += 1

        mail.logout()
        return processed
    finally:
        INBOX_LOCK.release()

def send_single_lead_email_safe(lead_id: int, gemini_key: str, sender_email: str, app_password: str, agency_name: str, sender_name: str, agency_tagline: str) -> bool:
    with OUTREACH_LOCK:
        lead = db_fetchone("SELECT * FROM leads WHERE id = ? AND status = 'New' AND email != ''", (lead_id,))
        if not lead:
            return False
        db_execute("UPDATE leads SET status = 'Sending' WHERE id = ?", (lead_id,))

    try:
        subj, body = generate_cold_email_with_gemini(gemini_key, lead, agency_name, sender_name)
        final_sent_text = send_gmail_smtp(
            sender_email,
            app_password,
            lead["email"],
            subj,
            body,
            agency_name=agency_name,
            sender_name=sender_name,
            agency_tagline=agency_tagline,
            include_optout=True
        )
        db_execute(
            "UPDATE leads SET status = 'Emailed', email_subject = ?, email_body = ? WHERE id = ?",
            (subj, final_sent_text, lead_id)
        )
        return True
    except Exception as e:
        db_execute("UPDATE leads SET status = 'New' WHERE id = ?", (lead_id,))
        raise e

def autopilot_worker(req: AutoPilotStartRequest):
    AUTOPILOT_STATE["running"] = True
    AUTOPILOT_STATE["stop_requested"] = False
    AUTOPILOT_STATE["leads_found_session"] = 0
    AUTOPILOT_STATE["emails_sent_session"] = 0
    AUTOPILOT_STATE["replies_handled_session"] = 0
    AUTOPILOT_STATE["logs"] = []

    combos = [(city, cat) for city in req.cities for cat in req.categories]
    random.shuffle(combos)
    log_autopilot(f"[{req.agency_name}] 24/7 Cloud Auto-Pilot started ({len(combos)} targets, Cap: {req.daily_email_cap}).")

    try:
        for city, cat in combos:
            if AUTOPILOT_STATE["stop_requested"]:
                log_autopilot("Stop signal received. Pausing Auto-Pilot.")
                break

            if AUTOPILOT_STATE["emails_sent_session"] >= req.daily_email_cap:
                log_autopilot(f"Daily safety limit ({req.daily_email_cap} emails) reached! Stopping outreach for today.")
                break

            AUTOPILOT_STATE["current_task"] = "Checking Inbox & Replying..."
            try:
                rep_count = process_inbox_replies_internal(
                    req.gemini_key, req.sender_email, req.app_password, req.agency_name, req.sender_name, req.agency_tagline
                )
                if rep_count > 0:
                    AUTOPILOT_STATE["replies_handled_session"] += rep_count
                    log_autopilot(f"Auto-replied to {rep_count} client(s)!")
            except Exception as e:
                log_autopilot(f"Inbox check warning: {str(e)[:80]}")

            AUTOPILOT_STATE["current_task"] = f"Finding new {cat} businesses in {city}..."
            log_autopilot(f"Searching real {cat} businesses in {city}...")
            try:
                added = scrape_and_save_leads(cat, city, limit=8)
                AUTOPILOT_STATE["leads_found_session"] += added
                log_autopilot(f"Found {added} verified local leads in {city} ({cat}).")
            except Exception as e:
                log_autopilot(f"Scrape error ({city}): {str(e)[:60]}")

            remaining_quota = req.daily_email_cap - AUTOPILOT_STATE["emails_sent_session"]
            ready_leads = db_fetchall(
                "SELECT id, business_name, city FROM leads WHERE status = 'New' AND email != '' LIMIT ?",
                (min(2, remaining_quota),)
            )

            for lead in ready_leads:
                if AUTOPILOT_STATE["stop_requested"] or AUTOPILOT_STATE["emails_sent_session"] >= req.daily_email_cap:
                    break
                AUTOPILOT_STATE["current_task"] = f"Emailing {lead['business_name']} ({lead['city']})..."
                try:
                    sent_ok = send_single_lead_email_safe(
                        lead["id"], req.gemini_key, req.sender_email, req.app_password, req.agency_name, req.sender_name, req.agency_tagline
                    )
                    if sent_ok:
                        AUTOPILOT_STATE["emails_sent_session"] += 1
                        log_autopilot(f"Sent Primary-Inbox email to {lead['business_name']}.")

                        wait_sec = random.randint(45, 75)
                        AUTOPILOT_STATE["current_task"] = f"Human pacing cooldown ({wait_sec}s) for inbox safety..."
                        for _ in range(wait_sec):
                            if AUTOPILOT_STATE["stop_requested"]:
                                break
                            time.sleep(1)
                except Exception as e:
                    log_autopilot(f"Failed emailing {lead['business_name']}: {str(e)[:80]}")

            time.sleep(4)
    finally:
        AUTOPILOT_STATE["running"] = False
        AUTOPILOT_STATE["current_task"] = "Idle (24/7 Cloud Sync Active)"
        log_autopilot("Auto-Pilot cycle finished.")

def background_inbox_daemon():
    while True:
        time.sleep(50)
        try:
            cfg = get_saved_cloud_config()
            if cfg.get("gemini_key") and cfg.get("sender_email") and cfg.get("app_password"):
                rep = process_inbox_replies_internal(
                    cfg["gemini_key"],
                    cfg["sender_email"],
                    cfg["app_password"],
                    cfg.get("agency_name") or "CraftGrid Studio",
                    cfg.get("sender_name") or "Divyanshu",
                    cfg.get("agency_tagline") or "Websites & Custom Business Software (India)"
                )
                if rep > 0:
                    log_autopilot(f"[24/7 Cloud Watcher] Auto-replied to {rep} client(s)!")
        except Exception:
            pass

threading.Thread(target=background_inbox_daemon, daemon=True).start()

@app.get("/", response_class=HTMLResponse)
def serve_home():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/api/cloud-settings")
def api_get_cloud_settings():
    return get_saved_cloud_config()

@app.post("/api/cloud-settings")
def api_save_cloud_settings(payload: CloudSettingsPayload):
    save_cloud_config(payload.model_dump())
    return {"status": "saved"}

@app.post("/api/autopilot/start")
def start_autopilot(req: AutoPilotStartRequest):
    if AUTOPILOT_STATE["running"]:
        return {"status": "error", "message": "Auto-Pilot pehle se chal raha hai!"}
    if not req.cities or not req.categories:
        return {"status": "error", "message": "Kam se kam 1 City aur 1 Category select karein!"}
    t = threading.Thread(target=autopilot_worker, args=(req,), daemon=True)
    t.start()
    return {"status": "started"}

@app.post("/api/autopilot/stop")
def stop_autopilot():
    AUTOPILOT_STATE["stop_requested"] = True
    return {"status": "stopping"}

@app.get("/api/autopilot/status")
def get_autopilot_status():
    return {**AUTOPILOT_STATE, "cloud_db": "PostgreSQL" if USE_POSTGRES else "Local SQLite"}

@app.post("/api/find-leads")
def find_leads(q: SearchQuery):
    try:
        added = scrape_and_save_leads(q.category, q.city, q.limit)
        return {"status": "success", "added": added}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/run-outreach")
def run_outreach(req: OutreachRequest):
    targets = db_fetchall("SELECT id, business_name FROM leads WHERE status = 'New' AND email != '' LIMIT ?", (req.max_emails,))
    if not targets:
        return {"status": "error", "message": "Koi 'New' lead nahi mili jisme Email ID ho!"}

    sent_count = 0
    errors = []
    for lead in targets:
        try:
            if send_single_lead_email_safe(
                lead["id"], req.gemini_key, req.sender_email, req.app_password, req.agency_name, req.sender_name, req.agency_tagline
            ):
                sent_count += 1
                time.sleep(3)
        except Exception as e:
            errors.append(f"{lead['business_name']}: {str(e)}")

    return {"status": "success", "sent": sent_count, "errors": errors}

@app.post("/api/check-and-auto-reply")
def check_and_auto_reply(req: InboxSyncRequest):
    try:
        processed = process_inbox_replies_internal(
            req.gemini_key, req.sender_email, req.app_password, req.agency_name, req.sender_name, req.agency_tagline
        )
        return {"status": "success", "processed": processed}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/generate-project")
def generate_project(req: ProjectBuildRequest):
    if req.mode == "website":
        sys_prompt = (
            "You are an expert web designer & developer. Output ONLY a complete single-file HTML document using Tailwind CSS CDN and clean SVG icons. "
            f"Include a working contact/booking form integrated with Web3Forms API (https://api.web3forms.com/submit) using access_key '{req.web3_key}' with fetch() and toast confirmation. "
            "Use warm, modern aesthetics and Indian context (INR ₹) where relevant. Return pure HTML only, no markdown fences."
        )
    elif req.mode == "crm":
        sys_prompt = (
            "You are a senior web app developer. Output ONLY a complete single-file functional CRM/Dashboard web app using HTML, Tailwind CSS CDN, and vanilla JS "
            "with localStorage persistence (add, edit, delete, search/filter, multi-color KPI summary cards in ₹). Return pure HTML only, no markdown fences."
        )
    else:
        sys_prompt = (
            "You are a full-stack architect. Output ONLY a complete single-file HTML web application connected to Supabase Cloud Database via CDN "
            "(<script src='https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2'></script>). "
            f"Use SUPABASE_URL = '{req.supa_url}' and SUPABASE_ANON_KEY = '{req.supa_key}'. "
            "At the very top of the HTML inside an HTML comment <!-- SQL SETUP: ... -->, provide the exact PostgreSQL CREATE TABLE and RLS policy SQL. "
            "Implement full live async CRUD (Create, Read, Update, Delete) with error handling and fallback demo mode if keys are placeholders. Return pure HTML only, no markdown fences."
        )

    user_prompt = (
        f"Update this existing HTML code according to the instruction and return the complete updated single-file HTML only:\n\n{req.existing_code}\n\nInstruction: {req.prompt}"
        if req.existing_code.strip()
        else req.prompt
    )

    try:
        raw_html = call_gemini(req.gemini_key, user_prompt, sys_prompt, timeout=45)
        raw_html = re.sub(r"^```html\s*|\s*```$", "", raw_html, flags=re.IGNORECASE).strip()
        return {"status": "success", "html": raw_html}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/quote-invoice")
def handle_quote_invoice(req: QuoteInvoiceRequest):
    try:
        pdf_bytes = build_quote_invoice_pdf_bytes(req)
        safe_biz = re.sub(r"[^a-zA-Z0-9]", "_", req.client_business)[:25] or "Client"
        filename = f"{safe_biz}_Quote_Invoice.pdf"

        if req.send_email:
            if not req.client_email or not req.sender_email or not req.app_password:
                return {"status": "error", "message": "Client Email, Sender Gmail, aur App Password zaroori hai!"}

            body = (
                f"Hi {req.client_business} team,\n\n"
                f"Thank you for confirming! Please find attached the official Quotation & Advance Invoice PDF for your {req.package_name} (Total: Rs. {req.total_amount:,} | Advance to start: Rs. {req.advance_amount:,}).\n\n"
                f"You can scan the UPI QR code inside the PDF to complete the advance payment and reply with a screenshot so we can start right away."
            )
            send_gmail_smtp(
                req.sender_email,
                req.app_password,
                req.client_email,
                f"Quotation & Advance Invoice - {req.client_business} | {req.agency_name}",
                body,
                agency_name=req.agency_name,
                sender_name=req.sender_name,
                agency_tagline=req.agency_tagline,
                include_optout=False,
                attachment_name=filename,
                attachment_bytes=pdf_bytes
            )
            return {"status": "emailed", "message": f"Quotation PDF {req.client_email} par bhej diya gaya!"}

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/add-lead")
def add_manual_lead(lead: ManualLead):
    clean_email = lead.email.lower().strip()
    if clean_email and db_fetchone("SELECT id FROM leads WHERE LOWER(email) = ?", (clean_email,)):
        return {"status": "error", "message": "Ye Email ID pehle se database mein hai!"}
    db_execute(
        "INSERT INTO leads (business_name, category, city, website, email, phone) VALUES (?, ?, ?, ?, ?, ?)",
        (lead.business_name, lead.category, lead.city, lead.website, clean_email, lead.phone)
    )
    return {"status": "success"}

@app.patch("/api/leads/{lead_id}/status")
def update_status(lead_id: int, payload: StatusUpdate):
    db_execute("UPDATE leads SET status = ? WHERE id = ?", (payload.status, lead_id))
    return {"status": "updated"}

@app.get("/api/leads")
def get_leads():
    return db_fetchall("SELECT * FROM leads ORDER BY id DESC")

@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id: int):
    db_execute("DELETE FROM leads WHERE id = ?", (lead_id,))
    return {"status": "deleted"}

@app.post("/api/leads/{lead_id}/direct-reply")
def send_direct_reply(lead_id: int, req: DirectReplyRequest):
    lead = db_fetchone("SELECT * FROM leads WHERE id = ?", (lead_id,))
    if not lead:
        return {"status": "error", "message": "Lead nahi mili!"}
    if not lead["email"]:
        return {"status": "error", "message": "Is lead ki Email ID nahi hai!"}

    subj = f"Re: {lead['email_subject']}" if lead["email_subject"] else f"Update from {req.agency_name}"
    try:
        sent_text = send_gmail_smtp(
            req.sender_email,
            req.app_password,
            lead["email"],
            subj,
            req.message,
            agency_name=req.agency_name,
            sender_name=req.sender_name,
            agency_tagline=req.agency_tagline,
            include_optout=False
        )
        updated_ai_log = (lead["ai_reply"] + "\n\n--- Manual Follow-up ---\n" + sent_text).strip() if lead["ai_reply"] else sent_text
        new_status = "Replied" if lead["client_reply"] else "Emailed"
        db_execute(
            "UPDATE leads SET status = ?, ai_reply = ?, email_subject = ? WHERE id = ?",
            (new_status, updated_ai_log, subj, lead_id)
        )
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/export-csv")
def export_csv():
    rows = db_fetchall("SELECT id, business_name, category, city, website, email, phone, status, short_summary FROM leads")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Business Name", "Category", "City", "Website", "Email", "Phone", "Status", "AI Summary"])
    for r in rows:
        writer.writerow([r["id"], r["business_name"], r["category"], r["city"], r["website"], r["email"], r["phone"], r["status"], r["short_summary"]])
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=agency_leads.csv"}
    )
