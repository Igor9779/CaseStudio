"""Offline witnesses for the real reference and deliberately synthetic shapes."""

from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tests/case_geometry_python"))

from witnesses import library_inputs, read
from test_case_geometry import _synthetic
from case_geometry import calculate_case, with_trial
from camera_geometry import MatingOffsets, calculate_camera
from geometry_core import Point2D


def inputs(synthetic=None, *, magnets=False):
    src=library_inputs()
    phone,template,config,nominal,limits,guard=src
    raw=read(config["reference"]["geometryProfile"]["path"])
    audit=read(config["reference"]["engineeringAudit"]["path"])
    s=audit["selected"]
    seed=(s["camera"],s["radius"],s["stretch"])
    d=audit["frame_dimensions_mm"]
    offsets=MatingOffsets(d["wall"],d["fit"],d["capture"],0.,d["liner_relief"])
    radius=raw["plateau_radius"]
    if synthetic is not None:
        phone,template,config,nominal,limits,guard=_synthetic(src)
        evidence="test.synthetic"
        positions=((35,24),(35,33)) if synthetic==2 else ((35,24),(43,24),(39,33))
        phone["cameraPlatforms"]=[{
            "id":"synthetic-platform","evidenceRef":evidence,
            "outerTransitionBounds":{"minX":30,"maxX":52,"minY":17,"maxY":39},
            "lenses":[{"id":f"lens-{i}","center":{"x":x,"y":y,"z":-2},"diameter":6,"evidenceRef":evidence}
                       for i,(x,y) in enumerate(positions)],
            "flashes":[{"id":"synthetic-flash","center":{"x":48,"y":28,"z":0},
                        "diameter":4,"evidenceRef":evidence}],
        }]
        phone["capabilities"]["cameraPlatform"]="present"
        phone["microphones"]=[{"id":"synthetic-mic","face":"rear","role":"microphone",
            "center":{"x":43,"y":34,"z":0},"diameter":1,"evidenceRef":evidence}]
        if magnets:
            phone["magSafe"]["availability"] = "present"
            nominal = with_trial(nominal, {"preview.magSafeEnabled": True})
        seed=radius=None
    body=calculate_case(phone,template,config,nominal,limits,rear_protection=guard)
    assert body.ok,body.errors
    return phone,template,config,body.plan,limits,offsets,seed,radius


def calculate(dataset, options, offsets=None):
    phone,t,c,b,limits,nominal,seed,radius=dataset
    return calculate_camera(phone,t,c,b,limits,options,offsets or nominal,preset=seed,plateau_radius=radius)
