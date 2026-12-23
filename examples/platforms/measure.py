"""python3 measure.py <side>   side [platforms ...]   side: gpt55 | gpt5mini | qwen35 | qwen9 | extella
The model alone gets the policy and the API data for one case and must decide and write the text. With Extella the program decides, Qwen 3.5 9B only reads the request and writes the text."""
import csv, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import check_programs as C
H = C.H; KEY = open(os.path.expanduser("~/.openrouter/api_key")).read().strip(); POL = json.load(open(os.path.join(H, "policies.json"))); TODAY = "Today is 2026-12-23.\n"
MODEL = {"gpt55": "openai/gpt-5.5", "gpt5mini": "openai/gpt-5-mini", "qwen35": "qwen/qwen3.5-35b-a3b", "qwen9": "qwen/qwen3.5-9b", "extella": "qwen/qwen3.5-9b"}
side = sys.argv[1]; D = {p: json.load(open(os.path.join(H, "data", p + ".json"))) for p in POL}
rows = lambda n: list(csv.DictReader(open(os.path.join(H, "data", n))))
def ask(system, user, use):
    b = {"model": MODEL[side], "max_tokens": 8000 if "gpt" in MODEL[side] else 16000, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "usage": {"include": True}}
    if "qwen" in b["model"]: b.update(temperature=0, reasoning={"enabled": False})
    for i in range(4):
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(b).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY}), timeout=280).read())
            u = r["usage"]; use.append([u["prompt_tokens"], u["completion_tokens"], u.get("cost") or 0]); return r["choices"][0]["message"].get("content") or ""
        except Exception as e: err = e; time.sleep(3 * (i + 1))
    raise RuntimeError(str(err)[:150])
def js(t):
    try: return json.loads(t[t.index("{"):t.rindex("}") + 1])
    except Exception: return {}
def data(p, k):
    if p == "gorgias":
        t = D[p]["tickets"][k]; m = re.search("#([0-9]+)", D[p]["messages"][k][0]["body_text"]); return {"ticket": t, "messages": D[p]["messages"][k], "order_lines": [r for r in rows("gorgias_orders.csv") if m and r["order"] == m.group(1)]}
    if p == "helpscout": return {"conversation": D[p][k], "payments": [r for r in rows("helpscout_payments.csv") if r["email"] == D[p][k]["primaryCustomer"]["email"]]}
    if p == "pipedrive":
        d = [x for x in D[p]["deals"] if x["pipeline_id"] == int(k)]; ids = {x["id"] for x in d}; return {"deals": d, "activities": [a for a in D[p]["activities"] if a["deal_id"] in ids]}
    if p == "kommo": return {"lead": D[p][k]}
    tx = [x for x in D[p]["banktransactions"] if x["account_id"] == k]; names = {x["payee"] for x in tx}; return {"banktransactions": tx, "invoices": [i for i in D[p]["invoices"] if i["customer_name"] in names]}
FORM = {"gorgias": '{"decision": "...", "amount": 0.00, "reply": "short reply to the customer"}', "helpscout": '{"decision": "...", "amount": 0.00, "reply": "short reply to the customer"}', "pipedrive": '{"flags": {"<deal id>": ["flag"]}, "summary": "up to 60 words for the sales lead"}', "kommo": '{"score": 0, "route": "...", "reply": "short next message to the lead"}', "zoho": '{"results": {"<transaction_id>": ["result", "invoice number"]}, "summary": "up to 60 words for the accountant"}'}
def right(p, a, t):
    try:
        if p in ("gorgias", "helpscout"): return a.get("decision") == t["decision"] and abs(float(a.get("amount") or 0) - t["amount"]) < 0.005
        if p == "kommo": return a.get("route") == t["route"] and int(a.get("score")) == t["score"]
        if p == "pipedrive": return {k: sorted(v) for k, v in (a.get("flags") or {}).items() if v} == t
        return {k: [v[0], v[1] or ""] for k, v in (a.get("results") or {}).items()} == t
    except Exception: return False
def case(job):
    p, k, t = job; use = []; t0 = time.time(); textok = None
    if side != "extella":
        out = ask(TODAY + POL[p] + "\nAnswer with JSON only: " + FORM[p], json.dumps(data(p, k)), use); a = js(out); text = str(a.get("reply") or a.get("summary") or "")
    else:
        f = C.fn(p); W = "You write for a business. Use only the facts given, state amounts exactly, invent nothing. Up to 60 words, text only."
        if p == "gorgias": a = f(int(k)); text = ask(W, "Write the reply to the customer. Decision of the return check: " + json.dumps(a), use)
        elif p == "helpscout":
            q = f(int(k))["customer_text"]; rq = ask("Answer with one word: cancel or duplicate_charge.", q, use).strip().strip('."').lower(); a = f(int(k), rq, q); text = ask(W, "Customer wrote: " + q + "\nWrite the reply. Decision of the refund check: " + json.dumps(a), use)
        elif p == "kommo": a = f([int(k)])["leads"][0]; text = ask(W, "Write the next message to this lead. Do not mention the score or route. Check: " + json.dumps(a), use)
        elif p == "pipedrive": r = f(int(k)); a = {"flags": f(int(k), full=True)["flags_by_deal"]}; text = ask(W, "Summary for the sales lead of this pipeline check: " + json.dumps(r), use)
        else: r = f(k); a = {"results": f(k, full=True)["all"]}; text = ask(W, "Summary for the accountant of this bank matching: " + json.dumps(r), use)
    if p in ("gorgias", "helpscout") and t["amount"]: textok = "%.2f" % t["amount"] in text.replace(",", "") or ("%g" % t["amount"]) in text.replace(",", "")
    return {"p": p, "case": k, "ok": right(p, a, t), "text_has_amount": textok, "in": sum(u[0] for u in use), "out": sum(u[1] for u in use), "usd": sum(u[2] for u in use), "sec": round(time.time() - t0, 1), "answer": a, "text": text}
if __name__ == "__main__":
    jobs = []
    only = sys.argv[2:] or list(POL); path = os.path.join(H, "data", "measure_%s.json" % side)
    for p in only:
        T = C.truth(p); ks = list(T)
        if side == "gpt55": ks = ks[::2] if len(ks) == 20 else ks[:4]
        jobs += [(p, k, T[k]) for k in ks]
    with ThreadPoolExecutor(5 if "gpt" in MODEL[side] else 16) as ex: R = list(ex.map(case, jobs))
    if os.path.exists(path): R += [r for r in json.load(open(path)) if r["p"] not in only]
    json.dump(R, open(path, "w"), indent=1)
    for p in only:
        g = [r for r in R if r["p"] == p]; n = len(g); tx = [r["text_has_amount"] for r in g if r["text_has_amount"] is not None]
        print("%-9s %-10s right %2d of %2d | tokens per case in %6d out %5d | $ per case %.5f | %5.1f s | amount in text %s" % (side, p, sum(r["ok"] for r in g), n, sum(r["in"] for r in g) / n, sum(r["out"] for r in g) / n, sum(r["usd"] for r in g) / n, sum(r["sec"] for r in g) / n, "%d of %d" % (sum(tx), len(tx)) if tx else "-"))
