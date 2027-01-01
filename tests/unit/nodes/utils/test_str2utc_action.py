from pydag.buffers.DictBuffer import DictBuffer
from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
from pydag.nodes.utils.Str2UTCAction import Str2UTCAction


def test_000():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2023-01-01"})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d")
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())
    
    
def test_010():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01 15:00:03"})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d %H:%M:%S")
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())
    
def test_020():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01 15:00:03", "value": 42})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d %H:%M:%S")
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())
    
def test_030():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01 15:00:03.097", "value": "2026-08-01 09:18:03.0"})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d %H:%M:%S.%f")
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())
    
    
def test_040():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01 15:00:03.097", "value": "2026-08-01 09:18:03.0"})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d %H:%M:%S.%f", input_keys=["date"])
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())
    
def test_050():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01 15:00:03.097", "value": 54})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d %H:%M:%S.%f", keep_non_date=True)
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())
    
def test_051():
    buf = DictBuffer()
    buf.install()
    buf.push({"date": "2026-09-01 15:00:03.097", "value": "Hello World!"})
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    
    a = Str2UTCAction(format="%Y-%m-%d %H:%M:%S.%f", keep_non_date=True)
    a.add_parent(lba)
    
    a.install()
    
    a.execute()
    
    print(a.get_data())