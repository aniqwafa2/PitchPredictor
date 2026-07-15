from enum import Enum


class Recommendation(str, Enum):
    KEEP = "KEEP"
    EVALUATE = "EVALUATE"
    WATCH = "WATCH"
    FUSE = "FUSE"


RECOMMENDATION_LABELS: dict[Recommendation, str] = {
    Recommendation.KEEP: "KEEP (save for upgrade)",
    Recommendation.EVALUATE: "EVALUATE (uncertain — wait for more data)",
    Recommendation.WATCH: "WATCH (low data — consider scouting)",
    Recommendation.FUSE: "FUSE (safe to consume)",
}
