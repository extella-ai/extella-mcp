def zoho_books_match(account_id: str = "", top: int = 25, full: bool = False, config: str = "") -> dict:
    import json, os, csv, re, urllib.request, urllib.parse
    from datetime import date
    cfg = json.load(open(os.path.expanduser(config or "~/.config/extella-examples/zoho.json")))
    day = lambda s: date.fromisoformat(str(s)[:10])
    now = day(cfg["today"]) if cfg.get("today") else date.today()

    def call(method, path, body=None):
        req = urllib.request.Request(cfg["base_url"].rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Zoho-oauthtoken " + cfg["access_token"])
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        return json.loads(raw) if raw else {}

    org = "organization_id=" + str(cfg["organization_id"])

    def pages(path, key):
        rows, n = [], 1
        while True:
            r = call("GET", path + org + "&per_page=200&page=%d" % n)
            rows += r[key]
            if not (r.get("page_context") or {}).get("has_more_page"):
                return rows
            n += 1

    tx = pages("/books/v3/banktransactions?account_id=%s&filter_by=Status.Uncategorized&" % account_id, "banktransactions")
    inv = [i for i in pages("/books/v3/invoices?", "invoices") if i["balance"] > 0]
    c = lambda x: int(round(float(x) * 100))
    seen, res = [], []
    for t in sorted(tx, key=lambda t: (t["date"], t["transaction_id"])):
        a, ref = c(t["amount"]), t.get("reference_number") or ""
        cause, number = "human", ""
        hit = [i for i in inv if ref and i["invoice_number"] in ref]
        if ref and any(s[0] == ref and s[1] == a and (day(t["date"]) - s[2]).days <= 3 for s in seen):
            cause, number = "duplicate", hit[0]["invoice_number"] if hit else ""
        elif len(hit) == 1:
            b = c(hit[0]["balance"])
            number = hit[0]["invoice_number"]
            gap = b - a
            cause = "match" if gap == 0 else "overpaid" if gap < 0 else "match_with_fee" if gap <= max(2500, b // 100) else "partial"
        elif not hit:
            same = [i for i in inv if i["customer_name"].lower() == (t.get("payee") or "").lower() and c(i["balance"]) == a]
            if len(same) == 1:
                cause, number = "match_by_name", same[0]["invoice_number"]
        seen.append((ref, a, day(t["date"])))
        res.append({"transaction_id": t["transaction_id"], "invoice": number, "result": cause, "amount": t["amount"], "payee": t.get("payee")})
    count = {}
    for r in res:
        count[r["result"]] = count.get(r["result"], 0) + 1
    odd = [r for r in res if r["result"] in ("human", "overpaid", "partial", "duplicate")]
    return {"transactions": len(res), "by_result": count, "needs_a_person": odd[:top], "needs_a_person_total": len(odd), "all": {r["transaction_id"]: [r["result"], r["invoice"]] for r in res} if full else "pass full=true for the list"}
