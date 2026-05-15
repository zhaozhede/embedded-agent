#!/usr/bin/env bun
import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process"
import path from "node:path"
import process from "node:process"
import readline from "node:readline"
import { fileURLToPath } from "node:url"

import { createOpencodeClient } from "../tools/opencode/packages/sdk/js/src/v2/client.ts"

type RunArgs = {
  dir: string
  title: string
  agent?: string
  model?: string
  variant?: string
  thinking: boolean
  skipPermissions: boolean
  message: string
}

type SourceServer = {
  url: string
  close: () => Promise<void>
}

type SessionInfo = {
  id: string
  parentID?: string
  label?: string
  description?: string
  title?: string
}

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(SCRIPT_DIR, "..")
const SOURCE_DIR = path.resolve(process.env.OPENCODE_SOURCE_DIR || path.join(ROOT_DIR, "tools", "opencode"))
const BUN_BIN = process.env.BUN_BIN || process.execPath

let activeSessionID = ""
let activeClient: ReturnType<typeof createOpencodeClient> | undefined

async function main() {
  const args = parseRunArgs(process.argv.slice(2))
  const stdin = await readStdin()
  const prompt = mergePrompt(args.message, stdin)
  if (!prompt.trim()) {
    throw new Error("缺少任务内容：请通过 stdin 或 run 参数传入 prompt。")
  }

  emit("bridge", {
    part: {
      type: "bridge",
      text: "OpenCode 源码 SDK bridge 启动，准备启动 headless server。",
    },
  })

  const server = await startSourceServer()
  try {
    const client = createOpencodeClient({
      baseUrl: server.url,
      directory: args.dir,
    })
    activeClient = client

    emit("bridge", {
      part: {
        type: "bridge",
        text: `OpenCode 源码 server 已启动：${server.url}`,
      },
    })

    const session = await client.session.create({
      title: args.title || undefined,
      agent: args.agent,
      model: sessionModel(args.model, args.variant),
      permission: defaultPermissionRules(),
    })
    if (session.error) throw new Error(formatError(session.error))
    const sessionID = session.data?.id
    if (!sessionID) throw new Error("OpenCode session 创建失败：响应中没有 session id。")
    activeSessionID = sessionID

    const emitted = new Set<string>()
    const sessions = new Map<string, SessionInfo>([[sessionID, { id: sessionID, label: "主会话" }]])
    // Match OpenCode's own headless CLI: the client already carries the
    // directory/workspace context, and adding another directory query here can
    // subscribe to an event stream that never receives the prompt's parts.
    const events = await client.event.subscribe()
    const consumeTask = consumeEvents(client, events, sessionID, args, emitted, sessions)
    emit("bridge", {
      part: {
        type: "bridge",
        text: "OpenCode prompt 已提交，等待事件流。",
      },
    })
    const heartbeat = startProgressHeartbeat()
    const result = await client.session.prompt({
      sessionID,
      agent: args.agent,
      model: promptModel(args.model),
      variant: args.variant || undefined,
      parts: [{ type: "text", text: prompt }],
    }).finally(() => clearInterval(heartbeat))
    if (result.error) {
      emit("error", { error: result.error })
      throw new Error(formatError(result.error))
    }
    emitPromptResult(result.data, sessionID, args, emitted, sessions)
    const errorText = await Promise.race([consumeTask, delay(750).then(() => "")])
    if (errorText) throw new Error(errorText)
  } finally {
    activeSessionID = ""
    activeClient = undefined
    await server.close()
  }
}

function parseRunArgs(argv: string[]): RunArgs {
  const args = [...argv]
  if (args[0] === "run") args.shift()
  const result: RunArgs = {
    dir: process.cwd(),
    title: "",
    thinking: false,
    skipPermissions: false,
    message: "",
  }
  const message: string[] = []

  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index] ?? ""
    const takeValue = () => {
      const value = args[index + 1]
      if (value === undefined) throw new Error(`参数 ${arg} 缺少值。`)
      index += 1
      return value
    }
    const [name, inline] = arg.startsWith("--") && arg.includes("=") ? arg.split(/=(.*)/s, 2) : [arg, undefined]
    const value = () => inline ?? takeValue()

    switch (name) {
      case "--format":
        value()
        break
      case "--dir":
        result.dir = path.resolve(value())
        break
      case "--title":
        result.title = value()
        break
      case "--agent":
        result.agent = value()
        break
      case "--model":
      case "-m":
        result.model = value()
        break
      case "--variant":
        result.variant = value()
        break
      case "--thinking":
        result.thinking = true
        break
      case "--dangerously-skip-permissions":
        result.skipPermissions = true
        break
      default:
        if (arg.startsWith("-")) {
          message.push(arg)
        } else {
          message.push(arg)
        }
    }
  }

  result.message = message.join(" ")
  return result
}

async function readStdin() {
  const chunks: Buffer[] = []
  for await (const chunk of process.stdin) {
    chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk))
  }
  return Buffer.concat(chunks).toString("utf8")
}

function mergePrompt(message: string, stdin: string) {
  if (!message.trim()) return stdin
  if (!stdin.trim()) return message
  return `${message}\n${stdin}`
}

async function startSourceServer(): Promise<SourceServer> {
  const serverArgs = [
    "run",
    "--conditions=browser",
    "packages/opencode/src/index.ts",
    "serve",
    "--hostname",
    "127.0.0.1",
    "--port",
    "0",
  ]
  const proc = spawn(BUN_BIN, serverArgs, {
    cwd: SOURCE_DIR,
    env: process.env,
    stdio: ["ignore", "pipe", "pipe"],
  }) as ChildProcessWithoutNullStreams

  let url: string
  try {
    url = await waitForServerUrl(proc)
  } catch (error) {
    if (proc.exitCode === null && proc.signalCode === null) proc.kill("SIGTERM")
    throw error
  }
  return {
    url,
    async close() {
      if (proc.exitCode !== null || proc.signalCode !== null) return
      proc.kill("SIGTERM")
      await new Promise<void>((resolve) => {
        const timer = setTimeout(() => {
          if (proc.exitCode === null && proc.signalCode === null) proc.kill("SIGKILL")
          resolve()
        }, 1500)
        proc.once("exit", () => {
          clearTimeout(timer)
          resolve()
        })
      })
    },
  }
}

async function waitForServerUrl(proc: ChildProcessWithoutNullStreams) {
  return await new Promise<string>((resolve, reject) => {
    let resolved = false
    const timer = setTimeout(() => {
      reject(new Error("等待 OpenCode 源码 server 启动超时。"))
    }, Number(process.env.OPENCODE_SOURCE_SERVER_START_TIMEOUT_MS || 15000))

    const done = (fn: () => void) => {
      if (resolved) return
      resolved = true
      clearTimeout(timer)
      fn()
    }

    readline.createInterface({ input: proc.stdout }).on("line", (line) => {
      const match = line.match(/opencode server listening on\s+(https?:\/\/[^\s]+)/)
      if (match) {
        done(() => resolve(match[1]!))
        return
      }
      if (isBenignServerWarning(line)) return
      process.stderr.write(`[opencode-source] ${line}\n`)
    })

    readline.createInterface({ input: proc.stderr }).on("line", (line) => {
      if (isBenignServerWarning(line)) return
      process.stderr.write(`[opencode-source] ${line}\n`)
    })

    proc.once("error", (error) => done(() => reject(error)))
    proc.once("exit", (code, signal) => {
      if (!resolved) done(() => reject(new Error(`OpenCode 源码 server 已退出：code=${code} signal=${signal}`)))
    })
  })
}

function isBenignServerWarning(line: string) {
  return line.includes("OPENCODE_SERVER_PASSWORD is not set")
}

function startProgressHeartbeat() {
  return setInterval(() => {
    emit("bridge", {
      part: {
        type: "bridge",
        text: "OpenCode 正在生成，等待模型或工具事件返回。",
      },
    })
  }, Number(process.env.OPENCODE_SOURCE_PROGRESS_INTERVAL_MS || 30000))
}

async function consumeEvents(
  client: ReturnType<typeof createOpencodeClient>,
  events: Awaited<ReturnType<ReturnType<typeof createOpencodeClient>["event"]["subscribe"]>>,
  sessionID: string,
  args: RunArgs,
  emitted: Set<string>,
  sessions: Map<string, SessionInfo>,
) {
  let errorText = ""

  for await (const event of events.stream) {
    const type = String((event as any).type || "")
    const properties = (event as any).properties || {}
    if (type === "message.part.updated") {
      const part = properties.part
      if (!part || !sessionTracked(part.sessionID, sessions)) continue
      maybeTrackTaskSession(part, sessions)
      const key = partEmitKey(part)
      if (part.type === "tool") {
        if (part.state?.status === "running") {
          if (emitted.has(key)) continue
          emitted.add(key)
          emit("tool_use", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
          continue
        }
        if (part.state?.status === "completed" || part.state?.status === "error") {
          if (emitted.has(key)) continue
          emitted.add(key)
          emit("tool_use", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
          continue
        }
      }
      if (part.type === "step-start") {
        if (emitted.has(key)) continue
        emitted.add(key)
        emit("step_start", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
        continue
      }
      if (part.type === "step-finish") {
        if (emitted.has(key)) continue
        emitted.add(key)
        emit("step_finish", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
        continue
      }
      if (part.type === "text" && part.time?.end) {
        if (emitted.has(key)) continue
        emitted.add(key)
        emit("text", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
        continue
      }
      if (part.type === "reasoning" && part.time?.end && args.thinking) {
        if (emitted.has(key)) continue
        emitted.add(key)
        emit("reasoning", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
      }
    }

    if (type === "session.error" && sessionTracked(properties.sessionID, sessions) && properties.error) {
      const next = formatError(properties.error)
      errorText = errorText ? `${errorText}\n${next}` : next
      emit("error", { error: properties.error, ...sessionMeta(properties.sessionID, sessionID, sessions) })
    }

    if (type === "permission.asked" && sessionTracked(properties.sessionID, sessions)) {
      const reply = args.skipPermissions ? "once" : "reject"
      await client.permission.reply({
        requestID: properties.id,
        reply,
      })
      emit("bridge", {
        part: {
          type: "bridge",
          text: `权限请求 ${properties.permission || "-"} 已${reply === "once" ? "自动允许一次" : "拒绝"}。`,
        },
        ...sessionMeta(properties.sessionID, sessionID, sessions),
      })
    }

    if (type === "session.status" && properties.sessionID === sessionID && properties.status?.type === "idle") {
      break
    }
  }

  return errorText
}

function emitPromptResult(
  data: unknown,
  sessionID: string,
  args: RunArgs,
  emitted: Set<string>,
  sessions: Map<string, SessionInfo>,
) {
  if (!data || typeof data !== "object") return
  const parts = (data as any).parts
  if (!Array.isArray(parts)) return
  for (const part of parts) {
    if (!part || !sessionTracked(part.sessionID, sessions)) continue
    maybeTrackTaskSession(part, sessions)
    const key = partEmitKey(part)
    if (emitted.has(key)) continue
    if (part.type === "tool") {
      emitted.add(key)
      emit("tool_use", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
      continue
    }
    if (part.type === "step-start") {
      emitted.add(key)
      emit("step_start", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
      continue
    }
    if (part.type === "step-finish") {
      emitted.add(key)
      emit("step_finish", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
      continue
    }
    if (part.type === "text" && part.time?.end) {
      emitted.add(key)
      emit("text", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
      continue
    }
    if (part.type === "reasoning" && part.time?.end && args.thinking) {
      emitted.add(key)
      emit("reasoning", { part, ...sessionMeta(part.sessionID, sessionID, sessions) })
    }
  }
}

function maybeTrackTaskSession(part: any, sessions: Map<string, SessionInfo>) {
  if (part?.type !== "tool" || part?.tool !== "task") return
  const childID = metadataText(part, "sessionId") || metadataText(part, "sessionID")
  if (!childID || sessions.has(childID)) return
  const input = part.state?.input || {}
  const info: SessionInfo = {
    id: childID,
    parentID: part.sessionID,
    label: String(input.subagent_type || "subagent"),
    description: String(input.description || ""),
    title: String(part.state?.title || ""),
  }
  sessions.set(childID, info)
  emit("subagent_session", {
    ...sessionMeta(childID, sessions.values().next().value?.id || part.sessionID, sessions),
    part,
    subagent: info,
  })
}

function sessionTracked(sessionID: unknown, sessions: Map<string, SessionInfo>) {
  return typeof sessionID === "string" && sessions.has(sessionID)
}

function sessionMeta(sessionID: unknown, rootSessionID: string, sessions: Map<string, SessionInfo>) {
  const id = typeof sessionID === "string" ? sessionID : rootSessionID
  const info = sessions.get(id)
  return {
    sessionID: id,
    rootSessionID,
    parentSessionID: info?.parentID,
    isSubagent: Boolean(info?.parentID),
    subagent: info,
  }
}

function metadataText(part: any, key: string) {
  const value = part?.state?.metadata?.[key] ?? part?.metadata?.[key]
  return typeof value === "string" ? value : undefined
}

function partEmitKey(part: any) {
  return `${part.type}:${part.id}:${part.state?.status || part.time?.end || ""}`
}

function delay(ms: number) {
  return new Promise<void>((resolve) => setTimeout(resolve, ms))
}

function emit(type: string, data: Record<string, unknown>) {
  process.stdout.write(
    JSON.stringify({
      type,
      timestamp: Date.now(),
      sessionID: activeSessionID || undefined,
      ...data,
    }) + "\n",
  )
}

function promptModel(value?: string) {
  if (!value) return undefined
  const [providerID, ...rest] = value.split("/")
  return {
    providerID,
    modelID: rest.join("/"),
  }
}

function sessionModel(value?: string, variant?: string) {
  const model = promptModel(value)
  if (!model) return undefined
  return {
    providerID: model.providerID,
    id: model.modelID,
    variant: variant || undefined,
  }
}

function defaultPermissionRules() {
  return [
    { permission: "question", action: "deny", pattern: "*" },
    { permission: "plan_enter", action: "deny", pattern: "*" },
    { permission: "plan_exit", action: "deny", pattern: "*" },
  ]
}

function formatError(value: unknown) {
  if (value instanceof Error) return value.message
  if (typeof value === "string") return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

async function abortActiveSession() {
  if (!activeClient || !activeSessionID) return
  await activeClient.session.abort({ sessionID: activeSessionID }).catch(() => undefined)
}

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, () => {
    abortActiveSession()
      .catch(() => undefined)
      .finally(() => process.exit(signal === "SIGINT" ? 130 : 143))
  })
}

main().catch((error) => {
  emit("error", { error: formatError(error) })
  process.exitCode = 1
})
