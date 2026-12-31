import os

import jsonschema
import pytest
import yaml

UI_SCHEMA_PATH = "pydag" + os.sep + "agents" + os.sep + "ui" + os.sep + "datamodel" + os.sep + "DATAMODEL_UI_SCHEMA.yaml"
SAMPLE_DATA_PATH = os.path.dirname(__file__) + os.sep + "datamodel_ui_sample.yaml"
SAMPLE_ERR_PATH = os.path.dirname(__file__) + os.sep + "datamodel_ui_err_sample.yaml"
    

def test_read_ui_schema_yaml():
    with open(UI_SCHEMA_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    print(config)
    
def test_sample_data_vs_schema():
    with open(UI_SCHEMA_PATH, "r", encoding="utf-8") as file:
        schema = yaml.safe_load(file)

    with open(SAMPLE_DATA_PATH, "r", encoding="utf-8") as file:
        sample = yaml.safe_load(file)

    jsonschema.validate(instance=sample, schema=schema)
    
def test_err_sample_data_vs_schema():
    with open(UI_SCHEMA_PATH, "r", encoding="utf-8") as file:
        schema = yaml.safe_load(file)

    with open(SAMPLE_ERR_PATH, "r", encoding="utf-8") as file:
        sample = yaml.safe_load(file)
    
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=sample, schema=schema)