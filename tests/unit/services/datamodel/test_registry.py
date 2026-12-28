import os

from pydag.services.datamodel.FormulaModels import FormulaSet
from pydag.services.datamodel.FormulaRegistry import FormulaRegistry
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry
    

def test_formula_set_load():
    fp : str = os.path.dirname(__file__) + os.sep + "models" + os.sep + "fugenpressung_zylinderverbund.yaml"
    fs : FormulaSet = FormulaRegistry._load_yaml(fp)
    print(fs)

def test_formula_set_load2():
    fp : str = os.path.dirname(__file__) + os.sep + "models" + os.sep + "metrisches_gewinde_geometrie.yaml"
    fs : FormulaSet = FormulaRegistry._load_yaml(fp)
    print(fs) 

def test_formula_registry():
    fr = FormulaRegistry(model_sources=[os.path.dirname(__file__) + os.sep + "models"])
    fr.install()
    print(len(fr.formula_sets()))
    assert len(fr.formula_sets()) > 0
    
def test_material_registry():
    mr = MaterialRegistry(material_sources=[os.path.dirname(__file__) + os.sep + "materials" + os.sep])
    mr.install()
    print(len(mr.materials()))
    assert len(mr.materials()) > 0
    