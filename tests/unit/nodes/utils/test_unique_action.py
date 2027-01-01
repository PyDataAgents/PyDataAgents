from pydag.buffers.DictBuffer import DictBuffer
from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
from pydag.nodes.utils.UniqueAction import UniqueAction


def test_000():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01"})
    buf.push({"date": "2026-09-01"})
    buf.push({"date": "2026-09-02"})
    buf.push({"date": "2026-09-03"})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    ua = UniqueAction()
    ua.add_parent(lba)
    ua.install()
    ua.execute()
    
    d = ua.get_data(by_rows=True)
    print(d)
    
    assert len(d) == 3, "wrong number of unique rows"
    
def test_001():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01", "value": 1})
    buf.push({"date": "2026-09-01", "value": 1})
    buf.push({"date": "2026-09-02", "value": 2})
    buf.push({"date": "2026-09-03", "value": 3})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    ua = UniqueAction()
    ua.add_parent(lba)
    ua.install()
    ua.execute()
    
    d = ua.get_data(by_rows=True)
    print(d)
    
    assert len(d) == 3, "wrong number of unique rows"
    
def test_010():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01", "value": 1})
    buf.push({"date": "2026-09-01", "value": 2})
    buf.push({"date": "2026-09-01", "value": 2})
    buf.push({"date": "2026-09-03", "value": 3})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    ua = UniqueAction(input_keys=["date"])
    ua.add_parent(lba)
    ua.install()
    ua.execute()
    
    d = ua.get_data(by_rows=True)
    print(d)
    
    assert len(d) == 2, "wrong number of unique rows"
    