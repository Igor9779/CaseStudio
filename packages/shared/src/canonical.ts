import type { JsonValue } from "@case-studio/config-schema";

/** Input for SHA-256 after UTF-8 encoding. The canonical text uses tagged binary64 numbers. */
export function canonicalGeometryText(value: JsonValue): string {
  const chunks: string[] = [];
  const bits = new DataView(new ArrayBuffer(8));

  function write(item: JsonValue): void {
    if (typeof item === "number") {
      if (!Number.isFinite(item) || Math.abs(item) > Number.MAX_SAFE_INTEGER) {
        throw new Error("Number is outside the canonical binary64 range.");
      }
      bits.setFloat64(0, item === 0 ? 0 : item);
      chunks.push("n", bits.getBigUint64(0).toString(16).padStart(16, "0"));
    } else if (item === null || typeof item !== "object") {
      chunks.push(JSON.stringify(item));
    } else if (Array.isArray(item)) {
      chunks.push("[");
      item.forEach((child, index) => {
        if (index) chunks.push(",");
        write(child);
      });
      chunks.push("]");
    } else {
      chunks.push("{");
      Object.keys(item)
        .sort()
        .forEach((key, index) => {
          if (index) chunks.push(",");
          chunks.push(JSON.stringify(key), ":");
          write(item[key]!);
        });
      chunks.push("}");
    }
  }

  write(value);
  return chunks.join("");
}
