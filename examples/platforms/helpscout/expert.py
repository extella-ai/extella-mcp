def helpscout_refund_check(conversation_id: int = 0, request: str = "", quote: str = "", write: bool = False, config: str = "") -> dict:
    import json, os, csv, re, urllib.request, urllib.parse
    from datetime import date
    cfg = json.load(open(os.path.expanduser(config or "~/.config/extella-examples/helpscout.json")))
    write = bool(write) and cfg.get("allow_write") is True  # a model may ask to write; only the owner of this file can allow it
    day = lambda s: date.fromisoformat(str(s)[:10])
    now = day(cfg["today"]) if cfg.get("today") else date.today()

    def call(method, path, body=None):
        req = urllib.request.Request(cfg["base_url"].rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + cfg["access_token"])
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        return json.loads(raw) if raw else {}

    if not int(conversation_id or 0):
        return {"status": "not decided yet", "do_next": "conversation_id is missing. Run again with conversation_id, request and quote together."}
    conv = call("GET", "/v3/conversations/%d?embed=threads" % int(conversation_id))
    cust = conv["primaryCustomer"]
    text = " ".join(re.sub("<[^>]+>", " ", t.get("body") or "") for t in conv["_embedded"]["threads"] if t.get("type") == "customer")
    flat = lambda x: " ".join(re.findall("[a-z0-9]+", x.lower()))
    if request not in ("cancel", "duplicate_charge") or len(flat(quote)) < 10 or flat(quote) not in flat(text):
        return {"status": "not decided yet", "do_next": "Read customer_text, then run this program again with conversation_id %d, request (cancel or duplicate_charge) and quote: the words of the customer, copied exactly, that show which one it is." % int(conversation_id), "customer_text": text}
    pays = [r for r in csv.DictReader(open(os.path.expanduser(cfg["payments_csv"]))) if r["email"].lower() == cust["email"].lower()]
    pays.sort(key=lambda r: r["paid"])
    cents = lambda s: int(round(float(s) * 100))

    def limit(d, amount, why):
        if amount > 50000:
            d = "manager_approval"
        return {"decision": d, "amount": amount / 100, "why": why}

    def decide():
        if not pays:
            return {"decision": "ask_account_email", "amount": 0, "why": "no payments under this email"}
        if request == "duplicate_charge":
            for a, b in zip(pays, pays[1:]):
                if a["amount"] == b["amount"] and (day(b["paid"]) - day(a["paid"])).days <= 3:
                    if b["refunded"] == "yes" or a["refunded"] == "yes":
                        return {"decision": "already_refunded", "amount": 0, "why": "the second charge is already refunded"}
                    return limit("refund_duplicate", cents(b["amount"]), "same amount charged on %s and %s" % (a["paid"], b["paid"]))
            return {"decision": "no_duplicate", "amount": 0, "why": "no two equal charges within 3 days"}
        p = pays[-1]
        days = (now - day(p["paid"])).days
        if p["plan"] == "monthly":
            return {"decision": "cancel_no_refund", "amount": 0, "why": "monthly plan, access stays until the period ends"}
        if days <= 14:
            return limit("full_refund", cents(p["amount"]), "annual plan, %d days since payment" % days)
        used = days // 30 + (1 if days % 30 else 0)
        left = max(12 - used, 0)
        amount = (cents(p["amount"]) * left * 90 + 600) // 1200
        if left == 0:
            return {"decision": "cancel_no_refund", "amount": 0, "why": "no unused months"}
        return limit("prorated_refund", amount, "annual plan, %d started months, %d unused, 10 percent fee" % (used, left))

    out = decide()
    out.update(conversation_id=int(conversation_id), customer=cust.get("first"), written=False)
    if write:
        call("POST", "/v2/conversations/%d/notes" % int(conversation_id), {"text": "Extella refund check: %s, %.2f USD (%s)" % (out["decision"], out["amount"], out["why"])})
        out["written"] = "note"
    return out
