from dataclasses import dataclass

from ...buffers.Buffer import Buffer
from ...buffers.DictBuffer import DictBuffer
from ...utils.DataUtils import DataUtils
from ..Node import Node
from ..NodeException import NodeException
from ..utils.IfTransition import IfTransition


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
        self._false_buffer = DictBuffer(
            id=f"{self.id}-false",
            capacity=buffer.capacity,
            data_type=buffer.data_type,
            timestamps_enabled=getattr(buffer, "timestamps_enabled", False),
            timestamps_key=getattr(buffer, "timestamps_key", "timestamps"),
            index_enabled=getattr(buffer, "index_enabled", False),
            index_key=getattr(buffer, "index_key", "index"),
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
        if child.id == self.get_children()[0].id:
            return self.get_buffer()
        if child.id == self.get_children()[1].id:
            return self._false_buffer
        raise NodeException(f"{child.id} is not a child of {self.id}")

    def _on_check(self) -> bool:
        self._next_children = []
        if self._query is None:
            raise NodeException("IfElseTransition is not installed")
        self._validate_children()
        rows = self._json_copy(self.get_parent_data(by_rows=True))
        partitions = [[], []]
        for row in rows:
            partitions[0 if self._evaluate(row) else 1].append(row)
        for child, partition in zip(self.get_children(), partitions):
            buffer = self.get_buffer_for_child(child)
            buffer.clear()
            if partition:
                buffer.push(DataUtils.list_to_dict(partition))
                self._next_children.append(child)
        return bool(rows)

    def get_next_children(self) -> list[Node]:
        """Return children with rows from the last completed check."""
        return list(self._next_children)
