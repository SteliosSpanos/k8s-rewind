from scraper.plaintext import html_to_text


def test_strips_tags_and_decodes_entities():
    assert html_to_text("<p>Exams &amp; <b>labs</b></p>") == "Exams & labs"


def test_drops_script_and_style_content():
    html = "<style>p{}</style>Hi<script>alert(1)</script> there"
    assert html_to_text(html) == "Hi there"


def test_collapses_whitespace():
    assert html_to_text("<p>a\n\n   b</p>\t<p>c</p>") == "a b c"


def test_truncates():
    assert html_to_text("x" * 50, max_chars=10) == "x" * 10


def test_empty_input():
    assert html_to_text(None) == ""
    assert html_to_text("") == ""
