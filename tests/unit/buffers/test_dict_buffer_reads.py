import pytest

from pydag.buffers.DictBuffer import DictBuffer


@pytest.mark.parametrize("n,expected,remaining", [
    (0, [10, 20, 30], []), (-1, [10, 20, 30], []),
    (1, [10], [20, 30]), (2, [10, 20], [30]),
    (10, [10, 20, 30], []), (float("inf"), [10, 20, 30], []),
])
@pytest.mark.parametrize("persistent", [True, False])
def test_read_limits_preserve_fifo_and_consumption(n, expected, remaining, persistent):
    buffer = DictBuffer(initial_values={"number": [10, 20, 30], "label": ["a", "b", "c"]})
    buffer.install()
    assert buffer.data(n=n, persistent=persistent) == {
        "number": expected, "label": ["a", "b", "c"][:len(expected)],
    }
    retained = [10, 20, 30] if persistent else remaining
    assert buffer.data()["number"] == retained
    assert buffer.size() == len(retained)


@pytest.mark.parametrize("n", [0, -1, 1, 5])
@pytest.mark.parametrize("persistent", [True, False])
def test_empty_buffer_reads(n, persistent):
    buffer = DictBuffer()
    buffer.install()
    assert buffer.data(n=n, persistent=persistent) == {}


@pytest.mark.parametrize("n", [0, -1])
def test_all_sample_reads_deep_copy_nested_values(n):
    buffer = DictBuffer(initial_values={"nested": [{"value": 10}]})
    buffer.install()
    result = buffer.data(n=n)
    result["nested"][0]["value"] = 99
    assert buffer.data()["nested"] == [{"value": 10}]


def test_limited_reads_keep_existing_shallow_copy_behavior():
    buffer = DictBuffer(initial_values={"nested": [{"value": 10}]})
    buffer.install()
    result = buffer.data(n=1)
    result["nested"][0]["value"] = 99
    assert buffer.data()["nested"] == [{"value": 99}]
    result["nested"].append({"value": 100})
    assert buffer.size() == 1


@pytest.mark.parametrize("payload", [None, {"number": [10]}])
def test_invalid_read_count_is_rejected_even_for_an_empty_buffer(payload):
    buffer = DictBuffer(initial_values=payload)
    buffer.install()
    with pytest.raises(TypeError):
        buffer.data(n="invalid")
