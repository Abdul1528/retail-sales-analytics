"""Basket completion using invoice similarity and frequent purchase rules."""
from collections import defaultdict
from itertools import combinations
from math import ceil
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

from retail_baskets import BASKET_SQL, COLUMNS, apriori, fp_growth
from retail_insights import extract

META = """WITH orders AS (
 SELECT InvoiceNo, MAX(InvoiceDate) purchased, MAX(CustomerID) buyer
 FROM v_sales WHERE InvoiceNo IS NOT NULL GROUP BY InvoiceNo
)
SELECT JSON_ARRAY(InvoiceNo, purchased, buyer) FROM orders"""


def load_orders():
    products = extract(BASKET_SQL, COLUMNS)
    meta = extract(META, ["Invoice", "Day", "Buyer"])
    meta["Day"] = pd.to_datetime(meta.Day)
    by_invoice = defaultdict(set)
    names = {}
    for sku, label, invoices in products.itertuples(index=False, name=None):
        names[sku] = f"{sku} · {label or 'Unnamed'}"
        for invoice in invoices:
            by_invoice[invoice].add(sku)
    orders = meta[meta.Invoice.isin(by_invoice)].sort_values(["Day", "Invoice"]).copy()
    orders["Items"] = orders.Invoice.map(by_invoice)
    return orders, names


class Recommender:
    def __init__(self, baskets):
        self.codes = sorted(set().union(*baskets))
        self.pos = {c:i for i,c in enumerate(self.codes)}
        self.n = len(baskets)
        if self.n < 2 or len(self.codes) < 2:
            raise ValueError("Insufficient basket history")
        ids = [self.pos[c] for row in baskets for c in row]
        offsets = np.cumsum([0] + [len(row) for row in baskets])
        self.matrix = csr_matrix((np.ones(len(ids)), ids, offsets),
                                 shape=(self.n, len(self.codes))).T.tocsr()
        self.invoices = self.matrix.T.tocsr()
        self.freq = np.diff(self.matrix.indptr)
        self.popular = np.argsort(-self.freq, kind="stable")
        self.rules = defaultdict(list)
        minimum = ceil(self.n/100)
        counts = apriori(baskets, minimum)
        if counts != fp_growth(baskets, minimum):
            raise ValueError("Rule counts disagree")
        for key, count in counts.items():
            if len(key) < 2:
                continue
            for item in key:
                left = tuple(i for i in key if i != item)
                j = self.pos[item]
                conf = count / counts[left]
                if conf * self.n > self.freq[j]:
                    self.rules[left].append((j, conf, count))

    def rank(self, seeds, k, method="Hybrid", exclude=()):
        known = sorted(set(seeds).intersection(self.pos))
        blocked = set(exclude).union(seeds)
        out = []
        size = len(self.codes)
        if known and method != "Popular":
            idx = [self.pos[c] for c in known]
            joint = (self.matrix[idx] @ self.invoices).toarray()
            cosine = joint / np.sqrt(self.freq[idx, None] * self.freq)
            cosine[joint < 3] = 0
            similarity = cosine.mean(axis=0)
            conf = np.zeros(size)
            reasons = {}
            for length in (1, 2):
                for left in combinations(known, length):
                    for j, value, count in self.rules.get(left, ()):
                        if value > conf[j]:
                            conf[j] = value
                            reasons[j] = (left, count)
            scores = similarity if method == "Cosine" else .5 * (similarity + conf)
            for j in np.argsort(-scores, kind="stable"):
                if scores[j] <= 0 or len(out) >= k:
                    break
                code = self.codes[j]
                if code in blocked:
                    continue
                if method == "Hybrid" and j in reasons:
                    left, count = reasons[j]
                    why = f"{' + '.join(left)} → {code} · {count:,} baskets · {conf[j]:.1%} confidence"
                else:
                    best = cosine[:, j].argmax()
                    why = f"With {known[best]} in {int(joint[best,j]):,} baskets"
                out.append((code, float(scores[j]), why))
                blocked.add(code)
        for j in self.popular:
            if len(out) >= k:
                break
            if self.codes[j] not in blocked:
                out.append((self.codes[j], None, f"Popular · {self.freq[j]:,} baskets"))
        return out


def evaluate(orders):
    cutoff = orders.Day.max().normalize() - pd.Timedelta(days=59)
    model = Recommender(orders.loc[orders.Day < cutoff, "Items"].tolist())
    rng = np.random.default_rng(42)
    examples = []
    for row in orders.loc[orders.Day >= cutoff, "Items"]:
        if len(row) >= 2:
            seed = str(rng.choice(sorted(row)))
            examples.append((seed, row - {seed}))
    if not examples:
        raise ValueError("No test baskets")
    results = []
    for method in ("Popular", "Cosine", "Hybrid"):
        picks = {}
        stats = []
        for seed, actual in examples:
            if seed not in picks:
                picks[seed] = {r[0] for r in model.rank([seed], 5, method)}
            hits = len(picks[seed] & actual)
            stats.append([hits/5, hits/len(actual), float(hits > 0)])
        results.append([method, *np.mean(stats, axis=0)])
    return cutoff, len(examples), pd.DataFrame(results, columns=["Method","Precision@5","Recall@5","Hit rate"])
