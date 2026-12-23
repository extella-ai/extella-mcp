def kommo_lead_qualify(lead_ids: list = [], write: bool = False, config: str = "") -> dict:
    import json, os, csv, re, urllib.request, urllib.parse
    from datetime import date
    cfg = json.load(open(os.path.expanduser(config or "~/.config/extella-examples/kommo.json")))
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

    ids = [int(x) for x in (lead_ids if isinstance(lead_ids, list) else [lead_ids])]
    q = "&".join("filter[id][]=%d" % i for i in ids)
    leads = call("GET", "/api/v4/leads?limit=250&" + urllib.parse.quote(q, safe="&=[]"))["_embedded"]["leads"]
    out = []
    for l in leads:
        f = {c["field_name"]: c["values"][0]["value"] for c in l.get("custom_fields_values") or []}
        price, size = l.get("price") or 0, int(f.get("Company size") or 0)
        days = (now - day(f["Last message"])).days
        s = 30 if price >= 5000 else 15 if price >= 1000 else 0
        s += 20 if size >= 50 else 10 if size >= 10 else 0
        s += {"referral": 15, "whatsapp": 10, "ads": 5}.get(f.get("Source"), 0)
        s += 15 if days <= 2 else 5 if days <= 7 else 0
        s += 20 if f.get("Decision maker") == "yes" else 0
        if f.get("Country") not in cfg["countries"]:
            route, s = "not_served", 0
        elif f.get("Email", "").split("@")[-1] in cfg["competitors"]:
            route, s = "competitor", 0
        else:
            route = "hot" if s >= 70 else "warm" if s >= 40 else "cold"
        out.append({"id": l["id"], "name": l["name"], "score": s, "route": route})
        if write:
            call("PATCH", "/api/v4/leads/%d" % l["id"], {"status_id": cfg["status_by_route"][route], "tags_to_add": [{"name": "extella-" + route}]})
    return {"leads": out, "written": bool(write)}
