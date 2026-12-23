"""Synthetic data for the five examples. The right answer is fixed when a case is built, not computed by the program under test.
python3 make_data.py  writes data/ here and the connection files in ~/.config/extella-examples/"""
import sys, csv, json, os, random
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "data"); CONF = os.path.expanduser("~/.config/extella-examples")
os.makedirs(OUT, exist_ok=True); os.makedirs(CONF, exist_ok=True)
NOW = date(2026, 12, 23); R = random.Random(2412)
ago = lambda n: (NOW - timedelta(days=n)).isoformat()
q = lambda x: x.quantize(D("0.01"), ROUND_HALF_UP)
NAMES = ["Nora Blake", "Omar Reyes", "Lena Fischer", "Ivy Chen", "Tom Walsh", "Sara Lind", "Paul Moreau", "Aya Tanaka", "Ben Ortiz", "Mia Novak"]
def save(name, obj): json.dump(obj, open(os.path.join(OUT, name), "w"), indent=1)
def table(name, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
def conf(p, port, **k):
    f = os.path.join(CONF, p + ".json")
    if os.path.exists(f) and "127.0.0.1" not in open(f).read():
        sys.exit(f + " holds a real connection. Move it away first; nothing was overwritten.")
    json.dump({"base_url": "http://127.0.0.1:%d" % port, "today": NOW.isoformat(), **k}, open(f, "w"), indent=1); os.chmod(f, 0o600)

# Gorgias: returns
items = [("LS-20", "Linen Shirt", "64.00"), ("DJ-07", "Denim Jacket", "118.50"), ("SC-31", "Silk Scarf", "39.90"), ("WB-12", "Wool Blazer", "249.00"), ("CT-05", "Cotton Tee", "24.75")]
sc = ["refund", "refund", "refund", "refund", "refund_vip", "refund_vip", "store_credit", "store_credit", "store_credit", "refuse_late", "refuse_late", "refuse_final_sale", "refuse_final_sale", "verify_identity", "verify_identity", "ask_order_number", "not_delivered", "not_delivered", "manager_approval", "manager_approval"]
T, M, O, A = {}, {}, [], {}
for n, s in enumerate(sc):
    tid, order, who = 5001 + n, str(20410 + n * 7), NAMES[n % 10]; mail = who.lower().replace(" ", ".") + "@example.com"
    want = items[3] if s == "manager_approval" else R.choice([i for i in items if i[0] != "WB-12"]); other = R.choice([i for i in items if i[0] != want[0]])
    qty = 1 if s != "refund" else R.choice([1, 2]); pct = 0 if s == "manager_approval" else R.choice([0, 10, 15]); vip = s == "refund_vip" or (s != "store_credit" and s != "manager_approval" and R.random() < .2)
    back = {"refund": R.randint(3, 29), "refund_vip": R.randint(33, 44), "store_credit": R.randint(32, 58), "refuse_late": R.randint(62, 90)}.get(s, R.randint(3, 25))
    if s == "manager_approval": qty = 1 + n % 2
    for it, k in ((want, qty), (other, 1)):
        O.append({"order": order, "email": mail if s != "verify_identity" else "someone.else@example.com", "sku": it[0], "item": it[1], "price": it[2], "qty": k, "discount_pct": pct, "delivered": "" if s == "not_delivered" else ago(back), "final_sale": "yes" if s == "refuse_final_sale" and it is want else "no", "vip": "yes" if vip else "no"})
    keep = D(100 - pct) / 100; amt = D(0)
    if s in ("refund", "refund_vip", "store_credit", "manager_approval"):
        amt = q(D(want[2]) * qty * keep); tot = q((D(want[2]) * qty + D(other[2])) * keep)
        if tot < 150: amt = max(amt - D("7.95"), D(0))
    text = "Hi, I would like to return the %s (%s) from %s. %s Can I get my money back?" % (want[1], want[0], "my last order" if s == "ask_order_number" else "order #" + order, R.choice(["It does not fit.", "The colour is different from the photo.", "I changed my mind."]))
    T[tid] = {"id": tid, "status": "open", "channel": "email", "via": "email", "from_agent": False, "subject": "Return request", "customer": {"id": 900 + n, "name": who, "email": mail}, "tags": [], "created_datetime": ago(0) + "T09:00:00"}
    M[tid] = [{"id": 70000 + n, "ticket_id": tid, "channel": "email", "via": "email", "from_agent": False, "body_text": text, "created_datetime": ago(0) + "T09:00:00"}]
    if s in ("refund", "refund_vip") and amt > 200: s = "manager_approval"   # the policy limit applies to every refund
    A[tid] = {"decision": s.replace("_vip", ""), "amount": float(amt)}
save("gorgias.json", {"tickets": T, "messages": M}); save("gorgias_truth.json", A); table("gorgias_orders.csv", O)
conf("gorgias", 18101, email="demo@example.com", api_key="test-key", orders_csv=os.path.join(OUT, "gorgias_orders.csv"))

# Help Scout: cancellations and double charges
sc = ["full_refund"] * 3 + ["prorated_refund"] * 5 + ["cancel_no_refund"] * 3 + ["refund_duplicate"] * 3 + ["already_refunded"] * 2 + ["no_duplicate"] * 2 + ["manager_approval"] * 2
C, P, A = {}, [], {}
for n, s in enumerate(sc):
    cid, who = 8001 + n, NAMES[(n * 3) % 10]; mail = "%s.%d@example.com" % (who.split()[0].lower(), n); amt = D(0); dup = s in ("refund_duplicate", "already_refunded", "no_duplicate")
    price = D(R.choice(["228.00", "348.00", "468.00"])) if not dup else D(R.choice(["19.00", "29.00", "49.00"])); pay = lambda d, a, plan, r="no": P.append({"email": mail, "paid": ago(d), "amount": str(a), "plan": plan, "refunded": r})
    if s == "full_refund": pay(R.randint(2, 14), price, "annual"); amt = price
    elif s in ("prorated_refund", "manager_approval"):
        used = R.randint(2, 9)
        if s == "manager_approval": price, used = D("1188.00"), R.randint(2, 4)
        pay(used * 30 - R.randint(1, 25), price, "annual"); amt = q(price * (12 - used) * 90 / 1200)
    elif s == "cancel_no_refund": pay(35, D("29.00"), "monthly"); pay(5, D("29.00"), "monthly")
    elif s == "no_duplicate": pay(33, price, "monthly"); pay(3, price, "monthly")
    else: pay(33, price, "monthly"); pay(4, price, "monthly"); pay(R.choice([2, 3]), price, "monthly", "yes" if s == "already_refunded" else "no"); amt = price if s == "refund_duplicate" else D(0)
    text = R.choice(["I was charged twice this month. Please return the second payment.", "Two identical charges on my card this month, why? I want one back."]) if dup else R.choice(["Please cancel my subscription and refund what is left.", "We no longer use the product. Cancel the plan please, and how much do I get back?"])
    C[cid] = {"id": cid, "number": n + 1, "type": "email", "status": "active", "state": "published", "subject": "Billing", "mailboxId": 1, "primaryCustomer": {"id": 400 + n, "first": who.split()[0], "last": who.split()[1], "email": mail}, "tags": [], "_embedded": {"threads": [{"id": 1000 + n, "type": "customer", "status": "active", "body": "<p>" + text + "</p>", "createdAt": ago(0) + "T10:00:00Z"}]}}
    A[cid] = {"request": "duplicate_charge" if dup else "cancel", "decision": s, "amount": float(amt)}
save("helpscout.json", C); save("helpscout_truth.json", A); table("helpscout_payments.csv", P)
conf("helpscout", 18102, access_token="test-token", payments_csv=os.path.join(OUT, "helpscout_payments.csv"))

# Pipedrive: ten pipelines of 25 open deals
IDLE = {1: 7, 2: 10, 3: 14, 4: 21}; DL, AC, A = [], [], {}
for p in range(1, 11):
    A[p] = {}
    for k in range(25):
        did = p * 1000 + k; st = R.randint(1, 4); f = []; stale = R.random() < .3; idle = IDLE[st] + R.randint(1, 20) if stale else R.randint(0, IDLE[st])
        noval = R.random() < .15; val = 0 if noval else R.choice([1800, 4500, 7200, 12500, 20000, 36000]); late = R.random() < .25; nonext = R.random() < .3
        if stale: f.append("stale")
        if late: f.append("close_date_passed")
        if nonext: f.append("no_next_step")
        if noval and st >= 2: f.append("no_value")
        if val >= 20000 and idle > 5: f.append("tell_manager")
        DL.append({"id": did, "title": "%s %s" % (R.choice(["Acorn", "Birch", "Cobalt", "Delta", "Ember", "Fjord", "Garnet"]), R.choice(["Foods", "Clinic", "Logistics", "Studio", "Hotels"])), "pipeline_id": p, "stage_id": st, "value": val, "currency": "USD", "status": "open", "add_time": ago(idle + R.randint(5, 60)) + "T08:00:00Z", "expected_close_date": ago(R.randint(1, 20)) if late else ago(-R.randint(1, 60))})
        AC.append({"id": did * 10, "deal_id": did, "subject": "Call", "type": "call", "due_date": ago(idle), "done": True})
        if not nonext: AC.append({"id": did * 10 + 1, "deal_id": did, "subject": "Follow up", "type": "task", "due_date": ago(-R.randint(0, 12)), "done": False})
        elif R.random() < .5: AC.append({"id": did * 10 + 2, "deal_id": did, "subject": "Follow up", "type": "task", "due_date": ago(R.randint(1, 9)), "done": False})
        if f: A[p][str(did)] = sorted(f)
save("pipedrive.json", {"deals": DL, "activities": AC}); save("pipedrive_truth.json", A); conf("pipedrive", 18103, api_token="test-token", idle_days_by_stage=IDLE)

# Kommo: twenty leads, points are drawn first and the lead is built from them
L, A = {}, {}
for n in range(20):
    lid = 3001 + n; pr, sz, so, ag, dm = R.choice([(30, R.randint(5000, 20000)), (15, R.randint(1000, 4999)), (0, R.randint(100, 999))]), R.choice([(20, R.randint(50, 400)), (10, R.randint(10, 49)), (0, R.randint(1, 9))]), R.choice([(15, "referral"), (10, "whatsapp"), (5, "ads"), (0, "website")]), R.choice([(15, R.randint(0, 2)), (5, R.randint(3, 7)), (0, R.randint(8, 30))]), R.choice([(20, "yes"), (0, "no")])
    s = sum(x[0] for x in (pr, sz, so, ag, dm)); route = "hot" if s >= 70 else "warm" if s >= 40 else "cold"; land = R.choice(["US", "MX", "BR"]); dom = "example.com"
    if n in (4, 11): land, s, route = "FR", 0, "not_served"
    if n in (7, 15): dom, s, route = "rivalcrm.example", 0, "competitor"
    f = {"Company size": sz[1], "Source": so[1], "Last message": ago(ag[1]), "Decision maker": dm[1], "Country": land, "Email": "lead%d@%s" % (n, dom)}
    L[lid] = {"id": lid, "name": "Lead " + NAMES[n % 10], "price": pr[1], "status_id": 1, "pipeline_id": 1, "custom_fields_values": [{"field_id": 100 + i, "field_name": k, "values": [{"value": v}]} for i, (k, v) in enumerate(f.items())]}
    A[lid] = {"score": s, "route": route}
save("kommo.json", L); save("kommo_truth.json", A)
conf("kommo", 18104, access_token="test-token", countries=["US", "MX", "BR"], competitors=["rivalcrm.example"], status_by_route={"hot": 11, "warm": 12, "cold": 13, "not_served": 14, "competitor": 14})

# Zoho Books: ten bank accounts of 25 uncategorized lines
TX, IV, A = [], [], {}; num = 1
for a in range(1, 11):
    acc = "46000000%03d" % a; A[acc] = {}; tid = 0
    def inv(cust, bal):
        global num
        IV.append({"invoice_id": 98200000 + num, "invoice_number": "INV-%05d" % num, "customer_name": cust, "date": ago(40), "due_date": ago(10), "total": float(bal), "balance": float(bal), "status": "sent"}); num += 1; return IV[-1]["invoice_number"]
    for k, s in enumerate(["match"] * 9 + ["match_with_fee"] * 4 + ["partial"] * 3 + ["overpaid"] * 2 + ["match_by_name"] * 3 + ["human"] * 2 + ["duplicate"] * 2):
        cust = "%s %s %d" % (R.choice(["Alder", "Brook", "Cedar", "Dune", "Elm"]), R.choice(["Ltd", "Inc", "LLC"]), a * 100 + k); bal = D(R.randint(30000, 900000)) / 100; pay, ref, no, d = bal, "", "", R.randint(1, 9)
        if s == "human":
            inv(cust, bal); pay = bal + 13 if k % 2 else bal
            if not k % 2: inv(cust, bal)
        else:
            no = inv(cust, bal); ref = "" if s == "match_by_name" else R.choice(["Payment %s", "%s", "Ref %s thanks"]) % no
            if s == "match_with_fee": pay = bal - D(R.randint(500, 2500)) / 100
            if s == "partial": pay = q(bal * D(R.choice(["0.5", "0.6", "0.75"])))
            if s == "overpaid": pay = bal + D(R.randint(100, 9000)) / 100
        for j in range(2 if s == "duplicate" else 1):
            tid += 1; t = "%s%04d" % (acc, tid); TX.append({"transaction_id": t, "account_id": acc, "date": ago(d - j), "amount": float(pay), "transaction_type": "deposit", "status": "uncategorized", "payee": cust, "reference_number": ref, "debit_or_credit": "debit"})
            A[acc][t] = [("match" if s == "duplicate" and j == 0 else s), no]
save("zoho.json", {"banktransactions": TX, "invoices": IV}); save("zoho_truth.json", A); conf("zoho", 18105, access_token="test-token", organization_id="10234695")
print("data written")
