"""Shared standard-library test inputs and reference comparison helpers."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"cad-engine"))

from case_geometry import RearProtection, calculate_case, nominal_parameters
from geometry_core import BoundingBox2D, Point2D


def read(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))


def library_inputs():
    phone = read("phone-profiles/apple.iphone16/1.0.0.json")
    template = read("case-templates/universal-leather-case/1.0.0.json")
    config = read("case-configurations/iphone16-v64-experimental/1.0.0.json")
    catalog = read("packages/config-schema/src/data/current-parameter-catalog.json")
    p, limits = nominal_parameters(catalog,config)
    path = config["reference"]["engineeringAudit"]["path"]
    audit = read(path)
    raw = read(config["reference"]["geometryProfile"]["path"])
    dims = audit["frame_dimensions_mm"]
    offset = dims["wall"]+dims["fit"]+dims["capture"]+dims["liner_relief"]
    endpoints = (Point2D(x+d*dx,y+d*dy) for (x,y),(dx,dy) in zip(raw["base"],raw["normals"])
                 for d in (0.,offset))
    protection = RearProtection((BoundingBox2D.from_points(endpoints),),path)
    return phone,template,config,p,limits,protection


def nominal_plan():
    phone,t,c,p,k,guard = library_inputs()
    result = calculate_case(phone,t,c,p,k,rear_protection=guard)
    assert result.ok, result.errors
    return result.plan
