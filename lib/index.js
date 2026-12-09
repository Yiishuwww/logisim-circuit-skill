/**
 * dsh-skill-logisim — register the `logisim-circuit` skill.
 *
 * Modeled on `@deepseek-ai/dsh-skill-office`: a Cordis plugin that injects the
 * `skills` service and serves one SKILL.md (plus its `references/`, `lc/` and
 * `examples/`) from `assets/`.
 */
import { readFile } from "node:fs/promises";
import { isAbsolute, join, sep } from "node:path";
import { fileURLToPath } from "node:url";
import z from "@deepseek-ai/schemastery";
import { BUNDLED_SKILL_RANK } from "@deepseek-ai/dsh-skill";
import { parse } from "yaml";

const SKILL_NAMES = ["logisim-circuit"];

/** Validated resource configuration. */
export const Config = z.object({
  /** Absolute directory that holds one sub-directory per skill. */
  assetRoot: z.string().min(1),
});

/** Cordis plugin identity. */
export const name = "skill-logisim";

/** Registry used by the bundled provider. */
export const inject = ["skills"];

function parseSkill(raw, path) {
  const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u.exec(raw);
  if (frontmatter?.[1] === undefined) {
    throw new Error(`skill-logisim: ${path} has no YAML frontmatter`);
  }
  const metadata = parse(frontmatter[1]);
  const description =
    typeof metadata === "object" && metadata !== null && "description" in metadata
      ? metadata.description
      : undefined;
  if (typeof description !== "string" || description.length === 0) {
    throw new Error(`skill-logisim: ${path} has no description`);
  }
  return { description, content: raw.slice(frontmatter[0].length).trim() };
}

export function apply(ctx, config) {
  const assetRoot = config.assetRoot ?? fileURLToPath(new URL("../assets/", import.meta.url));
  if (!isAbsolute(assetRoot)) {
    throw new Error("skill-logisim: assetRoot must be an absolute directory");
  }

  async function readSkill(skillName, signal) {
    const path = join(assetRoot, skillName, "SKILL.md");
    try {
      const raw = await readFile(path, { encoding: "utf8", signal });
      return { kind: "loaded", ...parseSkill(raw, path) };
    } catch (error) {
      if (signal?.aborted === true) throw error;
      const code = error instanceof Error && "code" in error ? error.code : undefined;
      const persistent = code === "ENOENT" || code === "ENOTDIR";
      ctx.logger.warn(`skill-logisim: skill "${skillName}" is unavailable: ${String(error)}`);
      return { kind: "failed", error, persistent };
    }
  }

  ctx.skills.registerProvider(() => ({
    name: "dsh-logisim",
    async list(options) {
      const reads = await Promise.all(
        SKILL_NAMES.map(async (skillName) => ({ skillName, read: await readSkill(skillName, options?.signal) })),
      );
      const candidates = [];
      for (const { skillName, read } of reads) {
        if (read.kind === "failed") continue;
        const directory = join(assetRoot, skillName);
        candidates.push({
          name: skillName,
          description: read.description,
          invocation: { modelInvocable: true, userInvocable: true },
          provider: "dsh-logisim",
          source: "bundled",
          rank: BUNDLED_SKILL_RANK,
          resourceBase: { kind: "directory", path: directory.split(sep).join("/") },
          locator: join(directory, "SKILL.md"),
        });
      }
      return {
        candidates,
        complete: reads.every(({ read }) => read.kind === "loaded" || read.persistent),
      };
    },
    async get(candidate, options) {
      const { rank: _rank, locator: _locator, ...summary } = candidate;
      const read = await readSkill(candidate.name, options?.signal);
      if (read.kind === "failed") {
        if (!read.persistent) throw read.error;
        return undefined;
      }
      return { ...summary, content: read.content };
    },
  }));
}
