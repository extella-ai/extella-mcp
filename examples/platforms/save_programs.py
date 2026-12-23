"""Saves the five programs to your Extella agent. EXTELLA_API_TOKEN_FILE=path python3 save_programs.py [gorgias ...]"""
import json, os, sys, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); API = "https://api.extella.ai/api"
TOK = open(os.path.expanduser(os.environ["EXTELLA_API_TOKEN_FILE"])).read().strip()
def post(path, body, agent=None):
    h = {"Content-Type": "application/json", "X-Auth-Token": TOK, "X-Profile-Id": "default"}; h.update({"X-Agent-Id": agent} if agent else {})
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + path, data=json.dumps(body).encode(), headers=h), timeout=60).read())
DESC = {
 "gorgias": ("gorgias_return_check", "Gorgias helpdesk: checks the return request in one ticket against the store's return policy and gives the decision and the exact refund. Parameter ticket_id. write=true leaves an internal note, only if the connection file allows it."),
 "helpscout": ("helpscout_refund_check", "Help Scout: subscription refund check for one conversation: cancellation or double charge, exact amount. First run with conversation_id only: it returns the customer's text. Then run again with request (cancel or duplicate_charge) and quote (the customer's exact words that show it). write=true adds a note, only if the connection file allows it."),
 "pipedrive": ("pipedrive_pipeline_check", "Pipedrive CRM: checks every open deal of a pipeline for stale deals, passed close dates, missing next steps and values. Parameter pipeline_id. write=true adds notes to deals, only if the connection file allows it."),
 "kommo": ("kommo_lead_qualify", "Kommo CRM: scores and routes leads (hot, warm, cold, not_served, competitor) by fixed rules. Parameter lead_ids, a list of lead numbers. write=true sets status and tag, only if the connection file allows it."),
 "zoho": ("zoho_books_match", "Zoho Books: matches uncategorized bank transactions of an account with open invoices: match, fee, partial, overpaid, duplicate. Parameter account_id. Read only.")}
if __name__ == "__main__":
    agent = post("/token/validate", {"token": TOK})["agent_id"]
    for p in sys.argv[1:] or DESC:
        name, d = DESC[p]; r = post("/expert/save", {"name": name, "description": d, "code": open(os.path.join(H, p, "expert.py")).read(), "cspl": "fython", "kwargs": {}, "global": False}, agent); print(name, r.get("status") or str(r)[:200])
