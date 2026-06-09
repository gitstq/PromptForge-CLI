"""
Unit tests for PromptForge-CLI core modules.
"""

import json
import os
import sys
import tempfile
import unittest

# Add src to path
src_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, src_dir)

from promptforge.store import TemplateStore
from promptforge.scorer import QualityScorer
from promptforge.search import SearchEngine
from promptforge.exporter import ImportExport


class TestTemplateStore(unittest.TestCase):
    """Test TemplateStore CRUD and versioning operations."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.store_path = os.path.join(self.tmp_dir, "test_templates.json")
        self.store = TemplateStore(self.store_path)

    def test_create_template(self):
        """Test basic template creation."""
        tmpl = self.store.create_template(
            name="Test Template",
            content="Hello {{name}}, welcome to {{place}}!",
            description="A test template",
            tags=["test", "greeting"],
            category="general",
        )
        self.assertEqual(tmpl["name"], "Test Template")
        self.assertEqual(tmpl["version"], 1)
        self.assertEqual(tmpl["variables"], ["name", "place"])
        self.assertEqual(tmpl["tags"], ["test", "greeting"])
        self.assertIsNotNone(tmpl["id"])

    def test_get_template(self):
        """Test template retrieval by ID and name."""
        created = self.store.create_template(
            name="Unique Name",
            content="Content here",
        )
        by_id = self.store.get_template(created["id"])
        self.assertEqual(by_id["name"], "Unique Name")

        by_name = self.store.get_template_by_name("unique name")
        self.assertEqual(by_name["id"], created["id"])

    def test_update_template(self):
        """Test template update with versioning."""
        created = self.store.create_template(
            name="Update Test",
            content="Original content",
        )
        updated = self.store.update_template(
            created["id"],
            content="Updated content",
            change_note="Test update",
        )
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["content"], "Updated content")
        self.assertEqual(len(updated["versions"]), 2)

    def test_delete_template(self):
        """Test template deletion."""
        created = self.store.create_template(
            name="Delete Me",
            content="Content",
        )
        result = self.store.delete_template(created["id"])
        self.assertTrue(result)
        self.assertIsNone(self.store.get_template(created["id"]))

    def test_list_templates(self):
        """Test template listing with filters."""
        self.store.create_template(name="T1", content="C1", category="dev")
        self.store.create_template(name="T2", content="C2", category="dev")
        self.store.create_template(name="T3", content="C3", category="writing")

        dev_templates = self.store.list_templates(category="dev")
        self.assertEqual(len(dev_templates), 2)

    def test_variable_injection(self):
        """Test variable injection."""
        content = "Hello {{name}}, you are {{age}} years old."
        result = TemplateStore.inject_variables(content, {"name": "Alice", "age": "30"})
        self.assertEqual(result, "Hello Alice, you are 30 years old.")

    def test_version_history(self):
        """Test version history retrieval."""
        created = self.store.create_template(name="VH Test", content="v1")
        self.store.update_template(created["id"], content="v2", change_note="update")
        self.store.update_template(created["id"], content="v3", change_note="update2")

        history = self.store.get_version_history(created["id"])
        self.assertEqual(len(history), 3)

    def test_rollback(self):
        """Test version rollback."""
        created = self.store.create_template(name="RB Test", content="original")
        self.store.update_template(created["id"], content="modified")
        rolled = self.store.rollback_template(created["id"], 1)
        self.assertEqual(rolled["content"], "original")
        self.assertEqual(rolled["version"], 3)

    def test_export_import_json(self):
        """Test JSON export and import round-trip."""
        self.store.create_template(
            name="Export Test",
            content="Test content with {{var}}",
            tags=["export"],
        )
        exported = self.store.export_all(fmt="json")
        data = json.loads(exported)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["name"], "Export Test")

    def test_stats(self):
        """Test statistics."""
        self.store.create_template(name="S1", content="C1", tags=["a"])
        self.store.create_template(name="S2", content="C2", tags=["b"])
        stats = self.store.get_stats()
        self.assertEqual(stats["total_templates"], 2)
        self.assertIn("a", stats["unique_tags"])
        self.assertIn("b", stats["unique_tags"])


class TestQualityScorer(unittest.TestCase):
    """Test prompt quality scoring engine."""

    def setUp(self):
        self.scorer = QualityScorer()

    def test_empty_prompt(self):
        """Test scoring empty prompt."""
        result = self.scorer.score("")
        self.assertEqual(result["overall_score"], 0.0)
        self.assertEqual(result["grade"], "F")

    def test_high_quality_prompt(self):
        """Test scoring a well-structured prompt."""
        prompt = """You are an expert Python developer with 10 years of experience.

Please analyze the following code and provide:

1. **Code Quality Assessment**: Evaluate naming, structure, and DRY compliance
2. **Performance Analysis**: Identify bottlenecks and optimization opportunities
3. **Security Review**: Check for common vulnerabilities (SQL injection, XSS, etc.)
4. **Best Practices**: Suggest Pythonic improvements

For each issue, provide:
- Severity level (Critical/Warning/Suggestion)
- Clear explanation
- Code example showing the fix

Output format: Markdown with proper headers and code blocks."""
        result = self.scorer.score(prompt)
        self.assertGreater(result["overall_score"], 6.0)
        self.assertIn(result["grade"], ["A", "B", "S"])

    def test_low_quality_prompt(self):
        """Test scoring a poor prompt."""
        prompt = "hi"
        result = self.scorer.score(prompt)
        self.assertLess(result["overall_score"], 3.0)

    def test_compare_prompts(self):
        """Test prompt comparison."""
        good = "You are an expert Python developer. Please write a function that sorts a list of dictionaries by a given key, handling edge cases like missing keys and None values. Output in Python with type hints."
        bad = "sort code"
        result = self.scorer.compare_prompts(good, bad)
        self.assertEqual(result["winner"], "A")
        self.assertGreater(result["prompt_a"]["score"], result["prompt_b"]["score"])

    def test_dimension_scores(self):
        """Test individual dimension scores."""
        prompt = "You are an expert data scientist. Analyze the dataset and provide 3 key insights with specific examples."
        result = self.scorer.score(prompt)
        self.assertIn("clarity", result["dimensions"])
        self.assertIn("specificity", result["dimensions"])
        self.assertIn("structure", result["dimensions"])
        self.assertIn("context", result["dimensions"])
        self.assertIn("actionability", result["dimensions"])
        self.assertIn("variables", result["dimensions"])

    def test_suggestions(self):
        """Test suggestion generation."""
        prompt = "do something"
        result = self.scorer.score(prompt)
        self.assertTrue(len(result["suggestions"]) > 0)


class TestSearchEngine(unittest.TestCase):
    """Test TF-IDF search engine."""

    def setUp(self):
        self.engine = SearchEngine()
        self.engine.index_document("doc1", "Python code review expert")
        self.engine.index_document("doc2", "JavaScript frontend developer")
        self.engine.index_document("doc3", "Python data analysis specialist")

    def test_basic_search(self):
        """Test basic search functionality."""
        results = self.engine.search("Python")
        self.assertTrue(len(results) >= 2)
        # doc1 and doc3 should rank higher than doc2
        ids = [r["id"] for r in results]
        self.assertIn("doc1", ids)
        self.assertIn("doc3", ids)

    def test_empty_search(self):
        """Test search with empty query."""
        results = self.engine.search("")
        self.assertEqual(len(results), 0)

    def test_fuzzy_search(self):
        """Test fuzzy search."""
        results = self.engine.fuzzy_search("python")
        self.assertTrue(len(results) > 0)

    def test_snippet_extraction(self):
        """Test snippet extraction with highlighting."""
        results = self.engine.search("Python")
        if results:
            self.assertTrue(len(results[0]["snippet"]) > 0)

    def test_stats(self):
        """Test search engine statistics."""
        stats = self.engine.get_stats()
        self.assertEqual(stats["total_documents"], 3)


class TestImportExport(unittest.TestCase):
    """Test import/export functionality."""

    def setUp(self):
        self.template = {
            "id": "test123",
            "name": "Test Template",
            "content": "Hello {{name}}, welcome!",
            "description": "A test",
            "tags": ["test"],
            "category": "general",
            "version": 1,
            "rating": 4.5,
            "variables": ["name"],
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }

    def test_json_export(self):
        """Test JSON export."""
        result = ImportExport.to_json(self.template)
        data = json.loads(result)
        self.assertEqual(data["name"], "Test Template")

    def test_markdown_export(self):
        """Test Markdown export."""
        result = ImportExport.to_markdown(self.template)
        self.assertIn("# Test Template", result)
        self.assertIn("Hello {{name}}", result)

    def test_yaml_export(self):
        """Test YAML export."""
        result = ImportExport.to_yaml_simple(self.template)
        self.assertIn("name:", result)
        self.assertIn("Hello {{name}}", result)

    def test_format_detection(self):
        """Test auto format detection."""
        self.assertEqual(ImportExport.detect_format('{"name": "test"}'), "json")
        self.assertEqual(ImportExport.detect_format("# Title\nContent"), "markdown")
        self.assertEqual(ImportExport.detect_format("name: test"), "yaml")

    def test_markdown_parsing(self):
        """Test Markdown parsing."""
        md = """# My Template
> A description here
| Tags | tag1, tag2 |
```python
code here
```"""
        result = ImportExport.from_markdown(md)
        self.assertEqual(result["name"], "My Template")
        self.assertEqual(result["description"], "A description here")
        self.assertEqual(result["content"], "code here")


if __name__ == "__main__":
    unittest.main(verbosity=2)
