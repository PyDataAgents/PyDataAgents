import math

import pytest

from pydag.agents.AgentElementException import AgentElementException
from pydag.agents.AgentStates import ServiceState
from pydag.buffers.DictBuffer import DictBuffer
from pydag.nodes.NodeException import NodeException
from pydag.nodes.buffers.CopyDataAction import CopyDataAction
from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
from pydag.nodes.utils.IfTransition import IfTransition
from pydag.nodes.utils.StopAction import StopAction
from pydag.services.ThreadType import ThreadType
from pydag.services.statemachine.SFCService import SFCService
from pydag.utils.ClassUtils import ClassUtils


def make_filter(payload=None, **kwargs):
    buffer = DictBuffer(initial_values=payload)
    buffer.install()
    source = LinkBufferAction(id="source")
    source.set_buffer(buffer)
    source.install()
    transition = IfTransition(id="filter", **kwargs)
    transition.set_buffer(DictBuffer())
    transition.get_buffer().install()
    source.add_child(transition)
    transition.install()
    return source, transition


def test_filters_matching_rows_and_forwards_full_rows():
    _, transition = make_filter(
        {"temperature": [72, 91, 85], "label": ["normal", "hot", "warm"]},
        json_path="$.temperature", condition="greater_than", value=80,
    )
    assert transition.check() is True
    assert transition.get_data() == {"temperature": [91, 85], "label": ["hot", "warm"]}


def test_default_condition_passes_all_rows():
    _, transition = make_filter({"number": [1, 2]})
    assert transition.check() is True
    assert transition.get_data() == {"number": [1, 2]}


def test_repeated_checks_replace_output_including_when_nothing_matches():
    source, transition = make_filter({"number": [8]}, json_path="$.number", condition="greater_than", value=5)
    assert transition.check() is True
    assert transition.check() is True
    assert transition.get_data() == {"number": [8]}
    source.get_buffer().clear()
    source.get_buffer().push({"number": [1]})
    assert transition.check() is False
    assert transition.get_data() == {}


@pytest.mark.parametrize("ignore_empty", [True, False])
def test_empty_parent_respects_configuration(ignore_empty):
    _, transition = make_filter(ignore_empty_parents=ignore_empty)
    if ignore_empty:
        assert transition.check() is False
        assert transition.get_data() == {}
    else:
        with pytest.raises(NodeException, match="No data was found"):
            transition.check()


def test_missing_path_does_not_match_even_for_not_equals():
    _, transition = make_filter({"number": [8]}, json_path="$.missing", condition="not_equals", value=5)
    assert transition.check() is False
    assert transition.get_data() == {}


@pytest.mark.parametrize("mode,expected", [("any", ["mixed", "high"]), ("all", ["high"])])
def test_multiple_matches_are_combined_per_row(mode, expected):
    _, transition = make_filter(
        {"readings": [[1, 8], [7, 9], [1, 2]], "label": ["mixed", "high", "low"]},
        json_path="$.readings[*]", condition="greater_than", value=5, match_mode=mode,
    )
    assert transition.check() is True
    assert transition.get_data()["label"] == expected


@pytest.mark.parametrize("persistent", [True, False])
def test_input_selection_and_consumption(persistent):
    source, transition = make_filter(
        {"number": [8, 1], "ignore": [3, 4]},
        json_path="$.number", condition="greater_than", value=5,
        n=1, persistent=persistent, input_keys=["number", "ignore"], ignore_keys=["ignore"],
    )
    assert transition.check() is True
    assert transition.get_data() == {"number": [8]}
    assert source.get_buffer().size() == (2 if persistent else 1)


@pytest.mark.parametrize("condition,expected", [
    ("greater_than", [8]), ("not_equals", [float("nan"), 8]),
    ("is_null", []), ("is_not_null", [float("nan"), 8]),
])
def test_nan_uses_python_comparisons(condition, expected):
    _, transition = make_filter(
        {"number": [float("nan"), 8]}, json_path="$.number", condition=condition, value=5,
    )
    assert transition.check() is bool(expected)
    values = transition.get_data().get("number", [])
    assert len(values) == len(expected)
    for actual, wanted in zip(values, expected):
        assert math.isnan(actual) if math.isnan(wanted) else actual == wanted


def test_unrelated_nan_is_preserved_in_matching_row():
    _, transition = make_filter(
        {"number": [8, 1], "missing": [float("nan"), float("nan")]},
        json_path="$.number", condition="greater_than", value=5,
    )
    assert transition.check() is True
    assert transition.get_data()["number"] == [8]
    assert math.isnan(transition.get_data()["missing"][0])


def test_late_comparison_failure_does_not_publish_partial_results():
    _, transition = make_filter(
        {"number": [8, "invalid"]}, json_path="$.number", condition="greater_than", value=5,
    )
    with pytest.raises(NodeException, match="could not evaluate"):
        transition.check()
    assert transition.get_data() == {}


@pytest.mark.parametrize("kwargs", [
    {"condition": "unknown"}, {"json_path": "$["}, {"match_mode": "some"},
])
def test_invalid_configuration_fails_installation(kwargs):
    with pytest.raises(AgentElementException):
        make_filter(**kwargs)


def test_uninstall_and_reinstall():
    _, transition = make_filter({"number": [8]})
    transition.uninstall()
    with pytest.raises(NodeException):
        transition.check()
    transition.install()
    assert transition.check() is True


def test_legacy_expression_configuration_is_rejected():
    with pytest.raises(TypeError, match="expression"):
        IfTransition(expression="data.number > 5")
    transition = IfTransition()
    with pytest.raises(ValueError, match="expression"):
        ClassUtils.set_properties(transition, {"expression": "data.number > 5"})
    assert "expression" not in transition.config_options()
    assert transition.type == "pydag.nodes.utils.IfTransition"


def test_chained_filters_replace_a_compound_condition():
    _, enabled = make_filter(
        {"number": [1, 8, 9], "enabled": [True, False, True]},
        json_path="$.enabled", condition="equals", value=True,
    )
    high = IfTransition(json_path="$.number", condition="greater_than", value=5)
    high.set_buffer(DictBuffer())
    high.get_buffer().install()
    enabled.add_child(high)
    high.install()
    assert enabled.check() is True
    assert high.check() is True
    assert high.get_data() == {"number": [9], "enabled": [True]}


def test_sfc_passes_only_matching_rows_to_children():
    source, transition = make_filter(
        {"number": [1, 8, 9]}, json_path="$.number", condition="greater_than", value=5,
    )
    child = CopyDataAction(id="child")
    child.set_buffer(DictBuffer())
    child.get_buffer().install()
    stop = StopAction(id="stop")
    transition.add_child(child)
    child.add_child(stop)
    service = SFCService(thread_type=ThreadType.ONLY_ONCE.value)
    for node in (source, transition, child, stop):
        service.add_node(node)
    service.install()
    try:
        service.start()
        service._thread.join(timeout=2)
        assert not service._thread.is_alive()
        assert service.get_state() == ServiceState.INSTALLED
        assert child.get_data() == {"number": [8, 9]}
    finally:
        service.stop()
        service.uninstall()


@pytest.mark.parametrize("condition,expected", [("exists", True), ("is_null", True), ("is_not_null", False)])
def test_switching_to_unary_condition_ignores_previously_installed_value(condition, expected):
    _, transition = make_filter({"number": [None]}, json_path="$.number", condition="equals", value=5)
    transition.condition = condition
    assert transition.check() is expected
