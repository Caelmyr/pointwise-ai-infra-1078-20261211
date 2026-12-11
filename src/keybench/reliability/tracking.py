"""Piece-pair tracking strength between the two reference rounds.

A standard piece contributes one valid pair when each round offers exactly
one trustworthy, distinct physical stroke.  The tracking strength is the
Pearson product-moment correlation of the paired readings, expressed in
basis points (+-10000).  Each round is judged against its own zero point and
span: translating a round or rescaling it by a positive factor never changes
the conclusion.  Threshold decisions use exact integer arithmetic so the
displayed basis-point value is never coarsely rounded before comparison.
"""

import math

from keybench.values import Problem


# Reasons that keep a single piece from supplying a pair.
MISSING_ROUND = "missing_round"
AMBIGUOUS_ROUND = "ambiguous_round"
SHARED_IMPACT = "shared_impact"

# Group-level reasons once the usable pairs are known.
INSUFFICIENT_PAIRS = "insufficient_pairs"
NO_VARIATION = "no_reading_variation"
BELOW_THRESHOLD = "tracking_below_threshold"
ACCEPTED = "tracking_accepted"


def piece_pairs(rows):
    """Collapse reports to one physical stroke per piece and round.

    Returns ``(pairs, exclusions)`` where ``pairs`` holds ``(first, second)``
    score tuples for pieces with one trustworthy, distinct stroke in each
    round, and ``exclusions`` maps every unusable piece to its reason.
    Mirrored reports sharing an impact count as a single physical stroke.
    """
    pieces = {}
    for row in rows:
        rounds = pieces.setdefault(row["piece"], {1: {}, 2: {}})
        strokes = rounds[row["round"]]
        previous = strokes.setdefault(row["impact"], row["score"])
        if previous != row["score"]:
            raise Problem(f"impact {row['impact']} carries conflicting scores", 409)
    pairs = []
    exclusions = {}
    for piece in sorted(pieces):
        rounds = pieces[piece]
        if not rounds[1] or not rounds[2]:
            exclusions[piece] = MISSING_ROUND
            continue
        if len(rounds[1]) != 1 or len(rounds[2]) != 1:
            exclusions[piece] = AMBIGUOUS_ROUND
            continue
        first_impact, first_score = next(iter(rounds[1].items()))
        second_impact, second_score = next(iter(rounds[2].items()))
        if first_impact == second_impact:
            exclusions[piece] = SHARED_IMPACT
            continue
        pairs.append((first_score, second_score))
    return pairs, exclusions


def _centered_sums(pairs):
    count = len(pairs)
    sum_x = sum(x for x, _ in pairs)
    sum_y = sum(y for _, y in pairs)
    sum_xx = sum(x * x for x, _ in pairs)
    sum_yy = sum(y * y for _, y in pairs)
    sum_xy = sum(x * y for x, y in pairs)
    # Centered moments multiplied through by ``count`` so they stay integral.
    var_x = count * sum_xx - sum_x * sum_x
    var_y = count * sum_yy - sum_y * sum_y
    cov_xy = count * sum_xy - sum_x * sum_y
    return var_x, var_y, cov_xy


def tracking_bps(pairs):
    """Return the rounded correlation in basis points, or None without variation."""
    var_x, var_y, cov_xy = _centered_sums(pairs)
    if var_x <= 0 or var_y <= 0:
        return None
    correlation = cov_xy / math.sqrt(var_x * var_y)
    return max(-10000, min(10000, round(correlation * 10000)))


def moments_meet_threshold(var_x, var_y, cov_xy, accept_bps):
    """Exact integer test of ``correlation >= accept_bps / 10000``.

    The square root and the basis-point rounding are both avoided: every term
    is an integer and both sides of the squared inequality are non-negative.
    """
    if var_x <= 0 or var_y <= 0 or cov_xy < 0:
        return False
    scaled = 10000 * cov_xy
    return scaled * scaled >= accept_bps * accept_bps * var_x * var_y


def meets_threshold(pairs, accept_bps):
    """Exact threshold test for a set of centered integer reading pairs."""
    var_x, var_y, cov_xy = _centered_sums(pairs)
    return moments_meet_threshold(var_x, var_y, cov_xy, accept_bps)


def round_scores(rows, round_number):
    """Distinct physical strokes of one round, keyed by impact then scored."""
    strokes = {}
    for row in rows:
        if row["round"] == round_number:
            strokes.setdefault(row["impact"], row["score"])
    return sorted(strokes.values())
