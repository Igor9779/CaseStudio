import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { format } from "prettier";

const sourcePath = "docs/architecture/current-parameter-registry.json";
const source = await readFile(new URL(`../../../${sourcePath}`, import.meta.url));
const audit = JSON.parse(source);
const classes = {
  case_user: ["userEditable", "caseDesign"],
  phone_factory: ["phoneProfile", "phoneProfile"],
  derived: ["derived", "calculation"],
  manufacturing: ["manufacturing", "insertOrMaterial"],
  engineering_limit: ["engineeringConstraint", "rule"],
  internal: ["internal", "runtime"],
};
const categories = {
  phone: "phoneProfile",
  case_body: "caseBody",
  screen_protection: "screenProtection",
  functional_cutouts: "functionalCutouts",
  buttons: "buttons",
  camera_openings: "cameraOpenings",
  camera_frame: "cameraFrame",
  magsafe: "magSafe",
  leather: "leather",
  inner_lining: "innerLining",
  manufacturing: "manufacturing",
  validation: "validation",
  export: "export",
};

const caveats = {
  "fusion.phoneWidth":
    "Исторический сбой обновления spline/Offset. На более позднем Sweep этот шаг не был достигнут.",
  "fusion.wallThickness":
    "Проба 1,80 мм потеряла нативные профили Loft в двух генераторах. Номинальная база была восстановлена.",
};
const confidence = {
  provisional_model_assumption: "provisional",
  geometry_dataset: "engineeringBound",
};

function cmToMm(value) {
  const [mantissa, exponent = "0"] = String(value).split("e");
  return Number(`${mantissa}e${Number(exponent) + 1}`);
}

function adapt(row) {
  const classification = classes[row.parameterClass];
  const category =
    row.id === "fusion.fitClearance" || row.id === "fusion.rearAirGap"
      ? "fitAndClearances"
      : categories[row.category];
  if (!classification || !category) throw new Error(`Unknown classification for ${row.id}`);
  const [kind, sourceKind] = classification;
  const dataset = row.dataSource?.jsonPointer && row.provenance === "geometry_dataset";
  const nativeNominal = row.id.startsWith("fusion.");
  const blocked = row.id in caveats;
  const coupled = row.updateMode === "regenerate_coupled_profile_and_report_then_full_build";
  const partial =
    blocked || coupled || row.implementation.v51 === "declared_no_direct_geometry_use";
  const changeNotes = [...row.implementedConstraints];
  if (blocked) changeNotes.push(caveats[row.id]);
  if (coupled) changeNotes.push("Размер связан с профилем V6.4 и хешем инженерного отчёта.");
  if (row.implementationNote) changeNotes.push(row.implementationNote);

  return {
    type: "ParameterDefinition",
    schemaVersion: "1.0.0",
    id: row.id,
    title: { ru: row.title },
    description: { ru: row.description },
    category,
    classification: kind,
    dataType: row.dataType,
    unit: row.unit === "cm" ? "mm" : (row.unit ?? "unitless"),
    editPolicy: "readOnly",
    level: kind === "userEditable" ? "advanced" : "expert",
    changeImpact:
      coupled || row.updateMode === "replace_complete_versioned_dataset_and_reaudit" || blocked
        ? "recompileStrategy"
        : row.updateMode.startsWith("native")
          ? "recompute"
          : "fullBuild",
    dependsOn: row.dependencies,
    source: {
      kind: sourceKind,
      confidence:
        confidence[row.provenance] ??
        (row.provenance === "manufacturer_or_derived_from_drawing"
          ? "derivedFromManufacturer"
          : "unknown"),
      location: row.source,
      ...(row.dataSource?.jsonPointer ? { dataLocation: row.dataSource } : {}),
      legacyId: row.id,
      ...(row.defaultExpression ? { legacyExpression: row.defaultExpression } : {}),
    },
    implementation: partial ? "partial" : "implemented",
    verification: {
      offline: nativeNominal ? "verified" : "unverified",
      native: nativeNominal ? "verified" : "unverified",
      physical: "unverified",
      scope: nativeNominal ? "nominalValue" : "none",
      ...(nativeNominal
        ? {
            evidence: [
              { file: "docs/architecture/parameter-catalog.md", line: 16 },
              { file: "exports/20261125-214947-654441/baseline_validation.json", line: 1 },
            ],
          }
        : {}),
    },
    checkRefs: [
      ...new Set(
        row.validations
          .filter(({ symbol }) => symbol)
          .map(({ file, symbol }) => `${file.split("/")[0]}.${symbol}`),
      ),
    ],
    ...(dataset ? {} : { defaultValue: row.unit === "cm" ? cmToMm(row.value) : row.value }),
    control: "readOnly",
    ...(changeNotes.length ? { changeNotes } : {}),
  };
}

const catalog = {
  type: "ParameterCatalog",
  schemaVersion: "1.0.0",
  id: "legacy.phase1.parameters",
  revision: "1.0.0",
  origin: {
    file: sourcePath,
    sha256: createHash("sha256").update(source).digest("hex"),
    revision: audit.snapshotCommit,
  },
  definitions: audit.parameters.map(adapt),
};

const output = await format(JSON.stringify(catalog), { parser: "json", printWidth: 100 });
const file = new URL("../src/data/current-parameter-catalog.json", import.meta.url);
if (process.argv.includes("--check")) {
  if ((await readFile(file, "utf8")) !== output) {
    throw new Error("Parameter catalog is stale. Run npm run contracts:generate.");
  }
} else {
  await writeFile(file, output);
}
