"""Offline tests using temporary documents and mocked model, parser, and store.

Chunking and metadata filtering use real implementations. These tests do not
assess model quality or PDF parsing (covered by the RAGService PDF tests).
"""

from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document

import pydag.services.documents.FileEmbeddingService as embedding_module
from pydag.services.documents.FileEmbeddingService import FileEmbeddingService
from pydag.services.ServiceException import ServiceException


@pytest.fixture
def embedding_backend(tmp_path, monkeypatch):
    model_root = tmp_path / "models"
    model_root.mkdir()
    monkeypatch.setattr(FileEmbeddingService, "MODEL_RESOURCE_FOLDER", model_root)
    monkeypatch.setattr(FileEmbeddingService, "EMBEDDINGS_RESOURCE_FOLDER", tmp_path / "stores")
    model = Mock()
    model.save.side_effect = lambda path: Path(path).mkdir(parents=True)
    sentence_transformer = Mock(return_value=model)
    embeddings = Mock()
    monkeypatch.setattr(embedding_module, "SentenceTransformer", sentence_transformer)
    monkeypatch.setattr(embedding_module, "HuggingFaceEmbeddings", embeddings)
    stores = {}

    def create_store(embedding_function, persist_directory=None):
        # Reopening a persistent store retains its indexed document IDs.
        if persist_directory is not None and persist_directory in stores:
            return stores[persist_directory]
        store = Mock()
        indexed = {}
        store.get_by_ids.side_effect = lambda ids: [indexed[key] for key in ids if key in indexed]

        def add_documents(documents, ids):
            assert len(documents) == len(ids)
            indexed.update(zip(ids, documents))

        store.add_documents.side_effect = add_documents
        store.get.return_value = indexed
        if persist_directory is not None:
            stores[persist_directory] = store
        return store

    chroma = Mock(side_effect=create_store)
    monkeypatch.setattr(embedding_module, "Chroma", chroma)

    def load_document(path, strategy):
        assert strategy == "auto"
        loader = Mock()
        loader.load.return_value = [Document(
            page_content=Path(path).read_text(encoding="utf-8"),
            metadata={"source": path, "complex": [1, 2]},
        )]
        return loader

    loader = Mock(side_effect=load_document)
    monkeypatch.setattr(embedding_module, "UnstructuredLoader", loader)
    services = []

    def start_service(folders, store_name=None):
        service = FileEmbeddingService(docs_folder=folders, store_name=store_name)
        service.install()
        services.append(service)
        service.start()
        return service

    yield start_service, loader, chroma, sentence_transformer, embeddings
    for service in services:
        service.stop()
        service.uninstall()


@pytest.fixture
def docs_folder(tmp_path):
    folder = tmp_path / "documents"
    folder.mkdir()
    (folder / "manual.txt").write_text("Industrial machine maintenance manual.", encoding="utf-8")
    (folder / "authors.txt").write_text("The authors are Alex Example and Sam Example.", encoding="utf-8")
    return folder


@pytest.mark.parametrize("as_string", [False, True])
def test_embed_files_from_folder(embedding_backend, docs_folder, as_string):
    start, loader, _, _, _ = embedding_backend
    service = start(str(docs_folder) if as_string else [str(docs_folder)])
    indexed = service._embedding_store.get()
    assert set(indexed) == {str(path) + "_0" for path in docs_folder.iterdir()}
    assert {doc.page_content for doc in indexed.values()} == {
        path.read_text(encoding="utf-8") for path in docs_folder.iterdir()
    }
    assert all("complex" not in doc.metadata for doc in indexed.values())
    assert loader.call_count == 2


def test_named_store_and_local_model_paths(embedding_backend, docs_folder):
    start, _, chroma, model, embeddings = embedding_backend
    service = start([str(docs_folder)], store_name="test-store")
    model.assert_called_once_with(service.embedding_model_name)
    model.return_value.save.assert_called_once_with(
        str(service.MODEL_RESOURCE_FOLDER / service.embedding_model_name)
    )
    embeddings.assert_called_once_with(
        model_name=str(service.MODEL_RESOURCE_FOLDER / service.embedding_model_name),
        encode_kwargs={"convert_to_tensor": True},
    )
    chroma.assert_called_once_with(
        persist_directory=str(service.EMBEDDINGS_RESOURCE_FOLDER / "test-store"),
        embedding_function=embeddings.return_value,
    )


def test_empty_folder(embedding_backend, tmp_path):
    start, loader, _, _, _ = embedding_backend
    empty = tmp_path / "empty"
    empty.mkdir()
    service = start([str(empty)])
    service._embedding_store.add_documents.assert_not_called()
    loader.assert_not_called()


def test_multiple_folders(embedding_backend, docs_folder, tmp_path):
    start, _, _, _, _ = embedding_backend
    other = tmp_path / "other"
    other.mkdir()
    extra = other / "extra.txt"
    extra.write_text("Additional operating instructions.", encoding="utf-8")
    service = start([str(docs_folder), str(other)])
    assert set(service._embedding_store.get()) == {
        str(path) + "_0" for path in [*docs_folder.iterdir(), extra]
    }


@pytest.mark.parametrize("folders", [None, []])
def test_no_folders(embedding_backend, folders):
    start, _, _, _, _ = embedding_backend
    with pytest.raises(ServiceException) as error:
        start(folders)
    assert "No folders provided" in str(error.value.__cause__)


@pytest.mark.parametrize("include_valid_folder", [False, True])
def test_invalid_folder_path(embedding_backend, docs_folder, tmp_path, include_valid_folder):
    start, _, _, _, _ = embedding_backend
    folders = [str(docs_folder)] if include_valid_folder else []
    folders.append(str(tmp_path / "missing"))
    with pytest.raises(ServiceException) as error:
        start(folders)
    assert "not valid" in str(error.value.__cause__)


def test_non_text_files_are_not_loaded(embedding_backend, docs_folder):
    start, loader, _, _, _ = embedding_backend
    ignored = docs_folder / "image.PNG"
    ignored.write_bytes(b"not an image")
    service = start([str(docs_folder)])
    assert len(service._embedding_store.get()) == 2
    assert str(ignored) not in [call.args[0] for call in loader.call_args_list]


def test_file_path_is_rejected_as_folder(embedding_backend, docs_folder):
    start, _, _, _, _ = embedding_backend
    with pytest.raises(ServiceException) as error:
        start([str(docs_folder / "manual.txt")])
    assert "not valid" in str(error.value.__cause__)


def test_repeated_folder_does_not_duplicate_documents(embedding_backend, docs_folder):
    start, loader, _, _, _ = embedding_backend
    service = start([str(docs_folder), str(docs_folder)])
    assert len(service._embedding_store.get()) == 2
    assert loader.call_count == 2


def test_restart_skips_existing_documents(embedding_backend, docs_folder):
    start, loader, _, model, _ = embedding_backend
    service = start([str(docs_folder)], store_name="restart-store")
    store = service._embedding_store
    service.stop()
    service.start()
    assert service._embedding_store is store
    assert len(store.get()) == 2
    assert store.add_documents.call_count == 2
    assert loader.call_count == 2
    assert model.call_count == 1


def test_restart_indexes_new_documents(embedding_backend, docs_folder):
    start, loader, _, _, _ = embedding_backend
    service = start([str(docs_folder)], store_name="updated-store")
    service.stop()
    added = docs_folder / "new.txt"
    added.write_text("New safety instructions.", encoding="utf-8")
    service.start()
    assert len(service._embedding_store.get()) == 3
    assert service._embedding_store.get()[str(added) + "_0"].page_content == "New safety instructions."
    assert loader.call_count == 3


def test_long_document_is_split_with_stable_chunk_ids(embedding_backend, tmp_path):
    start, _, _, _, _ = embedding_backend
    folder = tmp_path / "long-document"
    folder.mkdir()
    source = folder / "long.txt"
    source.write_text("Machine operating instructions. " * 80, encoding="utf-8")
    service = start([str(folder)])
    indexed = service._embedding_store.get()
    assert len(indexed) > 1
    assert list(indexed) == [str(source) + "_" + str(i) for i in range(len(indexed))]
    assert all(0 < len(doc.page_content) <= 500 for doc in indexed.values())
