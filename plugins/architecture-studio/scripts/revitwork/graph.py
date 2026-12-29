"""The Dynamo graph: one Python node with no inputs, kept in one fixed folder in Documents so it is added to Dynamo Player and trusted once."""
import json
import os
import uuid

from desk import calling
from records import store
from records.words import Stop

FOLDER = "architecture-studio for Revit"
NAME = "architecture-studio"
SPACE = "7f0c2f3e-8d1b-4a57-9a55-1a7f5f1d2c10"


def folder(computer):
    return os.path.join(computer.documents(), FOLDER)


def made(here):
    """The graph as Dynamo reads it. The same folder gives the same ids, so an unchanged graph is not written again."""
    node, port, whole = (uuid.uuid5(uuid.UUID(SPACE), part + here) for part in ("node", "port", "graph"))
    code = calling.template("revit_node.py").replace('"@JOB_FOLDER@"', json.dumps(here))
    return {
        "Uuid": str(whole), "IsCustomNode": False, "Description": "Lists or exports sheets and views for architecture-studio. Changes nothing.",
        "Name": NAME, "ElementResolver": {"ResolutionMap": {}}, "Inputs": [], "Outputs": [],
        "Nodes": [{"ConcreteType": "PythonNodeModels.PythonNode, PythonNodeModels", "NodeType": "PythonScriptNode", "Code": code,
                   "Engine": "CPython3", "EngineName": "CPython3", "VariableInputPorts": True, "Id": node.hex, "Inputs": [],
                   "Outputs": [{"Id": port.hex, "Name": "OUT", "Description": "Result of the python script", "UsingDefaultValue": False,
                                "Level": 2, "UseLevels": False, "KeepListStructure": False}],
                   "Replication": "Disabled", "Description": "Runs an embedded Python script."}],
        "Connectors": [], "Dependencies": [], "NodeLibraryDependencies": [], "Bindings": [],
        "View": {"Dynamo": {"ScaleFactor": 1.0, "HasRunWithoutCrash": True, "IsVisibleInDynamoLibrary": True, "Version": "3.0.0.0",
                            "RunType": "Manual", "RunPeriod": "1000"},
                 "Camera": {"Name": "Background Preview", "EyeX": -17.0, "EyeY": 24.0, "EyeZ": 50.0, "LookX": 12.0, "LookY": -13.0,
                            "LookZ": -58.0, "UpX": 0.0, "UpY": 1.0, "UpZ": 0.0},
                 "NodeViews": [{"ShowGeometry": True, "Name": "Result", "Id": node.hex, "IsSetAsInput": False, "IsSetAsOutput": True,
                                "Excluded": False, "X": 200.0, "Y": 200.0}],
                 "Annotations": [], "X": 0.0, "Y": 0.0, "Zoom": 1.0}}


def put(computer):
    """Write the graph where Dynamo Player finds it. Returns "new", "updated" or "same"."""
    here = folder(computer)
    path, want = os.path.join(here, NAME + ".dyn"), made(here)
    was = "same" if os.path.exists(path) else "new"
    if was == "same":
        try:
            was = "same" if store.read(path) == want else "updated"
        except Stop:
            was = "updated"
    if was != "same":
        store.write(path, want)
    return was
