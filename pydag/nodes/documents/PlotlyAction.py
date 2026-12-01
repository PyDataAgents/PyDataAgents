from dataclasses import dataclass, field
import plotly.graph_objects as go

from pydag.agents.Agent import Agent
from pydag.buffers.Buffer import Buffer
from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode
from pydag.nodes.NodeException import NodeException


@dataclass
class PlotlyAction(BufferNode, Action):
    """ `Action` that generates a plotly file based on the data and layout specified and extracted from parents' `Buffer`s.
    """
        
    plot_path : str = field(default=None, metadata={"description": "path for plotly html file"})
    data : list[dict] = field(default_factory=list[dict], metadata={"description": "plotly data dictionary with buffer keys for x,y,z data"})
    layout : dict = field(default_factory=dict, metadata={"description": "plotly layout dictionary"})
    open_in_browser : bool = field(default=True, metadata={"description": "specifies whether to open the plotly file in browser after creation"})
    colors : list[str] = field(default=None, metadata={"description": "lets you specify the colors to use from, when creating traces"})
    output_keys : list[str] = field(default_factory=lambda: ["html"], metadata={"description": "default output is the generated html"})
    
    def _on_install(self, agent : Agent = None):
        super()._on_install(agent)
        if len(self.data) > 0 and len(self._parents) == 0:
            raise NodeException("no parents were specified")
        
    def _on_execute(self):
        if len(self.data) == 0:
            d = self.get_parent_data()
            if len(d) > 0:
                new_data = []
                i = 0
                for k, v in d.items():
                    trace = {}
                    trace["y"] = v
                    trace["name"] = k
                    if self.colors is not None:
                        if len(d) <= len(self.colors):
                            trace["line"] = {"color": self.colors[i]}
                    new_data.append(trace)
                    i += 1
            else:
                return
        else:
            new_data : list = self.data.copy()
            parent_data : dict = self.get_parent_data()
            if len(parent_data) > 0:
                first_x : bool = True
                first_y : bool = True
                first_z : bool = True
                x_ok : bool = True
                y_ok : bool = False
                z_ok : bool = True
                x_count : int = 0
                y_count : int = 0
                z_count : int = 0
                # replace x, y, z props in 
                for dic in new_data:
                    if "x" in dic:
                        if first_x:
                            x_ok = False
                            first_x = False
                        x = dic["x"]
                        if x in parent_data:
                            x_data = parent_data[x]
                            dic["x"] = x_data
                            x_ok = True
                            x_count += x_count                            
                        else:
                            if len(parent_data) == 1:
                                raise NodeException("key '" + x + "' is not present in this " + Buffer.cname() + " data")
                    if "y" in dic:
                        if first_y:
                            y_ok = False
                            first_y = False
                        y = dic["y"]
                        if y in parent_data:
                            y_data = parent_data[y]
                            dic["y"] = y_data
                            y_ok = True
                            y_count += y_count
                        else:
                            if len(parent_data) == 1:
                                raise NodeException("key '" + y + "' is not present in this " + Buffer.cname() + " data")
                    if "z" in dic:
                        if first_z:
                            z_ok = False
                            first_z = False                        
                        z = dic["z"]
                        if z in parent_data:
                            z_data = parent_data[z]
                            dic["z"] = z_data
                            z_ok = True
                            z_count += z_count
                        else:
                            if len(parent_data) == 1:
                                raise NodeException("key '" + z + "' is not present in this " + Buffer.cname() + " data")
                    if self.colors is not None:
                        if len(parent_data) <= len(self.colors):
                            dic["line"] = {"color": self.colors[i]}
                                
                if not x_ok or not y_ok or not z_ok:
                    raise NodeException("any of the specified x, y, z mappings could not be found in the buffer data")
                
                if x_count > 1 or y_count > 1 or z_count > 1:
                    raise NodeException(" ")
            else:
                raise NodeException(f"no data was provided in {self.cname()} {Buffer.cname()}")

        fig = go.Figure(data=new_data, layout=self.layout)
        
        fig.write_html(
            self.plot_path,
            full_html=True,
            include_plotlyjs="cdn",
            auto_open=self.open_in_browser
        )
        
        html = fig.to_html(
            full_html=False,
            include_plotlyjs="cdn"
        )
        
        self.add_data(html)