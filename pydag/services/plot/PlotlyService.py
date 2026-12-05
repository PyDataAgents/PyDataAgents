from typing import Sequence

import numpy as np
from loguru import logger
import plotly.graph_objects as go

from pydag.buffers.Buffer import Buffer
from pydag.services.Service import Service
from pydag.services.ServiceException import ServiceException
from pydag.services.Service import Service

class PlotlyService(Service):

    def _on_start(self):
        return

    def _on_stop(self):
        return
    
    @staticmethod
    def line(
        x: Sequence | np.ndarray | None = None,
        y: Sequence | np.ndarray | None = None,
        z: Sequence | np.ndarray | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        z_label: str = "z",
    ) -> go.Figure:
        """Create a two-dimensional or three-dimensional line figure."""
        if y is None:
            raise ValueError("y data must be specified")

        if z is not None:
            trace = go.Scatter3d(
                x=x,
                y=y,
                z=z,
                mode="lines+markers",
                name=name,
            )
            layout = go.Layout(
                title=title,
                scene=go.layout.Scene(
                    xaxis=go.layout.scene.XAxis(title=x_label),
                    yaxis=go.layout.scene.YAxis(title=y_label),
                    zaxis=go.layout.scene.ZAxis(title=z_label),
                    aspectmode="cube"
                )
            )
        else:
            trace = go.Scatter(
                x=x,
                y=y,
                mode="lines+markers",
                name=name,
            )
            layout = go.Layout(
                title={"text": title},
                xaxis={"title": x_label},
                yaxis={"title": y_label},
            )

        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def lines(
        x: Sequence[Sequence] | list[np.ndarray] | None = None,
        y: Sequence[Sequence] | list[np.ndarray] | None = None,
        z: Sequence[Sequence] | list[np.ndarray] | None = None,
        names: list[str] | None = None,
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        z_label: str = "z",
    ) -> go.Figure:
        """Create a figure containing multiple line traces."""
        if y is None:
            raise ValueError("y data must be specified")

        traces = []
        for index, y_values in enumerate(y):
            trace_args = {
                "y": y_values,
                "mode": "lines",
                "name": (
                    names[index]
                    if names is not None and index < len(names)
                    else f"trace{index + 1}"
                ),
            }
            if x is not None:
                trace_args["x"] = x[index]
            if z is not None:
                trace_args["z"] = z[index]

            traces.append(
                go.Scatter3d(**trace_args)
                if z is not None
                else go.Scatter(**trace_args)
            )

        if z is not None:
            layout = go.Layout(
                title=title,
                scene={
                    "xaxis": {"title": x_label},
                    "yaxis": {"title": y_label},
                    "zaxis": {"title": z_label},
                    "aspectmode": "cube",
                },
            )
        else:
            layout = go.Layout(
                title={"text": title},
                xaxis={"title": x_label},
                yaxis={"title": y_label},
            )
        return go.Figure(data=traces, layout=layout)

    @staticmethod
    def scatter(
        x: Sequence | np.ndarray | None = None,
        y: Sequence | np.ndarray | None = None,
        z: Sequence | np.ndarray | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        z_label: str = "z",
    ) -> go.Figure:
        """Create a two-dimensional or three-dimensional scatter figure."""
        if y is None:
            raise ValueError("y data must be specified")

        if z is not None:
            trace = go.Scatter3d(
                x=x, y=y, z=z, mode="markers", name=name
            )
            layout = go.Layout(
                title=title,
                scene={
                    "xaxis": {"title": x_label},
                    "yaxis": {"title": y_label},
                    "zaxis": {"title": z_label},
                    "aspectmode": "cube",
                },
            )
        else:
            trace = go.Scatter(
                x=x, y=y, mode="markers", name=name
            )
            layout = go.Layout(
                title={"text": title},
                xaxis={"title": x_label},
                yaxis={"title": y_label},
            )
        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def area(
        x: Sequence | np.ndarray | None = None,
        y: Sequence | np.ndarray | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        fill_color: str | None = None,
    ) -> go.Figure:
        """Create an area plot that fills down to the zero y-axis."""
        if y is None:
            raise ValueError("y data must be specified")

        trace = go.Scatter(
            x=x,
            y=y,
            mode="lines",
            name=name,
            fill="tozeroy",
            fillcolor=fill_color,
        )
        layout = go.Layout(
            title={"text": title},
            xaxis={"title": x_label},
            yaxis={"title": y_label},
        )
        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def bar(
        x: Sequence | np.ndarray | None = None,
        y: Sequence | np.ndarray | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        color: str | None = None,
        orientation: str = "v",
    ) -> go.Figure:
        """Create a two-dimensional bar figure."""
        if y is None:
            raise ValueError("y data must be specified")

        trace = go.Bar(
            x=x,
            y=y,
            name=name,
            marker={"color": color},
            orientation=orientation,
        )
        layout = go.Layout(
            title={"text": title},
            xaxis={"title": x_label},
            yaxis={"title": y_label},
        )
        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def surface(
        x: np.ndarray | Sequence | None = None,
        y: np.ndarray | Sequence | None = None,
        z: np.ndarray | Sequence | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        z_label: str = "z",
        color: str | None = None,
    ) -> go.Figure:
        """Create a three-dimensional surface figure."""
        if x is None or y is None or z is None:
            raise ValueError("x, y, and z data must be specified")

        trace_args = {"x": x, "y": y, "z": z, "name": name}
        if color is not None:
            trace_args["surfacecolor"] = np.zeros_like(z).tolist()
            trace_args["colorscale"] = [[0, color], [1, color]]
        trace = go.Surface(**trace_args)

        layout = go.Layout(
            title=title,
            scene={
                "xaxis": {"title": x_label},
                "yaxis": {"title": y_label},
                "zaxis": {"title": z_label},
                "aspectmode": "cube",
            },
        )
        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def mesh3d(
        x: np.ndarray | Sequence | None = None,
        y: np.ndarray | Sequence | None = None,
        z: np.ndarray | Sequence | None = None,
        i: Sequence[int] | np.ndarray | None = None,
        j: Sequence[int] | np.ndarray | None = None,
        k: Sequence[int] | np.ndarray | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        z_label: str = "z",
    ) -> go.Figure:
        """Create a three-dimensional mesh figure."""
        if x is None or y is None or z is None:
            raise ValueError("x, y, and z data must be specified")

        trace = go.Mesh3d(
            x=x, y=y, z=z, i=i, j=j, k=k, name=name
        )
        layout = go.Layout(
            title=title,
            scene={
                "xaxis": {"title": x_label},
                "yaxis": {"title": y_label},
                "zaxis": {"title": z_label},
                "aspectmode": "cube",
            },
        )
        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def annotation(
        x: float | None = None,
        y: float | None = None,
        text: str = "",
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
    ) -> go.Figure:
        """Create an empty figure with a Plotly text annotation."""
        layout = go.Layout(
            title={"text": title},
            xaxis={"title": x_label},
            yaxis={"title": y_label},
        )
        if x is not None or y is not None:
            layout["annotations"] = [
                {
                    "x": x,
                    "y": y,
                    "text": text,
                    "showarrow": True,
                }
            ]
        return go.Figure(layout=layout)

    @staticmethod
    def arrow(
        x_start: float | Sequence | None = None,
        y_start: float | Sequence | None = None,
        x_end: float | Sequence | None = None,
        y_end: float | Sequence | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        color: str | None = None,
    ) -> go.Figure:
        """Create one or more two-dimensional arrows."""
        x_values = (
            [x_start, x_end]
            if np.isscalar(x_start) and np.isscalar(x_end)
            else x_start
        )
        y_values = (
            [y_start, y_end]
            if np.isscalar(y_start) and np.isscalar(y_end)
            else y_start
        )
        trace = go.Scatter(
            x=x_values,
            y=y_values,
            mode="lines",
            name=name,
            line={"color": color},
        )
        layout = go.Layout(
            title={"text": title},
            xaxis={"title": x_label},
            yaxis={"title": y_label},
        )
        if (
            np.isscalar(x_start)
            and np.isscalar(y_start)
            and np.isscalar(x_end)
            and np.isscalar(y_end)
        ):
            layout["annotations"] = [
                {
                    "x": x_end,
                    "y": y_end,
                    "ax": x_start,
                    "ay": y_start,
                    "xref": "x",
                    "yref": "y",
                    "axref": "x",
                    "ayref": "y",
                    "showarrow": True,
                    "arrowhead": 2,
                }
            ]
        return go.Figure(data=[trace], layout=layout)

    @staticmethod
    def arrow3D(
        x_start: float | None = None,
        y_start: float | None = None,
        z_start: float | None = None,
        x_end: float | None = None,
        y_end: float | None = None,
        z_end: float | None = None,
        name: str = "trace1",
        title: str = "Plotly",
        x_label: str = "x",
        y_label: str = "y",
        z_label: str = "z",
        color: str | None = None,
    ) -> go.Figure:
        """Create a three-dimensional arrow figure."""
        trace = go.Scatter3d(
            x=[x_start, x_end],
            y=[y_start, y_end],
            z=[z_start, z_end],
            mode="lines",
            name=name,
            line={"color": color},
        )
        layout = go.Layout(
            title=title,
            scene={
                "xaxis": {"title": x_label},
                "yaxis": {"title": y_label},
                "zaxis": {"title": z_label},
                "aspectmode": "cube",
            },
        )
        return go.Figure(data=[trace], layout=layout)
