"""Pure camera contour and separate frame planning."""

from .models import (
    AsymmetricShape, CameraCalculation, CameraInputs, CameraPlan, CameraSection,
    ManualOpening, MatingOffsets, SectionRequest,
)
from .planner import calculate_camera
from .rounded_rectangle import RoundedRectangle
from .catalog import mathematical_strategy_support, parameter_support
from .frame import CameraFramePlan, FrameCalculation, FrameInputs, calculate_camera_frame
from .frame_sections import BevelInputs, FrameSection, FrameSweep
from .height_profile import HeightInputs, MeridianHeightPolicy
from .retention_groove import GrooveInputs

__all__ = [
    "AsymmetricShape", "CameraCalculation", "CameraInputs", "CameraPlan", "CameraSection",
    "ManualOpening", "MatingOffsets", "RoundedRectangle", "SectionRequest", "calculate_camera",
    "mathematical_strategy_support", "parameter_support",
    "BevelInputs", "CameraFramePlan", "FrameCalculation", "FrameInputs", "FrameSection", "FrameSweep",
    "GrooveInputs", "HeightInputs", "MeridianHeightPolicy", "calculate_camera_frame",
]
