def gorgias_return_check(ticket_id: int = 0, write: bool = False, config: str = "") -> dict:
    import json, os, csv, re, urllib.request, urllib.parse
    from datetime import date
    cfg = json.load(open(os.path.expanduser(config or "~/.config/extella-examples/gorgias.json")))
    write = bool(write) and cfg.get("allow_write") is True  # a model may ask to write; only the owner of this file can allow it
    day = lambda s: date.fromisoformat(str(s)[:10])
    now = day(cfg["today"]) if cfg.get("today") else date.today()

    def call(method, path, body=None):
        req = urllib.request.Request(cfg["base_url"].rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Content-Type", "application/json")
        import base64; req.add_header("Authorization", "Basic " + base64.b64encode((cfg["email"] + ":" + cfg["api_key"]).encode()).decode())
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        return json.loads(raw) if raw else {}

    ticket = call("GET", "/api/tickets/%d" % int(ticket_id))
    msgs = call("GET", "/api/messages?ticket_id=%d&limit=100" % int(ticket_id))["data"]
    text = " ".join([ticket.get("subject") or ""] + [m.get("body_text") or "" for m in msgs if not m.get("from_agent")])
    email = (ticket.get("customer") or {}).get("email", "").lower()
    rows = list(csv.DictReader(open(os.path.expanduser(cfg["orders_csv"]))))

    def decide():
        m = re.search("#([0-9]{4,})", text)
        lines = [r for r in rows if m and r["order"] == m.group(1)]
        if not lines:
            return {"decision": "ask_order_number", "amount": 0, "why": "no known order number in the ticket"}
        o = lines[0]
        if o["email"].lower() != email:
            return {"decision": "verify_identity", "amount": 0, "why": "the order belongs to another email"}
        if not o["delivered"]:
            return {"decision": "not_delivered", "amount": 0, "why": "the order is not delivered yet"}
        want = [r for r in lines if r["sku"] in text]
        if not want:
            return {"decision": "ask_item", "amount": 0, "why": "the ticket does not name an item of this order"}
        if any(r["final_sale"] == "yes" for r in want):
            return {"decision": "refuse_final_sale", "amount": 0, "why": "final sale item"}
        days = (now - day(o["delivered"])).days
        window = 45 if o["vip"] == "yes" else 30
        cents = lambda s: int(round(float(s) * 100))
        total = sum(cents(r["price"]) * int(r["qty"]) for r in lines)
        gross = sum(cents(r["price"]) * int(r["qty"]) for r in want)
        pct = int(o["discount_pct"])
        amount = (gross * (100 - pct) + 50) // 100
        if (total * (100 - pct) + 50) // 100 < 15000:
            amount -= 795
        amount = max(amount, 0)
        why = "%d days since delivery, window %d" % (days, window)
        if days > 60:
            return {"decision": "refuse_late", "amount": 0, "why": why}
        if days > window:
            return {"decision": "store_credit", "amount": amount / 100, "why": why}
        if amount > 20000:
            return {"decision": "manager_approval", "amount": amount / 100, "why": why + ", refund above 200"}
        return {"decision": "refund", "amount": amount / 100, "why": why}

    out = decide()
    out.update(ticket_id=int(ticket_id), customer=(ticket.get("customer") or {}).get("name"), written=False)
    if write:
        note = "Extella return check: %s, amount %.2f USD (%s)" % (out["decision"], out["amount"], out["why"])
        call("POST", "/api/tickets/%d/messages" % int(ticket_id), {"channel": "internal-note", "from_agent": True, "via": "api", "body_text": note})
        out["written"] = "internal note"
    return out
