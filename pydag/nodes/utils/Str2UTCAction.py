from dataclasses import dataclass, field

from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode
from pydag.utils.TimeUtils import TimeUtils

@dataclass
class Str2UTCAction(BufferNode, Action):
    """ Action node to convert a string to a UTC timestamp """
    
    format : str = field(default="%Y-%m-%d", metadata={"description": "Date format for conversion"})
    keep_non_date : bool = field(default=False, metadata={"description": "Keep non-date values in the output"})
    
    def _on_execute(self):
        data = self.get_parent_data(by_rows=True)
        
        row : dict
        for row in data:
            new_row = {}
            for k, v in row.items():
                if isinstance(v, str):
                    try:
                        new_row[k] = TimeUtils.str_to_utc(v, self.format)
                    except ValueError:
                        if self.keep_non_date:
                            new_row[k] = v
                else:
                    if self.keep_non_date:
                        new_row[k] = v
            if len(new_row) > 0:
                self.add_data(new_row)
            