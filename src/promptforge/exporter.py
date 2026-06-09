"""
Multi-format import/export handler for prompt templates.
Supports JSON, YAML (subset), Markdown, and plain text formats.
"""

import json
import re
from typing import Any, Dict, List, Optional


class ImportExport:
    """Handle import/export of templates in multiple formats."""

    @staticmethod
    def to_json(data: Any) -> str:
        """Serialize data to JSON string."""
        return json.dumps(data, ensure_ascii=False, indent=2)

    @staticmethod
    def from_json(text: str) -> Any:
        """Deserialize JSON string to data."""
        try:
            return json.loads(text)
        except (json.JSONDecodeError, ValueError) as e:
            raise ValueError(f"Invalid JSON: {e}")

    @staticmethod
    def to_markdown(template: Dict[str, Any]) -> str:
        """Convert a template to Markdown format."""
        lines = [
            f"# {template.get('name', 'Untitled')}",
            "",
        ]

        desc = template.get("description", "")
        if desc:
            lines.append(f"> {desc}")
            lines.append("")

        # Metadata
        lines.append("## Metadata")
        lines.append("")
        lines.append(f"| Field | Value |")
        lines.append(f"|-------|-------|")
        lines.append(f"| Category | {template.get('category', 'N/A')} |")
        lines.append(f"| Version | {template.get('version', 1)} |")
        lines.append(f"| Rating | {template.get('rating', 0)}/5.0 |")
        lines.append(f"| Usage | {template.get('usage_count', 0)} |")
        tags = ", ".join(template.get("tags", [])) or "None"
        lines.append(f"| Tags | {tags} |")
        variables = ", ".join(template.get("variables", [])) or "None"
        lines.append(f"| Variables | {variables} |")
        lines.append(f"| Created | {template.get('created_at', 'N/A')} |")
        lines.append(f"| Updated | {template.get('updated_at', 'N/A')} |")
        lines.append("")

        # Content
        lines.append("## Prompt Content")
        lines.append("")
        lines.append("```")
        lines.append(template.get("content", ""))
        lines.append("```")
        lines.append("")

        # Version history
        versions = template.get("versions", [])
        if versions and len(versions) > 1:
            lines.append("## Version History")
            lines.append("")
            for v in versions:
                lines.append(f"### v{v['version']} — {v.get('timestamp', 'N/A')}")
                lines.append(f"> {v.get('change_note', '')}")
                lines.append("")

        return "\n".join(lines)

    @staticmethod
    def from_markdown(text: str) -> Dict[str, Any]:
        """Parse a Markdown template into template data."""
        result = {
            "name": "Imported",
            "content": "",
            "description": "",
            "tags": [],
            "category": "general",
        }

        # Extract title
        title_match = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
        if title_match:
            result["name"] = title_match.group(1).strip()

        # Extract description (blockquote)
        desc_match = re.search(r'^>\s+(.+)$', text, re.MULTILINE)
        if desc_match:
            result["description"] = desc_match.group(1).strip()

        # Extract tags from table
        tags_match = re.search(r'\|\s*Tags\s*\|\s*([^|]+)\|', text)
        if tags_match:
            tags_str = tags_match.group(1).strip()
            if tags_str.lower() != "none":
                result["tags"] = [t.strip() for t in tags_str.split(",")]

        # Extract category from table
        cat_match = re.search(r'\|\s*Category\s*\|\s*([^|]+)\|', text)
        if cat_match:
            result["category"] = cat_match.group(1).strip()

        # Extract content from code block
        content_match = re.search(r'```(?:\w*)\n(.+?)```', text, re.DOTALL)
        if content_match:
            result["content"] = content_match.group(1).strip()

        return result

    @staticmethod
    def to_yaml_simple(template: Dict[str, Any]) -> str:
        """Convert a template to a simple YAML-like format (not full YAML spec)."""
        lines = []

        def _yaml_value(key: str, value: Any, indent: int = 0) -> None:
            prefix = "  " * indent
            if isinstance(value, list):
                lines.append(f"{prefix}{key}:")
                for item in value:
                    lines.append(f"{prefix}  - {item}")
            elif isinstance(value, str) and "\n" in value:
                lines.append(f"{prefix}{key}: |")
                for vline in value.splitlines():
                    lines.append(f"{prefix}  {vline}")
            elif isinstance(value, (int, float)):
                lines.append(f"{prefix}{key}: {value}")
            else:
                lines.append(f'{prefix}{key}: "{value}"')

        _yaml_value("name", template.get("name", ""))
        _yaml_value("description", template.get("description", ""))
        _yaml_value("category", template.get("category", "general"))
        _yaml_value("tags", template.get("tags", []))
        _yaml_value("variables", template.get("variables", []))
        _yaml_value("version", template.get("version", 1))
        _yaml_value("rating", template.get("rating", 0.0))
        _yaml_value("content", template.get("content", ""))

        return "\n".join(lines)

    @staticmethod
    def detect_format(text: str) -> str:
        """Auto-detect the format of template text."""
        text = text.strip()

        # JSON detection
        if text.startswith("{") or text.startswith("["):
            try:
                json.loads(text)
                return "json"
            except (json.JSONDecodeError, ValueError):
                pass

        # Markdown detection
        if text.startswith("#") or re.search(r'^\|\s*\w+', text, re.MULTILINE):
            return "markdown"

        # YAML detection
        if re.search(r'^\w+:', text, re.MULTILINE) and not text.startswith("#"):
            return "yaml"

        # Default: treat as plain text content
        return "text"

    @staticmethod
    def batch_export(templates: List[Dict[str, Any]], fmt: str = "json") -> str:
        """Export multiple templates."""
        if fmt == "json":
            return json.dumps(templates, ensure_ascii=False, indent=2)
        elif fmt == "markdown":
            parts = []
            for tmpl in templates:
                parts.append(ImportExport.to_markdown(tmpl))
                parts.append("\n---\n")
            return "\n".join(parts)
        elif fmt == "yaml":
            parts = []
            for tmpl in templates:
                parts.append(ImportExport.to_yaml_simple(tmpl))
                parts.append("\n---\n")
            return "\n".join(parts)
        return ""
