import unittest
from rag import load, retrieve


class RagTests(unittest.TestCase):
    def test_finds_relevant_note(self):
        self.assertIn("Kupiec", retrieve("Explain the Kupiec test", load())[0])

    def test_unknown_question(self):
        self.assertEqual(retrieve("football score", load()), [])


if __name__ == "__main__":
    unittest.main()
