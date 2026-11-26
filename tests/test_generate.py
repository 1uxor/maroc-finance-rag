"""Tests for generation (prompt building, LLM abstraction)."""

from bvc_rag.generate.prompt import SYSTEM_PROMPT, build_messages, format_context


class TestPrompt:
    def test_format_context_single_chunk(self):
        """Context formatting should include source info."""
        chunks = [
            {
                "text": "Le PNB atteint 30 milliards MAD.",
                "source_file": "ATW_2023_rapport_annuel.pdf",
                "page_num": 5,
                "ticker": "ATW",
                "year": 2023,
            }
        ]
        ctx = format_context(chunks)
        assert "ATW 2023" in ctx
        assert "page 5" in ctx
        assert "30 milliards MAD" in ctx

    def test_format_context_multiple_chunks(self):
        chunks = [
            {"text": "Chunk 1", "source_file": "a.pdf", "page_num": 1,
             "ticker": "ATW", "year": 2023},
            {"text": "Chunk 2", "source_file": "b.pdf", "page_num": 10,
             "ticker": "IAM", "year": 2022},
        ]
        ctx = format_context(chunks)
        assert "[Extrait 1]" in ctx
        assert "[Extrait 2]" in ctx
        assert "---" in ctx

    def test_build_messages_structure(self):
        """Messages should have system + user roles."""
        chunks = [
            {"text": "Texte", "source_file": "a.pdf", "page_num": 1,
             "ticker": "ATW", "year": 2023},
        ]
        msgs = build_messages("Quel est le PNB ?", chunks)
        assert len(msgs) == 2
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"
        assert "Quel est le PNB ?" in msgs[1]["content"]

    def test_system_prompt_contains_refusal_instruction(self):
        """System prompt should instruct the model to refuse when info is absent."""
        assert "Je ne dispose pas" in SYSTEM_PROMPT

    def test_system_prompt_contains_citation_format(self):
        """System prompt should specify citation format [DOC, p.X]."""
        assert "[DOC, p.X]" in SYSTEM_PROMPT
