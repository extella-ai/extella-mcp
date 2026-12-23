"""Every program against every synthetic case, without a model. mock_servers.py must be running."""
import importlib.util, json, os
H = os.path.dirname(os.path.abspath(__file__))
def fn(p):
    s = importlib.util.spec_from_file_location(p, os.path.join(H, p, "expert.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return next(v for k, v in vars(m).items() if k.startswith(p))
truth = lambda p: json.load(open(os.path.join(H, "data", p + "_truth.json")))
def show(p, ok, n, bad): print("%-10s %d of %d" % (p, ok, n), bad[:3] or "")
if __name__ == "__main__":
    T = truth("gorgias"); f = fn("gorgias"); r = {k: f(int(k)) for k in T}; b = [(k, r[k], T[k]) for k in T if (r[k]["decision"], r[k]["amount"]) != (T[k]["decision"], T[k]["amount"])]; show("gorgias", len(T) - len(b), len(T), b)
    T = truth("helpscout"); f = fn("helpscout"); r = {k: f(int(k), T[k]["request"], f(int(k))["customer_text"]) for k in T}; b = [(k, r[k], T[k]) for k in T if (r[k]["decision"], r[k]["amount"]) != (T[k]["decision"], T[k]["amount"])]; show("helpscout", len(T) - len(b), len(T), b)
    T = truth("pipedrive"); f = fn("pipedrive"); b = [(k, d) for k in T for d in [f(int(k), full=True)["flags_by_deal"]] if d != T[k]]; show("pipedrive", len(T) - len(b), len(T), b)
    T = truth("kommo"); r = {str(x["id"]): x for x in fn("kommo")([int(k) for k in T])["leads"]}; b = [(k, r[k], T[k]) for k in T if (r[k]["score"], r[k]["route"]) != (T[k]["score"], T[k]["route"])]; show("kommo", len(T) - len(b), len(T), b)
    T = truth("zoho"); f = fn("zoho"); b = [(k, [(t, d[t], T[k][t]) for t in T[k] if d[t] != T[k][t]]) for k in T for d in [f(k, full=True)["all"]] if d != T[k]]; show("zoho", len(T) - len(b), len(T), b)
    f = fn("helpscout"); g = [f(8012), f(8012, "cancel"), f(8012, "cancel", "please cancel my plan")]; print("helpscout refuses without a true quote:", all("customer_text" in x for x in g))
    print("write=true without allow_write writes nothing:", [fn("gorgias")(5019, True)["written"], f(8005, "cancel", f(8005)["customer_text"], True)["written"], fn("pipedrive")(1, write=True)["written"], fn("kommo")([3001], True)["written"]])
