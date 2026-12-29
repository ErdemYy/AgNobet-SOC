"""Marks of a model beside those of the rules, as periods on one time axis. Only counts and times:
neither side is called right."""

JOIN = 60  # marks at most this many seconds apart are one period, for both sides


def together(marks, join=JOIN):
    """Sorted (begin, end, item) as periods: (begin, end, [items])."""
    out = []
    for begin, end, item in sorted(marks, key=lambda m: m[:2]):
        if out and begin - out[-1][1] <= join:
            out[-1][1] = max(out[-1][1], end)
            out[-1][2].append(item)
        else:
            out.append([begin, end, [item]])
    return out


def meets(period, others):
    return any(
        period["from"] <= o["to"] + JOIN and o["from"] <= period["to"] + JOIN for o in others
    )


def compare(model, rules):
    """Periods, not minutes: how many the two sides share and how many only one of them has."""
    shared = [p for p in model if meets(p, rules)]
    alone = [p for p in rules if not meets(p, model)]
    return {
        "modelPeriods": len(model),
        "rulePeriods": len(rules),
        "both": len(shared),
        "onlyModel": len(model) - len(shared),
        "onlyRules": len(alone),
    }
