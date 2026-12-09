/**
 * dsh-skill-logisim — register the `logisim-circuit` skill.
 *
 * A Cordis plugin that injects the `skills` service and serves
 * `assets/logisim-circuit/SKILL.md` (plus its `references/`, `lc/` and
 * `examples/`). Modeled on `@deepseek-ai/dsh-skill-office`.
 */
import { readFile } from "node:fs/promises";
import { join, sep } from "node:path";
import { fileURLToPath } from "node:url";

/** Skill directories under `assets/`. */
const SKILL_NAMES = ["logisim-circuit"];

/** Fallback rank when the host's skill package cannot be imported. */
let rankCache;

async function skillRank() {
  if (rankCache !== undefined) return rankCache;
  try {
    const mod = await import("@deepseek-ai/dsh-skill");
    rankCache = mod.BUNDLED_SKILL_RANK ?? 100;
  } catch {
    rankCache = 100;
  }
  return rankCache;
}

/** Cordis plugin identity. */
export const name = "skill-logisim";

/** Registry used by this provider. */
export const inject = ["skills"];

/** Read `description` out of a SKILL.md YAML frontmatter block. */
function parseSkill(raw, path) {
  const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u.exec(raw);
  if (frontmatter?.[1] === undefined) {
    throw new Error(`skill-logisim: ${path} has no YAML frontmatter`);
  }
  const body = frontmatter[1];
  const line = /^\s*description:\s*(.*)$/mu.exec(body);
  let description = line?.[1]?.trim();
  if (description !== undefined && /^[>|]/.test(description)) description = undefined;
  if (typeof description !== "string" || description.length === 0) {
    throw new Error(`skill-logisim: ${path} has no description`);
  }
  return { description, content: raw.slice(frontmatter[0].length).trim() };
}

export function apply(ctx) {
  // assets/ sits next to lib/ inside the installed package.
  const assetRoot = fileURLToPath(new URL("../assets/", import.meta.url));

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
      const rank = await skillRank();
      const reads = await Promise.all(
        SKILL_NAMES.map(async (skillName) => ({
          skillName,
          read: await readSkill(skillName, options?.signal),
        })),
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
          rank,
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
