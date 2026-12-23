def pipedrive_pipeline_check(pipeline_id: int = 1, top: int = 5, full: bool = False, write: bool = False, config: str = "") -> dict:
    import json, os, csv, re, urllib.request, urllib.parse
    from datetime import date
    cfg = json.load(open(os.path.expanduser(config or "~/.config/extella-examples/pipedrive.json")))
    write = bool(write) and cfg.get("allow_write") is True  # a model may ask to write; only the owner of this file can allow it
    day = lambda s: date.fromisoformat(str(s)[:10])
    now = day(cfg["today"]) if cfg.get("today") else date.today()

    def call(method, path, body=None):
        req = urllib.request.Request(cfg["base_url"].rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Content-Type", "application/json")
        req.add_header("x-api-token", cfg["api_token"])
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        return json.loads(raw) if raw else {}

    def pages(path):
        rows, cursor = [], ""
        while True:
            r = call("GET", path + ("&cursor=" + urllib.parse.quote(cursor) if cursor else ""))
            rows += r["data"] or []
            cursor = (r.get("additional_data") or {}).get("next_cursor") or ""
            if not cursor:
                return rows

    deals = pages("/api/v2/deals?status=open&limit=100&pipeline_id=%d" % int(pipeline_id))
    acts = pages("/api/v2/activities?limit=100")
    idle_max = {int(k): v for k, v in cfg["idle_days_by_stage"].items()}
    found = []
    for d in deals:
        mine = [a for a in acts if a["deal_id"] == d["id"]]
        done = [day(a["due_date"]) for a in mine if a["done"]]
        last = max(done + [day(d["add_time"])])
        idle = (now - last).days
        flags = []
        if idle > idle_max[d["stage_id"]]:
            flags.append("stale")
        if d.get("expected_close_date") and day(d["expected_close_date"]) < now:
            flags.append("close_date_passed")
        if not any(not a["done"] and day(a["due_date"]) >= now for a in mine):
            flags.append("no_next_step")
        if not d.get("value") and d["stage_id"] >= 2:
            flags.append("no_value")
        if (d.get("value") or 0) >= 20000 and idle > 5:
            flags.append("tell_manager")
        if flags:
            found.append({"id": d["id"], "title": d["title"], "value": d.get("value") or 0, "idle_days": idle, "flags": sorted(flags)})
    found.sort(key=lambda x: (-x["value"], x["id"]))
    count = {}
    for f in found:
        for k in f["flags"]:
            count[k] = count.get(k, 0) + 1
    if write:
        for f in found:
            call("POST", "/api/v1/notes", {"deal_id": f["id"], "content": "Extella pipeline check: " + ", ".join(f["flags"])})
    return {"open_deals": len(deals), "deals_with_flags": len(found), "by_flag": count, "value_at_risk": sum(f["value"] for f in found), "top": found[:top], "flags_by_deal": {str(f["id"]): f["flags"] for f in found} if full else "pass full=true for the list", "written": bool(write)}
