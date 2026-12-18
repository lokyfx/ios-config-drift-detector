import re
import sys
import yaml

SEVERITY_NAME = {
    0: "emergency",
    1: "alert",
    2: "critical",
    3: "error",
    4: "warning",
    5: "notification",
    6: "information",
    7: "debug",
}

def load_policy(path="policy.yaml"):
    with open (path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

