// site-studio for OpenCode: the fixed loader (dev 1181, D8). It is dumb on purpose. Every decision lives in
// registry.json, which the maintainers' OpenCode generator writes; any new behaviour goes there first.
// It reads each body from the plugin's own source file, in place, and never copies one. Imports are pinned
// to these four modules by the maintainers' loader-boundary test, as is the 150-line budget.
//
// Field names below were read from the OpenCode 2.5.1 plugin API and are re-proved by the load half of
// the maintainers' owner-run load check:
//   ctx.skill.transform(e => e.add({id, name, description, autoinvoke?, path, content}))
//   ctx.command.transform(e => e.add({name, description, execute({prompt, sessionID, delivery})}))
//   ctx.agent.transform(e => e.update(id, a => ...)): update on a new id creates the agent (TESTED, P-12);
//     a.name, a.description, a.mode, a.system (the agent's prompt) and a.permissions (a list we push onto)
//   ctx.permission.hook("evaluate", ev => ...): ev.action, ev.resources, and ev.effect / ev.message to deny.
import { Plugin } from "@opencode/plugin"
import fs from "fs"
import path from "path"
import { fileURLToPath } from "url"

const fail = (why) => { throw new Error("site-studio (opencode): " + why) }

// The root is `reg.root.up` directories above this file's directory; the registry is read from beside us.
function resolveRoot(reg) {
  let dir = path.dirname(fs.realpathSync(fileURLToPath(import.meta.url)))
  for (let i = 0; i < reg.root.up; i++) dir = path.dirname(dir)
  if (!new RegExp(reg.root.safe).test(dir)) fail("the install path " + dir + " has characters this loader refuses")
  for (const need of reg.root.must_exist) {
    const p = path.join(dir, need)
    if (!fs.existsSync(p) || !fs.statSync(p).isDirectory()) fail("incomplete install: " + p + " is not a directory")
  }
  return dir
}

function readRegistry() {
  const file = path.join(path.dirname(fileURLToPath(import.meta.url)), "registry.json")
  const reg = JSON.parse(fs.readFileSync(file, "utf8"))
  if (reg.schema !== 1) fail("registry.json schema " + reg.schema + " is not one this loader reads; update site-studio")
  return reg
}

// A registered body: the source file from `body_line` on, `reg.root.token` replaced by the root, then each
// reg.substitutions pair applied with split/join. No regex, no frontmatter parsing.
function body(reg, root, entry) {
  const abs = path.resolve(root, entry.source)
  if (path.relative(root, abs).startsWith("..") || !fs.existsSync(abs)) fail("registered source is missing: " + entry.source)
  let text = fs.readFileSync(abs, "utf8").split("\n").slice(entry.body_line - 1).join("\n")
  text = text.split(reg.root.token).join(root)
  for (const [from, to] of reg.substitutions) text = text.split(from).join(to)
  return { abs, text }
}

export default Plugin.define({
  id: "site-studio",
  setup: async (ctx) => {
    const reg = readRegistry()
    const root = resolveRoot(reg)

    // Read everything before registering anything, so a bad root or source registers nothing at all.
    const skills = reg.skills.map((s) => {
      const b = body(reg, root, s)
      return { id: s.id, name: s.name, description: s.description, ...(s.hidden ? { autoinvoke: false } : {}), path: b.abs, content: b.text }
    })
    const commands = reg.commands.map((c) => {
      const text = c.source ? body(reg, root, c).text : c.template
      if (typeof text !== "string") fail("command " + c.name + " has neither a source nor a template")
      return { name: c.name, description: c.description, text }
    })
    const agents = reg.agents.map((a) => ({ ...a, text: body(reg, root, a).text }))

    await ctx.skill.transform((e) => { for (const s of skills) e.add(s) })

    await ctx.command.transform((e) => {
      for (const c of commands) {
        e.add({
          name: c.name,
          description: c.description,
          execute: (input) => ctx.session.prompt({
            ...input.prompt,
            sessionID: input.sessionID,
            text: c.text.split("$ARGUMENTS").join(input.prompt.text.trim()),
            delivery: input.delivery,
          }),
        })
      }
    })

    await ctx.agent.transform((e) => {
      for (const a of agents) {
        e.update(a.id, (draft) => {
          draft.name = a.id
          draft.description = a.description
          draft.mode = a.mode
          draft.system = a.text
          draft.permissions.push(...a.permissions)
        })
      }
    })

    // Deny only, never ask: an ask is auto-approved under --auto and this hook cannot see --auto (TESTED, P-4).
    const g = reg.guard
    const guard = new RegExp(g.pattern, g.flags)
    await ctx.permission.hook("evaluate", (ev) => {
      if (ev.action !== g.action || !ev.resources.some((r) => guard.test(r))) return
      ev.effect = "deny"
      ev.message = g.message
    })
  },
})
