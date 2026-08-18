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
  throw new Error("找不到 embedded_driver_pipeline。请把 EMBEDDED_AGENT_ROOT 设置为仓库根目录。")
}

function pythonCommand(root: string): string {
  const local = path.join(root, ".venv", "bin", "python")
  return existsSync(local) ? local : "python3"
}

function truncate(value: string, limit = 24000): string {
  if (value.length <= limit) return value
  return value.slice(0, limit) + "\n...[embedded-agent 工具输出已截断]..."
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
  const status = result.code === 0 ? "成功" : `退出码=${result.code}`
  return {
    title: `${title} (${status})`,
    output: [result.stdout.trim(), result.stderr.trim() ? `标准错误输出:\n${result.stderr.trim()}` : ""]
      .filter(Boolean)
      .join("\n\n"),
    metadata: { exit_code: result.code },
  }
}

export const EmbeddedAgentPlugin: Plugin = async () => {
  return {
    tool: {
      embedded_project_context: tool({
        description:
          "读取当前 embedded-agent 项目的结构化上下文，包括 requirements、board_profile、pin_map、硬件事实、MCU 系列能力和模板状态。开始开发、换板适配或不确定硬件事实时，应先调用该工具。",
        args: {
          max_chars: tool.schema.number().describe("返回文本的最大字符数。").default(32000),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: "读取项目上下文" })
          return formatResult(
            "项目上下文",
            await runPythonTool(ctx, ["project-context", "--cwd", ctx.directory, "--max-chars", String(args.max_chars)]),
          )
        },
      }),

      embedded_ensure_overlay: tool({
        description:
          "确认当前 CubeMX/STM32 工程已经接入 embedded-agent overlay：创建 embedded_agent.mk，并让 Makefile/CMakeLists.txt 以最小方式包含它。CubeMX 工程开始生成代码前必须先调用。",
        args: {},
        async execute(_args, ctx) {
          ctx.metadata({ title: "确认 overlay 构建入口" })
          return formatResult("确认 overlay", await runPythonTool(ctx, ["ensure-overlay", "--cwd", ctx.directory]))
        },
      }),

      embedded_manual_search: tool({
        description:
          "检索当前 embedded-agent 项目已选择并解析过的技术手册。涉及 AT 指令、外设行为、寄存器细节、时序要求或模块协议时，必须先使用该工具，不要凭空猜测。",
        args: {
          query: tool.schema.string().describe("检索关键词，例如 'AT+CIPSERVER 语法' 或 'USART 中断接收'。"),
          limit: tool.schema.number().describe("最多返回的片段数量。").default(6),
          max_chars: tool.schema.number().describe("返回文本的最大总字符数。").default(12000),
          manual_ids: tool.schema.array(tool.schema.string()).describe("可选的手册 ID。留空时使用当前项目已选择的手册。").default([]),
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
          return formatResult("手册检索", await runPythonTool(ctx, cliArgs))
        },
      }),

      embedded_build_project: tool({
        description:
          "运行嵌入式工程构建命令，并返回结构化构建报告。修改 STM32 固件文件后必须使用该工具验证。",
        args: {
          command: tool.schema.string().describe("在工程目录中执行的构建命令。CubeMX Makefile 默认使用 make all。").default("make all"),
          timeout_seconds: tool.schema.number().describe("构建超时时间，单位秒。").default(300),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: `构建工程: ${args.command}` })
          const result = await runPythonTool(
            ctx,
            ["build", "--cwd", ctx.directory, "--command", args.command, "--timeout", String(args.timeout_seconds)],
            Math.max(1000, args.timeout_seconds * 1000 + 5000),
          )
          return formatResult("构建工程", result)
        },
      }),

      embedded_flash_project: tool({
        description:
          "烧录当前 STM32 工程固件。默认执行 make flash；会把烧录报告同步回 embedded-agent 当前工程 output/reports/，用于后续修复和 WebUI 回看。",
        args: {
          command: tool.schema.string().describe("在工程目录中执行的烧录命令，默认 make flash。").default("make flash"),
          timeout_seconds: tool.schema.number().describe("烧录超时时间，单位秒。").default(300),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: `烧录固件: ${args.command}` })
          const result = await runPythonTool(
            ctx,
            ["flash", "--cwd", ctx.directory, "--command", args.command, "--timeout", String(args.timeout_seconds)],
            Math.max(1000, args.timeout_seconds * 1000 + 5000),
          )
          return formatResult("烧录固件", result)
        },
      }),

      embedded_quality_gates: tool({
        description:
          "运行 embedded-agent 的源码、Makefile、资源预算、低功耗和 RTOS 基础检查。构建通过后或修复完成前建议调用。",
        args: {
          timeout_seconds: tool.schema.number().describe("每个 gate 的超时时间，单位秒。").default(120),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: "运行质量检查" })
          const result = await runPythonTool(
            ctx,
            ["quality-gates", "--cwd", ctx.directory, "--timeout", String(args.timeout_seconds)],
            Math.max(10000, args.timeout_seconds * 1000 * 5 + 5000),
          )
          return formatResult("质量检查", result)
        },
      }),

      embedded_runtime_validate: tool({
        description:
          "执行上板运行验证：可先 make flash，然后打开串口、复位目标板、采集运行日志，并检查 [BOOT]/[INIT]/[STATE] 等事件。代码生成完成后必须使用它完成自动烧录和串口验证；失败后根据报告做最小修复。",
        args: {
          no_flash: tool.schema.boolean().describe("是否跳过烧录。默认 false，会先执行 make flash。").default(false),
          flash_command: tool.schema.string().describe("烧录命令。").default("make flash"),
          flash_timeout_seconds: tool.schema.number().describe("烧录超时时间，单位秒。").default(300),
          reset_command: tool.schema.string().describe("打开串口后执行的复位命令。").default("make reset"),
          reset_timeout_seconds: tool.schema.number().describe("复位命令超时时间，单位秒。").default(60),
          port: tool.schema.string().describe("串口路径，或使用 auto 自动选择。").default("auto"),
          baud: tool.schema.number().describe("波特率。").default(115200),
          seconds: tool.schema.number().describe("串口采集时长，单位秒。").default(8),
          max_bytes: tool.schema.number().describe("最多采集字节数。").default(30000),
          required_events: tool.schema.array(tool.schema.string()).describe("必须在串口日志里出现的事件，例如 [BOOT]、[INIT]、[STATE]、[BUTTON]。").default([]),
          interaction: tool.schema.string().describe("交互类型：none 或 button。button 时调用前应先提示用户按键。").default("none"),
        },
        async execute(args, ctx) {
          ctx.metadata({ title: `上板验证: ${args.no_flash ? "串口验证" : "烧录+串口验证"}` })
          const cliArgs = [
            "runtime-validate",
            "--cwd",
            ctx.directory,
            "--flash-command",
            args.flash_command,
            "--flash-timeout",
            String(args.flash_timeout_seconds),
            "--reset-command",
            args.reset_command,
            "--reset-timeout",
            String(args.reset_timeout_seconds),
            "--port",
            args.port || "auto",
            "--baud",
            String(args.baud),
            "--seconds",
            String(args.seconds),
            "--max-bytes",
            String(args.max_bytes),
            "--interaction",
            args.interaction || "none",
          ]
          if (args.no_flash) cliArgs.push("--no-flash")
          for (const event of args.required_events || []) cliArgs.push("--required-event", event)
          const result = await runPythonTool(ctx, cliArgs, Math.max(10000, (args.flash_timeout_seconds + args.reset_timeout_seconds + args.seconds) * 1000 + 20000))
          return formatResult("上板运行验证", result)
        },
      }),

      embedded_serial_capture: tool({
        description:
          "采集目标板串口输出。可在打开串口后自动复位开发板，避免漏掉启动日志。",
        args: {
          port: tool.schema.string().describe("串口路径，或使用 'auto' 自动选择。").default("auto"),
          baud: tool.schema.number().describe("波特率。").default(115200),
          seconds: tool.schema.number().describe("采集时长，单位秒。").default(5),
          max_bytes: tool.schema.number().describe("最多采集的字节数。").default(20000),
          reset_command: tool.schema.string().describe("可选复位命令，会在打开串口后执行。").default(""),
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
          return formatResult("串口采集", await runPythonTool(ctx, cliArgs, Math.max(10000, args.seconds * 1000 + 20000)))
        },
      }),
    },
  }
}

export default EmbeddedAgentPlugin
