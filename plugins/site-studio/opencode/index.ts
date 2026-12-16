// site-studio for OpenCode: the fixed loader (dev 1181, D8). It is dumb on purpose: every decision lives in
// registry.json, which the maintainers' OpenCode generator writes. Each body is read in place, never copied.
// Imports are pinned to these four modules by the maintainers' loader-boundary test, as is the 150-line budget.
//
// Field names below were read from the OpenCode 2.5.1 plugin API and are re-proved by the load half of
// the maintainers' owner-run load check:
//   ctx.skill.transform(e => e.add({id, name, description, autoinvoke?, path, content}))
//   ctx.command.transform(e => e.add({name, description, execute({prompt, sessionID, delivery})}))
//   ctx.agent.transform(e => e.update(id, a => ...)): update on a new id creates the agent (TESTED, P-12);
//     a.name, a.description, a.mode, a.system (the agent's prompt) and a.permissions (a list we push onto)
//   ctx.permission.hook("evaluate", async ev => ...): ev.action, ev.resources, ev.sessionID, ev.agent, ev.source;
//     ev.effect / ev.message decide. ctx.permission.assert({..., metadata: {required: true}}), .list, .reply;
//     ctx.session.get({sessionID}) -> {parentID, location.directory}; ctx.app.version (TESTED, A1-A22).
import { Plugin } from "@opencode/plugin"
import fs from "fs"
import path from "path"
import { fileURLToPath } from "url"

const fail = (why) => { throw new Error("site-studio (opencode): " + why) }

// The root is `reg.root.up` directories above this file's directory; the registry is read from beside us.
function resolveRoot(reg) {
  if (process.platform === "win32") fail(reg.root.windows)      // before the root check: say Windows plainly (dev 1202)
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

    // The publish guard (design-opencode-publish sections 2 to 3). An ask is auto-approved under --auto and this hook
    // cannot see --auto (TESTED, P-4), so a publish is asked through a required request instead, which every tested
    // client leaves for the person (TESTED, A6-A8, A13). Anything else that ends the request is a deny.
    const g = reg.guard
    const pattern = new RegExp(g.pattern, g.flags)
    const hand = new RegExp(g.hand, g.flags)
    const pending = new Map(), projects = new Map() // per family root / per session, in this project's instance
    // A site-studio project: one of project.files within project.up parents; no directory reads as yes (asks more).
    const inProject = (dir) => {
      if (typeof dir !== "string" || !dir) return true
      for (let i = 0; i <= g.project.up; i++, dir = path.dirname(dir))
        if (g.project.files.some((f) => fs.existsSync(path.join(dir, f)))) return true
      return false
    }
    const lookup = async (sessionID) => {
      let id = sessionID, project = projects.get(sessionID)
      try {
        for (let i = 0; i < 8; i++) {
          const s = await ctx.session.get({ sessionID: id })
          if (project === undefined) { project = inProject(s && s.location && s.location.directory); projects.set(sessionID, project) }
          if (!s || !s.parentID) break
          id = s.parentID
        }
      } catch (e) { if (project === undefined) project = true }
      return { family: id, project }
    }
    await ctx.permission.hook("evaluate", async (ev) => {
      if (ev.action === g.approval.action) { ev.effect = "ask"; ev.message = g.approval.message; return }
      if (ev.action !== g.action) return
      const deny = (m) => { ev.effect = "deny"; ev.message = m }
      const { family, project } = await lookup(ev.sessionID)
      if (pending.get(family)) return deny(g.messages.waiting)
      const asked = ev.resources.some((r) => pattern.test(r)) || (project && ev.resources.some((r) => hand.test(r)))
      if (!asked) return
      if (!g.tested_versions.includes(ctx.app && ctx.app.version)) return deny(g.messages.version.split("%VERSION%").join(String(ctx.app && ctx.app.version)))
      pending.set(family, (pending.get(family) || 0) + 1)
      let timer
      try {
        const timeout = new Promise((_, no) => { timer = setTimeout(() => no(new Error("timeout")), g.approval.timeout_s * 1000) })
        await Promise.race([ctx.permission.assert({ sessionID: ev.sessionID, agent: ev.agent, source: ev.source,
          action: g.approval.action, resources: ev.resources, metadata: { required: true } }), timeout])
      } catch (e) {
        if (e && e.message === "timeout") {
          try { for (const p of (await ctx.permission.list({ sessionID: ev.sessionID })) || [])
            if (p.action === g.approval.action) await ctx.permission.reply({ sessionID: ev.sessionID, requestID: p.id, decision: "reject" })
          } catch (e2) { /* the deny below stands either way */ }
        }
        deny(g.messages.refused)
      } finally { clearTimeout(timer); pending.set(family, pending.get(family) - 1) }
    })
  },
})
