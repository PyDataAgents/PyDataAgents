import os

from pydag.services.datamodel.DataModelRegistry import DataModelRegistry


def test_000():
    dmr = DataModelRegistry(load_runtime_models=True)
    dmr.install()
    print(dmr)
    
def test_010():
    fo = os.path.dirname(__file__)
    dmr = DataModelRegistry(load_runtime_models=False, model_sources=[fo])
    dmr.install()
    print(dmr)
       
