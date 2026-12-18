"""Deterministic K-Means comparison for customer-level purchase features."""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def compare(features):
    x = StandardScaler().fit_transform(np.log1p(features))
    limit = min(8, len(x) - 1, len(np.unique(x, axis=0)))
    scores, groups = [], {}
    with threadpool_limits(limits=1):
        for k in range(2, limit + 1):
            model = KMeans(n_clusters=k, random_state=42, n_init=20).fit(x)
            labels = model.labels_
            score = silhouette_score(x, labels)
            # Number groups by descending median spend for consistent presentation.
            order = features.groupby(labels).Gross.median().sort_values(ascending=False)
            groups[k] = np.array([f"Group {i+1}" for i in order.index.get_indexer(labels)])
            scores.append((k, score, model.inertia_, np.bincount(labels).min()))
    return pd.DataFrame(scores, columns=["K", "Silhouette", "Inertia", "Smallest group"]), groups
