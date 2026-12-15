"""Bounded chronological context for explicit whole-video summaries."""
import re

_VIDEO_SCOPE = re.compile(
    r"\b(?:this|the|entire|whole|full)\s+(?:(?:entire|whole|full)\s+)?"
    r"(?:video|transcript|clip)\b", re.I
)
_SUMMARY = re.compile(r"\b(?:summari[sz]e|summari[sz]ation|summary|recap|overview)\b", re.I)
_SECTION = re.compile(
    r"\b(?:first|last|opening|closing|section|chapter|segment|part)\b"
    r"|\b\d+:\d{2}\b|\b(?:from|between)\s+\d+\b", re.I
)


def wants_video_summary(question):
    text = question.strip()
    if _SECTION.search(text):
        return False
    return bool((_SUMMARY.search(text) and (_VIDEO_SCOPE.search(text) or
                 re.fullmatch(r"(?:please\s+)?summari[sz]e(?:\s+it)?[.!?]*", text, re.I)))
                or re.fullmatch(r"(?:what(?:'s| is)\s+(?:this|the)\s+video\s+about)[.!?]*", text, re.I))


def even_sample(items, count):
    if not items or count <= 0:
        return []
    if len(items) <= count:
        return list(items)
    if count == 1:
        return [items[len(items) // 2]]
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


def select_summary_documents(documents, budget=36000, max_chunks=36):
    usable = [doc for doc in documents if doc.page_content.strip()]
    if not usable:
        return [], False
    sizes = [len(doc.page_content) + 7 for doc in usable]
    if len(usable) <= max_chunks and sum(sizes) <= budget:
        return usable, False
    count = min(max_chunks, budget // max(sizes))
    return even_sample(usable, count), True


def summary_prompt(question, sampled):
    coverage = "sampled captions from across the video" if sampled else "captions across the video"
    return (f"{question}\nSummarize the main thread based on the {coverage} provided. "
            "Use only supported details. Follow the requested length; omit unsupported details.")
