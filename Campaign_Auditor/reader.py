"""Turns a creator's posts into the arrays that the checks need."""
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression


class Reader:
    """Turns titles into numbers, so two titles can be compared."""
    def fit(self, d):
        s = d.sample(min(30000, len(d)), random_state=0)
        t = s.title.fillna("").str.lower()
        self.words = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=20, max_features=40000, sublinear_tf=True)
        self.squeeze = TruncatedSVD(80, random_state=0)
        e = self._unit(self.squeeze.fit_transform(self.words.fit_transform(t)))
        self.topic = LogisticRegression(max_iter=300, C=3).fit(e, s.topics)
        return self

    @staticmethod
    def _unit(e):
        return e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9)

    def histories(self, d):
        t = d.title.fillna("").str.lower()
        e = self._unit(self.squeeze.transform(self.words.transform(t)))
        q = self.topic.predict_proba(e)
        day = (d.publishedAt.dt.normalize() - pd.Timestamp("2025-01-01")).dt.days.values
        indic = t.str.contains("[\u0900-\u0D7F]").values.astype(float)
        return {c: dict(day=day[i], views=d.views.values[i].astype(float), likes=d.likes.values[i].astype(float),
                        seconds=d.duration.values[i].astype(float), indic=indic[i], text=e[i], topic=q[i])
                for c, i in d.groupby("channel_id").indices.items()}
