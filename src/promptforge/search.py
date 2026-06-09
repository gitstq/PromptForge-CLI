"""
TF-IDF based semantic search engine for prompt templates.
Zero external dependencies — pure Python implementation.
"""

import math
import re
import string
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Tuple


class SearchEngine:
    """TF-IDF based search with fuzzy matching and keyword highlighting."""

    STOP_WORDS = {
        "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
        "have", "has", "had", "do", "does", "did", "will", "would", "could",
        "should", "may", "might", "shall", "can", "need", "dare", "ought",
        "used", "to", "of", "in", "for", "on", "with", "at", "by", "from",
        "as", "into", "through", "during", "before", "after", "above", "below",
        "between", "out", "off", "over", "under", "again", "further", "then",
        "once", "here", "there", "when", "where", "why", "how", "all", "each",
        "every", "both", "few", "more", "most", "other", "some", "such", "no",
        "nor", "not", "only", "own", "same", "so", "than", "too", "very",
        "just", "because", "but", "and", "or", "if", "while", "about", "up",
        "it", "its", "this", "that", "these", "those", "i", "me", "my", "we",
        "our", "you", "your", "he", "him", "his", "she", "her", "they", "them",
        "their", "what", "which", "who", "whom",
    }

    def __init__(self):
        self._documents: Dict[str, str] = {}
        self._doc_tokens: Dict[str, List[str]] = {}
        self._idf: Dict[str, float] = {}
        self._doc_freq: Dict[str, int] = defaultdict(int)
        self._total_docs = 0

    def index_document(self, doc_id: str, text: str) -> None:
        """Add or update a document in the search index."""
        # Remove old document if re-indexing
        if doc_id in self._documents:
            self._remove_from_index(doc_id)

        self._documents[doc_id] = text
        tokens = self._tokenize(text)
        self._doc_tokens[doc_id] = tokens

        unique_tokens = set(tokens)
        for token in unique_tokens:
            self._doc_freq[token] += 1

        self._total_docs = len(self._documents)
        self._compute_idf()

    def _remove_from_index(self, doc_id: str) -> None:
        """Remove a document from the index."""
        if doc_id not in self._documents:
            return

        tokens = self._doc_tokens.get(doc_id, [])
        unique_tokens = set(tokens)
        for token in unique_tokens:
            self._doc_freq[token] = max(0, self._doc_freq[token] - 1)

        del self._documents[doc_id]
        del self._doc_tokens[doc_id]

    def _compute_idf(self) -> None:
        """Compute IDF values for all terms."""
        self._idf = {}
        for term, freq in self._doc_freq.items():
            if freq > 0:
                self._idf[term] = math.log(self._total_docs / freq) + 1
            else:
                self._idf[term] = 0

    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text into lowercase words, removing punctuation and stop words."""
        # Convert to lowercase
        text = text.lower()
        # Remove variable placeholders like {{name}}
        text = re.sub(r'\{\{[^}]+\}\}', ' ', text)
        # Replace punctuation with spaces
        text = re.sub(r'[^\w\s]', ' ', text)
        # Split into tokens
        tokens = text.split()
        # Remove stop words and short tokens
        return [t for t in tokens if t not in self.STOP_WORDS and len(t) > 1]

    def search(
        self,
        query: str,
        limit: int = 10,
        min_score: float = 0.0,
        category_filter: Optional[str] = None,
        tag_filter: Optional[str] = None,
    ) -> List[Dict]:
        """Search documents using TF-IDF scoring."""
        if not query or not self._documents:
            return []

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        results = []

        for doc_id, doc_text in self._documents.items():
            doc_tokens = self._doc_tokens.get(doc_id, [])

            # TF-IDF cosine similarity
            score = self._cosine_similarity(query_tokens, doc_tokens)

            if score >= min_score:
                # Extract snippet with highlighted matches
                snippet = self._extract_snippet(doc_text, query_tokens)

                results.append({
                    "id": doc_id,
                    "score": round(score, 4),
                    "snippet": snippet,
                    "matched_terms": list(set(query_tokens) & set(doc_tokens)),
                })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    def _cosine_similarity(self, query_tokens: List[str], doc_tokens: List[str]) -> float:
        """Compute cosine similarity between query and document."""
        query_tf = Counter(query_tokens)
        doc_tf = Counter(doc_tokens)

        # Build vectors
        all_terms = set(query_tf.keys()) | set(doc_tf.keys())
        query_vec = []
        doc_vec = []

        for term in all_terms:
            q_weight = query_tf.get(term, 0) * self._idf.get(term, 0)
            d_weight = doc_tf.get(term, 0) * self._idf.get(term, 0)
            query_vec.append(q_weight)
            doc_vec.append(d_weight)

        # Cosine similarity
        dot_product = sum(q * d for q, d in zip(query_vec, doc_vec))
        q_mag = math.sqrt(sum(q ** 2 for q in query_vec))
        d_mag = math.sqrt(sum(d ** 2 for d in doc_vec))

        if q_mag == 0 or d_mag == 0:
            return 0.0

        return dot_product / (q_mag * d_mag)

    def _extract_snippet(self, text: str, query_tokens: List[str], max_length: int = 150) -> str:
        """Extract a relevant snippet from the document with highlighted matches."""
        sentences = re.split(r'[.!?]+', text)
        query_set = set(query_tokens)

        best_sentence = ""
        best_score = 0

        for sentence in sentences:
            sentence_tokens = set(self._tokenize(sentence))
            overlap = len(sentence_tokens & query_set)
            if overlap > best_score:
                best_score = overlap
                best_sentence = sentence.strip()

        if not best_sentence:
            best_sentence = text[:max_length]

        if len(best_sentence) > max_length:
            best_sentence = best_sentence[:max_length] + "..."

        # Highlight matched terms
        for term in query_tokens:
            if len(term) > 2:
                pattern = re.compile(re.escape(term), re.IGNORECASE)
                best_sentence = pattern.sub(f"**{term}**", best_sentence)

        return best_sentence

    def fuzzy_search(self, query: str, limit: int = 5) -> List[Dict]:
        """Fuzzy search using character-level bigram similarity."""
        if not query or not self._documents:
            return []

        query_bigrams = self._get_bigrams(query.lower())
        if not query_bigrams:
            return []

        results = []
        for doc_id, doc_text in self._documents.items():
            # Check name match first (faster)
            name_bigrams = self._get_bigrams(doc_id.lower())
            name_score = self._bigram_similarity(query_bigrams, name_bigrams)

            # Also check content
            content_bigrams = self._get_bigrams(doc_text.lower()[:200])
            content_score = self._bigram_similarity(query_bigrams, content_bigrams)

            score = max(name_score, content_score)

            if score > 0.15:
                results.append({
                    "id": doc_id,
                    "score": round(score, 4),
                    "type": "fuzzy",
                })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    def _get_bigrams(self, text: str) -> List[str]:
        """Get character-level bigrams from text."""
        text = re.sub(r'\s+', '', text)
        return [text[i:i+2] for i in range(len(text) - 1)]

    def _bigram_similarity(self, bigrams_a: List[str], bigrams_b: List[str]) -> float:
        """Compute Jaccard-like similarity between bigram sets."""
        if not bigrams_a or not bigrams_b:
            return 0.0

        set_a = set(b.lower() for b in bigrams_a)
        set_b = set(b.lower() for b in bigrams_b)
        intersection = len(set_a & set_b)
        union = len(set_a | set_b)

        return intersection / union if union > 0 else 0.0

    def get_stats(self) -> Dict:
        """Get search engine statistics."""
        return {
            "total_documents": self._total_docs,
            "unique_terms": len(self._doc_freq),
            "indexed_tokens": sum(len(t) for t in self._doc_tokens.values()),
        }
