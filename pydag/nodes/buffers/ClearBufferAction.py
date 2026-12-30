from pydag.buffers.Buffer import Buffer
from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode


class ClearBufferAction(BufferNode, Action):
    
    def _on_execute(self):
        if isinstance(self._buffer, Buffer):
            self._buffer.clear()