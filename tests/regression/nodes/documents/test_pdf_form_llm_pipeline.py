import json
import os
from pathlib import Path
import re

import pytest


@pytest.mark.skip(reason="Test uses LLM")
def test_question_based_pipeline_read_llm_write_maps_answers_by_internal_field_id(tmp_path):
    from pydag.nodes.llm.LLMChatAction import LLMChatAction
    from pydag.services.llm.RAGService import RAGService

    import fitz  # noqa: F401
    from pypdf import PdfReader

    from pydag.buffers.DictBuffer import DictBuffer
    from pydag.buffers.ListBuffer import ListBuffer
    from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
    from pydag.nodes.documents.PDFReadFormAction import PDFReadFormAction
    from pydag.nodes.documents.PDFWriteFormAction import PDFWriteFormAction

    def _link_buffer(buffer):
        lba = LinkBufferAction()
        lba.set_buffer(buffer)
        lba.install()
        return lba

    def _normalize_pdf_value(value) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            text = value.decode("utf-8", errors="ignore")
        else:
            text = str(value)
        text = text.strip()
        if text.startswith("/"):
            text = text[1:]
        if text.lower() == "off":
            return ""
        return text

    def _normalized_pdf_field_values(pdf_path: str) -> dict[str, str]:
        reader = PdfReader(pdf_path)
        fields = reader.get_fields() or {}
        return {str(key): _normalize_pdf_value(value.get("/V") if isinstance(value, dict) else None) for key, value in fields.items()}

    def _normalize_pdf_name(value) -> str:
        if value is None:
            return ""
        text = str(value).strip()
        if text.startswith("/"):
            text = text[1:]
        if text.lower() == "off":
            return "Off"
        return text

    def _raw_field_value(pdf_path: str, field_name: str) -> str:
        reader = PdfReader(pdf_path)
        fields = reader.get_fields() or {}
        payload = fields.get(field_name)
        if not isinstance(payload, dict):
            return ""
        return _normalize_pdf_name(payload.get("/V"))

    def _widget_appearance_states(pdf_path: str, field_name: str) -> list[str]:
        reader = PdfReader(pdf_path)
        states: list[str] = []
        for page in reader.pages:
            annotations = page.get("/Annots") or []
            for annotation_ref in annotations:
                annotation = annotation_ref.get_object()
                if str(annotation.get("/Subtype")) != "/Widget":
                    continue
                parent_ref = annotation.get("/Parent")
                parent = parent_ref.get_object() if parent_ref is not None else None
                name = None
                if parent is not None:
                    name = parent.get("/T")
                if name is None:
                    name = annotation.get("/T")
                if str(name) != field_name:
                    continue
                states.append(_normalize_pdf_name(annotation.get("/AS")))
        return states

    class _DeterministicQuestionRAGService(RAGService):
        """Minimal test double that answers atomic field questions deterministically."""

        def _on_start(self):
            return

        def _on_stop(self):
            return

        def chat(
            self,
            question: str,
            instruction: str | None = None,
            input_context: str | dict | list | None = None,
            retrieval_query: str | None = None,
            use_rag_context: bool = True,
            session_id: str = "DEFAULT_SESSION",
        ) -> str:
            prompt = str(question)
            id_match = re.search(r'internal_field_id="([^"]+)"', prompt)
            type_match = re.search(r'type="([^"]+)"', prompt)
            internal_field_id = id_match.group(1) if id_match is not None else ""
            field_type = type_match.group(1) if type_match is not None else ""

            if internal_field_id == "kasse":
                payload = {"field_updates": [{"internal_field_id": internal_field_id, "value": "DAK"}]}
                return json.dumps(payload, ensure_ascii=True)
            if internal_field_id == "Kontrollkästchen2":
                payload = {"field_updates": [{"internal_field_id": internal_field_id, "selected_state": "Ja"}]}
                return json.dumps(payload, ensure_ascii=True)

            if field_type in {"checkbox", "radio"}:
                payload = {"field_updates": [{"internal_field_id": internal_field_id, "selected_state": "Off"}]}
                return json.dumps(payload, ensure_ascii=True)

            payload = {"field_updates": [{"internal_field_id": internal_field_id, "value": ""}]}
            return json.dumps(payload, ensure_ascii=True)

    pdf_file = Path(__file__).resolve().parents[3] / "unit/nodes/documents/fixtures/form_5031.pdf"

    path_buf = ListBuffer(id="B_Q_PIPE_PATHS")
    path_buf.install()
    path_buf.push(str(pdf_file))
    path_parent = _link_buffer(path_buf)

    reader = PDFReadFormAction(
        id="READ_Q_PIPE",
        input_keys=["values"],
        row_mode="per_field",
        include_bridge_prompt=True,
    )
    reader.add_parent(path_parent)
    reader.install()
    reader.execute()

    read_data = reader.get_buffer().data()
    rows = list(zip(read_data.get("filepath", []), read_data.get("fields", []), read_data.get("llm_prompt", [])))
    selected_rows: list[tuple[str, str]] = []
    target_checkbox = "Kontrollkästchen2"

    for filepath, fields, prompt in rows:
        if len(fields) != 1:
            continue
        field = fields[0]
        internal_field_id = str(field.get("internal_field_id", "")).strip()
        if internal_field_id == "kasse":
            selected_rows.append((str(filepath), str(prompt)))
            continue
        if internal_field_id != target_checkbox:
            continue
        option_text = str(field.get("option_text", "")).lower()
        if "ja" not in option_text:
            continue
        selected_rows.append((str(filepath), str(prompt)))

    assert len(selected_rows) == 2

    llm_input_buf = DictBuffer(id="B_Q_PIPE_LLM_INPUT")
    llm_input_buf.install()
    llm_input_buf.push(
        {
            "filepath": [item[0] for item in selected_rows],
            "llm_prompt": [item[1] for item in selected_rows],
        }
    )
    llm_parent = _link_buffer(llm_input_buf)

    service = _DeterministicQuestionRAGService(
        id="RAG_Q_PIPE_FAKE",
        model_provider="OPENAI",
        model="gpt-4.1-mini",
        retain_messages=False,
    )
    service.install()
    service.start()
    try:
        llm_action = LLMChatAction(
            id="LLM_Q_PIPE",
            question_key="llm_prompt",
            instruction_value=(
                "Return only JSON object without markdown. "
                "Return exactly one top-level key field_updates."
            ),
            use_rag_context=False,
            pass_through_keys=["filepath"],
        )
        llm_action.add_parent(llm_parent)
        llm_action.set_service(service)
        llm_action.install()
        llm_action.execute()

        writer = PDFWriteFormAction(
            id="WRITE_Q_PIPE",
            path_input_keys=["filepath"],
            fill_input_keys=["answer"],
            row_mode="per_field",
            output_folder=str(tmp_path),
            output_suffix="_ut_q_pipeline_",
        )
        writer.add_parent(llm_action)
        writer.install()
        writer.execute()

        out_data = writer.get_buffer().data()
        assert len(out_data.get("output_filepath", [])) == 1
        output_file = str(out_data["output_filepath"][0])
        assert os.path.isfile(output_file)

        values = _normalized_pdf_field_values(output_file)
        assert values["kasse"] == "DAK"

        checkbox_state = _raw_field_value(output_file, target_checkbox)
        widget_states = _widget_appearance_states(output_file, target_checkbox)
        assert checkbox_state.lower() == "ja"
        assert any(str(state).lower() == "ja" for state in widget_states)
    finally:
        service.stop()
