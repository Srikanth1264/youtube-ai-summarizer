import unittest
from types import SimpleNamespace
from summary_context import even_sample, select_summary_documents, summary_prompt, wants_video_summary


class SummaryTests(unittest.TestCase):
    def test_reported_question_chooses_video_summary(self):
        self.assertTrue(wants_video_summary("can you summarize this video into 2 to 3 sentences?"))
        self.assertTrue(wants_video_summary("What's this video about?"))
        self.assertTrue(wants_video_summary("Summarise it"))

    def test_specific_questions_still_use_search(self):
        self.assertFalse(wants_video_summary("What does the speaker say about Python?"))
        self.assertFalse(wants_video_summary("Summarize the first 5 minutes of this video"))
        self.assertFalse(wants_video_summary("Summarize this video from 2:00 to 3:00"))

    def test_short_transcript_covers_every_chunk(self):
        docs = [SimpleNamespace(page_content=f"caption {i}") for i in range(7)]
        self.assertEqual(select_summary_documents(docs), (docs, False))

    def test_long_transcript_spans_start_middle_and_end_within_budget(self):
        docs = [SimpleNamespace(page_content=f"{i:04d}" + "x" * 996) for i in range(100)]
        chosen, sampled = select_summary_documents(docs)
        self.assertTrue(sampled)
        self.assertEqual(chosen[0], docs[0])
        self.assertEqual(chosen[-1], docs[-1])
        self.assertTrue(any(doc in chosen for doc in docs[45:55]))
        self.assertLessEqual(sum(len(doc.page_content) + 7 for doc in chosen), 36000)
        self.assertEqual(len(even_sample(chosen, 5)), 5)
        self.assertIn("sampled captions", summary_prompt("Summary please", True))
