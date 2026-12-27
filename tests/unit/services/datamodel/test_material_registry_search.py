from pathlib import Path

import pytest

from pydag.services.datamodel.DataModelException import DataModelException
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry


MATERIALS_PATH = Path(__file__).parent / "materials"


@pytest.fixture
def registry() -> MaterialRegistry:
    material_registry = MaterialRegistry(material_sources=[str(MATERIALS_PATH)])
    material_registry.install()
    return material_registry


def test_search_matches_multiple_nested_properties_with_and(registry: MaterialRegistry):
    results = registry.search(
        "contains(tolower(name), 'mncr5') and mechanical_properties.rho.value eq 7850"
    )
  
    print(results)
    names = [material.name for material in results]
    print(names)
    assert names == ["20MnCr5"]


def test_search_supports_parenthesized_or_and_comparison(registry: MaterialRegistry):
    results = registry.search(
        "name eq 'not a material name' or (technological_properties.weldability eq 'yes' and mechanical_properties.rho.value ge 7000)"
    )
    print(results) 
    assert [material.name for material in results] == ["20MnCr5"]
    assert registry.search("name eq 'not a material name' and technological_properties.weldability eq 'yes'") == []


def test_search_matches_values_in_nested_collections(registry: MaterialRegistry):
    results = registry.search("contains(material_groups.en, 'structural steel')")
    print(results)
    assert [material.name for material in results] == ["20MnCr5"]


def test_search_supports_startswith_and_endswith(registry: MaterialRegistry):
    results = registry.search(
        "startswith(material_number_DIN_EN_100027_2, '1.7') and "
        "endswith(material_number_DIN_EN_100027_2, '47')"
    )
    print(results)
    assert [material.name for material in results] == ["20MnCr5"]


def test_search_supports_not_and_ne(registry: MaterialRegistry):
    results = registry.search(
        "not (technological_properties.weldability ne 'yes') and "
        "chemical_name_DIN_EN_10027_1 eq '20MnCr5'"
    )
    print(results)
    assert [material.name for material in results] == ["20MnCr5"]


def test_search_without_criteria_returns_all_materials(registry: MaterialRegistry):
    assert registry.search() == list(registry.materials().values())


def test_search_rejects_malformed_filter(registry: MaterialRegistry):
    with pytest.raises(DataModelException, match="Could not parse"):
        registry.search("name eq")
