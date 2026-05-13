from .models import NPSBucket, SurveyResponse

RECOMMEND_KEYWORDS = ("recommend", "likely", "nps")


def find_nps_response(responses: list[SurveyResponse]) -> SurveyResponse | None:
    """Pick the survey response that represents the NPS score.

    Prefer responses whose question mentions recommend/likely/NPS. Fall back to
    any numeric answer on a 0-10 scale.
    """
    for r in responses:
        q = r.question.lower()
        if r.numeric_response is not None and any(k in q for k in RECOMMEND_KEYWORDS):
            return r
    for r in responses:
        if r.numeric_response is not None:
            return r
    return None


def bucket_for_score(score: int) -> NPSBucket:
    if score <= 6:
        return NPSBucket.DETRACTOR
    if score <= 8:
        return NPSBucket.PASSIVE
    return NPSBucket.PROMOTER
