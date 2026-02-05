from __future__ import annotations

import re

ROLE_KEYWORDS = {
    "backend": [r"\bbackend\b", r"\bapi\b", r"\bdistributed\b", r"\bmicroservices?\b", r"\bgrpc\b", r"\bjava\b", r"\bgo\b"],
    "infra": [r"\binfrastructure\b", r"\bplatform\b", r"\biac\b", r"\bterraform\b", r"\bcloudformation\b", r"\bcdk\b"],
    "devops": [r"\bdevops\b", r"\bsre\b", r"\bon-?call\b", r"\bincident\b", r"\bobservability\b", r"\bmonitoring\b"],
    "data": [r"\bdata\b", r"\banalytics\b", r"\betl\b", r"\bsql\b", r"\bwarehouse\b", r"\bbi\b"],
}

def detect_role(text: str) -> tuple[str, float]:
    t = (text or "").lower()
    scores = {}
    for role, pats in ROLE_KEYWORDS.items():
        s = 0
        for p in pats:
            if re.search(p, t):
                s += 1
        scores[role] = s

    best = max(scores, key=scores.get)
    total = sum(scores.values()) or 1
    conf = scores[best] / total
    return best, round(conf, 3)
