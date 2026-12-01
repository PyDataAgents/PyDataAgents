import json
import os
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import numpy as np
from pydag.services.plot.PlotlyService import PlotlyService
from pydag.utils.MathUtils import MathUtils


def test_000():
    t : go.Scatter = go.Scatter()
    t.x = [1.0, 2.0, 3.0, 4.0]
    t.y = [1.0, 1.1, 1.2, 1.3]
    
    #print(t)
    #print(t.__dict__)
    print(t.to_json())
        
def test_010():    
    fig : go.Figure = go.Figure()
    t : go.Scatter = go.Scatter()
    t.x = [1.0, 2.0, 3.0, 4.0]
    t.y = [1.0, 1.1, 1.2, 1.3]
    fig.add_trace(t)
    print(fig.to_json())
    
def test_020():
    fig : go.Figure = go.Figure()
    t : go.Scatter = go.Scatter()
    t.x = [1.0, 2.0, 3.0, 4.0]
    t.y = [1.0, 1.1, 1.2, 1.3]
    fig.add_trace(t)
    print(fig.to_json())
    fig.write_html(os.path.dirname(__file__) + os.sep + "plotly_test_020.html", auto_open=True)
    
def test_021():
    fig = go.Figure(
        data=[
            go.Scatter(
                x=[1.0, 2.0, 3.0, 4.0],
                y=[1.0, 1.1, 1.2, 1.3],
                mode="lines+markers",
            )
        ],
        layout=go.Layout(height=800, width=1600),
    )

    fig.write_html(
        os.path.dirname(__file__) + os.sep + "plotly_test_021.html",
        auto_open=False,
    )
    
def test_030():    
    x, y = MathUtils.circle()
    fig = go.Figure(
        data=[
            go.Scatter(
                x=x,
                y=y,
                mode="lines+markers",
            )
        ],
        layout=go.Layout(
            yaxis={"scaleanchor": "x", "scaleratio": 1},
        ),
    )
    fig.write_html(
        os.path.dirname(__file__) + os.sep + "plotly_test_030.html",
        auto_open=False,
    )
    
def test_031():    
    x, y = MathUtils.circle()
    x2, y2 = MathUtils.circle(1.2, 0.1, 0.1)
    fig = go.Figure(
        data=[
            go.Scatter(x=x, y=y, mode="lines+markers"),
            go.Scatter(x=x2, y=y2, mode="lines+markers"),
        ],
        layout=go.Layout(
            yaxis={"scaleanchor": "x", "scaleratio": 1},
        ),
    )
    fig.write_html(
        os.path.dirname(__file__) + os.sep + "plotly_test_031.html",
        auto_open=False,
    )
    
def test_040():
    fig = make_subplots(rows=1, cols=2)
    fig.add_trace(
        go.Scatter(
            x=[1.0, 2.0, 3.0, 4.0],
            y=[1.0, 1.1, 1.2, 1.3],
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[1.0, 2.0, 3.0, 4.0],
            y=[1.0, 2.1, 0.2, 1.3],
        ),
        row=1,
        col=2,
    )
    fig.write_html(
        os.path.dirname(__file__) + os.sep + "plotly_test_040.html",
        auto_open=False,
    )
    
def test_050():
    lt = {
        "title": {
            "text": "test title"
        },
        "xaxis" : {
            "title": "x-axis",
            "tickmode": "auto"
        }
    }

    layout = go.Layout(**lt)
    print(layout.to_json())
    
def test_051():
    tr = {
        "x": [1.0, 2.0],
        "y": [1.1, 1.2],
        "mode": "lines+markers",
    }

    trace = go.Scatter(**tr)
    print(trace.to_json())
    
def test_052():
    tr = {
        "x": [1.0, 2.0],
        "y": [1.1, 1.2],
        "mode": "lines+markers",
    }

    d = [tr]

    lt = {
        "title": {
            "text": "test title"
        },
        "xaxis" : {
            "title": "x-axis",
            "tickmode": "auto"
        }
    }

    fig = go.Figure(data=d, layout=lt)
    fig.write_html(
        os.path.dirname(__file__) + os.sep + "plotly_test_052.html",
        auto_open=False,
    )
    
def test_set_color():
    tr = go.Scatter(mode="lines+markers", line={"color": "red"})
    print(tr.to_json())
    
def test_plotlyservice_area():    
    x = [1.0, 2.0, 3.0, 4.0]
    y = [1.0, 1.1, 1.2, 1.3]
    
    fig = PlotlyService.area(x=x, y=y)
    fig.write_html(os.path.dirname(__file__) + os.sep + "plotlyservice_test_000.html")
    