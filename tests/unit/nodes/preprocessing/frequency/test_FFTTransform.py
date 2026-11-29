import os

import numpy as np
import pytest

from pydag.agents.AgentElementException import AgentElementException
from pydag.buffers.DictBuffer import DictBuffer
from pydag.buffers.signals.SampledSine import SampledSine
from pydag.nodes.buffers.CopyDataAction import CopyDataAction
from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
from pydag.nodes.documents.PlotlifyAction import PlotlifyAction
from pydag.nodes.preprocessing.frequency.FFTTransform import FFTTransform


def _create_transform(input_data, **kwargs):
    source_buffer = DictBuffer(index_enabled=False, timestamps_enabled=False)
    source_buffer.install()
    source_buffer.push(input_data)

    source = LinkBufferAction()
    source.set_buffer(source_buffer)
    source.install()

    output_buffer = DictBuffer(index_enabled=False, timestamps_enabled=False)
    output_buffer.install()
    transform = FFTTransform(**kwargs)
    transform.set_buffer(output_buffer)
    transform.add_parent(source)
    return transform


def test_fft_transform_uses_input_keys_with_fft_suffix_and_sample_rate():
    sample_rate = 8.0
    samples = np.sin(2 * np.pi * np.arange(8) / 8).tolist()
    transform = _create_transform(
        {"vibration": samples},
        input_keys=["vibration"],
        sample_rate=sample_rate,
    )
    
    transform.install()

    transform.execute()

    spectrum = transform.get_buffer().data()["vibration_fft"]
    assert len(spectrum) == 5
    assert spectrum[1] == pytest.approx(1.0)


def test_fft_transform_uses_explicit_output_keys():
    transform = _create_transform(
        {"vibration": [1.0, 0.0, -1.0, 0.0]},
        input_keys=["vibration"],
        output_keys=["spectrum"],
        sample_rate=4.0,
    )

    transform.install()
    
    transform.execute()

    assert "spectrum" in transform.get_buffer().data()


@pytest.mark.parametrize("sample_rate", [0.0, -1.0, float("inf"), None])
def test_fft_transform_rejects_invalid_sample_rate(sample_rate):
    transform = _create_transform(
        {"vibration": [1.0, 0.0]},
        input_keys=["vibration"],
        sample_rate=sample_rate,
    )

    with pytest.raises(AgentElementException, match="sample_rate"):        
        transform.install()


def test_fft_transform_rejects_output_key_count_mismatch():
    transform = _create_transform(
        {"first": [1.0, 0.0], "second": [0.0, 1.0]},
        input_keys=["first", "second"],
        output_keys=["only_one"],
        sample_rate=2.0,
    )

    with pytest.raises(AgentElementException, match="output_keys"):
        transform.install()
        
def test_fft_transform_with_plotly_action():
    s = SampledSine(sample_rate=100, n=0.3)
    x,y = s.samples(n = 1000)
    
    transform = _create_transform(
        {"y": y},
        input_keys=["y"],
        sample_rate=100.0,
    )
    
    transform.install()
    transform.execute()
    
    
    data = [{"y": "y", "yaxis": "y"}, {"x": "y_fft_freq", "y": "y_fft", "xaxis": "x2", "yaxis": "y2"}]
    layout = {
        "grid": {
            "rows": 2,
            "columns": 2,
            "pattern": "independent"
        },
        "height": 600,
        "showlegend": False
    }
    
    cda = CopyDataAction(input_keys=["y", "y_fft", "y_fft_freq"])
    cda.add_parent(transform)
    cda.add_parent(transform.get_parents()[0])
    cda.install()
    cda.execute()
    
    pa = PlotlifyAction(input_keys=["y", "y_fft", "y_fft_freq"], data=data, layout=layout, plot_path=os.path.dirname(__file__) + os.sep + "test_plotly.html")
    pa.add_parent(cda)
    pa.install()
    
    pa.execute()
    
