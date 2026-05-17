/// <reference path="../env.d.ts" />
import { existsSync } from "node:fs"
import path from "node:path"
import { spawn } from "node:child_process"
import type { ToolContext } from "@opencode-ai/plugin"
import { tool, type Plugin } from "@opencode-ai/plugin"

type RunResult = {
  code: number | null
  stdout: string
  stderr: string
}

function findEmbeddedAgentRoot(start: string): string {
  const override = process.env.EMBEDDED_AGENT_ROOT
  if (override && existsSync(path.join(override, "embedded_driver_pipeline"))) return path.resolve(override)
  let current = path.resolve(start)
  while (true) {
    if (existsSync(path.join(current, "embedded_driver_pipeline"))) return current
    const parent = path.dirname(current)
    if (parent === current) break
    current = parent
  }
  throw new Error("Cannot find embedded_driver_pipeline. Set EMBEDDED_AGENT_ROOT to the repository root.")
}

function pythonCommand(root: string): string {
  const local = path.join(root, ".venv", "bin", "python")
  return existsSync(local) ? local : "python3"
}

function truncate(value: string, limit = 24000): string {
  if (value.length <= limit) return value
  return value.slice(0, limit) + "\n...[embedded-agent tool output truncated]..."
}

async function runPythonTool(ctx: ToolContext, args: string[], timeoutMs = 120000): Promise<RunResult> {
  const root = findEmbeddedAgentRoot(ctx.worktree || ctx.directory)
  const python = pythonCommand(root)
  return await new Promise((resolve, reject) => {
    const child = spawn(python, ["-m", "embedded_driver_pipeline", "opencode-tool", ...args], {
      cwd: root,
      env: { ...process.env, PYTHONUNBUFFERED: "1" },
      stdio: ["ignore", "pipe", "pipe"],
    })
    let stdout = ""
    let stderr = ""
    const timer = setTimeout(() => {
      child.kill("SIGKILL")
    }, timeoutMs)
    child.stdout.on("data", (chunk) => {
      stdout += String(chunk)
    })
    child.stderr.on("data", (chunk) => {
      stderr += String(chunk)
    })
    child.on("error", reject)
    child.on("close", (code) => {
      clearTimeout(timer)
      resolve({ code, stdout: truncate(stdout), stderr: truncate(stderr, 8000) })
    })
  })
}

function formatResult(title: string, result: RunResult) {
  const status = result.code === 0 ? "ok" : `exit=${result.code}`
  return {
    title: `${title} (${status})`,
    output: [result.stdout.trim(), result.stderr.trim() ? `stderr:\n${result.stderr.trim()}` : ""]
      .filter(Boolean)
      .join("\n\n"),
    metadata: { exit_code: result.code },
  }
}

export const EmbeddedAgentPlugin: Plugin = async () => {
  return {
    tool: {
      embedded_manual_search: tool({
        description:
          "Search parsed technical manuals selected for the current embedded-agent project. Use this before guessing AT commands, peripheral behavior, register details, timing requirements, or module protocol details.",
        args: {
          query: tool.schema.string().describe("Search query, for example 'AT+CIPSERVER syntax' or 'USART interrupt receive'."),
          limit: tool.schema.number().describe("Maximum chunks to return.").default(6),
          max_chars: tool.schema.number().describe("Maximum total text characters to return.").default(12000),
          manual_ids: tool.schema.array(tool.schema.string()).describe("Optional explicit manual IDs. Leave empty to use the current project selection.").default([]),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: `检索手册: ${args.query}` })
          const cliArgs = [
            "manual-search",
            "--cwd",
            ctx.directory,
            "--query",
            args.query,
            "--limit",
            String(args.limit),
            "--max-chars",
            String(args.max_chars),
          ]
          for (const id of args.manual_ids) cliArgs.push("--manual-id", id)
          return formatResult("embedded manual search", await runPythonTool(ctx, cliArgs))
        },
      }),

      embedded_build_project: tool({
        description:
          "Run the embedded project build command and return the structured build report. Use after editing STM32 firmware files.",
        args: {
          command: tool.schema.string().describe("Build command to run in the project directory.").default("make build"),
          timeout_seconds: tool.schema.number().describe("Build timeout in seconds.").default(300),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: `构建工程: ${args.command}` })
          const result = await runPythonTool(
            ctx,
            ["build", "--cwd", ctx.directory, "--command", args.command, "--timeout", String(args.timeout_seconds)],
            Math.max(1000, args.timeout_seconds * 1000 + 5000),
          )
          return formatResult("embedded build project", result)
        },
      }),

      embedded_serial_capture: tool({
        description:
          "Capture serial output from the target board. Optionally reset the board after opening the port so boot logs are not missed.",
        args: {
          port: tool.schema.string().describe("Serial port path, or 'auto'.").default("auto"),
          baud: tool.schema.number().describe("Baud rate.").default(115200),
          seconds: tool.schema.number().describe("Capture duration in seconds.").default(5),
          max_bytes: tool.schema.number().describe("Maximum bytes to capture.").default(20000),
          reset_command: tool.schema.string().describe("Optional reset command to run after opening the serial port.").default(""),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: `读取串口: ${args.port || "auto"} @ ${args.baud}` })
          const cliArgs = [
            "serial-capture",
            "--cwd",
            ctx.directory,
            "--port",
            args.port || "auto",
            "--baud",
            String(args.baud),
            "--seconds",
            String(args.seconds),
            "--max-bytes",
            String(args.max_bytes),
          ]
          if (args.reset_command.trim()) cliArgs.push("--reset-command", args.reset_command.trim())
          return formatResult("embedded serial capture", await runPythonTool(ctx, cliArgs, Math.max(10000, args.seconds * 1000 + 20000)))
        },
      }),
    },
  }
}

export default EmbeddedAgentPlugin
