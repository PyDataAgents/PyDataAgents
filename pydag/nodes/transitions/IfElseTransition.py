from dataclasses import dataclass

from pydag.buffers.Buffer import Buffer
from pydag.buffers.DictBuffer import DictBuffer
from pydag.utils.DataUtils import DataUtils
from pydag.nodes.Node import Node
from pydag.nodes.NodeException import NodeException
from pydag.nodes.utils.IfTransition import IfTransition


@dataclass
class IfElseTransition(IfTransition):
    """Partition parent rows between true and false children in ``SFCService``.

    Children are ordered true first, false second. Conditions evaluate each
    row as in ``IfTransition``. Only children with rows to process activate;
    a mixed batch activates both. Empty input returns False.
    Requires the optional ``jsonpath-ng`` package at installation.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self._next_children: list[Node] = []
        self._false_buffer: DictBuffer | None = None

    def _validate_children(self) -> None:
        children = self.get_children()
        if len(children) != 2 or children[0].id == children[1].id:
            raise NodeException("IfElseTransition requires exactly two distinct children, true first and false second")

    def _on_install(self, agent=None) -> None:
        self._next_children = []
        self._validate_children()
        super()._on_install(agent)
        buffer = self.get_buffer()
        # Copy storage settings, leaving identity, initial data and duplicates independent.
        settings = ("capacity", "data_type", "timestamps_enabled", "timestamps_key", "index_enabled", "index_key")
        self._false_buffer = DictBuffer(
            id=f"{self.id}-false",
            **{name: getattr(buffer, name) for name in settings if hasattr(buffer, name)},
        )
        self._false_buffer.install(agent)

    def _on_uninstall(self, agent=None) -> None:
        self._next_children = []
        if self._false_buffer is not None:
            self._false_buffer.uninstall(agent)
            self._false_buffer = None
        super()._on_uninstall(agent)

    def get_buffer_for_child(self, child: Node) -> Buffer:
        """Return only the rows assigned to this direct child."""
        self._validate_children()
        for node, buffer in zip(self.get_children(), (self.get_buffer(), self._false_buffer)):
            if child.id == node.id:
                return buffer
        raise NodeException(f"{child.id} is not a child of {self.id}")

    def _on_check(self) -> bool:
        self._next_children = []
        self._validate_children()
        rows = self._json_copy(self.get_parent_data(by_rows=True))
        partitions = [[], []]
        for row in rows:
            partitions[0 if self._evaluate(row) else 1].append(row)
        for child, buffer, partition in zip(self.get_children(), (self.get_buffer(), self._false_buffer), partitions):
            buffer.clear()
            if partition:
                buffer.push(DataUtils.list_to_dict(partition))
                self._next_children.append(child)
        return bool(rows)

    def get_next_children(self) -> list[Node]:
        """Return children with rows from the last completed check."""
        return list(self._next_children)
