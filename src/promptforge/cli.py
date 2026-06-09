#!/usr/bin/env python3
"""
PromptForge-CLI — Lightweight Terminal AI Prompt Engineering Workbench
轻量级终端AI提示词工程工作台

Usage:
    promptforge <command> [options] [arguments]

Commands:
    create    Create a new prompt template
    list      List all templates
    show      Show template details
    update    Update an existing template
    delete    Delete a template
    score     Score prompt quality
    compare   Compare two prompts
    search    Search templates
    inject    Inject variables into a template
    export    Export template(s)
    import    Import template(s)
    history   Show version history
    rollback  Rollback to a previous version
    diff      Diff two versions
    stats     Show statistics
    init      Initialize with sample templates
"""

import argparse
import os
import sys
import json

# Add src to path for development
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from promptforge import __version__
from promptforge.store import TemplateStore
from promptforge.scorer import QualityScorer
from promptforge.search import SearchEngine
from promptforge.tui import TUI
from promptforge.exporter import ImportExport


def cmd_create(args):
    """Create a new prompt template."""
    store = TemplateStore(args.store)

    # Read content from file or stdin
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read()
    elif args.content:
        content = args.content
    else:
        print(TUI.error("Error: Provide --content or --file"))
        sys.exit(1)

    tags = args.tags.split(",") if args.tags else []

    template = store.create_template(
        name=args.name,
        content=content,
        description=args.description or "",
        tags=tags,
        category=args.category,
    )

    print(TUI.success(f"✅ Template created successfully!"))
    print(TUI.key_value({
        "ID": template["id"],
        "Name": template["name"],
        "Category": template["category"],
        "Variables": template["variables"] or "None",
        "Version": template["version"],
    }))


def cmd_list(args):
    """List all templates."""
    store = TemplateStore(args.store)
    engine = SearchEngine()

    templates = store.list_templates(
        category=args.category,
        tag=args.tag,
        sort_by=args.sort,
        limit=args.limit,
    )

    if not templates:
        print(TUI.dim("  No templates found. Use 'promptforge create' to add one."))
        return

    # Build search index for display
    for t in templates:
        engine.index_document(t["id"], f"{t['name']} {t['description']} {t['content']}")

    print(TUI.header(f"\n📋 Prompt Templates ({len(templates)})\n"))

    headers = ["ID", "Name", "Category", "Tags", "Version", "Rating", "Updated"]
    rows = []
    for t in templates:
        tags = ",".join(t.get("tags", [])[:2]) or "-"
        rating = f"{t.get('rating', 0):.1f}"
        updated = t.get("updated_at", "")[:10]
        rows.append([
            t["id"][:8],
            t["name"][:20],
            t.get("category", "-")[:12],
            tags[:15],
            str(t.get("version", 1)),
            rating,
            updated,
        ])

    print(TUI.table(headers, rows))


def cmd_show(args):
    """Show template details."""
    store = TemplateStore(args.store)
    template = store.get_template(args.id) or store.get_template_by_name(args.id)

    if not template:
        print(TUI.error(f"❌ Template '{args.id}' not found."))
        sys.exit(1)

    # Score the template
    scorer = QualityScorer()
    score_result = scorer.score(template["content"])

    print(TUI.header(f"\n📝 Template: {template['name']}\n"))
    print(TUI.key_value({
        "ID": template["id"],
        "Description": template.get("description", "No description"),
        "Category": template.get("category", "general"),
        "Tags": ", ".join(template.get("tags", [])) or "None",
        "Variables": ", ".join(template.get("variables", [])) or "None",
        "Version": template.get("version", 1),
        "Rating": f"{template.get('rating', 0):.1f}/5.0",
        "Usage Count": template.get("usage_count", 0),
        "Quality Score": f"{score_result['overall_score']}/10.0 ({score_result['grade']})",
        "Created": template.get("created_at", "N/A"),
        "Updated": template.get("updated_at", "N/A"),
    }))

    print(f"\n{ TUI.bold('Content:')}")
    print(TUI.box("Prompt", template["content"]))

    # Show suggestions
    if score_result.get("suggestions"):
        print(f"\n{ TUI.info('💡 Quality Suggestions:')}")
        for s in score_result["suggestions"]:
            print(f"  {s}")


def cmd_update(args):
    """Update an existing template."""
    store = TemplateStore(args.store)
    template = store.get_template(args.id) or store.get_template_by_name(args.id)

    if not template:
        print(TUI.error(f"❌ Template '{args.id}' not found."))
        sys.exit(1)

    tid = template["id"]

    content = None
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read()
    elif args.content:
        content = args.content

    tags = args.tags.split(",") if args.tags else None

    updated = store.update_template(
        tid,
        content=content,
        name=args.name,
        description=args.description,
        tags=tags,
        category=args.category,
        change_note=args.note or "",
    )

    if updated:
        print(TUI.success(f"✅ Template updated to v{updated['version']}!"))
    else:
        print(TUI.dim("No changes made."))


def cmd_delete(args):
    """Delete a template."""
    store = TemplateStore(args.store)
    template = store.get_template(args.id) or store.get_template_by_name(args.id)

    if not template:
        print(TUI.error(f"❌ Template '{args.id}' not found."))
        sys.exit(1)

    if args.force or input(f"Delete '{template['name']}'? [y/N] ").lower() == "y":
        store.delete_template(template["id"])
        print(TUI.success(f"🗑️ Template '{template['name']}' deleted."))
    else:
        print(TUI.dim("Cancelled."))


def cmd_score(args):
    """Score prompt quality."""
    scorer = QualityScorer()

    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read()
    elif args.content:
        content = args.content
    else:
        print(TUI.error("Error: Provide --content or --file"))
        sys.exit(1)

    result = scorer.score(content)

    print(TUI.header(f"\n🎯 Prompt Quality Score\n"))
    print(f"  Overall: {TUI.bold(str(result['overall_score']))}/10.0  "
          f"Grade: {TUI.grade_badge(result['grade'])}")
    print(f"  Words: {result['word_count']}  "
          f"Chars: {result['char_count']}  "
          f"Sentences: {result['sentence_count']}")

    print(f"\n  {TUI.bold('Dimension Scores:')}")
    for dim, detail in result.get("dimensions", {}).items():
        bar = TUI.progress_bar(detail["score"], 10.0, 15)
        print(f"    {dim.capitalize():15s} {bar}  (×{detail['weight']:.0%})")

    if result.get("suggestions"):
        print(f"\n  {TUI.info('Suggestions:')}")
        for s in result["suggestions"]:
            print(f"    {s}")

    if args.json:
        print(f"\n{json.dumps(result, indent=2, ensure_ascii=False)}")


def cmd_compare(args):
    """Compare two prompts."""
    scorer = QualityScorer()

    def read_input(source):
        if source and source.startswith("@"):
            with open(source[1:], "r", encoding="utf-8") as f:
                return f.read()
        return source or ""

    content_a = read_input(args.prompt_a)
    content_b = read_input(args.prompt_b)

    if not content_a or not content_b:
        print(TUI.error("Error: Provide both prompts"))
        sys.exit(1)

    result = scorer.compare_prompts(content_a, content_b)

    print(TUI.header(f"\n⚖️ Prompt Comparison\n"))
    print(f"  Prompt A: {TUI.bold(str(result['prompt_a']['score']))}/10.0 "
          f"({result['prompt_a']['grade']}) — {result['prompt_a']['word_count']} words")
    print(f"  Prompt B: {TUI.bold(str(result['prompt_b']['score']))}/10.0 "
          f"({result['prompt_b']['grade']}) — {result['prompt_b']['word_count']} words")
    print(f"\n  Difference: {result['difference']:+.1f}  "
          f"Winner: {TUI.bold(result['winner'])}")

    print(f"\n  {TUI.bold('Dimension Breakdown:')}")
    for dim, scores in result.get("dimension_comparison", {}).items():
        print(f"    {dim.capitalize():15s}  A: {scores['a']:.1f}  B: {scores['b']:.1f}")


def cmd_search(args):
    """Search templates."""
    store = TemplateStore(args.store)
    engine = SearchEngine()

    # Index all templates
    templates = store.list_templates(limit=1000)
    for t in templates:
        engine.index_document(t["id"], f"{t['name']} {t['description']} {t['content']}")

    results = engine.search(args.query, limit=args.limit)

    if not results:
        print(TUI.dim(f"  No results for '{args.query}'"))
        return

    print(TUI.header(f"\n🔍 Search Results for '{args.query}' ({len(results)} found)\n"))

    for r in results:
        template = store.get_template(r["id"])
        if template:
            print(f"  {TUI.bold(template['name'])} [{template['id'][:8]}] "
                  f"(score: {r['score']:.3f})")
            print(f"    {TUI.dim(r['snippet'][:100])}")
            if r.get("matched_terms"):
                print(f"    Matched: {', '.join(r['matched_terms'][:5])}")
            print()


def cmd_inject(args):
    """Inject variables into a template."""
    store = TemplateStore(args.store)
    template = store.get_template(args.id) or store.get_template_by_name(args.id)

    if not template:
        print(TUI.error(f"❌ Template '{args.id}' not found."))
        sys.exit(1)

    variables = {}
    if args.vars:
        for pair in args.vars:
            if "=" in pair:
                key, value = pair.split("=", 1)
                variables[key.strip()] = value.strip()

    # Check for missing variables
    required = set(template.get("variables", []))
    provided = set(variables.keys())
    missing = required - provided

    if missing:
        print(TUI.warning(f"⚠️ Missing variables: {', '.join(missing)}"))
        for var in missing:
            val = input(f"  Enter value for {{{{{var}}}}}: ")
            variables[var] = val

    result = TemplateStore.inject_variables(template["content"], variables)

    print(TUI.success(f"✅ Variables injected successfully!\n"))
    print(TUI.box("Rendered Prompt", result))

    # Output to file if requested
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
        print(TUI.info(f"\n💾 Output saved to: {args.output}"))

    # Increment usage counter
    store.increment_usage(template["id"])


def cmd_export(args):
    """Export template(s)."""
    store = TemplateStore(args.store)

    if args.all:
        content = store.export_all(fmt=args.format)
    else:
        template = store.get_template(args.id) or store.get_template_by_name(args.id)
        if not template:
            print(TUI.error(f"❌ Template '{args.id}' not found."))
            sys.exit(1)
        content = store.export_template(template["id"], fmt=args.format)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(content)
        print(TUI.success(f"💾 Exported to: {args.output}"))
    else:
        print(content)


def cmd_import(args):
    """Import template(s)."""
    store = TemplateStore(args.store)

    with open(args.file, "r", encoding="utf-8") as f:
        data = f.read()

    fmt = args.format or ImportExport.detect_format(data)
    result = store.import_template(data, fmt=fmt)

    if result:
        if isinstance(result, dict) and "imported" in result:
            print(TUI.success(f"✅ Imported {result['imported']} templates!"))
        else:
            print(TUI.success(f"✅ Imported template: {result.get('name', 'Unknown')} [{result.get('id', '')[:8]}]"))
    else:
        print(TUI.error("❌ Import failed. Check file format."))


def cmd_history(args):
    """Show version history of a template."""
    store = TemplateStore(args.store)
    template = store.get_template(args.id) or store.get_template_by_name(args.id)

    if not template:
        print(TUI.error(f"❌ Template '{args.id}' not found."))
        sys.exit(1)

    versions = store.get_version_history(template["id"])
    if not versions:
        print(TUI.dim("No version history."))
        return

    print(TUI.header(f"\n📜 Version History: {template['name']}\n"))

    headers = ["Version", "Timestamp", "Change Note"]
    rows = []
    for v in reversed(versions):
        rows.append([
            f"v{v['version']}",
            v.get("timestamp", "")[:19],
            v.get("change_note", "")[:40],
        ])
    print(TUI.table(headers, rows))


def cmd_rollback(args):
    """Rollback a template to a specific version."""
    store = TemplateStore(args.store)
    result = store.rollback_template(args.id, args.version)

    if result:
        print(TUI.success(f"✅ Rolled back to v{args.version}!"))
    else:
        print(TUI.error(f"❌ Rollback failed. Version {args.version} not found."))


def cmd_diff(args):
    """Diff two versions of a template."""
    store = TemplateStore(args.store)
    result = store.diff_versions(args.id, args.v1, args.v2)

    if not result:
        print(TUI.error("❌ Diff failed. Check template ID and versions."))
        sys.exit(1)

    print(TUI.header(f"\n📊 Version Diff: {result['template_name']} (v{args.v1} → v{args.v2})\n"))

    if result["added_lines"]:
        print(TUI.success(f"  + Added lines ({len(result['added_lines'])}):"))
        for line in result["added_lines"][:10]:
            print(f"    {TUI.success('+')} {line}")

    if result["removed_lines"]:
        print(TUI.error(f"  - Removed lines ({len(result['removed_lines'])}):"))
        for line in result["removed_lines"][:10]:
            print(f"    {TUI.error('-')} {line}")

    if not result["added_lines"] and not result["removed_lines"]:
        print(TUI.dim("  No differences found."))


def cmd_stats(args):
    """Show store statistics."""
    store = TemplateStore(args.store)
    stats = store.get_stats()

    print(TUI.header(f"\n📊 PromptForge Statistics\n"))
    print(TUI.key_value({
        "Total Templates": stats["total_templates"],
        "Total Versions": stats["total_versions"],
        "Total Usage": stats["total_usage"],
        "Categories": str(stats["categories"]),
        "Unique Tags": ", ".join(stats["unique_tags"][:10]) or "None",
        "Store Path": stats["store_path"],
    }))


def cmd_init(args):
    """Initialize with sample templates."""
    store = TemplateStore(args.store)

    samples = [
        {
            "name": "Code Review Assistant",
            "content": """You are an expert code reviewer with 10+ years of experience in {{language}}.

Please review the following code and provide:

1. **Critical Issues**: Security vulnerabilities, bugs, and logic errors
2. **Code Quality**: Naming conventions, code organization, DRY violations
3. **Performance**: Potential bottlenecks and optimization opportunities
4. **Best Practices**: {{language}}-specific idioms and patterns

For each issue found, provide:
- Severity level (🔴 Critical / 🟡 Warning / 🔵 Suggestion)
- File location and line number
- Clear explanation of the issue
- Specific fix recommendation with code example

Code to review:
```{{language}}
{{code}}
```

Please be thorough but constructive. Focus on actionable feedback.""",
            "description": "Professional code review prompt with structured output",
            "tags": ["code-review", "development", "quality"],
            "category": "development",
        },
        {
            "name": "Technical Blog Writer",
            "content": """Write a {{tone}} technical blog post about {{topic}}.

Requirements:
- Target audience: {{audience}}
- Length: approximately {{length}} words
- Include at least 2 code examples
- Add a practical "Key Takeaways" section at the end

Structure:
1. Engaging introduction with a real-world scenario
2. Clear explanation of core concepts
3. Step-by-step walkthrough with code examples
4. Common pitfalls and how to avoid them
5. Performance considerations
6. Key Takeaways summary

Use markdown formatting with proper headers, code blocks, and inline code.
Make complex concepts accessible without oversimplifying.""",
            "description": "Structured technical blog post generation",
            "tags": ["writing", "blog", "technical"],
            "category": "writing",
        },
        {
            "name": "Data Analysis Report",
            "content": """Analyze the following dataset and generate a comprehensive report.

Dataset context: {{context}}
Analysis goal: {{goal}}

Please provide:

## Executive Summary
- Key findings in 3-5 bullet points
- Overall assessment

## Detailed Analysis
1. **Statistical Overview**: Mean, median, std dev, outliers
2. **Trends & Patterns**: Seasonal trends, correlations, anomalies
3. **Key Insights**: Actionable findings with supporting data
4. **Visualizations**: Recommend specific chart types for key findings

## Recommendations
- Top 3 data-driven recommendations
- Suggested next steps for deeper analysis

## Methodology Notes
- Assumptions made
- Limitations of the analysis

Data:
{{data}}

Format the output in clean markdown suitable for stakeholder presentation.""",
            "description": "Comprehensive data analysis report generator",
            "tags": ["data", "analysis", "report"],
            "category": "data",
        },
        {
            "name": "API Documentation Generator",
            "content": """Generate professional API documentation for the following endpoint.

Endpoint details:
- Method: {{method}}
- Path: {{path}}
- Description: {{description}}

Please document:

### Endpoint Overview
- HTTP method and full URL
- Authentication requirements
- Rate limiting info

### Request
- Headers (with examples)
- Path parameters
- Query parameters
- Request body schema (with types and validation rules)
- Example request (curl and JavaScript fetch)

### Response
- Success response (200/201) with schema
- Error responses (400, 401, 403, 404, 500) with examples
- Response headers

### Code Examples
- cURL
- Python (requests)
- JavaScript (fetch)
- Go (net/http)

### Notes
- Common errors and troubleshooting
- Related endpoints
- Changelog entry format

Use OpenAPI/Swagger-compatible formatting.""",
            "description": "Complete API endpoint documentation generator",
            "tags": ["api", "documentation", "rest"],
            "category": "development",
        },
        {
            "name": "Meeting Summary Generator",
            "content": """Summarize the following meeting transcript into a structured format.

Meeting context:
- Project: {{project}}
- Meeting type: {{meeting_type}}
- Date: {{date}}

Transcript:
{{transcript}}

Please generate:

## 📋 Meeting Summary
Brief overview (2-3 sentences)

## 👥 Participants & Roles
List participants and their key contributions

## 🎯 Key Decisions
Numbered list of decisions made with rationale

## ✅ Action Items
| Owner | Task | Deadline | Priority |
|-------|------|----------|----------|

## 📝 Discussion Points
Key topics discussed with outcomes

## ⚠️ Open Issues / Risks
Unresolved items that need follow-up

## 📅 Next Steps
Recommended agenda for the next meeting

Keep the summary concise but comprehensive. Use markdown tables where appropriate.""",
            "description": "Structured meeting summary from transcript",
            "tags": ["productivity", "meeting", "summary"],
            "category": "productivity",
        },
    ]

    count = 0
    for sample in samples:
        existing = store.get_template_by_name(sample["name"])
        if not existing:
            store.create_template(**sample)
            count += 1

    print(TUI.success(f"✅ Initialized with {count} sample templates!"))
    print(TUI.dim("  Use 'promptforge list' to see all templates."))


def build_parser():
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="promptforge",
        description="PromptForge-CLI — Lightweight Terminal AI Prompt Engineering Workbench",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--version", action="version", version=f"PromptForge-CLI v{__version__}")
    parser.add_argument("--store", type=str, default=None, help="Custom store path")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # create
    p = subparsers.add_parser("create", help="Create a new prompt template")
    p.add_argument("-n", "--name", required=True, help="Template name")
    p.add_argument("-c", "--content", help="Template content")
    p.add_argument("-f", "--file", help="Read content from file")
    p.add_argument("-d", "--description", default="", help="Description")
    p.add_argument("-t", "--tags", default="", help="Comma-separated tags")
    p.add_argument("--category", default="general", help="Category")

    # list
    p = subparsers.add_parser("list", help="List all templates")
    p.add_argument("--category", help="Filter by category")
    p.add_argument("--tag", help="Filter by tag")
    p.add_argument("--sort", default="updated_at", help="Sort field")
    p.add_argument("--limit", type=int, default=50, help="Max results")

    # show
    p = subparsers.add_parser("show", help="Show template details")
    p.add_argument("id", help="Template ID or name")

    # update
    p = subparsers.add_parser("update", help="Update a template")
    p.add_argument("id", help="Template ID or name")
    p.add_argument("-n", "--name", help="New name")
    p.add_argument("-c", "--content", help="New content")
    p.add_argument("-f", "--file", help="Read content from file")
    p.add_argument("-d", "--description", help="New description")
    p.add_argument("-t", "--tags", help="Comma-separated tags")
    p.add_argument("--category", help="New category")
    p.add_argument("--note", default="", help="Change note")

    # delete
    p = subparsers.add_parser("delete", help="Delete a template")
    p.add_argument("id", help="Template ID or name")
    p.add_argument("-f", "--force", action="store_true", help="Skip confirmation")

    # score
    p = subparsers.add_parser("score", help="Score prompt quality")
    p.add_argument("-c", "--content", help="Prompt content to score")
    p.add_argument("-f", "--file", help="Read from file")
    p.add_argument("--json", action="store_true", help="Output as JSON")

    # compare
    p = subparsers.add_parser("compare", help="Compare two prompts")
    p.add_argument("prompt_a", help="First prompt (or @filepath)")
    p.add_argument("prompt_b", help="Second prompt (or @filepath)")

    # search
    p = subparsers.add_parser("search", help="Search templates")
    p.add_argument("query", help="Search query")
    p.add_argument("--limit", type=int, default=10, help="Max results")

    # inject
    p = subparsers.add_parser("inject", help="Inject variables into template")
    p.add_argument("id", help="Template ID or name")
    p.add_argument("-v", "--vars", nargs="*", help="key=value pairs")
    p.add_argument("-o", "--output", help="Output to file")

    # export
    p = subparsers.add_parser("export", help="Export template(s)")
    p.add_argument("id", nargs="?", help="Template ID or name")
    p.add_argument("--format", choices=["json", "markdown", "yaml"], default="json")
    p.add_argument("--all", action="store_true", help="Export all")
    p.add_argument("-o", "--output", help="Output file")

    # import
    p = subparsers.add_parser("import", help="Import template(s)")
    p.add_argument("file", help="Input file")
    p.add_argument("--format", choices=["json", "markdown", "yaml"], default=None)

    # history
    p = subparsers.add_parser("history", help="Show version history")
    p.add_argument("id", help="Template ID or name")

    # rollback
    p = subparsers.add_parser("rollback", help="Rollback to a version")
    p.add_argument("id", help="Template ID or name")
    p.add_argument("version", type=int, help="Target version")

    # diff
    p = subparsers.add_parser("diff", help="Diff two versions")
    p.add_argument("id", help="Template ID or name")
    p.add_argument("v1", type=int, help="First version")
    p.add_argument("v2", type=int, help="Second version")

    # stats
    subparsers.add_parser("stats", help="Show statistics")

    # init
    subparsers.add_parser("init", help="Initialize with sample templates")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    commands = {
        "create": cmd_create,
        "list": cmd_list,
        "show": cmd_show,
        "update": cmd_update,
        "delete": cmd_delete,
        "score": cmd_score,
        "compare": cmd_compare,
        "search": cmd_search,
        "inject": cmd_inject,
        "export": cmd_export,
        "import": cmd_import,
        "history": cmd_history,
        "rollback": cmd_rollback,
        "diff": cmd_diff,
        "stats": cmd_stats,
        "init": cmd_init,
    }

    cmd_func = commands.get(args.command)
    if cmd_func:
        try:
            cmd_func(args)
        except KeyboardInterrupt:
            print(f"\n{TUI.dim('Cancelled.')}")
            sys.exit(0)
        except Exception as e:
            print(TUI.error(f"❌ Error: {e}"))
            sys.exit(1)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
