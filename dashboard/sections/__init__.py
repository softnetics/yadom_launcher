"""Dashboard sections, one module each, shown as nav tabs in this order.

A section module has NAME, TITLE (the tab label) and routes(app) -> [(method, path_regex, handler)],
handler(req) -> (status, json_or_bytes[, content_type]). Add a company section by adding a module
here and to SECTIONS, plus its page under static/.
"""
from . import yadom

SECTIONS = [yadom]
