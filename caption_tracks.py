"""Choose a caption track with enough content for grounded answers."""


def usable_caption_text(captions):
    words = []
    for entry in captions:
        for token in entry.text.split():
            word = "".join(char for char in token.casefold() if char.isalnum())
            if word:
                words.append(word)
    # Discard title cards, logos, musical placeholders and repeated branding.
    return sum(len(word) for word in words) >= 32 and len(set(words)) >= 4


def select_usable_caption_track(tracks, languages, fetch_error):
    rank = {language: i for i, language in enumerate(languages)}
    candidates = sorted(
        (track for track in tracks if track.language_code in rank),
        key=lambda track: (track.is_generated, rank[track.language_code]),
    )
    for track in candidates:
        try:
            captions = track.fetch()
        except fetch_error:
            continue
        if usable_caption_text(captions):
            return track, captions
    return None
