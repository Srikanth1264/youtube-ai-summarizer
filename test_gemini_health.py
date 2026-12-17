import unittest

from gemini_health import TranscriptError, classify_error, stream_with_retry, user_message


class ProviderError(Exception):
    def __init__(self, code):
        self.code = code


class ReliabilityTests(unittest.TestCase):
    def test_wrapped_quota(self):
        outer = RuntimeError("sensitive example")
        outer.__cause__ = ProviderError(429)
        self.assertEqual(classify_error(outer), "quota")
        message = user_message(outer, "Transcript search")
        self.assertIn("quota", message)
        self.assertNotIn("sensitive", message)

    def test_statuses(self):
        for code, kind in [(401, "auth"), (403, "auth"), (404, "model"), (505, "unknown"), (503, "overload")]:
            with self.subTest(code=code):
                self.assertEqual(classify_error(ProviderError(code)), kind)

    def test_caption_error_remains_actionable(self):
        self.assertEqual(user_message(TranscriptError("No captions."), "Load"), "No captions.")

    def test_retry_once_before_visible_text(self):
        history = []
        def stream():
            history.append("attempt")
            yield " "
            if len(history) == 1:
                raise ProviderError(503)
            yield "answer"
        self.assertEqual("".join(stream_with_retry(stream, pause=lambda _: None)), " answer")
        self.assertEqual(len(history), 2)

    def test_does_not_retry_after_partial_answer(self):
        def stream():
            yield "partial"
            raise ProviderError(503)
        def should_not_pause(_):
            self.fail("Retried after a partial answer")
        chunks = stream_with_retry(stream, pause=should_not_pause)
        self.assertEqual(next(chunks), "partial")
        with self.assertRaises(ProviderError):
            next(chunks)

    def test_does_not_retry_quota(self):
        def stream():
            raise ProviderError(429)
        with self.assertRaises(ProviderError):
            list(stream_with_retry(stream, pause=lambda _: self.fail("Retried quota")))


if __name__ == "__main__":
    unittest.main()
