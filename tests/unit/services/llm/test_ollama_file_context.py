import base64
from email.message import Message
from io import BytesIO
from zipfile import ZipFile

import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from pydag.services.ServiceException import ServiceException
from pydag.services.llm.LLMService import LLMService


PNG = b"\x89PNG\r\n\x1a\nimage payload"


@pytest.fixture
def service():
    calls = []
    service = LLMService(model_provider="OLLAMA")
    service._llm = RunnableLambda(lambda messages: calls.append(messages) or AIMessage(content="ok"))
    service.calls = calls
    return service


@pytest.mark.parametrize("source", ["path", "file_url", "data_uri", "base64", "bytes", "list"])
def test_image_input_forms(service, tmp_path, source):
    path = tmp_path / "picture.png"
    path.write_bytes(PNG)
    encoded = base64.b64encode(PNG).decode("ascii")
    uri = "data:image/png;base64," + encoded
    inputs = {
        "path": str(path), "file_url": path.as_uri(), "data_uri": uri,
        "base64": encoded, "bytes": PNG,
        "list": [str(path), path.as_uri(), uri, encoded, PNG, b"supporting text"],
    }
    assert service.chat("Describe", context_files=inputs[source]) == "ok"
    blocks = service.calls[0][-1].content
    images = [block for block in blocks if block["type"] == "image_url"]
    assert images == [{"type": "image_url", "image_url": {"url": uri}}] * (5 if source == "list" else 1)
    if source == "list":
        assert "File Context: context_file_6\nsupporting text" in blocks[0]["text"]


@pytest.mark.parametrize("content_type, filename", [("image/png", "download.bin"), ("application/octet-stream", "picture.png"), (None, "download")])
def test_remote_images_are_downloaded(service, monkeypatch, content_type, filename):
    import importlib
    module = importlib.import_module("pydag.services.llm.LLMService")
    response = BytesIO(PNG)
    response.headers = Message()
    if content_type:
        response.headers["Content-Type"] = content_type
    calls = []

    def download(url, timeout):
        calls.append((url, timeout))
        return response

    monkeypatch.setattr(module, "urlopen", download)
    url = "https://example.test/" + filename
    service.chat("Describe", context_files=url)
    assert calls == [(url, 30)]
    assert service.calls[0][-1].content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert response.closed


def test_download_failure_has_file_context(service, monkeypatch):
    import importlib
    module = importlib.import_module("pydag.services.llm.LLMService")

    def download(*args, **kwargs):
        raise OSError("unreachable")

    monkeypatch.setattr(module, "urlopen", download)
    with pytest.raises(ServiceException, match="Failed to read Ollama context file: report.txt"):
        service.chat("Q", context_files="https://example.test/report.txt")


def test_text_file_is_labeled_in_prompt(service, tmp_path):
    path = tmp_path / "report.txt"
    path.write_text("Temperature: 42 °C", encoding="utf-8")
    service.chat("Summarize", context_files=str(path))
    text = service.calls[0][-1].content[0]["text"]
    assert "Summarize" in text
    assert "File Context: report.txt\nTemperature: 42 °C" in text


def test_pdf_text_extraction_and_empty_marker(service, tmp_path):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 100 Td (PDF context) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    path = tmp_path / "report.pdf"
    with path.open("wb") as handle:
        writer.write(handle)
    service.chat("Q", context_files=[str(path), path.read_bytes()])
    text = service.calls[0][-1].content[0]["text"]
    assert "File Context: report.pdf\nPDF context" in text
    assert "File Context: context_file_2\nPDF context" in text

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    data = BytesIO()
    writer.write(data)
    service.chat("Q", context_files=data.getvalue())
    assert "No extractable text" in service.calls[1][-1].content[0]["text"]
    assert "not OCR'd" in service.calls[1][-1].content[0]["text"]


@pytest.mark.parametrize("kind", ["docx", "xlsx", "pptx"])
def test_office_extraction_uses_existing_document_service(service, tmp_path, monkeypatch, kind):
    from pydag.services.documents.DocumentTextService import DocumentTextService

    data = BytesIO()
    prefix = {"docx": "word", "xlsx": "xl", "pptx": "ppt"}[kind]
    with ZipFile(data, "w") as archive:
        archive.writestr(prefix + "/document.xml", "<document>Office text</document>")
    paths = []

    def extract(path):
        from pathlib import Path
        paths.append(Path(path))
        assert Path(path).suffix == "." + kind
        assert Path(path).read_bytes() == data.getvalue()
        return "Office text"

    monkeypatch.setattr(DocumentTextService, "extract_text", extract)
    path = tmp_path / ("report." + kind)
    path.write_bytes(data.getvalue())
    service.chat("Q", context_files=[str(path), data.getvalue(), base64.b64encode(data.getvalue()).decode()])
    assert service.calls[0][-1].content[0]["text"].count("Office text") == 3
    assert all(not path.exists() for path in paths)


def test_real_docx_text_is_included(service, tmp_path):
    docx = pytest.importorskip("docx")
    pytest.importorskip("unstructured.partition.docx")
    document = docx.Document()
    document.add_paragraph("Industrial report: temperature is 42 degrees.")
    path = tmp_path / "report.docx"
    document.save(str(path))
    service.chat("Summarize", context_files=str(path))
    assert "Industrial report: temperature is 42 degrees." in service.calls[0][-1].content[0]["text"]


@pytest.mark.parametrize("value", [b"\x00\xff\x01", "data:audio/wav;base64,YWJj", "https://", "https://[broken", "ftp://example.test/a", "not@@base64", "./relative.txt", {"url": "x"}])
def test_invalid_or_unsupported_inputs_fail(service, value):
    with pytest.raises(ServiceException):
        service.chat("Q", context_files=value)
    assert not service.calls


def test_missing_and_relative_paths_fail(service, tmp_path, monkeypatch):
    with pytest.raises(ServiceException, match="does not exist"):
        service.chat("Q", context_files=str(tmp_path / "missing.txt"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "exists.txt").write_text("hello")
    with pytest.raises(ServiceException, match="absolute local paths"):
        service.chat("Q", context_files="exists.txt")


def test_unsupported_local_file_and_corrupt_pdf_fail(service, tmp_path):
    audio = tmp_path / "sample.wav"
    audio.write_bytes(b"RIFF\x00\x01\x02\x03WAVE")
    with pytest.raises(ServiceException, match="unsupported binary context file type"):
        service.chat("Q", context_files=str(audio))
    with pytest.raises(ServiceException, match="Cannot extract Ollama context file"):
        service.chat("Q", context_files=b"%PDF-invalid")
    assert not service.calls


def test_retained_chat_includes_file_context_and_history(monkeypatch):
    calls = []

    def create_llm(self):
        self._llm = RunnableLambda(lambda messages: calls.append(messages) or AIMessage(content="ok"))

    monkeypatch.setattr(LLMService, "_create_llm", create_llm)
    service = LLMService(model_provider="OLLAMA", retain_messages=True)
    service._on_start()
    service.chat("First", context_files=[PNG, b"first context"])
    service.chat("Second", context_files=[PNG, b"second context"])
    assert "first context" in calls[0][-1].content[0]["text"]
    assert "second context" in calls[1][-1].content[0]["text"]
    assert calls[1][0].content == "First"
    assert calls[1][1].content == "ok"
    assert calls[1][-1].content[1]["type"] == "image_url"


def test_chat_ollama_creation_preserves_endpoint(monkeypatch):
    import importlib
    module = importlib.import_module("pydag.services.llm.LLMService")
    calls = []
    monkeypatch.setattr(module, "ChatOllama", lambda **kwargs: calls.append(kwargs))
    LLMService(model_provider="OLLAMA", model="vision:test", endpoint="http://localhost:11435")._create_llm()
    assert calls == [{"model": "vision:test", "base_url": "http://localhost:11435"}]
