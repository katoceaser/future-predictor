"""Yes/no facts about a page snapshot, read mechanically so that no model grades its own answers."""
import html as html_lib
import re


def visible_text(html):
    body = re.sub(r'(?is)<(script|style|noscript|svg|template)\b.*?</\1>', ' ', html)
    body = re.sub(r'(?s)<!--.*?-->', ' ', body)
    return re.sub(r'\s+', ' ', html_lib.unescape(re.sub(r'(?s)<[^>]+>', ' ', body))).strip()


def nav_text(html):
    return visible_text(' '.join(match.group(0) for match in re.finditer(r'(?is)<(header|nav)\b.*?</\1>', html)))


def title(html):
    found = re.search(r'(?is)<title[^>]*>(.*?)</title>', html)
    return html_lib.unescape(found.group(1)).strip() if found else ''


class View:
    def __init__(self, snapshot):
        self.html = snapshot['html']
        self.text = visible_text(self.html)
        self.nav = nav_text(self.html)
        self.style = self.html + '\n' + '\n'.join(snapshot['css'])

    def says(self, pattern, flags=re.I):
        return bool(re.search(pattern, self.text, flags))

    def nav_says(self, pattern):
        return bool(re.search(pattern, self.nav, re.I))

    def has(self, pattern, flags=re.I):
        return bool(re.search(pattern, self.style, flags))

    def count(self, pattern):
        return len(re.findall(pattern, self.style, re.I))


def dark_by_default(v):
    if re.search(r'<meta[^>]+name=["\']color-scheme["\'][^>]+content=["\']dark', v.html, re.I):
        return True
    opening = re.search(r'<html\b[^>]*>', v.html, re.I)
    return bool(opening and re.search(r'class=["\'][^"\']*\bdark\b|data-(theme|color-mode)=["\']dark', opening.group(0), re.I))


def serif_font(v):
    return any(re.search(r'(?<![-\w])serif\b', family, re.I)
               for family in re.findall(r'font-family:([^;}]+)', v.style, re.I))


# (id, group, plain-language statement, test)
FEATURES = [
    ('c_ai', 'content', 'The page text mentions AI or artificial intelligence', lambda v: v.says(r'\bAI\b', 0) or v.says(r'artificial intelligence|machine learning')),
    ('c_agent', 'content', 'The page text mentions agents', lambda v: v.says(r'\bagents?\b|\bagentic\b')),
    ('c_assistant', 'content', 'The page text mentions a copilot, assistant or chatbot', lambda v: v.says(r'\bcopilot\b|\bassistant\b|\bchatbot\b')),
    ('c_pricing_nav', 'content', 'The header or navigation links to pricing', lambda v: v.nav_says(r'pricing')),
    ('c_docs_nav', 'content', 'The header or navigation links to docs', lambda v: v.nav_says(r'\bdocs\b|documentation')),
    ('c_enterprise', 'content', 'The page text mentions enterprise', lambda v: v.says(r'enterprise')),
    ('c_customers', 'content', 'The page text mentions customers or case studies', lambda v: v.says(r'customer stories|case stud|\bcustomers\b')),
    ('c_login', 'content', 'The page offers log in or sign in', lambda v: v.says(r'\blog ?in\b|\bsign ?in\b')),
    ('c_free', 'content', 'The page offers something free (free trial, start for free)', lambda v: v.says(r'free trial|for free|(start|try|get started|sign up)\W+(\w+\W+){0,2}free')),
    ('c_demo', 'content', 'The page asks visitors to book a demo or contact sales', lambda v: v.says(r'(book|request|get|watch) a demo|contact sales|talk to sales')),
    ('c_open_source', 'content', 'The page text mentions open source', lambda v: v.says(r'open[- ]source')),
    ('c_email_capture', 'content', 'The page has an email input field', lambda v: bool(re.search(r'<input[^>]+type=["\']?email', v.html, re.I))),
    ('c_security', 'content', 'The page text mentions security or compliance', lambda v: v.says(r'\bsecurity\b|\bSOC ?2\b|\bGDPR\b|compliance')),
    ('c_community', 'content', 'The page text mentions community or Discord', lambda v: v.says(r'\bcommunity\b|\bdiscord\b')),
    ('c_changelog', 'content', "The page links to a changelog or what's new", lambda v: v.says(r"changelog|what'?s new|release notes")),
    ('c_developers', 'content', 'The page text addresses developers, APIs or SDKs', lambda v: v.says(r'\bAPIs?\b|\bSDKs?\b', 0) or v.says(r'\bdevelopers?\b')),
    ('c_mobile_app', 'content', 'The page mentions a mobile app (iOS, Android, app stores)', lambda v: v.says(r'App Store|Google Play|\biOS\b|\bAndroid\b', 0)),
    ('c_newsletter', 'content', 'The page mentions a newsletter or subscribing', lambda v: v.says(r'newsletter|\bsubscribe\b')),
    ('c_long', 'content', 'The page has more than 800 words of visible text', lambda v: len(v.text.split()) > 800),
    ('c_templates', 'content', 'The page text mentions templates or a marketplace', lambda v: v.says(r'\btemplates?\b|marketplace')),

    ('d_dark_default', 'design', 'The page is dark by default', dark_by_default),
    ('d_dark_support', 'design', "The styles respond to the visitor's dark-mode setting", lambda v: v.has(r'prefers-color-scheme\s*:\s*dark')),
    ('d_video', 'design', 'The page embeds video', lambda v: bool(re.search(r'<video\b', v.html, re.I))),
    ('d_gradients', 'design', 'The styles use gradients in five or more places', lambda v: v.count(r'(linear|radial|conic)-gradient\(') >= 5),
    ('d_glass', 'design', 'The styles use background blur (frosted glass)', lambda v: v.has(r'backdrop-filter')),
    ('d_variable_font', 'design', 'The styles use variable fonts', lambda v: v.has(r'font-variation-settings|font-weight:\s*\d{3}\s+\d{3}')),
    ('d_grid', 'design', 'The styles use CSS grid layout', lambda v: v.has(r'display:\s*(inline-)?grid')),
    ('d_tokens', 'design', 'The styles reference design tokens (CSS variables) 100 or more times', lambda v: v.count(r'var\(--') >= 100),
    ('d_fluid_type', 'design', 'The styles use fluid sizing with clamp()', lambda v: v.has(r'\bclamp\(')),
    ('d_round', 'design', 'The styles use large corner radii (12px or more)', lambda v: v.has(r'border-radius:\s*(1[2-9]|[2-9]\d|\d{3,})px|border-radius:\s*(\.[7-9]\d*|0\.[7-9]\d*|[1-9]\d*(\.\d+)?)rem')),
    ('d_motion', 'design', 'The styles define eight or more animations', lambda v: v.count(r'@keyframes') >= 8),
    ('d_modern_color', 'design', 'The styles use wide-gamut or mixed colours (oklch, color-mix, display-p3)', lambda v: v.has(r'\bokl(ch|ab)\(|color-mix\(|display-p3')),
    ('d_container_queries', 'design', 'The styles use container queries', lambda v: v.has(r'@container\b')),
    ('d_has_selector', 'design', 'The styles use the :has() selector', lambda v: v.has(r':has\(')),
    ('d_scroll_motion', 'design', 'The styles use scroll-driven animation or view transitions', lambda v: v.has(r'animation-timeline|view-transition|scroll-timeline')),
    ('d_serif', 'design', 'The styles use a serif typeface somewhere', serif_font),
    ('d_modern_images', 'design', 'The page serves AVIF or WebP images', lambda v: v.has(r'\.avif\b|\.webp\b|image/avif|image/webp')),
    ('d_canvas', 'design', 'The page has a canvas element (custom graphics)', lambda v: bool(re.search(r'<canvas\b', v.html, re.I))),
    ('d_svg_heavy', 'design', 'The page has ten or more inline SVG graphics', lambda v: len(re.findall(r'<svg\b', v.html, re.I)) >= 10),
    ('d_layers', 'design', 'The styles use cascade layers', lambda v: v.has(r'@layer\b')),
    ('d_sticky', 'design', 'The styles use sticky positioning', lambda v: v.has(r'position:\s*(-webkit-)?sticky')),
    ('d_aspect_ratio', 'design', 'The styles use aspect-ratio', lambda v: v.has(r'aspect-ratio\s*:')),
]

GROUP = {fid: group for fid, group, _, _ in FEATURES}
LABEL = {fid: label for fid, _, label, _ in FEATURES}


def english(snapshot):
    """The archive sometimes holds a capture made from another country; the wording rules only read English."""
    lang = re.search(r'<html\b[^>]*\blang=["\']?([a-zA-Z-]+)', snapshot['html'], re.I)
    return not lang or lang.group(1).lower().startswith('en')


def extract(snapshot):
    view = View(snapshot)
    return {fid: int(bool(test(view))) for fid, _, _, test in FEATURES}


def excerpt(snapshot, limit=1500):
    return {'title': title(snapshot['html']), 'text': visible_text(snapshot['html'])[:limit]}
