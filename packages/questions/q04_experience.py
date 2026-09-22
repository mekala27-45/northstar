"""Adjusted review associations and heldout Portuguese text classification."""

from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from statsmodels.stats.multitest import multipletests

from .common import chart, evidence, question, table

SQL = """-- Each order contributes one review outcome after its review observation window.
SELECT order_id,purchase_timestamp,seller_id,category,payment_type,installments,
item_value,freight_value,distance_km,weight_g,customer_state,seller_state,
is_late::INT is_late,review_score,review_text
FROM metric_orders WHERE delivered_order AND review_observed AND review_score IS NOT NULL
ORDER BY purchase_timestamp,order_id
"""

GLOSSARY = {
    "atras": "delay or late",
    "entreg": "delivery",
    "produto": "product",
    "receb": "received",
    "quebrad": "broken",
    "defeito": "defect",
    "excelente": "excellent",
    "bom": "good",
    "recomendo": "I recommend",
    "não": "not",
}


def english_gloss(text: str) -> str:
    words = [english for term, english in GLOSSARY.items() if term in str(text).lower()]
    return (
        "Verified term gloss: " + ", ".join(words)
        if words
        else "English gloss unavailable; original Portuguese retained."
    )


def run(root: Path, conn: duckdb.DuckDBPyConnection, metadata: dict[str, Any]) -> dict[str, Any]:
    frame = conn.execute(SQL).df()
    frame["freight_ratio"] = frame.freight_value / np.maximum(frame.item_value, 1)
    frame["log_item_value"] = np.log1p(frame.item_value)
    frame["log_distance"] = np.log1p(frame.distance_km.clip(lower=0))
    design = frame[["is_late", "freight_ratio", "installments", "log_item_value", "log_distance"]].copy()
    for column, limit in (("category", 15), ("seller_id", 30), ("payment_type", 8)):
        values = frame[column].fillna("unknown")
        design[column] = values.where(values.isin(values.value_counts().head(limit).index), "other")
    design = pd.get_dummies(design, drop_first=True, dtype=float).fillna(0).astype(float)
    fit = sm.OLS(frame.review_score.to_numpy(), sm.add_constant(design)).fit(
        cov_type="cluster", cov_kwds={"groups": frame.seller_id}
    )
    intervals = fit.conf_int()
    drivers = pd.DataFrame(
        {
            "feature": fit.params.index,
            "coefficient": fit.params.values,
            "lower": intervals[0].values,
            "upper": intervals[1].values,
            "p_value": fit.pvalues.values,
        }
    )
    drivers["bh_adjusted_p"] = multipletests(drivers.p_value.fillna(1), method="fdr_bh")[1]
    main_drivers = drivers[
        drivers.feature.isin(["is_late", "freight_ratio", "installments", "log_item_value", "log_distance"])
    ].copy()
    propensity_X = design.drop(columns=["is_late"])
    propensity = (
        LogisticRegression(max_iter=2000, C=0.2)
        .fit(propensity_X, frame.is_late.astype(int))
        .predict_proba(propensity_X)[:, 1]
    )
    trimmed = np.clip(propensity, 0.05, 0.95)
    treated = frame.is_late.to_numpy().astype(bool)
    outcome = frame.review_score.to_numpy()

    def adjusted(indices: np.ndarray[Any, Any]) -> float:
        t, y, p = treated[indices], outcome[indices], trimmed[indices]
        return float(np.average(y[t], weights=1 / p[t]) - np.average(y[~t], weights=1 / (1 - p[~t])))

    adjusted_difference = adjusted(np.arange(len(frame)))
    rng = np.random.default_rng(42)
    boot = np.asarray([adjusted(rng.integers(0, len(frame), len(frame))) for _ in range(200)])
    naive = float(outcome[treated].mean() - outcome[~treated].mean())
    interval = np.quantile(boot, [0.025, 0.975])
    pooled_variance = float(np.var(outcome, ddof=1))
    minimum_effect = 0.15
    sample_per_arm = int(
        np.ceil(2 * (norm.ppf(0.975) + norm.ppf(0.8)) ** 2 * pooled_variance / minimum_effect**2)
    )
    causal = {
        "naive_difference": naive,
        "adjusted_difference": adjusted_difference,
        "lower": float(interval[0]),
        "upper": float(interval[1]),
        "propensity_clipped_share": float(((propensity < 0.05) | (propensity > 0.95)).mean()),
        "experimental_mde_stars": minimum_effect,
        "randomized_experiment_orders_per_arm": sample_per_arm,
        "alpha": 0.05,
        "power": 0.8,
        "readout_calculator": "Unavailable in this workspace; normal-approximation power formula is implemented locally.",
    }
    # Order scores may average multiple reviews; exact-star NLP labels come from review grain.
    text = conn.execute("""SELECT o.order_id,r.review_id,r.review_answer_timestamp label_available_at,
        r.review_score,coalesce(r.review_comment_message,'') review_text
        FROM fact_reviews r JOIN metric_orders o USING(order_id)
        WHERE o.review_observed AND o.delivered_order AND r.review_score IS NOT NULL
        AND r.review_answer_timestamp <= (SELECT max(date)+INTERVAL 1 DAY FROM dim_date)
        ORDER BY r.review_answer_timestamp,r.review_id""").df()
    text = text[text.review_text.str.strip().str.len() > 5].copy()
    text = text.drop_duplicates("review_text", keep="first")
    cut = int(len(text) * 0.8)
    train, test = text.iloc[:cut], text.iloc[cut:]
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.98,
        max_features=18000,
        strip_accents="unicode",
        sublinear_tf=True,
    )
    train_X = vectorizer.fit_transform(train.review_text)
    test_X = vectorizer.transform(test.review_text)
    model = LogisticRegression(max_iter=1000, C=2).fit(train_X, train.review_score.astype(int))
    prediction = model.predict(test_X)
    labels = [1, 2, 3, 4, 5]
    majority = int(train.review_score.mode().iloc[0])
    baseline_pred = np.repeat(majority, len(test))
    scorecard = pd.DataFrame(
        [
            {
                "path": "majority_star",
                "status": "measured",
                "accuracy": accuracy_score(test.review_score, baseline_pred),
                "macro_f1": f1_score(
                    test.review_score, baseline_pred, labels=labels, average="macro", zero_division=0
                ),
                "holdout_reviews": len(test),
            },
            {
                "path": "tfidf_logistic",
                "status": "measured",
                "accuracy": accuracy_score(test.review_score, prediction),
                "macro_f1": f1_score(
                    test.review_score, prediction, labels=labels, average="macro", zero_division=0
                ),
                "holdout_reviews": len(test),
            },
            {
                "path": "multilingual_local",
                "status": "unavailable: no configured local model weights",
                "accuracy": None,
                "macro_f1": None,
                "holdout_reviews": 0,
            },
        ]
    )
    confusion = pd.DataFrame(
        confusion_matrix(test.review_score, prediction, labels=labels),
        columns=[f"predicted_{v}" for v in labels],
    )
    confusion.insert(0, "actual_star", labels)
    low = text[text.review_score <= 2]
    topic_vec = TfidfVectorizer(
        max_features=5000,
        min_df=3 if len(low) >= 20 else 1,
        max_df=0.85,
        strip_accents="unicode",
        ngram_range=(1, 2),
    )
    low_X = topic_vec.fit_transform(low.review_text)
    topic_count = min(5, len(low) - 1, low_X.shape[1] - 1)
    nmf = NMF(n_components=topic_count, random_state=42, max_iter=400, init="nndsvda")
    weights = nmf.fit_transform(low_X)
    terms = topic_vec.get_feature_names_out()
    assigned = weights.argmax(axis=1)
    topics = []
    for index in range(topic_count):
        top_terms = ", ".join(terms[nmf.components_[index].argsort()[-7:][::-1]])
        candidates = np.where(assigned == index)[0]
        examples = candidates[np.argsort(weights[candidates, index])[-3:][::-1]]
        for rank, row_index in enumerate(examples, 1):
            snippet = str(low.iloc[row_index].review_text)[:240]
            topics.append(
                {
                    "topic": index + 1,
                    "top_terms": top_terms,
                    "share_low_reviews": float(np.mean(assigned == index)),
                    "example": rank,
                    "portuguese": snippet,
                    "english_gloss": english_gloss(snippet),
                }
            )
    topic_table = pd.DataFrame(topics)
    sentiment = scorecard[scorecard.path == "tfidf_logistic"].iloc[0]
    evidence(root, conn, "q04_experience", SQL)
    return question(
        4,
        "experience",
        "Why are customers unhappy?",
        f"Late delivery is associated with {adjusted_difference:.2f} review stars after weighting; Portuguese text predicts the exact star rating with heldout macro F1 {sentiment.macro_f1:.3f}.",
        "A multivariate linear review model includes lateness, freight ratio, category, seller, payment type, installments, item value and distance. Intervals cluster by seller; coefficient comparisons use Benjamini-Hochberg adjustment. Propensity weighting uses pre-delivery variables with clipped overlap weights. The text classifier deduplicates exact comments, trains on early reviews, and evaluates later reviews. NMF topics use only low-score comments and retain their discovered terms.",
        [
            "The weighted difference is observational and cannot establish that lateness causes lower ratings; unmeasured product quality can confound it.",
            "The bootstrap samples orders rather than seller clusters, so its interval can understate dependence. Frequent sellers are controlled separately; remaining seller IDs share an other category.",
            "English glosses are verified term glossaries, not full translations. Multilingual weights and BERTopic embeddings are unavailable; the scored path is offline TF-IDF.",
            f"A randomized delivery intervention targeting a {minimum_effect:.2f}-star effect would need approximately {sample_per_arm:,} orders per arm under the stated variance and normal approximation. The external readout calculator was not available.",
        ],
        "Better delivery and product experiences can protect future purchases and delivered value.",
        [
            chart(
                "review-drivers",
                "Which review associations survive adjustment?",
                "bar",
                main_drivers,
                "feature",
                [("coefficient", "Adjusted coefficient")],
                f"The lateness coefficient is {float(drivers.loc[drivers.feature == 'is_late', 'coefficient'].iloc[0]):.2f} stars, with seller-clustered intervals in the table.",
                SQL,
            ),
            chart(
                "sentiment-scorecard",
                "Does review text predict star ratings beyond a majority guess?",
                "bar",
                scorecard[scorecard.status == "measured"],
                "path",
                [("accuracy", "Accuracy"), ("macro_f1", "Macro F1")],
                f"Heldout macro F1 is {sentiment.macro_f1:.3f} for the exact-star text classifier.",
                "Text split and evaluation: packages/questions/q04_experience.py",
                "percent",
            ),
            chart(
                "review-confusion",
                "Where does the text classifier confuse ratings?",
                "heatmap",
                confusion,
                "actual_star",
                [(str(c), str(c).replace("_", " ")) for c in confusion if c != "actual_star"],
                f"The confusion matrix scores {len(test):,} later, distinct review comments.",
                "Heldout confusion_matrix over actual star labels",
            ),
        ],
        SQL,
        {
            "adjusted_comparison": causal,
            "sentiment_path": "tfidf_logistic",
            "sentiment_accuracy": float(sentiment.accuracy),
            "sentiment_macro_f1": float(sentiment.macro_f1),
            "review_model_r_squared": float(fit.rsquared),
            "review_orders": len(frame),
            "text_train_reviews": len(train),
            "text_test_reviews": len(test),
            "topics_path": "NMF",
            "multilingual_status": "unavailable",
            "bertopic_status": "unavailable",
        },
        [
            table("Review driver coefficients and intervals", drivers),
            table("Sentiment scorecard by path", scorecard),
            table("Discovered low-review topics", topic_table),
            table("Naive and adjusted observational comparison", pd.DataFrame([causal])),
        ],
    )
