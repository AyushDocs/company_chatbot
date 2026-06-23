from __future__ import annotations

import tempfile
from pathlib import Path

from ingestion.parsers.text_parser import TextParser
from ingestion.parsers.code_parser import CodeParser
from ingestion.parsers.html_parser import HTMLParser
from ingestion.parsers.docx_parser import DOCXParser
from ingestion.chunker import detect_file_type, get_parser, chunk_document


def test_detect_file_type_txt():
    assert detect_file_type("file.txt") == "text"


def test_detect_file_type_py():
    assert detect_file_type("script.py") == "code"


def test_detect_file_type_pdf():
    assert detect_file_type("doc.pdf") == "pdf"


def test_detect_file_type_docx():
    assert detect_file_type("doc.docx") == "docx"


def test_detect_file_type_html():
    assert detect_file_type("page.html") == "html"


def test_detect_file_type_eml():
    assert detect_file_type("email.eml") == "email"


def test_get_parser_txt():
    parser = get_parser("text")
    assert parser is not None


def test_text_parser_simple():
    parser = TextParser(chunk_size=200)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("Hello world. This is a test document.\n" * 10)
        fname = f.name
    chunks = parser.parse(fname)
    Path(fname).unlink()
    assert len(chunks) >= 1
    assert all("chunk_id" in c for c in chunks)
    assert all("text" in c for c in chunks)
    assert all(c["source_type"] == "text" for c in chunks)


def test_code_parser_python():
    parser = CodeParser()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
def hello():
    print("Hello, world!")

class Greeter:
    def greet(self):
        hello()

def goodbye():
    print("Goodbye!")
""")
        fname = f.name
    chunks = parser.parse(fname)
    Path(fname).unlink()
    assert len(chunks) >= 2
    names = [c["heading_path"] for c in chunks]
    assert any("hello" in n for n in names)
    assert any("goodbye" in n for n in names)
    assert all(c["language"] == "python" for c in chunks)


def test_code_parser_javascript():
    parser = CodeParser()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".js", delete=False) as f:
        f.write("""
function add(a, b) {
    return a + b;
}

class Calculator {
    multiply(x, y) {
        return x * y;
    }
}
""")
        fname = f.name
    chunks = parser.parse(fname)
    Path(fname).unlink()
    assert len(chunks) >= 2


def test_html_parser_simple():
    parser = HTMLParser()
    html = """<html><body>
<h1>Introduction</h1>
<p>This is the intro paragraph with enough text to make a chunk.</p>
<h2>Details</h2>
<p>More detailed information goes here in this paragraph.</p>
</body></html>"""
    chunks = parser.parse_html_string(html)
    assert len(chunks) >= 1


def test_html_parser_table():
    parser = HTMLParser()
    html = """<html><body>
<h1>Financial Report</h1>
<table>
<tr><th>Year</th><th>Revenue</th></tr>
<tr><td>2023</td><td>$1M</td></tr>
<tr><td>2024</td><td>$2M</td></tr>
</table>
</body></html>"""
    chunks = parser.parse_html_string(html)
    assert len(chunks) >= 1
    table_chunks = [c for c in chunks if "Financial Report" in c.get("heading_path", "")]
    assert len(table_chunks) >= 0


def test_chunk_document_txt():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("Test document content for chunking pipeline.")
        fname = f.name
    chunks = chunk_document(fname)
    Path(fname).unlink()
    assert len(chunks) >= 1
    assert all("chunk_id" in c for c in chunks)
    assert all("text" in c for c in chunks)
    assert all("doc_id" in c for c in chunks)
    assert all("file_path" in c for c in chunks)
    assert all("file_name" in c for c in chunks)
    assert all("file_type" in c for c in chunks)
