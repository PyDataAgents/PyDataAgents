import numpy as np
from pydag.utils.DataUtils import DataUtils
import pytest


class SampleClass1():    
    def __init__(self):
        self.a = 10
        self.b = 'a'
        self.c = SampleClass2()
        
class SampleClass2():    
    def __init__(self):
        self.d = 'Joe'
        self.e = 10.1

def test_000():
    
    tc = SampleClass1()
    print(DataUtils.obj_to_dict(tc))
    
def test_001():    
    d = {"a": [1,2,3]}    
    a = DataUtils.dict_to_ndarray(d)    
    print(a)
    
def test_002():    
    d = {"a": [1,2,3], "v": [4,5,6]}    
    a = DataUtils.dict_to_ndarray(d)    
    print(a)
    
def test_010():
    a = np.array([1,2,3])
    d = DataUtils.ndarray_to_dict(a)
    print(d)
    
def test_011():
    a = np.array([[1,2,3], [3,4,5]])
    d = DataUtils.ndarray_to_dict(a)
    print(d)
    
    
ODATA = {
    "id": [1, 2, 3, 4, 5],
    "name": ["Motor", "Pump", "Sensor", "Motor2", "Valve"],
    "pressure": [10, 20, 30, 40, 50],
    "active": [True, False, True, True, False],
}

def test_odata_query0():
    d = DataUtils.query(ODATA, "$select=id,name")
    print(d)
    assert len(d["id"]) == 5
    
def test_odata_string_query():
    d = DataUtils.query(ODATA, "$filter=startswith(name,'Motor')&$select=name")
    print(d)
    assert len(d["name"]) == 2
    
def test_odata_string_case_query():
    d = DataUtils.query(ODATA, "$filter=contains(tolower(name),'motor')&$select=id")
    print(d)
    assert len(d["id"]) == 2
    
def test_odata_membership_operator_query():
    d = DataUtils.query(ODATA, "$filter=id in (1,3,5)&$select=name")
    print(d)
    assert len(d["name"]) == 3
    
def test_odata_negation_query():
    d = DataUtils.query(ODATA, "$filter=not active&$select=name")
    print(d)
    assert len(d["name"]) == 2

def test_odata_arithmetics1():
    d = DataUtils.query(ODATA, "$filter=pressure mul 2 gt 60&$select=name")
    print(d)
    assert len(d["name"]) == 2
    
def test_odata_ordering1():
    d = DataUtils.query(ODATA, "$orderby=active desc,pressure asc")
    print(d)
    assert len(d["name"]) == 5
    
def test_odata_pagination():
    d = DataUtils.query(ODATA, "$orderby=pressure desc&$skip=1&$top=2&$select=name")
    print(d)
    assert len(d["name"]) == 2
    
def test_odata_combo_query():
    d = DataUtils.query(ODATA, 
        "$filter=active eq true and pressure gt 10"
        "&$orderby=pressure desc"
        "&$top=1"
        "&$select=name,pressure"
    )
    print(d)
    assert len(d["name"]) == 1

def test_ge_filter_and_select():
    d = DataUtils.query(ODATA, "$select=pressure&$filter=pressure ge 30")
    print(d)
    assert len(d["pressure"]) == 3
    
    
ODATA_NESTED = {
    "id": [1, 2, 3],
    "sensor": [
        {"name": "S1", "value": 10},
        {"name": "S2", "value": 20},
        {"name": "S3", "value": 30},
    ],
}

def test_odata_nested_query():
    d = DataUtils.query(ODATA_NESTED, "$filter=sensor/value gt 15&$select=id,sensor")
    print(d)
    assert len(d["id"]) == 2
    
ODATA_MATCH = {
    "pressure": 10,
    "temperature": 25,
    "name": "Sensor1",
}

def test_odata_matches():
    assert DataUtils.matches(ODATA_MATCH, "pressure gt 5")
    # True

    assert not DataUtils.matches(ODATA_MATCH, "temperature lt 20")
    # False

    assert DataUtils.matches(ODATA_MATCH, "pressure gt 5 and name eq 'Sensor1'")
    # True
