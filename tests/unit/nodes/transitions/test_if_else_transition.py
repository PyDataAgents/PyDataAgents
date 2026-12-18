import builtins
import math
from unittest.mock import Mock

import pytest

from pydag.agents.AgentElementException import AgentElementException
from pydag.agents.AgentStates import ServiceState
from pydag.buffers.DictBuffer import DictBuffer
from pydag.nodes.NodeException import NodeException
from pydag.nodes.Transition import Transition
from pydag.nodes.buffers.CopyDataAction import CopyDataAction
from pydag.nodes.buffers.CaseBufferTransition import CaseBufferTransition
from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
from pydag.nodes.transitions.IfElseTransition import IfElseTransition
from pydag.nodes.utils.StopAction import StopAction
from pydag.services.ThreadType import ThreadType
from pydag.services.statemachine.SFCService import SFCService


def make_branch(payload=None, children=None, **kwargs):
    buffer = DictBuffer()
    buffer.install()
    if payload is not None:
        buffer.push(payload)
    source = LinkBufferAction(id="source")
    source.set_buffer(buffer)
    source.install()
    branch = IfElseTransition(**kwargs)
    branch.set_buffer(DictBuffer())
    branch.get_buffer().install()
    source.add_child(branch)
    for child in children if children is not None else (CopyDataAction(id="true"), CopyDataAction(id="false")):
        branch.add_child(child)
    return source, branch


def selected_data(branch):
    child = branch.get_next_children()[0]
    return branch.get_buffer_for_child(child).data()


@pytest.mark.parametrize("condition,value,expected", [
    ("equals", 5, True), ("equals", "5", False),
    ("not_equals", 5, False), ("not_equals", 6, True),
    ("greater_than", 4, True), ("greater_than", 5, False),
    ("greater_or_equal", 5, True), ("greater_or_equal", 6, False),
    ("less_than", 6, True), ("less_than", 5, False),
    ("less_or_equal", 5, True), ("less_or_equal", 4, False),
    ("exists", None, True), ("is_null", None, False),
    ("is_not_null", None, True),
])
def test_comparisons_select_exactly_one_child(condition, value, expected):
    _, branch = make_branch({"number": [5]}, json_path="$.number", condition=condition, value=value)
    branch.install()
    assert branch.get_next_children() == []
    assert branch.check() is True
    assert branch.get_next_children() == [branch.get_children()[0 if expected else 1]]
    assert selected_data(branch) == {"number": [5]}


@pytest.mark.parametrize("item,value,expected", [
    ("hello", "ell", True), ("hello", "bye", False),
    ([1, 2], 2, True), ([1, 2], 3, False),
    ({"key": 1}, "key", True), ({"key": 1}, "other", False),
])
def test_contains(item, value, expected):
    _, branch = make_branch({"item": [item]}, json_path="$.item", condition="contains", value=value)
    branch.install()
    branch.check()
    assert branch.get_next_children()[0].id == ("true" if expected else "false")


@pytest.mark.parametrize("condition,expected", [
    ("exists", True), ("is_null", True), ("is_not_null", False),
])
def test_explicit_null(condition, expected):
    _, branch = make_branch({"item": [None]}, json_path="$.item", condition=condition)
    branch.install()
    branch.check()
    assert branch.get_next_children()[0].id == ("true" if expected else "false")


@pytest.mark.parametrize("mode", ["any", "all"])
@pytest.mark.parametrize("condition", ["exists", "not_equals", "is_null"])
def test_missing_path_always_selects_false(mode, condition):
    _, branch = make_branch({"item": [1]}, json_path="$.missing", condition=condition, match_mode=mode)
    branch.install()
    assert branch.check() is True
    assert branch.get_next_children()[0].id == "false"


@pytest.mark.parametrize("mode,values,expected", [
    ("any", [1, 8], True), ("all", [1, 8], False),
    ("all", [7, 8], True), ("any", [1, 2], False),
    ("any", [], False), ("all", [], False),
])
def test_multiple_matches(mode, values, expected):
    _, branch = make_branch({"number": [values]}, json_path="$.number[*]", condition="greater_than", value=5, match_mode=mode)
    branch.install()
    branch.check()
    assert branch.get_next_children()[0].id == ("true" if expected else "false")


def test_repeated_checks_replace_payload_and_decision_and_read_parent_once():
    _, branch = make_branch(json_path="$.number", condition="greater_than", value=5)
    branch.install()
    branch.get_parent_data = Mock(side_effect=[[{"number": 8}], [{"number": 1}]])
    branch.check()
    assert branch.get_next_children()[0].id == "true"
    branch.check()
    assert branch.get_next_children()[0].id == "false"
    assert selected_data(branch) == {"number": [1]}
    assert branch.get_parent_data.call_count == 2


@pytest.mark.parametrize("persistent", [True, False])
def test_input_selection_and_parent_consumption(persistent):
    source, branch = make_branch(
        {"number": [1, 8], "keep": ["a", "b"], "ignore": [3, 4]},
        json_path="$.number", condition="equals", value=1,
        n=1, persistent=persistent, input_keys=["number", "keep", "ignore"], ignore_keys=["ignore"],
    )
    branch.install()
    branch.check()
    assert selected_data(branch) == {"number": [1], "keep": ["a"]}
    assert branch.get_next_children()[0].id == "true"
    assert source.get_buffer().size() == (2 if persistent else 1)


@pytest.mark.parametrize("kwargs", [
    {"condition": "unknown"}, {"condition": []}, {"match_mode": "some"},
    {"json_path": ""}, {"json_path": None}, {"json_path": "$["},
])
def test_invalid_configuration_fails_installation(kwargs):
    _, branch = make_branch(**kwargs)
    with pytest.raises(AgentElementException) as error:
        branch.install()
    assert isinstance(error.value.__cause__, NodeException)
    assert branch.get_next_children() == []


@pytest.mark.parametrize("child_count", [0, 1, 3])
def test_requires_two_children(child_count):
    branch = IfElseTransition()
    for i in range(child_count):
        branch.add_child(CopyDataAction(id=str(i)))
    with pytest.raises(AgentElementException, match="two distinct children"):
        branch.install()


def test_rejects_duplicate_children():
    branch = IfElseTransition()
    child = CopyDataAction()
    branch.add_child(child)
    branch.add_child(child)
    with pytest.raises(AgentElementException, match="two distinct children"):
        branch.install()


@pytest.mark.parametrize("invalid", [object(), {1, 2}])
def test_rejects_non_json_parent_data(invalid):
    _, branch = make_branch()
    branch.install()
    branch.get_parent_data = Mock(return_value=[{"item": invalid}])
    with pytest.raises(NodeException, match="JSON serializable"):
        branch.check()
    assert branch.get_next_children() == []


@pytest.mark.parametrize("reference", [5, float("nan")])
@pytest.mark.parametrize("condition,expected", [
    ("equals", False), ("not_equals", True),
    ("greater_than", False), ("greater_or_equal", False),
    ("less_than", False), ("less_or_equal", False),
    ("exists", True), ("is_null", False), ("is_not_null", True),
])
def test_nan_comparisons_and_payload_preservation(reference, condition, expected):
    source, branch = make_branch(
        {"number": [float("nan")]}, json_path="$.number", condition=condition, value=reference,
    )
    branch.install()
    assert branch.check() is True
    assert branch.get_next_children()[0].id == ("true" if expected else "false")
    assert math.isnan(selected_data(branch)["number"][0])
    assert math.isnan(source.get_data()["number"][0])


@pytest.mark.parametrize("number,expected", [(float("inf"), True), (float("-inf"), False)])
def test_infinity_is_compared_and_preserved(number, expected):
    _, branch = make_branch({"number": [number]}, json_path="$.number", condition="greater_than", value=5)
    branch.install()
    branch.check()
    assert branch.get_next_children()[0].id == ("true" if expected else "false")
    assert selected_data(branch)["number"] == [number]


@pytest.mark.parametrize("mode,expected", [("any", True), ("all", False)])
def test_nan_in_multiple_matches(mode, expected):
    _, branch = make_branch(
        {"number": [[float("nan"), 8]]}, json_path="$.number[*]",
        condition="greater_than", value=5, match_mode=mode,
    )
    branch.install()
    branch.check()
    assert branch.get_next_children()[0].id == ("true" if expected else "false")


def test_failed_evaluation_clears_previous_selection():
    source, branch = make_branch({"number": [8]}, json_path="$.number", condition="greater_than", value=5)
    branch.install()
    branch.check()
    source.get_buffer().clear()
    source.get_buffer().push({"number": ["invalid"]})
    with pytest.raises(NodeException, match="could not evaluate"):
        branch.check()
    assert branch.get_next_children() == []


def test_consuming_read_is_not_rolled_back_on_evaluation_failure():
    source, branch = make_branch({"number": ["invalid"]}, json_path="$.number", condition="greater_than", value=5, persistent=False)
    branch.install()
    with pytest.raises(NodeException):
        branch.check()
    assert source.get_buffer().size() == 0


def test_uninstall_and_reinstall_clear_selection():
    _, branch = make_branch({"number": [8]})
    branch.install()
    branch.check()
    branch.uninstall()
    assert branch.get_next_children() == []
    with pytest.raises(NodeException):
        branch.check()
    branch.install()
    assert branch.get_next_children() == []
    assert branch.check() is True


def test_missing_optional_dependency_has_actionable_error(monkeypatch):
    _, branch = make_branch()
    original_import = builtins.__import__

    def without_jsonpath(name, *args, **kwargs):
        if name.startswith("jsonpath_ng"):
            raise ImportError("not installed")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_jsonpath)
    with pytest.raises(AgentElementException, match="requires jsonpath-ng"):
        branch.install()


@pytest.mark.parametrize("value,selected", [(8, "true"), (1, "false"), (float("nan"), "false")])
def test_sfc_executes_only_selected_branch_with_configured_child_ids(value, selected):
    true, false = CopyDataAction(id="true"), CopyDataAction(id="false")
    branch = IfElseTransition(id="branch", json_path="$.number", condition="greater_than", value=5, child_ids=["true", "false"])
    branch.set_buffer(DictBuffer())
    branch.get_buffer().install()
    source = LinkBufferAction(id="source", child_ids=["branch"])
    buffer = DictBuffer(initial_values={"number": [value], "unrelated": [float("nan")]})
    buffer.install()
    source.set_buffer(buffer)
    for child in (true, false):
        child.set_buffer(DictBuffer())
        child.get_buffer().install()
    true_stop, false_stop = StopAction(id="true_stop"), StopAction(id="false_stop")
    true.add_child(true_stop)
    false.add_child(false_stop)
    service = SFCService(thread_type=ThreadType.ONLY_ONCE.value)
    for node in (source, branch, true, false, true_stop, false_stop):
        service.add_node(node)
    service.install()
    try:
        service.start()
        service._thread.join(timeout=2)
        assert not service._thread.is_alive()
        assert service.get_state() == ServiceState.INSTALLED
        chosen, other = (true, false) if selected == "true" else (false, true)
        data = chosen.get_data()
        if math.isnan(value):
            assert math.isnan(data["number"][0])
        else:
            assert data["number"] == [value]
        assert math.isnan(data["unrelated"][0])
        assert other.get_data() == {}
        assert chosen.get_last_timestamp() > 0
        assert other.get_last_timestamp() == 0
    finally:
        service.stop()
        service.uninstall()


def test_config_uses_new_module_path_and_keeps_runtime_state_private():
    _, branch = make_branch()
    branch.install()
    config = branch.config_options()
    assert config["type"] == "pydag.nodes.transitions.IfElseTransition"
    assert not any(key.startswith("_") for key in config)


def test_ordinary_transition_still_returns_all_children():
    _, branch = make_branch()
    assert Transition.get_next_children(branch) == branch.get_children()


def test_mixed_rows_are_partitioned_in_order_and_both_children_activate():
    _, branch = make_branch(
        {"temperature": [72, 91, 80, 95], "label": ["a", "b", "c", "d"]},
        json_path="$.temperature", condition="greater_than", value=80,
    )
    branch.install()
    assert branch.check() is True
    assert branch.get_next_children() == branch.get_children()
    true, false = branch.get_children()
    assert branch.get_buffer_for_child(true).data() == {"temperature": [91, 95], "label": ["b", "d"]}
    assert branch.get_buffer_for_child(false).data() == {"temperature": [72, 80], "label": ["a", "c"]}
    assert branch.get_data() == branch.get_buffer_for_child(true).data()


@pytest.mark.parametrize("ignore_empty", [True, False])
def test_empty_parent_respects_configuration_and_never_activates_a_branch(ignore_empty):
    _, branch = make_branch(ignore_empty_parents=ignore_empty)
    branch.install()
    if ignore_empty:
        assert branch.check() is False
        assert branch.get_next_children() == []
    else:
        with pytest.raises(NodeException, match="No data was found"):
            branch.check()
    assert branch.get_next_children() == []


def test_repeated_checks_clear_both_outputs_and_empty_input_clears_activation():
    source, branch = make_branch({"number": [1, 8]}, json_path="$.number", condition="greater_than", value=5)
    branch.install()
    assert branch.check() is True
    assert len(branch.get_next_children()) == 2
    source.get_buffer().clear()
    source.get_buffer().push({"number": [9]})
    branch.check()
    true, false = branch.get_children()
    assert branch.get_next_children() == [true]
    assert branch.get_buffer_for_child(true).data() == {"number": [9]}
    assert branch.get_buffer_for_child(false).data() == {}
    source.get_buffer().clear()
    assert branch.check() is False
    assert branch.get_next_children() == []
    assert branch.get_buffer_for_child(true).size() == 0
    assert branch.get_buffer_for_child(false).size() == 0


def test_child_reads_sizes_metadata_and_consumption_are_independent():
    _, branch = make_branch({"number": [1, 8, 2]}, json_path="$.number", condition="greater_than", value=5)
    branch.install()
    branch.check()
    true, false = branch.get_children()
    true.persistent = false.persistent = False
    assert true.get_data_size() == 1
    assert false.get_data_size() == 2
    assert true.get_meta_info()["id"] != false.get_meta_info()["id"]
    assert true.get_parent_data() == {"number": [8]}
    assert false.get_data_size() == 2
    assert false.get_parent_data() == {"number": [1, 2]}
    assert true.get_data_size() == false.get_data_size() == 0


def test_false_buffer_is_uninstalled_and_runtime_state_is_not_serialized():
    _, branch = make_branch({"number": [1]}, json_path="$.number", condition="greater_than", value=5)
    branch.install()
    branch.check()
    buffer = branch.get_buffer_for_child(branch.get_children()[1])
    assert buffer.size() == 1
    assert "_false_buffer" not in branch.config_options()
    branch.uninstall()
    assert buffer.size() == 0
    assert branch.get_next_children() == []


def test_case_transition_on_false_branch_uses_its_assigned_buffer():
    false = CaseBufferTransition(id="case", case_key="number", value=1)
    _, branch = make_branch(
        {"number": [1]}, children=[CopyDataAction(id="true"), false],
        json_path="$.number", condition="greater_than", value=5,
    )
    branch.install()
    false.install()
    assert branch.check() is True
    assert false.check() is True
    assert false.get_data()["number"] == [1]


def test_sfc_executes_both_branches_with_only_their_own_rows():
    source, branch = make_branch({"number": [1, 8, 2, 9]}, json_path="$.number", condition="greater_than", value=5)
    true, false = branch.get_children()
    stops = [StopAction(), StopAction()]
    for child, stop in zip((true, false), stops):
        child.set_buffer(DictBuffer())
        child.get_buffer().install()
        child.add_child(stop)
    service = SFCService(thread_type=ThreadType.ONLY_ONCE.value)
    for node in (source, branch, true, false, *stops):
        service.add_node(node)
    service.install()
    try:
        service.start()
        service._thread.join(timeout=2)
        assert not service._thread.is_alive()
        assert service.get_state() == ServiceState.INSTALLED
        assert true.get_data() == {"number": [8, 9]}
        assert false.get_data() == {"number": [1, 2]}
    finally:
        service.stop()
        service.uninstall()


def test_false_buffer_preserves_storage_settings_without_copying_identity_or_data():
    _, branch = make_branch({"number": [1]}, json_path="$.number", condition="greater_than", value=5)
    buffer = DictBuffer(
        id="configured-output", capacity=2, data_type="FLOAT",
        timestamps_enabled=True, timestamps_key="time", index_enabled=True, index_key="sequence",
        initial_values={"number": [99]},
    )
    buffer.install()
    branch.set_buffer(buffer)
    branch.install()
    false = branch.get_buffer_for_child(branch.get_children()[1])
    assert false.id != buffer.id
    assert false.size() == 0
    for key in ("capacity", "data_type", "timestamps_enabled", "timestamps_key", "index_enabled", "index_key"):
        assert getattr(false, key) == getattr(buffer, key)
    assert branch.check() is True
    assert false.data()["number"] == [1]
    assert "time" in false.data() and "sequence" in false.data()


@pytest.mark.parametrize("condition,expected", [("exists", True), ("is_null", True), ("is_not_null", False)])
def test_unary_conditions_ignore_nonserializable_comparison_value(condition, expected):
    _, branch = make_branch({"number": [None]}, json_path="$.number", condition=condition, value=object())
    branch.install()
    assert branch.check() is True
    assert branch.get_next_children()[0].id == ("true" if expected else "false")
