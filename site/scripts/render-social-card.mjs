/**
 * Name: Progressive Clarity social-card rendering
 * Description: Renders or verifies the project-owned social image and manifest.
 * Assumptions: The SVG is canonical and Sharp renders deterministic PNG bytes.
 * Expectations: Source, output, dimensions, and manifest remain synchronized.
 */
import { createHash, randomUUID } from "node:crypto";
import { readFile, rename, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const projectRoot = fileURLToPath(new URL("..", import.meta.url));
const sourcePath = join(
  projectRoot,
  "assets",
  "progressive-clarity-social-card.svg",
);
const manifestPath = join(
  projectRoot,
  "assets",
  "progressive-clarity-social-card.manifest.json",
);
const outputPath = join(
  projectRoot,
  "social",
  "progressive-clarity.png",
);
const expectedWidth = 1200;
const expectedHeight = 630;
const cliArguments = process.argv.slice(2);
const unsupportedArguments = cliArguments.filter(
  (argument) => argument !== "--check",
);
if (unsupportedArguments.length > 0) {
  throw new Error(`Unsupported arguments: ${unsupportedArguments.join(", ")}`);
}
const checkOnly = cliArguments.includes("--check");

function sha256(content) {
  return createHash("sha256").update(content).digest("hex");
}

async function readOptional(path) {
  try {
    return await readFile(path);
  } catch (error) {
    if (error?.code === "ENOENT") return undefined;
    throw error;
  }
}

function parseManifest(content) {
  let value;
  try {
    value = JSON.parse(content);
  } catch (error) {
    throw new Error(
      "Progressive Clarity social-card manifest is not valid JSON.",
      { cause: error },
    );
  }

  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error(
      "Progressive Clarity social-card manifest must be an object.",
    );
  }
  if (
    typeof value.sourceSha256 !== "string" ||
    !/^[a-f0-9]{64}$/u.test(value.sourceSha256) ||
    typeof value.outputSha256 !== "string" ||
    !/^[a-f0-9]{64}$/u.test(value.outputSha256) ||
    value.width !== expectedWidth ||
    value.height !== expectedHeight
  ) {
    throw new Error(
      "Progressive Clarity social-card manifest has an invalid contract.",
    );
  }

  return value;
}

const source = await readFile(sourcePath);
const sourceSha256 = sha256(source);
if (!checkOnly) {
  const suffix = `${process.pid}-${randomUUID()}`;
  const temporaryOutput = `${outputPath}.${suffix}.tmp`;
  const temporaryManifest = `${manifestPath}.${suffix}.tmp`;
  const previousOutput = await readOptional(outputPath);
  try {
    await sharp(source).png({ compressionLevel: 9 }).toFile(temporaryOutput);
    const output = await readFile(temporaryOutput);
    const metadata = await sharp(output).metadata();
    if (
      metadata.format !== "png" ||
      metadata.width !== expectedWidth ||
      metadata.height !== expectedHeight
    ) {
      throw new Error(
        `Progressive Clarity social card must be a valid ${expectedWidth}x${expectedHeight} PNG.`,
      );
    }
    const manifest = {
      sourceSha256,
      outputSha256: sha256(output),
      width: expectedWidth,
      height: expectedHeight,
    };
    await writeFile(
      temporaryManifest,
      `${JSON.stringify(manifest, null, 2)}\n`,
      "utf8",
    );
    await rename(temporaryOutput, outputPath);
    try {
      await rename(temporaryManifest, manifestPath);
    } catch (error) {
      if (previousOutput !== undefined) {
        await writeFile(temporaryOutput, previousOutput);
        await rename(temporaryOutput, outputPath);
      } else {
        await rm(outputPath, { force: true });
      }
      throw error;
    }
  } finally {
    await rm(temporaryOutput, { force: true });
    await rm(temporaryManifest, { force: true });
  }
}

const manifest = parseManifest(await readFile(manifestPath, "utf8"));
if (manifest.sourceSha256 !== sourceSha256) {
  throw new Error(
    "Progressive Clarity social-card source changed without regenerating its PNG.",
  );
}

const output = await readFile(outputPath);
if (manifest.outputSha256 !== sha256(output)) {
  throw new Error(
    "Progressive Clarity social-card PNG differs from its manifest.",
  );
}

const metadata = await sharp(output).metadata();
if (
  metadata.format !== "png" ||
  metadata.width !== expectedWidth ||
  metadata.height !== expectedHeight
) {
  throw new Error(
    `Progressive Clarity social card must be a valid ${expectedWidth}x${expectedHeight} PNG.`,
  );
}

console.log(
  checkOnly
    ? "Progressive Clarity social-card check passed."
    : "Progressive Clarity social card rendered.",
);
