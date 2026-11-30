"""Resolve department headings within page/section boundaries; never borrow the first heading."""

import re

DEPARTMENT = re.compile(r"([一-龥]{2,8}科)就诊指南")


def department_context(anchors, evidence):
    def page(anchor):
        match = re.search(r"#p(\d+)(?:[.]|$)", anchor.get("anchor_id", ""))
        return int(match.group(1)) if match else None

    index = next(
        (i for i, a in enumerate(anchors) if a.get("anchor_id") == evidence.get("anchor_id")), -1
    )
    headings = [(i, a) for i, a in enumerate(anchors) if a.get("kind") in {"heading", "section"}]
    number = page(evidence)

    def level(anchor):
        match = re.match(r"\s*(\d+(?:\.\d+)+)", anchor.get("text", ""))
        return match.group(1).count(".") + 1 if match else 1

    if number is not None:
        same = [(i, a) for i, a in headings if page(a) == number]
        if same and evidence.get("anchor_id", "").endswith(".pre"):
            minimum = min(level(a) for _, a in same)
            same = [(i, a) for i, a in same if level(a) == minimum]
        if len(same) == 1:
            # PDF preamble is emitted before the only heading on that page.
            selected = same[0][1]
        elif same:
            if evidence.get("anchor_id", "").endswith(".pre"):
                return None  # A whole-page preamble spans multiple headings; scope is ambiguous.
            prior = [(i, a) for i, a in same if i < index]
            selected = prior[-1][1] if prior else None
        else:
            prior = [
                (page(a), i, a) for i, a in headings if page(a) is not None and page(a) < number
            ]
            selected = max(prior, key=lambda x: (x[0], x[1]))[2] if prior else None
    else:
        prior = [a for i, a in headings if i < index]
        selected = prior[-1] if prior else None
    if selected:
        # Subsections inherit their parent chapter; a new top-level heading ends it.
        while level(selected) > 1 and not DEPARTMENT.search(selected.get("text", "")):
            position = next(i for i, a in headings if a is selected)
            parents = [a for i, a in headings if i < position and level(a) < level(selected)]
            if not parents:
                return None
            selected = parents[-1]
        match = DEPARTMENT.search(selected.get("text", ""))
        if match:
            return match.group(1), selected["anchor_id"]
    return None
