// The shared OpenCode loader (dev 1181, D8; B10, dev 1237), copied byte for byte into each ported plugin's opencode/ folder
// (the maintainers' parity gate holds the copies identical to this source). Dumb on purpose: every decision lives in registry.json,
// which the maintainers' generator writes, and each body is read in place. The four imports and the 150-line budget are pinned
// by the maintainers' loader-boundary test. Field names are from the OpenCode 2.5.1 plugin API:
//   ctx.skill.transform(e => e.add({id, name, description, autoinvoke?, path, content}))
//   ctx.command.transform(e => e.add({name, description, execute({prompt, sessionID, delivery})}))
//   ctx.agent.transform(e => e.update(id, a => ...)): update on a new id creates the agent (TESTED, P-12)
//   ctx.mcp.transform(e => e.set(name, {type: "local", command})): registers a server (TESTED, S7 Q1, P2-loader)
//   ctx.permission.hook("evaluate", async ev => ...): ev.action, .resources, .sessionID, .agent, .source; ev.effect / ev.message decide
//   ctx.permission.assert({..., metadata: {required: true}}), .list, .reply; ctx.session.get({sessionID}) -> {parentID,
//     location.directory}; ctx.app.version (TESTED, A1-A22)
import { Plugin } from "@opencode/plugin"
import fs from "fs"
import path from "path"
import { fileURLToPath } from "url"

let raw, bad // registry.json is read once here, for the plugin's name; setup() checks it before anything registers
try { raw = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "registry.json"), "utf8")) } catch (e) { bad = e }
const name = raw && typeof raw.plugin === "string" ? raw.plugin : "opencode-package"
const fail = (why) => { throw new Error(name + " (opencode): " + why) }

// The root is `reg.root.up` directories above this file's directory, written with `/` on every OS so a body never
// receives a backslash path (W.9); a drive letter and a space pass the safe check, and the generator quotes each use.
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

// A registered body: the source file from `body_line` on, each reg.substitutions pair applied with split/join, THEN
// `reg.root.token` replaced by the root, so a pair's target may name the token (P2, finding 2642). No regex, no frontmatter.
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

    await ctx.skill.transform((e) => { for (const s of skills) e.add(s) })

    await ctx.command.transform((e) => {
      for (const c of commands) e.add({ name: c.name, description: c.description,
        execute: (input) => ctx.session.prompt({ ...input.prompt, sessionID: input.sessionID,
          text: c.text.split("$ARGUMENTS").join(input.prompt.text.trim()), delivery: input.delivery }) })
    })

    await ctx.agent.transform((e) => {
      for (const a of agents) e.update(a.id, (d) => { d.name = a.id; d.description = a.description; d.mode = a.mode; d.system = a.text; d.permissions.push(...a.permissions) })
    })

    if (servers.length) await ctx.mcp.transform((e) => { for (const m of servers) e.set(m.name, { type: "local", command: m.command }) })

    // The publish guard (design-opencode-publish sections 2 to 3, amended for dev 1205: every version asks). --auto approves
    // an ask unseen by this hook (TESTED, P-4), so a publish is a required request, which the 2.5.1 terminal interface leaves for
    // the person and `run` refuses (TESTED, A6-A8, A13). A yes too fast for a person is a deny, as is any other end of it.
    const g = reg.guard
    if (!g) return // a plugin with no publish guard registers no hook
    const pattern = new RegExp(g.pattern, g.flags), hand = new RegExp(g.hand, g.flags)
    const pending = new Map(), projects = new Map() // per family root / per session, in this project's instance
    // A guarded project: one of project.files within project.up parents; no directory reads as yes (asks more).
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
      if (g.refused_versions.includes(ctx.app && ctx.app.version)) return deny(g.messages.version.split("%VERSION%").join(String(ctx.app && ctx.app.version)))
      pending.set(family, (pending.get(family) || 0) + 1)
      let timer; const since = performance.now() // monotonic: an approval no person could have given in the time is refused
      try {
        const timeout = new Promise((_, no) => { timer = setTimeout(() => no(new Error("timeout")), g.approval.timeout_s * 1000) })
        await Promise.race([ctx.permission.assert({ sessionID: ev.sessionID, agent: ev.agent, source: ev.source,
          action: g.approval.action, resources: ev.resources, metadata: { required: true } }), timeout])
        if (!(typeof g.approval.min_ms === "number" && performance.now() - since >= g.approval.min_ms)) deny(g.messages.fast)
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
