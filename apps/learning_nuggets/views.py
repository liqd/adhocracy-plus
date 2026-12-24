import difflib
import hashlib
import re
import urllib.error
import urllib.request
from html import unescape
from urllib.parse import urlparse

from django.core import signing
from django.core.cache import cache
from django.http import Http404
from django.http import HttpResponse
from django.utils.translation import gettext
from django.utils.translation import ngettext
from django.views.decorators.http import require_GET
from django.views.generic import DetailView
from django.views.generic import ListView

from .models import LearningCategory
from .suggestions import request_from_path
from .suggestions import suggested_nuggets
from .visibility import live_public_category_by_slug
from .visibility import live_public_center
from .visibility import live_public_nugget
from .visibility import live_public_nuggets
from .visibility import localized_categories

EMBED_THUMBNAIL_SALT = "learning-nuggets-embed-thumbnail"
EMBED_THUMBNAIL_TIMEOUT = 5
EMBED_THUMBNAIL_MAX_BYTES = 2 * 1024 * 1024
EMBED_THUMBNAIL_CACHE_SECONDS = 60 * 60 * 24 * 7
EMBED_THUMBNAIL_CACHE_PREFIX = "learning-nuggets-embed-thumbnail:"


WORD_RE = re.compile(r"\w+")
UMLAUT_TRANSLATION = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss"})

# German plural endings, longest first. The second value is the number of
# characters that must remain so short singulars (e.g. "Kurs") are not mangled.
PLURAL_ENDINGS = (
    ("innen", 3),
    ("ern", 4),
    ("en", 3),
    ("er", 4),
    ("e", 3),
    ("n", 4),
    ("s", 4),
)


def _stem(word, language_code="de"):
    """Reduce a word to a rough stem so singular and plural match."""
    word = word.casefold()
    if language_code == "de":
        word = word.translate(UMLAUT_TRANSLATION)
        for ending, min_remaining in PLURAL_ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= min_remaining:
                return word[: -len(ending)]
        return word

    if word.endswith("ies") and len(word) > 4:
        return f"{word[:-3]}y"
    if word.endswith("es") and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def _words_match(query_word, text_word):
    """Match two stems, allowing a prefix relation for partial words."""
    if query_word == text_word:
        return True

    shorter, longer = sorted((query_word, text_word), key=len)
    return len(shorter) >= 4 and longer.startswith(shorter)


def matches_text(text, query, language_code="de"):
    """Case-insensitive match with basic singular/plural support.

    The plain substring check keeps prefix searches such as "regist" ->
    "Registration" working. The token/stem comparison additionally makes
    "Profile" match "Profil" in German without introducing a search backend.
    """
    normalised_query = query.casefold()
    if normalised_query in text.casefold():
        return True

    query_words = [
        _stem(word, language_code) for word in WORD_RE.findall(normalised_query)
    ]
    if not query_words:
        return False

    text_words = {_stem(word, language_code) for word in WORD_RE.findall(text)}
    return all(
        any(_words_match(query_word, text_word) for text_word in text_words)
        for query_word in query_words
    )


def _description_text(description):
    """Return the visible text of a rich text description."""
    text = getattr(description, "source", None) or str(description)
    return unescape(re.sub(r"<[^>]+>", " ", text)).replace("\xa0", " ")


def _block_matches(block, query, language_code="de"):
    """Return whether a single StreamField block matches ``query``.

    The acceptance criteria define three searchable fields: the page title
    (handled by the caller), the nugget title and the nugget description.
    """
    if block.block_type != "learning_nugget":
        return False

    value = block.value
    if matches_text(value.get("title") or "", query, language_code):
        return True

    description = value.get("description")
    if description:
        # RichText exposes the raw HTML in ``source``. Replace tags with a
        # space (so words from adjacent blocks do not get glued together) and
        # decode entities before matching the visible text.
        if matches_text(_description_text(description), query, language_code):
            return True
    return False


def search_nuggets(query, language_code=None):
    """Return live, public nuggets matching ``query``.

    Matching is case-insensitive, finds partial words and understands common
    German singular/plural pairs. The curated help content is filtered in
    Python because a database ``icontains`` lookup on the StreamField would
    also match media/document metadata instead of only the nugget title and
    description.
    """
    if not query:
        return []
    return _search_nuggets_in(_searchable_nuggets(language_code), query)


def _searchable_nuggets(language_code=None):
    """Return the public, categorized nuggets once for a search request."""
    return [
        nugget
        for nugget in live_public_nuggets(language_code=language_code)
        if nugget.category_id
    ]


def _nugget_language(nugget):
    return getattr(getattr(nugget, "locale", None), "language_code", None) or "de"


def _search_nuggets_in(nuggets, query):
    """Match ``query`` against an already loaded list of nuggets."""
    return [
        nugget
        for nugget in nuggets
        if matches_text(nugget.title, query, _nugget_language(nugget))
        or any(
            _block_matches(block, query, _nugget_language(nugget))
            for block in nugget.content
        )
    ]


FUZZY_CUTOFF = 0.75
FUZZY_MIN_WORD_LENGTH = 4


def _nugget_search_tokens(nugget):
    """Collect the searchable tokens of a single nugget."""
    tokens = set(WORD_RE.findall(nugget.title.casefold()))
    for block in nugget.content:
        if block.block_type != "learning_nugget":
            continue
        value = block.value
        tokens.update(WORD_RE.findall((value.get("title") or "").casefold()))
        description = value.get("description")
        if description:
            tokens.update(WORD_RE.findall(_description_text(description).casefold()))
    return tokens


def _search_vocabulary(nuggets):
    """Build the vocabulary used for typo correction from eligible nuggets."""
    vocabulary = set()
    for nugget in nuggets:
        vocabulary.update(_nugget_search_tokens(nugget))
    return sorted(word for word in vocabulary if len(word) >= FUZZY_MIN_WORD_LENGTH)


def correct_search_query(query, nuggets):
    """Return a typo-corrected query, or ``None`` if nothing was corrected.

    Only words of a useful length are compared. This is deliberately a plain
    string-similarity correction, not a semantic search.
    """
    query_words = WORD_RE.findall(query)
    if not any(len(word) >= FUZZY_MIN_WORD_LENGTH for word in query_words):
        return None

    vocabulary = _search_vocabulary(nuggets)
    if not vocabulary:
        return None

    corrected_words = []
    changed = False
    for word in query_words:
        normalised = word.casefold()
        if len(normalised) < FUZZY_MIN_WORD_LENGTH:
            corrected_words.append(word)
            continue

        matches = difflib.get_close_matches(
            normalised, vocabulary, n=1, cutoff=FUZZY_CUTOFF
        )
        if matches:
            replacement = matches[0]
            if word[:1].isupper():
                replacement = replacement[:1].upper() + replacement[1:]
            corrected_words.append(replacement)
            changed = changed or replacement.casefold() != normalised
        else:
            corrected_words.append(word)

    if not changed:
        return None
    return " ".join(corrected_words)


def search_nuggets_with_correction(query, language_code=None):
    """Search normally and only retry with a typo correction on no results."""
    nuggets = _searchable_nuggets(language_code)
    results = _search_nuggets_in(nuggets, query)
    if results:
        return results, None

    corrected_query = correct_search_query(query, nuggets)
    if corrected_query:
        results = _search_nuggets_in(nuggets, corrected_query)
        if results:
            return results, corrected_query

    return [], None


def build_search_summary(query, result_count, corrected_query=None):
    """Human readable (and translatable) summary of a sidebar search."""
    result_query = corrected_query or query
    if not result_count:
        return gettext("No results for “%(query)s”.") % {"query": query}

    result_summary = ngettext(
        "%(count)s result for “%(query)s”",
        "%(count)s results for “%(query)s”",
        result_count,
    ) % {"count": result_count, "query": result_query}

    if corrected_query:
        return gettext("No exact results for “%(query)s”. %(results)s") % {
            "query": query,
            "results": result_summary,
        }
    return result_summary


def permission_level_sort_key(level):
    """Sort key for the category index, ordered by the editable levels."""
    return (
        level is None,
        level.order if level is not None else 0,
        level.name if level is not None else "",
    )


class HtmxTemplateMixin:
    """Mixin to serve the partial template for htmx requests.

    Non-htmx requests fall back to the full page so the sidebar also works
    without JavaScript (progressive enhancement).
    """

    htmx_template_name = None

    @property
    def is_htmx(self):
        return self.request.htmx

    def get_template_names(self):
        if self.is_htmx and self.htmx_template_name:
            return [self.htmx_template_name]
        return [self.template_name]

    def get_language_code(self):
        return getattr(self.request, "LANGUAGE_CODE", None)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_htmx"] = self.is_htmx
        context["from_path"] = request_from_path(self.request)
        return context


class LearningCenterView(HtmxTemplateMixin, ListView):
    template_name = "a4_candy_learning_nuggets/learning_center.html"
    htmx_template_name = "a4_candy_learning_nuggets/includes/nuggets_index.html"
    context_object_name = "grouped_categories"
    model = LearningCategory

    def get_queryset(self):
        return localized_categories(self.get_language_code())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        language_code = self.get_language_code()

        # The custom view does not go through Wagtail's page serving, so the
        # page (used for the heading) is looked up once here for both the full
        # page and the htmx partial. This also enforces its view restrictions.
        context["page"] = live_public_center(language_code=language_code)

        # Live sidebar search. The query is capped to keep pathological input
        # from being echoed back (and matched) in full.
        query = self.request.GET.get("q", "").strip()[:100]
        context["query"] = query
        if query:
            context["nuggets"], context["search_correction"] = (
                search_nuggets_with_correction(query, language_code=language_code)
            )
            context["search_summary"] = build_search_summary(
                query,
                len(context["nuggets"]),
                context["search_correction"],
            )
        else:
            context["nuggets"] = []
            context["search_correction"] = None
            context["search_summary"] = ""

        if query:
            # Search results replace the category index in the partial.
            context["suggested_nuggets"] = []
            return context

        context["suggested_nuggets"] = suggested_nuggets(
            self.request, context["from_path"], language_code=language_code
        )

        categories = list(context.get("grouped_categories") or [])

        # One query for all visible nuggets keeps the per-category lists free
        # of N+1 queries.
        nuggets_by_category = {}
        for nugget in live_public_nuggets(language_code=language_code):
            if nugget.category_id:
                nuggets_by_category.setdefault(
                    nugget.category.translation_key, []
                ).append(nugget)

        grouped = {}
        for category in categories:
            level = category.permission_level
            key = level.pk if level else None
            group = grouped.setdefault(
                key, {"permission_level": level, "categories": []}
            )
            group["categories"].append(
                {
                    "category": category,
                    "nuggets": nuggets_by_category.get(category.translation_key, []),
                }
            )

        # Order by the editable permission level order; categories without a
        # permission level are always shown last so they are never dropped.
        context["grouped_categories"] = sorted(
            grouped.values(),
            key=lambda group: permission_level_sort_key(group["permission_level"]),
        )

        return context


class LearningCategoryView(HtmxTemplateMixin, DetailView):
    """View for a specific category, showing all nuggets in that category"""

    template_name = "a4_candy_learning_nuggets/learning_category.html"
    htmx_template_name = "a4_candy_learning_nuggets/includes/nuggets_list.html"
    context_object_name = "category"

    def get_object(self):
        # A restricted Learning Center also hides its category listings.
        return live_public_category_by_slug(
            self.kwargs["category_slug"], self.get_language_code()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Evaluate the (live, public, ordered) nuggets once and reuse the list.
        context["nuggets"] = self.object.ordered_nuggets(
            language_code=self.get_language_code()
        )
        return context


class LearningNuggetView(HtmxTemplateMixin, DetailView):
    """View for a specific learning nugget"""

    template_name = "a4_candy_learning_nuggets/learning_nugget_page.html"
    htmx_template_name = "a4_candy_learning_nuggets/includes/nugget_detail.html"
    context_object_name = "nugget"

    def get_object(self):
        # Get the nugget based on the slug, ensuring it belongs to the correct
        # category and is live / not private.
        language_code = self.get_language_code()
        category = live_public_category_by_slug(
            self.kwargs["category_slug"], language_code
        )
        return live_public_nugget(category, self.kwargs["nugget_slug"], language_code)


def _fetch_embed_thumbnail(url):
    """Fetch a provider preview image server-side, or return ``None``."""
    request = urllib.request.Request(url, headers={"User-Agent": "adhocracy-plus"})
    try:
        with urllib.request.urlopen(
            request, timeout=EMBED_THUMBNAIL_TIMEOUT
        ) as response:
            content_type = response.headers.get_content_type()
            if not content_type.startswith("image/"):
                return None
            content = response.read(EMBED_THUMBNAIL_MAX_BYTES + 1)
    except (urllib.error.URLError, OSError, ValueError):
        return None

    if len(content) > EMBED_THUMBNAIL_MAX_BYTES:
        return None
    return content, content_type


@require_GET
def embed_thumbnail(request, token):
    """Serve a provider preview image from our own origin.

    The signed token contains the thumbnail URL returned by the provider's
    oEmbed endpoint. Proxying it keeps the browser from contacting YouTube or
    Vimeo before the user consents to loading the video.
    """
    try:
        url = signing.loads(token, salt=EMBED_THUMBNAIL_SALT)
    except signing.BadSignature:
        raise Http404

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise Http404

    cache_key = EMBED_THUMBNAIL_CACHE_PREFIX + hashlib.sha256(url.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached is None:
        cached = _fetch_embed_thumbnail(url)
        if cached is None:
            raise Http404
        cache.set(cache_key, cached, EMBED_THUMBNAIL_CACHE_SECONDS)

    content, content_type = cached
    response = HttpResponse(content, content_type=content_type)
    response["Cache-Control"] = f"public, max-age={EMBED_THUMBNAIL_CACHE_SECONDS}"
    return response
