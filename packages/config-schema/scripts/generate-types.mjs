import { readFile, readdir, writeFile } from "node:fs/promises";
import { compile } from "json-schema-to-typescript";
import { format } from "prettier";

const source = new URL("../src/schemas/v1/", import.meta.url);
const target = new URL("../src/generated/", import.meta.url);
const files = (await readdir(source)).filter((name) => name.endsWith(".schema.json")).sort();
const schemas = await Promise.all(
  files.map(async (file) => JSON.parse(await readFile(new URL(file, source), "utf8"))),
);
const byId = new Map(schemas.map((schema) => [schema.$id, schema]));
const definitions = {};
const rootTypes = [];

// Compile a local bundle. Every ref must resolve to one of the checked-in
// schemas, allowing the type generator to run with no remote schema access.
function transform(value, base) {
  if (Array.isArray(value)) return value.map((item) => transform(item, base));
  if (value === null || typeof value !== "object") return value;
  return Object.fromEntries(
    Object.entries(value)
      // The existing allOf clauses are runtime guards on properties already
      // declared by the parent schema. JSON Schema remains authoritative.
      .filter(([key]) => key !== "allOf")
      .map(([key, child]) => {
        if (key !== "$ref") return [key, transform(child, base)];
        const resolved = new URL(child, base);
        const [id, fragment] = resolved.href.split("#");
        const schema = byId.get(id);
        if (!schema) throw new Error(`Unknown schema reference ${resolved.href}`);
        if (!fragment) return [key, `#/$defs/${schema.title}`];
        const match = /^\/\$defs\/([A-Za-z][A-Za-z0-9]*)$/.exec(fragment);
        if (!match || !Object.hasOwn(schema.$defs ?? {}, match[1])) {
          throw new Error(`Unknown definition ${resolved.href}`);
        }
        return [key, `#/$defs/${match[1]}`];
      }),
  );
}

function add(name, schema, base) {
  if (Object.hasOwn(definitions, name)) throw new Error(`Duplicate type name ${name}`);
  definitions[name] = { title: name, ...transform(schema, base) };
}

for (const { $id, $schema, $defs, title, ...body } of schemas) {
  if ($schema !== "https://json-schema.org/draft/2020-12/schema") {
    throw new Error(`Unexpected schema draft for ${$id}`);
  }
  for (const [name, value] of Object.entries($defs ?? {})) add(name, value, $id);
  if (title === "Common") continue;
  add(title, body, $id);
  rootTypes.push({ $ref: `#/$defs/${title}` });
}

definitions.ContractDocument = { title: "ContractDocument", oneOf: rootTypes };
const declarations = await compile(
  {
    title: "ContractTypeIndex",
    $defs: definitions,
    type: "object",
    properties: {
      document: { $ref: "#/$defs/ContractDocument" },
      issue: { $ref: "#/$defs/Issue" },
    },
    required: ["document", "issue"],
    additionalProperties: false,
  },
  "ContractTypeIndex",
  {
    bannerComment: "// Generated from the canonical Draft 2020-12 schemas. Do not edit.",
    unknownAny: true,
    unreachableDefinitions: true,
    $refOptions: { resolve: { external: false } },
  },
);

const imports = files.map(
  (file, i) => `import schema${i} from "../schemas/v1/${file}" with { type: "json" };`,
);
const members = schemas.map((schema, i) => `${schema.title}: schema${i},`);
const documents = `// Generated from the canonical schemas. Do not edit.
${imports.join("\n")}

export const schemaDocuments = {
  ${members.join("\n  ")}
} as const;
`;

for (const [filename, output] of [
  ["contracts.ts", declarations],
  ["documents.ts", documents],
]) {
  const file = new URL(filename, target);
  const formatted = await format(output, { parser: "typescript", printWidth: 100 });
  if (process.argv.includes("--check")) {
    if ((await readFile(file, "utf8")) !== formatted) {
      throw new Error(`Generated file is stale: ${filename}. Run npm run contracts:generate.`);
    }
  } else {
    await writeFile(file, formatted);
  }
}
