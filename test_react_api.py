from types import SimpleNamespace
from unittest import TestCase
from react_api import answer_with_citations

class ReactCitationTests(TestCase):
    def test_grouped_citations_only_link_retrieved_timestamps(self):
        docs = [SimpleNamespace(metadata={"start_seconds": 31}), SimpleNamespace(metadata={"start_seconds": 62})]
        answer = answer_with_citations(
            "Facts [[S1], [S2], [S1], [S9]]. [99:00](https://www.youtube.com/watch?v=UgChJuTqxXw&t=5940s)",
            "UgChJuTqxXw", docs
        )
        self.assertEqual(answer.count("&t=31s"),1)
        self.assertEqual(answer.count("&t=62s"),1)
        self.assertNotIn("S9",answer)
        self.assertNotIn("5940",answer)
