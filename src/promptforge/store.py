"""
Prompt template storage engine — JSON-based, zero database dependency.
Manages CRUD operations, versioning, tags, and variable extraction.
"""

import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class TemplateStore:
    """JSON file-based template storage with versioning support."""

    VARIABLE_PATTERN = re.compile(r'\{\{(\w+(?::[^}]+)?)\}\}')

    def __init__(self, store_path: Optional[str] = None):
        if store_path is None:
            store_path = os.path.join(
                os.path.expanduser("~"), ".promptforge", "templates.json"
            )
        self.store_path = store_path
        self._ensure_store()

    def _ensure_store(self) -> None:
        """Create store directory and file if they don't exist."""
        directory = os.path.dirname(self.store_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        if not os.path.exists(self.store_path):
            self._write_store({"templates": {}, "metadata": {"version": "1.0.0"}})

    def _read_store(self) -> Dict[str, Any]:
        """Read the entire store from disk."""
        with open(self.store_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write_store(self, data: Dict[str, Any]) -> None:
        """Write the entire store to disk atomically."""
        tmp_path = self.store_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.store_path)

    # ── CRUD Operations ──────────────────────────────────────────────

    def create_template(
        self,
        name: str,
        content: str,
        description: str = "",
        tags: Optional[List[str]] = None,
        category: str = "general",
    ) -> Dict[str, Any]:
        """Create a new prompt template with auto-generated ID and metadata."""
        template_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat()

        variables = self._extract_variables(content)

        template = {
            "id": template_id,
            "name": name,
            "content": content,
            "description": description,
            "tags": tags or [],
            "category": category,
            "variables": variables,
            "created_at": now,
            "updated_at": now,
            "version": 1,
            "versions": [
                {
                    "version": 1,
                    "content": content,
                    "description": description,
                    "timestamp": now,
                    "change_note": "Initial version",
                }
            ],
            "usage_count": 0,
            "rating": 0.0,
            "ab_tests": [],
        }

        store = self._read_store()
        store["templates"][template_id] = template
        self._write_store(store)

        return template

    def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a template by its ID."""
        store = self._read_store()
        return store["templates"].get(template_id)

    def get_template_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Retrieve a template by its name (case-insensitive)."""
        store = self._read_store()
        name_lower = name.lower()
        for tmpl in store["templates"].values():
            if tmpl["name"].lower() == name_lower:
                return tmpl
        return None

    def update_template(
        self,
        template_id: str,
        content: Optional[str] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        category: Optional[str] = None,
        change_note: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Update a template and create a new version entry if content changes."""
        store = self._read_store()
        template = store["templates"].get(template_id)
        if template is None:
            return None

        now = datetime.now(timezone.utc).isoformat()
        updated = False

        if content is not None and content != template["content"]:
            template["version"] += 1
            template["versions"].append(
                {
                    "version": template["version"],
                    "content": content,
                    "description": description or template["description"],
                    "timestamp": now,
                    "change_note": change_note or f"Updated to v{template['version']}",
                }
            )
            template["content"] = content
            template["variables"] = self._extract_variables(content)
            updated = True

        if name is not None and name != template["name"]:
            template["name"] = name
            updated = True

        if description is not None and description != template["description"]:
            template["description"] = description
            updated = True

        if tags is not None:
            template["tags"] = tags
            updated = True

        if category is not None and category != template["category"]:
            template["category"] = category
            updated = True

        if updated:
            template["updated_at"] = now
            self._write_store(store)

        return template

    def delete_template(self, template_id: str) -> bool:
        """Delete a template by its ID."""
        store = self._read_store()
        if template_id in store["templates"]:
            del store["templates"][template_id]
            self._write_store(store)
            return True
        return False

    def list_templates(
        self,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        sort_by: str = "updated_at",
        ascending: bool = False,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """List templates with optional filtering and sorting."""
        store = self._read_store()
        templates = list(store["templates"].values())

        if category:
            templates = [t for t in templates if t["category"] == category]
        if tag:
            templates = [t for t in templates if tag in t["tags"]]

        reverse = not ascending
        if sort_by in ("name", "category", "rating", "usage_count", "version"):
            templates.sort(key=lambda t: t.get(sort_by, ""), reverse=reverse)
        else:
            templates.sort(key=lambda t: t.get(sort_by, ""), reverse=reverse)

        return templates[:limit]

    # ── Variable Extraction & Injection ───────────────────────────────

    def _extract_variables(self, content: str) -> List[str]:
        """Extract {{variable}} placeholders from template content."""
        matches = self.VARIABLE_PATTERN.findall(content)
        variables = []
        for m in matches:
            var_name = m.split(":")[0]
            if var_name not in variables:
                variables.append(var_name)
        return variables

    @staticmethod
    def inject_variables(content: str, variables: Dict[str, str]) -> str:
        """Replace {{variable}} placeholders with provided values."""
        result = content
        for key, value in variables.items():
            result = result.replace(f"{{{{{key}}}}}", str(value))
        return result

    # ── Version Management ────────────────────────────────────────────

    def get_version_history(self, template_id: str) -> Optional[List[Dict[str, Any]]]:
        """Get the full version history of a template."""
        template = self.get_template(template_id)
        if template:
            return template.get("versions", [])
        return None

    def rollback_template(self, template_id: str, version: int) -> Optional[Dict[str, Any]]:
        """Rollback a template to a specific version."""
        template = self.get_template(template_id)
        if not template:
            return None

        target_version = None
        for v in template["versions"]:
            if v["version"] == version:
                target_version = v
                break

        if not target_version:
            return None

        return self.update_template(
            template_id,
            content=target_version["content"],
            description=target_version.get("description", template["description"]),
            change_note=f"Rolled back to v{version}",
        )

    def diff_versions(
        self, template_id: str, v1: int, v2: int
    ) -> Optional[Dict[str, Any]]:
        """Compare two versions of a template."""
        template = self.get_template(template_id)
        if not template:
            return None

        version_a = version_b = None
        for v in template["versions"]:
            if v["version"] == v1:
                version_a = v
            if v["version"] == v2:
                version_b = v

        if not version_a or not version_b:
            return None

        lines_a = version_a["content"].splitlines()
        lines_b = version_b["content"].splitlines()

        added = []
        removed = []
        for line in lines_b:
            if line not in lines_a:
                added.append(line)
        for line in lines_a:
            if line not in lines_b:
                removed.append(line)

        return {
            "template_id": template_id,
            "template_name": template["name"],
            "version_a": v1,
            "version_b": v2,
            "added_lines": added,
            "removed_lines": removed,
            "content_a": version_a["content"],
            "content_b": version_b["content"],
        }

    # ── Statistics ────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        """Get overall statistics of the template store."""
        store = self._read_store()
        templates = list(store["templates"].values())

        categories = {}
        all_tags = set()
        total_versions = 0
        total_usage = 0

        for t in templates:
            cat = t.get("category", "uncategorized")
            categories[cat] = categories.get(cat, 0) + 1
            all_tags.update(t.get("tags", []))
            total_versions += t.get("version", 1)
            total_usage += t.get("usage_count", 0)

        return {
            "total_templates": len(templates),
            "total_versions": total_versions,
            "total_usage": total_usage,
            "categories": categories,
            "unique_tags": sorted(all_tags),
            "store_path": self.store_path,
        }

    def increment_usage(self, template_id: str) -> None:
        """Increment the usage counter for a template."""
        store = self._read_store()
        template = store["templates"].get(template_id)
        if template:
            template["usage_count"] = template.get("usage_count", 0) + 1
            self._write_store(store)

    def set_rating(self, template_id: str, rating: float) -> None:
        """Set the quality rating for a template (0.0 - 5.0)."""
        store = self._read_store()
        template = store["templates"].get(template_id)
        if template:
            template["rating"] = max(0.0, min(5.0, rating))
            self._write_store(store)

    # ── Import / Export ──────────────────────────────────────────────

    def export_template(self, template_id: str, fmt: str = "json") -> Optional[str]:
        """Export a single template in the specified format."""
        template = self.get_template(template_id)
        if not template:
            return None

        if fmt == "json":
            return json.dumps(template, ensure_ascii=False, indent=2)
        elif fmt == "markdown":
            lines = [
                f"# {template['name']}",
                f"",
                f"> {template.get('description', 'No description')}",
                f"",
                f"**Category:** {template.get('category', 'N/A')}  ",
                f"**Tags:** {', '.join(template.get('tags', [])) or 'None'}  ",
                f"**Version:** {template.get('version', 1)}  ",
                f"**Variables:** {', '.join(template.get('variables', [])) or 'None'}  ",
                f"**Rating:** {template.get('rating', 0)}/5.0  ",
                f"",
                f"## Prompt",
                f"",
                f"```",
                template["content"],
                f"```",
                f"",
                f"---",
                f"*Created: {template.get('created_at', 'N/A')} | Updated: {template.get('updated_at', 'N/A')}*",
            ]
            return "\n".join(lines)
        elif fmt == "yaml":
            lines = [f"name: {template['name']}"]
            lines.append(f"description: \"{template.get('description', '')}\"")
            lines.append(f"category: {template.get('category', 'general')}")
            if template.get("tags"):
                lines.append(f"tags:")
                for tag in template["tags"]:
                    lines.append(f"  - {tag}")
            lines.append(f"content: |")
            for line in template["content"].splitlines():
                lines.append(f"  {line}")
            if template.get("variables"):
                lines.append(f"variables:")
                for var in template["variables"]:
                    lines.append(f"  - {var}")
            return "\n".join(lines)

        return None

    def export_all(self, fmt: str = "json") -> str:
        """Export all templates."""
        store = self._read_store()
        if fmt == "json":
            return json.dumps(
                list(store["templates"].values()), ensure_ascii=False, indent=2
            )
        else:
            parts = []
            for tmpl in store["templates"].values():
                exported = self.export_template(tmpl["id"], fmt)
                if exported:
                    parts.append(exported)
                    parts.append("\n---\n")
            return "\n".join(parts)

    def import_template(self, data: str, fmt: str = "json") -> Optional[Dict[str, Any]]:
        """Import a template from a string in the specified format."""
        if fmt == "json":
            try:
                template_data = json.loads(data)
            except json.JSONDecodeError:
                return None

            if isinstance(template_data, list):
                results = []
                for item in template_data:
                    result = self.create_template(
                        name=item.get("name", "Imported"),
                        content=item.get("content", ""),
                        description=item.get("description", ""),
                        tags=item.get("tags", []),
                        category=item.get("category", "general"),
                    )
                    results.append(result)
                return {"imported": len(results), "templates": results}
            elif isinstance(template_data, dict):
                return self.create_template(
                    name=template_data.get("name", "Imported"),
                    content=template_data.get("content", ""),
                    description=template_data.get("description", ""),
                    tags=template_data.get("tags", []),
                    category=template_data.get("category", "general"),
                )
        return None

    # ── A/B Test Records ──────────────────────────────────────────────

    def add_ab_test(
        self,
        template_id: str,
        variant_a_content: str,
        variant_b_content: str,
        result_notes: str = "",
        winner: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Record an A/B test result for a template."""
        store = self._read_store()
        template = store["templates"].get(template_id)
        if not template:
            return None

        now = datetime.now(timezone.utc).isoformat()
        test_record = {
            "id": uuid.uuid4().hex[:8],
            "timestamp": now,
            "variant_a": variant_a_content,
            "variant_b": variant_b_content,
            "result_notes": result_notes,
            "winner": winner,
        }

        if "ab_tests" not in template:
            template["ab_tests"] = []
        template["ab_tests"].append(test_record)
        self._write_store(store)

        return test_record
