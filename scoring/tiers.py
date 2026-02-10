"""Tier classification for lead scoring."""


def assign_tier(score):
    """Assign a tier based on the lead's score.

    Tiers:
        Hot:          >= 80
        Warm:         >= 60
        Cold:         >= 40
        Unqualified:  < 40
    """
    if score >= 80:
        return "Hot"
    elif score >= 60:
        return "Warm"
    elif score >= 40:
        return "Cold"
    else:
        return "Unqualified"
