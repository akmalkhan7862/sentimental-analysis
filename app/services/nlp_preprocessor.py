import html
import re
from functools import lru_cache

try:
    from nltk.stem import WordNetLemmatizer
except ImportError:  # pragma: no cover
    WordNetLemmatizer = None

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
HTML_TAG_RE = re.compile(r"<[^>]+>")
NON_ALPHA_RE = re.compile(r"[^a-z\s]")
MULTI_SPACE_RE = re.compile(r"\s+")
ELONGATED_RE = re.compile(r"(.)\1{2,}")

CONTRACTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bcan't\b"), "can not"),
    (re.compile(r"\bcannot\b"), "can not"),
    (re.compile(r"\bwon't\b"), "will not"),
    (re.compile(r"\bshan't\b"), "shall not"),
    (re.compile(r"n't\b"), " not"),
    (re.compile(r"\bi'm\b"), "i am"),
    (re.compile(r"\bit's\b"), "it is"),
    (re.compile(r"\bthat's\b"), "that is"),
    (re.compile(r"\bthere's\b"), "there is"),
    (re.compile(r"\bwhat's\b"), "what is"),
    (re.compile(r"\blet's\b"), "let us"),
    (re.compile(r"'re\b"), " are"),
    (re.compile(r"'ve\b"), " have"),
    (re.compile(r"'ll\b"), " will"),
    (re.compile(r"'d\b"), " would"),
]

# Remove low-signal grammar words while keeping negations, contrast words,
# intensity qualifiers ("too", "very", "more"), and phrasal particles ("out", "off", "down").
STOPWORDS = {
    "a", "an", "the", "and", "or", "if", "while", "of", "at", "by", "for",
    "with", "about", "into", "through", "during", "before", "after", "to",
    "from", "in", "on", "then", "once", "here", "there", "all", "any",
    "both", "each", "few", "other", "some", "such", "own", "same", "so",
    "than", "s", "t", "now", "i", "me", "my", "myself", "we", "our", "ours",
    "you", "your", "yours", "he", "him", "his", "she", "her", "hers", "it",
    "its", "they", "them", "their", "theirs", "what", "which", "who", "whom",
    "this", "that", "these", "those", "am", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "having", "do", "does", "did",
    "doing", "as",
}

NEGATION_WORDS = {"no", "not", "nor", "never", "neither", "none", "nothing", "nowhere", "hardly", "barely"}


@lru_cache(maxsize=1)
def _get_lemmatizer():
    if WordNetLemmatizer is None:
        return None
    try:
        lemmatizer = WordNetLemmatizer()
        # Probe wordnet availability once; if corpus missing, fall back cleanly
        lemmatizer.lemmatize("reviews")
        return lemmatizer
    except LookupError:
        return None


def _expand_contractions(text: str) -> str:
    for pattern, replacement in CONTRACTION_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def preprocess_text(raw_text: str) -> str:
    """Normalize product review text while preserving negations and sentiment qualifiers."""
    if not raw_text:
        return ""

    text = html.unescape(str(raw_text)).lower()
    text = URL_RE.sub(" ", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = text.replace("’", "'").replace("`", "'")
    text = _expand_contractions(text)
    text = NON_ALPHA_RE.sub(" ", text)
    text = ELONGATED_RE.sub(r"\1\1", text)
    text = MULTI_SPACE_RE.sub(" ", text).strip()

    if not text:
        return ""

    lemmatizer = _get_lemmatizer()
    tokens: list[str] = []
    for token in text.split():
        if token in STOPWORDS and token not in NEGATION_WORDS:
            continue
        if len(token) == 1 and token not in {"a", "i"}:
            continue
        if lemmatizer is not None:
            token = lemmatizer.lemmatize(token)
        tokens.append(token)

    return " ".join(tokens)
