"""Invoice-level frequent itemsets. Both algorithms return exact integer counts."""
from collections import Counter, defaultdict
from itertools import combinations
from math import ceil
import pandas as pd

BASKET_SQL = """
WITH products AS (
 SELECT StockCode, MAX(Description) label, JSON_ARRAYAGG(InvoiceNo) invoices
 FROM v_sales
 WHERE InvoiceNo IS NOT NULL AND Quantity > 0 AND StockCode <> ''
 AND UPPER(StockCode) NOT IN ('POST','DOT','M','C2','BANK CHARGES','AMAZONFEE','S','B')
 AND LEFT(UPPER(StockCode),5) <> 'GIFT_'
 GROUP BY StockCode
)
SELECT JSON_ARRAY(StockCode,label,invoices) FROM products
"""
COLUMNS = ["Code", "Label", "Invoices"]


def baskets(data):
    items = defaultdict(set)
    names = {}
    for code, label, invoices in data.itertuples(index=False, name=None):
        names[code] = f"{code} · {label or 'Unnamed'}"
        for invoice in invoices:
            items[invoice].add(code)
    return list(items.values()), names


def apriori(rows, minimum):
    # Vertical invoice bitsets speed up support counting after candidate pruning.
    bits = defaultdict(int)
    for i, row in enumerate(rows):
        flag = 1 << i
        for code in row:
            bits[code] |= flag
    counts = {(c,): v.bit_count() for c, v in bits.items() if v.bit_count() >= minimum}
    level = sorted(counts)
    for size in (2, 3):
        prefixes = defaultdict(list)
        for key in level:
            prefixes[key[:-1]].append(key[-1])
        level = []
        for prefix, suffixes in prefixes.items():
            for a, b in combinations(suffixes, 2):
                key = prefix + (a, b)
                if size == 3 and (a, b) not in counts:
                    continue
                common = bits[a] & bits[b]
                if prefix:
                    common &= bits[prefix[0]]
                n = common.bit_count()
                if n >= minimum:
                    counts[key] = n
                    level.append(key)
    return counts


def fp_growth(rows, minimum):
    counts = {}

    def grow(paths, suffix):
        totals = Counter()
        for path, weight in paths:
            for item in path:
                totals[item] += weight
        order = sorted((i for i in totals if totals[i] >= minimum), key=lambda i: (-totals[i], i))
        ranks = {item: rank for rank, item in enumerate(order)}
        # Prefix tree stored as edges (parent index, item) and node arrays.
        edges, header = {}, defaultdict(list)
        parents, labels, weights = [0], [None], [0]
        for path, weight in paths:
            parent = 0
            for item in sorted((i for i in path if i in ranks), key=ranks.get):
                edge = (parent, item)
                if edge not in edges:
                    edges[edge] = len(parents)
                    header[item].append(len(parents))
                    parents.append(parent)
                    labels.append(item)
                    weights.append(0)
                parent = edges[edge]
                weights[parent] += weight
        for item in reversed(order):
            key = suffix + (item,)
            counts[tuple(sorted(key))] = totals[item]
            if len(key) == 3:
                continue
            conditional = []
            for node in header[item]:
                parent = parents[node]
                path = []
                while parent:
                    path.append(labels[parent])
                    parent = parents[parent]
                if path:
                    conditional.append((path, weights[node]))
            if conditional:
                grow(conditional, key)

    grow([(row, 1) for row in rows], ())
    return counts


def mine(data):
    rows, names = baskets(data)
    if not rows:
        raise ValueError("No eligible baskets")
    n = len(rows)
    minimum = ceil(n / 100)
    counts = apriori(rows, minimum)
    if counts != fp_growth(rows, minimum):
        raise ValueError("Algorithm counts disagree. Results withheld.")
    records = []
    for key, count in sorted(counts.items()):
        if len(key) < 2:
            continue
        for item in key:
            left = tuple(c for c in key if c != item)
            confidence = count / counts[left]
            records.append((" + ".join(names[i] for i in left), names[item], len(key),
                            count, count/n, confidence, confidence*n/counts[(item,)]))
    rules = pd.DataFrame(records, columns=["If basket contains", "Also purchased", "Size",
                                           "Baskets", "Support", "Confidence", "Lift"])
    return n, len(names), sum(map(len, rows)), Counter(map(len, counts)), rules
