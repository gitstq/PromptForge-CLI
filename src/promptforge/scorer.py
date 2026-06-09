"""
Prompt quality scoring engine — rule-based evaluation with zero dependencies.
Evaluates clarity, specificity, structure, and effectiveness of prompts.
"""

import re
import math
from typing import Dict, List, Tuple


class QualityScorer:
    """Rule-based prompt quality evaluator."""

    # Scoring dimensions and their weights
    DIMENSIONS = {
        "clarity": 0.20,
        "specificity": 0.25,
        "structure": 0.15,
        "context": 0.15,
        "actionability": 0.15,
        "variables": 0.10,
    }

    # Positive indicators (patterns that improve quality)
    POSITIVE_PATTERNS = {
        "clarity": [
            (r"\b(explain|describe|analyze|compare|evaluate|summarize|list|create|write|generate|translate|rewrite|proofread|improve|suggest|recommend)\b", 2),
            (r"\b(please|ensure|make sure|specifically|in detail|step by step|thoroughly)\b", 1),
            (r"[.!?]$", 1),  # Ends with punctuation
        ],
        "specificity": [
            (r"\b(\d+|one|two|three|four|five|first|second|third)\b", 1),
            (r"\b(exactly|precisely|at least|no more than|between \d+ and \d+)\b", 2),
            (r"\b(example|instance|such as|for instance|e\.g\.|i\.e\.)\b", 1),
            (r"\b(format|style|tone|language|output|json|markdown|yaml|csv|html)\b", 2),
            (r"\b(avoid|don't|do not|never|must not|should not)\b", 1),
        ],
        "structure": [
            (r"#{1,6}\s", 2),  # Markdown headers
            (r"\d+\.\s", 2),  # Numbered lists
            (r"[-*]\s", 1),  # Bullet points
            (r"```", 2),  # Code blocks
            (r"\n{2,}", 1),  # Paragraph breaks
            (r"\b(section|part|step|phase|stage|chapter)\b", 1),
        ],
        "context": [
            (r"\b(you are|act as|role|persona|expert|specialist|professional)\b", 2),
            (r"\b(audience|reader|user|beginner|advanced|technical|non-technical)\b", 1),
            (r"\b(background|context|scenario|situation|given that)\b", 2),
            (r"\b(purpose|goal|objective|aim|target)\b", 1),
        ],
        "actionability": [
            (r"\b(output|result|deliverable|produce|provide|return|generate)\b", 2),
            (r"\b(if|when|then|else|otherwise|condition|requirement)\b", 1),
            (r"\b(complete|include|contain|cover|address|handle)\b", 1),
            (r"\b(quality|criteria|standard|requirement|constraint|limitation)\b", 1),
        ],
        "variables": [
            (r"\{\{\w+\}\}", 3),  # Template variables
            (r"\$\w+", 1),  # Shell-style variables
            (r"\[.*?\]", 1),  # Placeholder brackets
        ],
    }

    # Negative indicators (patterns that reduce quality)
    NEGATIVE_PATTERNS = [
        (r"^(hi|hello|hey|ok|sure|yes|no|thanks?|bye)\s*[.!]?$", -10),  # Too short/generic
        (r"(.)\1{4,}", -2),  # Character repetition
        (r"^[A-Z\s]{1,20}$", -5),  # All caps short text
    ]

    def score(self, content: str) -> Dict:
        """Score a prompt and return detailed analysis."""
        if not content or not content.strip():
            return self._empty_result()

        content = content.strip()
        word_count = len(content.split())
        char_count = len(content)
        sentence_count = len(re.split(r'[.!?]+', content))

        dimension_scores = {}
        details = {}

        for dimension, weight in self.DIMENSIONS.items():
            raw_score, matches = self._score_dimension(content, dimension)
            normalized = min(10.0, raw_score)
            dimension_scores[dimension] = normalized
            details[dimension] = {
                "score": round(normalized, 1),
                "weight": weight,
                "weighted_score": round(normalized * weight, 2),
                "matches": matches,
            }

        # Apply negative pattern penalties
        penalty = 0
        for pattern, score in self.NEGATIVE_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE | re.MULTILINE):
                penalty += score

        # Length bonuses/penalties
        length_score = self._score_length(word_count)

        # Calculate final score
        weighted_total = sum(d["weighted_score"] for d in details.values())
        final_score = max(0.0, min(10.0, weighted_total + penalty / 10.0 + length_score))

        # Determine grade
        grade = self._score_to_grade(final_score)

        # Generate suggestions
        suggestions = self._generate_suggestions(content, dimension_scores, word_count)

        return {
            "overall_score": round(final_score, 1),
            "grade": grade,
            "word_count": word_count,
            "char_count": char_count,
            "sentence_count": max(1, sentence_count - 1),
            "dimensions": details,
            "suggestions": suggestions,
            "penalty": penalty,
            "length_bonus": round(length_score, 1),
        }

    def _score_dimension(self, content: str, dimension: str) -> Tuple[float, List[str]]:
        """Score a single dimension."""
        patterns = self.POSITIVE_PATTERNS.get(dimension, [])
        total_score = 0.0
        matches = []

        for pattern, score in patterns:
            found = re.findall(pattern, content, re.IGNORECASE)
            if found:
                total_score += min(score * len(found), score * 3)  # Cap per pattern
                matches.append(f"+{min(score * len(found), score * 3):.0f} ({pattern[:30]}... x{len(found)})")

        return total_score, matches

    def _score_length(self, word_count: int) -> float:
        """Score based on prompt length."""
        if word_count < 5:
            return -2.0
        elif word_count < 10:
            return -0.5
        elif word_count < 20:
            return 0.5
        elif word_count < 100:
            return 1.0
        elif word_count < 500:
            return 1.5
        elif word_count < 1000:
            return 1.0
        else:
            return 0.5

    def _score_to_grade(self, score: float) -> str:
        """Convert numeric score to letter grade."""
        if score >= 9.0:
            return "S"
        elif score >= 8.0:
            return "A"
        elif score >= 7.0:
            return "B"
        elif score >= 5.0:
            return "C"
        elif score >= 3.0:
            return "D"
        else:
            return "F"

    def _generate_suggestions(
        self, content: str, scores: Dict[str, float], word_count: int
    ) -> List[str]:
        """Generate improvement suggestions based on scores."""
        suggestions = []

        if scores.get("clarity", 0) < 5:
            suggestions.append(
                "💡 Add clear action verbs (explain, analyze, create) at the beginning"
            )
        if scores.get("specificity", 0) < 5:
            suggestions.append(
                "💡 Specify output format, length constraints, and concrete examples"
            )
        if scores.get("structure", 0) < 4:
            suggestions.append(
                "💡 Use markdown headers (#), numbered lists, or sections for better structure"
            )
        if scores.get("context", 0) < 4:
            suggestions.append(
                "💡 Define a role/persona and target audience for more contextual responses"
            )
        if scores.get("actionability", 0) < 4:
            suggestions.append(
                "💡 Include clear output requirements, quality criteria, and constraints"
            )
        if scores.get("variables", 0) < 2 and "{{" not in content:
            suggestions.append(
                "💡 Consider using {{variable}} placeholders for reusable templates"
            )
        if word_count < 15:
            suggestions.append(
                "💡 Prompt is too short — add more context, examples, and constraints"
            )
        elif word_count > 800:
            suggestions.append(
                "💡 Prompt is very long — consider splitting into sections or simplifying"
            )

        if not suggestions:
            suggestions.append("✅ Prompt quality looks good! No major improvements needed.")

        return suggestions

    def _empty_result(self) -> Dict:
        """Return empty result for empty content."""
        return {
            "overall_score": 0.0,
            "grade": "F",
            "word_count": 0,
            "char_count": 0,
            "sentence_count": 0,
            "dimensions": {},
            "suggestions": ["❌ Empty prompt — please provide content to evaluate"],
            "penalty": 0,
            "length_bonus": 0.0,
        }

    def compare_prompts(self, prompt_a: str, prompt_b: str) -> Dict:
        """Compare two prompts side by side."""
        score_a = self.score(prompt_a)
        score_b = self.score(prompt_b)

        return {
            "prompt_a": {
                "score": score_a["overall_score"],
                "grade": score_a["grade"],
                "word_count": score_a["word_count"],
            },
            "prompt_b": {
                "score": score_b["overall_score"],
                "grade": score_b["grade"],
                "word_count": score_b["word_count"],
            },
            "difference": round(score_a["overall_score"] - score_b["overall_score"], 1),
            "winner": "A" if score_a["overall_score"] > score_b["overall_score"] else (
                "B" if score_b["overall_score"] > score_a["overall_score"] else "TIE"
            ),
            "dimension_comparison": {
                dim: {
                    "a": score_a["dimensions"].get(dim, {}).get("score", 0),
                    "b": score_b["dimensions"].get(dim, {}).get("score", 0),
                }
                for dim in self.DIMENSIONS
            },
        }
