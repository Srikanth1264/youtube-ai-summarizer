import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from chat_context import build_chat_memory, format_numbered_sources, render_citations, retrieval_query
from summary_context import wants_video_summary


class ChatContextTests(unittest.TestCase):
    def test_memory_keeps_latest_five_and_rolls_up_only_older_topics(self):
        messages = []
        for i in range(10):
            messages.extend([{"role":"user", "content":f"Topic {i}"}, {"role":"assistant", "content":f"Answer {i}"}])
        memory, recent = build_chat_memory(messages)
        self.assertEqual(len(recent), 5)
        self.assertEqual(memory["processed"], 5)
        self.assertEqual(memory["topics"], [f"Topic {i}" for i in range(5)])
        self.assertNotIn("Answer 0", memory["prompt"])
        self.assertIn("Answer 9", memory["prompt"])
        self.assertIn("Topic 9", retrieval_query("Why did that happen?", memory, recent))
        self.assertEqual(retrieval_query("What is Gemini?", memory, recent), "What is Gemini?")
        self.assertEqual(build_chat_memory(messages, memory)[0], memory)
        self.assertEqual(build_chat_memory([], None)[0]["prompt"], "")

    def test_incomplete_user_turn_is_not_memory(self):
        memory, recent = build_chat_memory([{"role":"user", "content":"Failed question"}])
        self.assertFalse(recent)
        self.assertFalse(memory["topics"])

    def test_verified_source_only(self):
        docs = [SimpleNamespace(page_content="Caption", metadata={"start_seconds":64})]
        self.assertIn("[[S1]] Caption", format_numbered_sources(docs))
        self.assertEqual(
            render_citations("Fact [[S1]]", "jNQXAC9IVRw", docs),
            "Fact [01:04](https://www.youtube.com/watch?v=jNQXAC9IVRw&t=64s)",
        )
        self.assertNotIn("S2", render_citations("Fact [[S2]]", "jNQXAC9IVRw", docs))
        self.assertNotIn("http", render_citations("Fact [[S1]]", "bad/video", docs))
        self.assertEqual(render_citations("Fact [[S", "jNQXAC9IVRw", docs, streaming=True), "Fact ")

    def test_twelve_demo_shapes(self):
        cases = json.loads(Path(__file__).with_name("demo_questions.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 12)
        for case in cases:
            with self.subTest(language=case["language"], kind=case["kind"]):
                q = case["question"]
                self.assertEqual(wants_video_summary(q), case["kind"]=="summary")
                if case["kind"]=="follow_up":
                    query = retrieval_query(q, {}, [(case["previous_question"], case["previous_answer"])])
                    self.assertIn(case["previous_question"], query)
                self.assertTrue(case["expected"])


if __name__ == "__main__":
    unittest.main()
