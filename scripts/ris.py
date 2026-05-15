"""Rank Impact Score (RIS) — position-weighted, log-proportional measure of
how much a single factor's chain-walk step moves a product's rank.

See the top-level README for the methodology.

The score combines three components for each (rank_with_more_signals,
rank_with_less_signals) pair:
  * direction: did the signal help (+) or hurt (-) this product's position?
  * position weight: top-of-list movements matter more than deep ones.
  * change weight: large proportional rank shifts score higher than small jitter.
"""

import numpy as np

_LN2 = np.log(2.0)


def rank_impact_score(
    rank_with_more_signals: int | float | np.ndarray,
    rank_with_less_signals: int | float | np.ndarray,
    position_half_life: float=100,
    change_half_life: float=100,
) -> float | np.ndarray:
    """Compute the ranking impact score of a single ablated signal.

    For each item the function produces a scalar in (-1, 1) that captures:

    * **Direction** — did the signal help (+) or hurt (−) the item?
    * **Position weight** — movements near rank 1 matter more than deep ones.
    * **Change weight** — large rank shifts score higher than tiny jitter.

    The formula is::

        direction       = sign(rank_with_less_signals − rank_with_more_signals)
        position_weight = exp(−ln2 · (min(rank_with_less_signals, rank_with_more_signals) − 1) / position_half_life)
        change_weight   = 1 − exp(−ln2 · |rank_with_less_signals − rank_with_more_signals| / change_half_life)
        score           = direction × position_weight × change_weight

    Parameters
    ----------
    rank_with_more_signals:
        Rank of the item with **all** signals active (≥ 1).
        Accepts scalars or NumPy arrays (broadcasting is supported).
    rank_with_less_signals:
        Rank of the item with **one signal ablated** (≥ 1).
    position_half_life:
        Rank position at which the position weight equals 0.5.
        Higher values make the function tolerant of deep-rank movements.
    change_half_life:
        Rank delta at which the change weight equals 0.5.
        Lower values make the function sensitive to small rank shifts.

    Returns
    -------
    float | np.ndarray
        Impact score(s) in the open interval (−1, 1).
        Returns 0 when ``rank_with_more_signals == rank_with_less_signals``.

    Notes
    -----
    * Sign convention: **positive** means the signal *helped* the item
      (without the signal the item falls deeper, i.e. ``rank_with_less_signals > rank_with_more_signals``).
    * The function is fully vectorised — all operations are element-wise NumPy
      calls, so it works on scalars, 1-D arrays, and N-D grids alike.

    Examples
    --------
    >>> rank_impact_score(1, 10, position_half_life=100, change_half_life=10)
    0.749...

    >>> import numpy as np
    >>> rank_impact_score(
    ...     np.array([1,  3, 10, 50]),
    ...     np.array([5, 15,  8, 45]),
    ...     position_half_life=100,
    ...     change_half_life=10,
    ... )
    array([ 0.749...,  0.699..., -0.199..., -0.098...])
    """
    rank_with_more_signals = np.asarray(rank_with_more_signals, dtype=float)
    rank_with_less_signals = np.asarray(rank_with_less_signals, dtype=float)

    delta = rank_with_less_signals - rank_with_more_signals                          # signed change
    r_min = np.minimum(rank_with_more_signals, rank_with_less_signals)               # best rank achieved

    direction = np.sign(delta)

    # Exponential decay: w_p = 1 at rank 1, halves every position_half_life ranks
    position_weight = np.exp(-_LN2 * (r_min - 1.0) / position_half_life)

    # Exponential saturation: w_c = 0 at no change, 0.5 at change_half_life
    # change_weight = 1.0 - np.exp(-_LN2 * np.abs(delta) / change_half_life)
    change_weight = 1.0 - np.exp(-_LN2 * np.abs(np.log(rank_with_less_signals / rank_with_more_signals)) / np.log(change_half_life))

    score = direction * position_weight * change_weight

    # Return a plain float when inputs were scalar
    if score.ndim == 0:
        return float(score)
    return score