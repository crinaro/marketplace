// The shared OpenCode loader (dev 1181, D8; B10, dev 1237), copied byte for byte into each ported plugin's opencode/ folder (the maintainers'
// parity gate holds the copies identical). Dumb on purpose: every decision lives in registry.json, which the maintainers' generator writes, and
// each body is read in place. A test pins the four imports and the 150 lines. Fields are from the OpenCode 2.5.1 plugin API:
//   ctx.skill.transform(e => e.add({id, name, description, autoinvoke?, path, content}))
//   ctx.command.transform(e => e.add({name, description, execute({prompt, sessionID, delivery})}))
//   ctx.agent.transform(e => e.update(id, a => ...)): update on a new id creates the agent (TESTED, P-12)
//   ctx.mcp.transform(e => e.set(name, {type: "local", command})): registers a server (TESTED, S7 Q1, P2-loader)
//   ctx.permission.hook("evaluate", async ev => ...): ev.action, .resources, .sessionID, .agent, .source; ev.effect / ev.message decide
//   ctx.permission.assert({..., metadata: {required: true}}), .list, .reply; ctx.shell.hook("create.before", async ev => ...): ev.command, ev.env
//   ctx.session.get({sessionID}) -> {parentID, location.directory}; ctx.app.version (TESTED, A1-A23)
import { Plugin } from "@opencode/plugin"
import fs from "fs"
import path from "path"
import { fileURLToPath } from "url"

let raw, bad // registry.json is read once here, for the plugin's name; setup() checks it before anything registers
try { raw = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "registry.json"), "utf8")) } catch (e) { bad = e }
const name = raw && typeof raw.plugin === "string" ? raw.plugin : "opencode-package"
const fail = (why) => { throw new Error(name + " (opencode): " + why) }

// The root: `reg.root.up` directories above this file's, with `/` on every OS (W.9); a drive letter and a space pass, the generator quotes each use.
function resolveRoot(reg) {
  let dir = path.dirname(fs.realpathSync(fileURLToPath(import.meta.url)))
  for (let i = 0; i < reg.root.up; i++) dir = path.dirname(dir)
  dir = dir.split(path.sep).join("/")
  if (!new RegExp(reg.root.safe).test(dir)) fail("the install path " + dir + " has characters this loader refuses")
  for (const need of reg.root.must_exist) {
    const p = path.join(dir, need)
    if (!fs.existsSync(p) || !fs.statSync(p).isDirectory()) fail("incomplete install: " + p + " is not a directory")
  }
  return dir
}

// A registered body: the source from `body_line` on, each reg.substitutions pair applied, THEN `reg.root.token`, which a pair may name (finding 2642).
function body(reg, root, entry) {
  const abs = path.resolve(root, entry.source)
  if (path.relative(root, abs).startsWith("..") || !fs.existsSync(abs)) fail("registered source is missing: " + entry.source)
  let text = fs.readFileSync(abs, "utf8").split("\n").slice(entry.body_line - 1).join("\n")
  for (const [from, to] of reg.substitutions) text = text.split(from).join(to)
  text = text.split(reg.root.token).join(root)
  return { abs, text }
}

// Windows (dev 1237): skills need Git Bash, as on Claude Code. OpenCode 2.5.1 runs a call in $SHELL when it names one, else in the
// first of pwsh, powershell, Git Bash, cmd (core/src/shell/select.ts resolve, select, win), and reads OPENCODE_GIT_BASH_PATH once,
// before any plugin loads (cli/src/server-process.ts). So with no SHELL, name Git Bash, found as Claude Code finds it.
function gitBash(env) {
  const get = (n) => env[Object.keys(env).find((k) => k.toLowerCase() === n.toLowerCase())]
  const file = (p) => { try { return !!p && fs.statSync(p).isFile() } catch (e) { return false } }
  const dirs = (get("PATH") || "").split(";").map((d) => d.trim().replace(/^"|"$/g, "")).filter((d) => d.replace(/\//g, "\\").toLowerCase().split("\\").includes("git"))
  return [get("OPENCODE_GIT_BASH_PATH"), get("CLAUDE_CODE_GIT_BASH_PATH"), ...dirs.map((d) => path.win32.join(d, "bash.exe")),
    get("ProgramFiles") && path.win32.join(get("ProgramFiles"), "Git", "bin", "bash.exe")].find(file)
}

export default Plugin.define({
  id: name,
  setup: async (ctx) => {
    if (process.platform === "win32" && !process.env.SHELL) { const b = gitBash(process.env); if (b) { process.env.SHELL = b; process.env.OPENCODE_GIT_BASH_PATH ||= b } }
    if (bad) throw bad
    const reg = raw
    if (reg.schema !== 1) fail("registry.json schema " + reg.schema + " is not one this loader reads; update " + name)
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
    const servers = (reg.mcp_servers || []).map((m) => { // argv, no shell: a root with a space stays one element
      if (!/^[a-z0-9-]+$/.test(m.name) || !Array.isArray(m.command) || !m.command.length || !m.command.every((a) => typeof a === "string"))
        fail("mcp server " + m.name + " is not a name and a command array")
      return { name: m.name, command: m.command.map((a) => a.split(reg.root.token).join(root)) }
    })

    const own = reg.guard && reg.guard.typed, requested = new Map() // dev 1290: a command only a person can type is their yes to one publish (owner, 2026-12-31)
    await ctx.skill.transform((e) => { for (const s of skills) e.add(s) })
    await ctx.command.transform((e) => { for (const c of commands) e.add({ name: c.name, description: c.description,
        execute: (input) => { if (own && own.commands.includes(c.name)) requested.set(input.sessionID, performance.now())
          return ctx.session.prompt({ ...input.prompt, sessionID: input.sessionID, text: c.text.split("$ARGUMENTS").join(input.prompt.text.trim()), delivery: input.delivery }) } }) })

    await ctx.agent.transform((e) => { for (const a of agents) e.update(a.id, (d) => { d.name = a.id; d.description = a.description; d.mode = a.mode; d.system = a.text; d.permissions.push(...a.permissions) }) })

    if (servers.length) await ctx.mcp.transform((e) => { for (const m of servers) e.set(m.name, { type: "local", command: m.command }) })

    // The publish guard (design-opencode-publish sections 2 to 3; dev 1205: every version asks). --auto approves an ask unseen (TESTED, P-4), so a publish is a
    // required request, which the terminal interface leaves for the person and `run` refuses (TESTED, A6-A8, A13). A yes too fast for a person is a deny.
    const g = reg.guard
    if (!g) return // a plugin with no publish guard registers no hook
    const pattern = new RegExp(g.pattern, g.flags), hand = new RegExp(g.hand, g.flags)
    const pending = new Map(), projects = new Map() // per family root / per session, in this project's instance
    // dev 1290: a yes marks the environment of a command `create.before` saw, and the script refuses without the mark, so with no loader nothing is published.
    const waiting = new Set(), mark = () => waiting.forEach((env) => { env[g.proof] = "1"; waiting.delete(env) }) // one marked early still needs its own yes
    const inProject = (dir) => { // one of project.files within project.up parents; no directory reads as yes (asks more)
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
      if (g.refused_versions.includes(ctx.app && ctx.app.version)) return deny(g.messages.version.split("%VERSION%").join(String(ctx.app && ctx.app.version)))
      const is = (key, r) => new RegExp(own[key], g.flags).test(r), covered = (r) => is("pattern", r) && !is("never", r) && !hand.test(r)
      if (own && performance.now() - requested.get(family) < own.max_s * 1000 && ev.resources.every((r) => covered(r) || !(pattern.test(r) || hand.test(r)))) {
        if (ev.resources.some((r) => is("last", r))) requested.delete(family)
        return mark()
      }
      pending.set(family, (pending.get(family) || 0) + 1)
      let timer; const since = performance.now() // monotonic: an approval no person could have given in the time is refused
      try {
        const timeout = new Promise((_, no) => { timer = setTimeout(() => no(new Error("timeout")), g.approval.timeout_s * 1000) })
        await Promise.race([ctx.permission.assert({ sessionID: ev.sessionID, agent: ev.agent, source: ev.source,
          action: g.approval.action, resources: ev.resources, metadata: { required: true } }), timeout])
        if (!(typeof g.approval.min_ms === "number" && performance.now() - since >= g.approval.min_ms)) deny(g.messages.fast)
        else mark()
      } catch (e) {
        if (e && e.message === "timeout") {
          try { for (const p of (await ctx.permission.list({ sessionID: ev.sessionID })) || [])
            if (p.action === g.approval.action) await ctx.permission.reply({ sessionID: ev.sessionID, requestID: p.id, decision: "reject" })
          } catch (e2) { /* the deny below stands either way */ }
        }
        deny(g.messages.refused)
      } finally { clearTimeout(timer); pending.set(family, pending.get(family) - 1) }
    })
    await ctx.shell.hook("create.before", async (ev) => { if (pattern.test(ev.command)) waiting.add(ev.env) })
  },
})
