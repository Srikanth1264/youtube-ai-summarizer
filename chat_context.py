"""Small, local chat memory and links grounded in the active video's captions."""
import re

_RECENT = 5
_MAX_NOTES = 8
_MARKER = re.compile(r"\[\[\s*S([0-9]{1,4})\s*\]\]", re.I)
_TAIL = re.compile(r"\[\[\s*(?:S[0-9]{0,4})?\s*\]?$|\[$", re.I)
_VALID_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
_FOLLOWUP = re.compile(
    r"^\s*(?:and\b|what about\b|how about\b|tell me more\b|"
    r"what happened (?:next|after)\b|can you (?:explain|elaborate)\b|"
    r"(?:why|how|when|where|what|who)\b.{0,48}\b(?:it|that|they|he|she|this|those|these)\b)|"
    r"\b(?:the (?:first|second|third|previous|last) (?:point|one)|earlier (?:point|question))\b",
    re.I,
)


def _short(value, size):
    text = " ".join(str(value).split())
    return text if len(text) <= size else text[:size - 3].rsplit(" ", 1)[0] + "..."


def looks_like_followup(question):
    return bool(_FOLLOWUP.search(question))


def _completed_turns(messages):
    turns, pending = [], None
    for item in messages:
        if item.get("role") == "user":
            pending = item.get("content", "")
        elif item.get("role") == "assistant" and pending:
            turns.append((pending, item.get("content", "")))
            pending = None
    return turns


def build_chat_memory(messages, previous=None):
    completed = _completed_turns(messages)
    cut = max(0, len(completed) - _RECENT)
    earlier = previous or {}
    start = earlier.get("processed", 0)
    if start > cut:
        earlier, start = {}, 0
    topics = list(earlier.get("topics", []))
    for question, _ in completed[start:cut]:
        # Retain compact user topics, never turn an older model reply into evidence.
        note = _short(question, 135)
        topics = [item for item in topics if item.casefold() != note.casefold()]
        if note:
            topics.append(note)
    topics = topics[-_MAX_NOTES:]
    recent = completed[cut:]
    history = []
    if topics:
        history.append("Earlier question topics: " + " | ".join(topics))
    for question, answer in recent:
        answer = _MARKER.sub("", answer)
        answer = re.sub(r"\[\d+:\d+\]\(https?://[^)]+\)", "", answer)
        history.append(f"Q: {_short(question, 250)}\nA: {_short(answer, 300)}")
    return {"processed": cut, "topics": topics, "prompt": "\n".join(history)}, recent


def retrieval_query(question, memory, recent):
    if not looks_like_followup(question) or not (recent or memory.get("topics")):
        return question
    lines = [question, "Relevant conversation topics:"]
    if recent:
        anchor = next((q for q, _ in reversed(recent) if not looks_like_followup(q)), recent[-1][0])
        lines.append(_short(anchor, 220))
        latest_question, latest_answer = recent[-1]
        if latest_question != anchor:
            lines.append(_short(latest_question, 170))
        lines.append(_short(latest_answer, 210))
    elif memory.get("topics"):
        lines.extend(memory["topics"][-2:])
    return "\n".join(lines)


def format_numbered_sources(documents):
    return "\n\n".join(f"[[S{i}]] {doc.page_content}" for i, doc in enumerate(documents, 1))


def render_citations(answer, video_id, documents, *, streaming=False):
    safe_video_id = isinstance(video_id, str) and bool(_VALID_VIDEO_ID.fullmatch(video_id))
    if streaming:
        answer = _TAIL.sub("", answer)

    def replace(match):
        number = int(match.group(1))
        if not safe_video_id or not 1 <= number <= len(documents):
            return ""
        seconds = documents[number - 1].metadata.get("start_seconds")
        if not isinstance(seconds, int) or seconds < 0:
            return ""
        mins, secs = divmod(seconds, 60)
        return f"[{mins:02d}:{secs:02d}](https://www.youtube.com/watch?v={video_id}&t={seconds}s)"

    return _MARKER.sub(replace, answer)
