from dataclasses import dataclass

from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode


@dataclass
class UniqueAction(BufferNode, Action):
    """ `BufferNode` to ensure that only unique rows are kept in the `Buffer` """
    
    def _on_execute(self):
        data = self.get_parent_data(by_rows=True)
        seen = set()
        row : dict
        for row in data:
            row_tuple = tuple(sorted(row.items()))
            if row_tuple not in seen:
                seen.add(row_tuple)
                self.add_data(row)