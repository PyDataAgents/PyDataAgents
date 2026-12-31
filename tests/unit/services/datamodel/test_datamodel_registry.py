import os

from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


def test_000():
    dmr = DataModelRegistry(recursive=True, model_sources=["tests" + os.sep])
    dmr.install()
    print(dmr)
    assert len(dmr.models()) > 0
    
def test_010():
    fo = os.path.dirname(__file__)
    dmr = DataModelRegistry(recursive=False, model_sources=[fo])
    dmr.install()
    print(dmr)
    assert len(dmr.models()) > 0
