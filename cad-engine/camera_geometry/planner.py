"""Camera contour strategy selection and body-aware preliminary checks."""

from collections.abc import Mapping
from dataclasses import replace
import math

from case_geometry import CasePlan, EngineeringConstraints
from case_geometry.body import read_outline
from geometry_core import (
    CircumferentialLaw, GeometryDiagnostic, GeometryError, LineSegment, Point2D, Point3D,
    SpatialProfile, SpatialSection, SpatialStation, Vector3D, continuity_at_join, normal_offset_section,
)

from .asymmetric import AsymmetricContour, AsymmetricDimensions, fit_manual, generate
from .clearance import corners, platform_and_features, required_box, screen_opening, screen_surroundings
from .models import (
    AsymmetricShape, CameraCalculation, CameraInputs, CameraPlan, CameraSection,
    MatingOffsets, SectionRequest,
)
from .offsets import build_offsets
from .rounded_rectangle import RoundedRectangle


def _construction_inputs(platform, features, options, tolerance, seed):
    lens=sorted((item for item in features if item.kind=="lens"),key=lambda f:f.center.y)
    flash=tuple(item for item in features if item.kind=="flash")
    if len(lens)!=2 or len(flash)!=1 or abs(lens[0].center.x-lens[1].center.x)>tolerance.geometric_mm:
        raise GeometryError("camera.asymmetricLayout", "Two vertically aligned lenses and one adjacent flash are required.")
    a,b=(item.center for item in lens)
    light=flash[0]
    if not (light.center.x>a.x and a.y<light.center.y<b.y):
        raise GeometryError("camera.asymmetricLayout", "The flash is not beside the lens axis.")
    shape=options.asymmetric or AsymmetricShape()
    if platform.axis is not None:
        core_radius=platform.radius
    else:
        core_radius=max(math.hypot(point.x-a.x,max(a.y-point.y,point.y-b.y,0.))
                        for point in corners(platform.bounds))
    camera_floor=max(core_radius,*(item.radius for item in lens))+options.camera_clearance
    flash_floor=light.radius+options.flash_clearance
    cam, bump, extension=seed if seed is not None else (camera_floor+.15,flash_floor+.15,0.)
    dimensions=AsymmetricDimensions(
        max(cam,camera_floor+tolerance.approximation_mm) if shape.camera_radius is None else shape.camera_radius,
        b.y-a.y if shape.camera_span is None else shape.camera_span,
        max(bump,flash_floor+tolerance.approximation_mm) if shape.flash_radius is None else shape.flash_radius,
        extension if shape.flash_extension is None else shape.flash_extension,shape.flash_shift,
        shape.shoulder_radius,shape.transition_length,shape.stations,
    )
    return (a,b),light.center,dimensions


def _choose(options, platform, features, tolerance, seed):
    strategy=options.strategy
    if strategy in ("capsule","customContour"):
        raise GeometryError("camera.strategyPlanned", f"{strategy} remains planned.")
    if strategy=="auto":
        if options.asymmetric is not None and options.corner_radius is not None:
            raise GeometryError("camera.strategyInputs", "Controls from different strategies cannot be combined.")
        lens=sorted((x for x in features if x.kind=="lens"),key=lambda x:x.center.y)
        flashes=[x for x in features if x.kind=="flash"]
        compatible=(len(lens)==2 and len(flashes)==1 and
                    abs(lens[0].center.x-lens[1].center.x)<=tolerance.geometric_mm and
                    flashes[0].center.x>lens[0].center.x and lens[0].center.y<flashes[0].center.y<lens[1].center.y)
        if options.asymmetric is not None:
            strategy="asymmetric"
        elif options.corner_radius is not None:
            strategy="roundedRectangle"
        else:
            strategy="asymmetric" if seed is not None and compatible else "roundedRectangle"
    if strategy=="asymmetric":
        if options.corner_radius is not None:
            raise GeometryError("camera.strategyInputs", "Use the asymmetric shoulder radius for this strategy.")
        if options.manual is not None and options.asymmetric is not None and (
            options.asymmetric.camera_span is not None or options.asymmetric.flash_extension is not None
        ):
            raise GeometryError("camera.sizing", "Manual dimensions solve the span and extension; omit direct values.")
        axis,flash,d=_construction_inputs(platform,features,options,tolerance,seed)
        shape=fit_manual(axis,flash,d,options.manual,tolerance) if options.manual else generate(axis,flash,d,tolerance)
        return strategy,shape
    if strategy!="roundedRectangle":
        raise GeometryError("camera.strategy", "Unknown camera contour strategy.")
    if options.asymmetric is not None:
        raise GeometryError("camera.strategyInputs", "Asymmetric controls do not apply to rounded rectangles.")
    box=required_box(platform,features,options)
    center=box.minimum.lerp(box.maximum,.5)
    w,h=box.size.coords
    if options.manual:
        center,w,h=options.manual.center,options.manual.width,options.manual.height
    radius=options.corner_radius if options.corner_radius is not None else min(4.,min(w,h)/4)
    if not options.manual:
        # Adding this amount per side fits the whole input AABB even at rounded
        # corners, with a separate chord-approximation reserve.
        reserve=radius*(1-math.sqrt(.5))+2*tolerance.approximation_mm
        w,h=w+2*reserve,h+2*reserve
    return strategy,RoundedRectangle(center,w,h,radius,tolerance)


def _requests(body, offsets, additional, frame_enabled=True):
    floor,rear=body.body.floor_z,body.body.rear_z
    finish=body.materials
    root=offsets.wall
    seat=root+offsets.fit
    flange=seat+offsets.flange_overlap
    if not frame_enabled:
        seat = flange = 0.
    entries = (
        SectionRequest("rearGlassProjection",0.,0.),
        SectionRequest("freeAperture",floor,0.),
        SectionRequest("tpuCutInner",floor,seat),
        SectionRequest("tpuCutOuter",rear,seat),
    )
    if frame_enabled:
        entries += (
            SectionRequest("frameSeat",floor,root),
            SectionRequest("grooveRoot",rear,root),
            SectionRequest("lowerFlangeFootprint",floor,flange),
            SectionRequest("upperFlangeFootprint",finish.outside_surface_z,flange),
        )
    entries += (
        SectionRequest("outerAdhesiveOpening",rear-finish.nominal.outer_adhesive,seat+offsets.leather_allowance),
        SectionRequest("leatherOpening",finish.outside_surface_z,seat+offsets.leather_allowance),
        SectionRequest("linerOpening",finish.inside_surface_z,flange+offsets.lining_allowance),
    ) + additional
    if len({entry.role for entry in entries})!=len(entries):
        raise GeometryError("camera.sectionRole", "Section roles must be unique.")
    return entries


def _spatial(shape, sections, tolerance):
    if isinstance(shape,AsymmetricContour):
        stations=tuple(SpatialStation(Point3D(*p.coords,0.),Vector3D(*n.coords,0.))
                       for p,n in zip(shape.poles,shape.directions,strict=True))
        rings=tuple(normal_offset_section(stations,s.role,s.offset,anchor_z_mm=s.z) for s in sections)
        return SpatialProfile(stations,rings,circumferential_law=CircumferentialLaw.PERIODIC_UNIFORM_CUBIC)
    base=sections[0].contour
    common=tuple((i,k/count) for i,piece in enumerate(base.segments)
                 for count in ((1 if isinstance(piece,LineSegment) else 8),) for k in range(count))
    stations=tuple(SpatialStation(Point3D(*base.segments[i].point(t).coords,0.),
                                   Vector3D(*base.outward_normal(i,t).coords,0.)) for i,t in common)
    rings=[]
    for section in sections:
        if tuple(map(type,section.contour.segments))!=tuple(map(type,base.segments)):
            raise GeometryError("camera.sectionTopology", "Role section changes the analytic contour segment correspondence.")
        rings.append(SpatialSection(section.role,tuple(Point3D(*section.contour.segments[i].point(t).coords,section.z)
                                                      for i,t in common)))
    return SpatialProfile(stations,tuple(rings))


def _plan(strategy, shape, body, limits, options, offsets, platform, features, tolerance, *, frame_enabled=True):
    requests = _requests(body, offsets, options.additional_sections, frame_enabled)
    wall = offsets.wall if frame_enabled else None
    contours, boundaries, checks = build_offsets(shape, requests, limits.minimum_web, tolerance, wall)
    approximate=isinstance(shape,AsymmetricContour)
    for contour in contours.values():
        for a,b in zip(contour.segments,contour.segments[1:]+contour.segments[:1]):
            continuity=continuity_at_join(a,b,tolerance)
            if not (continuity.g2 if approximate else continuity.g1):
                raise GeometryError("camera.continuity", "The mating outline lost the continuity of its strategy.")
    # With nested sections, the smallest opening gates projected coverage.
    # The outermost footprint conservatively gates neighboring components.
    checks+=screen_opening(boundaries[min(boundaries)],platform,features,options,tolerance)
    checks+=screen_surroundings(boundaries[max(boundaries)],body,limits.minimum_web,tolerance)
    method="stationSplineDisplacement" if approximate else "analyticParallel"
    sections=tuple(CameraSection(s.role,s.z,s.offset,contours[s.offset],method) for s in requests)
    evidence=tuple(dict.fromkeys((platform.evidence,*(item.evidence for item in features),*body.input_evidence)))
    return CameraPlan(strategy,"preliminaryGeometry",contours[0.],sections,
                      _spatial(shape,sections,tolerance),checks,evidence,"notRun")


def calculate_camera(
    phone: Mapping,
    template: Mapping,
    configuration: Mapping,
    body: CasePlan,
    limits: EngineeringConstraints,
    options: CameraInputs,
    offsets: MatingOffsets,
    *,
    preset: tuple[float, float, float] | None = None,
    plateau_radius: float | None = None,
    frame_enabled: bool = True,
) -> CameraCalculation:
    """Plan from validated v1 documents and the matching Case Body result.

    The optional preset supplies camera radius, flash radius and flash extension
    from known construction data. The plateau radius supplies a documented
    two-center platform envelope in place of the rectangular bound.
    """
    warnings=[
        GeometryDiagnostic("camera.preliminary","Coverage uses physical projections at the planned contours."),
        GeometryDiagnostic("camera.unverified","Optics, RF, frame assembly, native BRep and physical fit remain pending."),
    ]
    if body.archived_keepout2=="fail":
        warnings.append(GeometryDiagnostic("camera.keepoutArchive",
            "V6.4 Keepout 2 failed. The earlier experimental exception does not apply to this plan."))
    try:
        if any(doc.get("schemaVersion")!="1.0.0" for doc in (phone,template,configuration)):
            raise GeometryError("camera.configuration", "Use the versioned v1 contract inputs.")
        ref,template_ref=configuration["profileRef"],configuration["templateRef"]
        if (phone["identity"]["id"],phone["profileRevision"],template["id"],template["revision"])!=(
            ref["id"],ref["revision"],template_ref["id"],template_ref["revision"]
        ) or configuration.get("overrides"):
            raise GeometryError("camera.configuration", "Profile/template revisions or public overrides differ.")
        tolerance=body.body.factory.outline.source.tolerance
        if (
            configuration.get("reference", {}).get("id") != body.case_reference_id
            or read_outline(phone, tolerance) != body.body.factory
        ):
            raise GeometryError("camera.body", "The body plan uses a different reference or factory geometry.")
        platform,features=platform_and_features(phone,tolerance,plateau_radius)
        strategy,shape=_choose(options,platform,features,tolerance,preset)
        return CameraCalculation(_plan(strategy,shape,body,limits,options,offsets,platform,features,tolerance,
                                       frame_enabled=frame_enabled),
                                 warnings=tuple(warnings))
    except GeometryError as error:
        return CameraCalculation(None,(error.diagnostic,),tuple(warnings))


def _archived_plan(phone, body, limits, shape, offsets, platform_radius, archive, config_id, exception,
                   options=CameraInputs()):
    """Exact geometry adapter. Its inputs are verified by the reference loader."""
    tolerance=body.body.factory.outline.source.tolerance
    platform,features=platform_and_features(phone,tolerance,platform_radius)
    plan=_plan("asymmetric",shape,body,limits,options,offsets,platform,features,tolerance)
    return replace(plan,applicability="archivedExperimental",keepout2="fail",keepout_exception=exception,
                   archived_configuration=config_id,archived_crest=archive)
