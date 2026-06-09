from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from research.market_state_dependencies import require_exact_dependencies

HMM_OBSERVATION_COLUMNS = ["log_return_1", "rolling_volatility", "garch_volatility_forecast", "trend_slope"]


def fit_gaussian_hmm(features: pd.DataFrame, n_components: int = 4, random_state: int = 42):
    require_exact_dependencies()
    from hmmlearn.hmm import GaussianHMM

    clean = features[HMM_OBSERVATION_COLUMNS].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    scaler = StandardScaler()
    observations = scaler.fit_transform(clean.to_numpy(dtype=float))
    model = GaussianHMM(
        n_components=n_components,
        covariance_type="full",
        n_iter=250,
        random_state=random_state,
        min_covar=1e-5,
    )
    model.fit(observations)
    probabilities = model.predict_proba(observations)
    hidden_states = model.predict(observations)
    prob_df = pd.DataFrame(probabilities, columns=[f"hmm_prob_{i}" for i in range(n_components)], index=features.index)
    prob_df.insert(0, "hmm_hidden_state", hidden_states)
    transition_df = pd.DataFrame(
        model.transmat_,
        index=[f"hidden_state_{i}" for i in range(n_components)],
        columns=[f"hidden_state_{i}" for i in range(n_components)],
    )
    enriched = pd.concat([features.reset_index(drop=True), prob_df.reset_index(drop=True)], axis=1)
    for i in range(n_components, 4):
        enriched[f"hmm_prob_{i}"] = 0.0
    return model, scaler, enriched, transition_df
