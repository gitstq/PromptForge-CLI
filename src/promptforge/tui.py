"""
Terminal UI (TUI) rendering utilities — colorful, zero-dependency terminal output.
"""

import os
import sys
import textwrap
from typing import Any, Dict, List, Optional


class TUI:
    """Lightweight terminal UI renderer with colors and formatting."""

    # ANSI color codes
    COLORS = {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[2m",
        "underline": "\033[4m",
        "red": "\033[91m",
        "green": "\033[92m",
        "yellow": "\033[93m",
        "blue": "\033[94m",
        "magenta": "\033[95m",
        "cyan": "\033[96m",
        "white": "\033[97m",
        "gray": "\033[90m",
        "bg_red": "\033[41m",
        "bg_green": "\033[42m",
        "bg_yellow": "\033[43m",
        "bg_blue": "\033[44m",
    }

    GRADE_COLORS = {
        "S": ("bg_yellow", "red"),
        "A": ("green", "reset"),
        "B": ("blue", "reset"),
        "C": ("cyan", "reset"),
        "D": ("yellow", "reset"),
        "F": ("red", "reset"),
    }

    @staticmethod
    def supports_color() -> bool:
        """Check if terminal supports color output."""
        if os.environ.get("NO_COLOR"):
            return False
        if os.environ.get("TERM") in ("dumb", ""):
            return False
        if sys.platform == "win32" and not os.environ.get("ANSICON"):
            return False
        return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

    @classmethod
    def colorize(cls, text: str, *colors: str) -> str:
        """Apply color codes to text."""
        if not cls.supports_color():
            return text
        result = ""
        for c in colors:
            result += cls.COLORS.get(c, "")
        result += text
        result += cls.COLORS["reset"]
        return result

    @classmethod
    def bold(cls, text: str) -> str:
        return cls.colorize(text, "bold")

    @classmethod
    def dim(cls, text: str) -> str:
        return cls.colorize(text, "dim")

    @classmethod
    def success(cls, text: str) -> str:
        return cls.colorize(text, "green")

    @classmethod
    def error(cls, text: str) -> str:
        return cls.colorize(text, "red")

    @classmethod
    def warning(cls, text: str) -> str:
        return cls.colorize(text, "yellow")

    @classmethod
    def info(cls, text: str) -> str:
        return cls.colorize(text, "cyan")

    @classmethod
    def header(cls, text: str) -> str:
        return cls.colorize(text, "bold", "blue")

    @classmethod
    def grade_badge(cls, grade: str) -> str:
        """Render a grade as a colored badge."""
        fg, bg = cls.GRADE_COLORS.get(grade, ("white", "reset"))
        return cls.colorize(f" {grade} ", bg, "bold", fg)

    @classmethod
    def progress_bar(cls, value: float, max_value: float = 10.0, width: int = 20) -> str:
        """Render a progress bar."""
        ratio = min(1.0, max(0.0, value / max_value))
        filled = int(ratio * width)
        empty = width - filled

        if ratio >= 0.8:
            bar_color = "green"
        elif ratio >= 0.5:
            bar_color = "yellow"
        else:
            bar_color = "red"

        bar = "█" * filled + "░" * empty
        return cls.colorize(bar, bar_color) + f" {value:.1f}/{max_value:.0f}"

    @classmethod
    def table(cls, headers: List[str], rows: List[List[str]], col_widths: Optional[List[int]] = None) -> str:
        """Render a simple table."""
        if not rows:
            return cls.dim("  (no data)")

        if col_widths is None:
            col_widths = []
            for i, header in enumerate(headers):
                max_w = len(header)
                for row in rows:
                    if i < len(row):
                        max_w = max(max_w, len(str(row[i])))
                col_widths.append(min(max_w + 2, 40))

        # Header
        lines = []
        header_line = ""
        for i, h in enumerate(headers):
            w = col_widths[i] if i < len(col_widths) else 15
            header_line += cls.colorize(h.ljust(w), "bold", "cyan")
        lines.append(header_line)

        # Separator
        sep = ""
        for w in col_widths:
            sep += "─" * w
        lines.append(cls.dim(sep))

        # Rows
        for row in rows:
            line = ""
            for i, cell in enumerate(row):
                w = col_widths[i] if i < len(col_widths) else 15
                line += str(cell).ljust(w)
            lines.append(line)

        return "\n".join(lines)

    @classmethod
    def box(cls, title: str, content: str, color: str = "blue") -> str:
        """Render content in a box."""
        lines = content.split("\n")
        max_width = max(len(line) for line in lines) if lines else 0
        max_width = max(max_width, len(title) + 4)

        border = cls.colorize("─" * (max_width + 4), color)
        top = cls.colorize(f"┌{border[2:]}", color)
        bottom = cls.colorize(f"└{border[2:]}", color)

        title_line = cls.colorize(f"│ {title}", color) + " " * (max_width - len(title) + 1) + cls.colorize("│", color)

        content_lines = []
        for line in lines:
            content_lines.append(
                cls.colorize("│ ", color) + line.ljust(max_width + 1) + cls.colorize("│", color)
            )

        return "\n".join([top, title_line] + content_lines + [bottom])

    @classmethod
    def key_value(cls, data: Dict[str, Any], indent: int = 2) -> str:
        """Render key-value pairs."""
        prefix = " " * indent
        lines = []
        for key, value in data.items():
            if isinstance(value, list):
                lines.append(f"{prefix}{cls.bold(key)}:")
                for item in value:
                    lines.append(f"{prefix}  • {item}")
            elif isinstance(value, dict):
                lines.append(f"{prefix}{cls.bold(key)}:")
                for k, v in value.items():
                    lines.append(f"{prefix}  {cls.dim(k)}: {v}")
            else:
                lines.append(f"{prefix}{cls.bold(key)}: {value}")
        return "\n".join(lines)

    @classmethod
    def wrap_text(cls, text: str, width: int = 70, indent: int = 0) -> str:
        """Wrap text to a specific width."""
        prefix = " " * indent
        wrapped = textwrap.wrap(text, width=width - indent)
        return "\n".join(prefix + line for line in wrapped)

    @classmethod
    def clear_screen(cls) -> None:
        """Clear the terminal screen."""
        os.system("cls" if sys.platform == "win32" else "clear")
