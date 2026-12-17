from types import SimpleNamespace
import unittest
from caption_tracks import select_usable_caption_track


class FetchError(Exception):
    pass


class Track:
    def __init__(self, text, *, generated=False, language="te", fails=False):
        self.text = text
        self.is_generated = generated
        self.language_code = language
        self.fails = fails

    def fetch(self):
        if self.fails:
            raise FetchError()
        return [SimpleNamespace(text=self.text)]


class CaptionTrackTests(unittest.TestCase):
    def test_reported_title_card_falls_back_to_generated_track(self):
        manual = Track("VR FACTS")
        auto = Track("The host discusses internet service interruptions and airline cancellations today.", generated=True)
        selected, captions = select_usable_caption_track([manual, auto], ("en", "te", "hi"), FetchError)
        self.assertIs(selected, auto)
        self.assertIn("airline", captions[0].text)

    def test_usable_manual_track_is_preferred(self):
        auto = Track("These longer captions cover public transport delays and customer updates.", generated=True)
        manual = Track("Edited captions discuss public transport delays and customer updates.")
        self.assertIs(select_usable_caption_track([auto, manual], ("en","te","hi"), FetchError)[0], manual)

    def test_try_another_track_if_fetch_fails(self):
        broken = Track("", fails=True)
        auto = Track("The host describes several airlines and airport scheduling changes.", generated=True)
        self.assertIs(select_usable_caption_track([broken, auto], ("en","te","hi"), FetchError)[0], auto)

    def test_reject_repeated_title_cards(self):
        self.assertIsNone(select_usable_caption_track([Track("VR FACTS " * 20)], ("en","te","hi"), FetchError))
