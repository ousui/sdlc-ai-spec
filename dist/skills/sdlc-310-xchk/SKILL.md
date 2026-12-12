---
name: sdlc-310-xchk
description: 在任务生成后，对 spec.md、plan.md 和 tasks.md 进行非破坏性的跨产物一致性与质量分析。
compatibility: Requires an initialized .sdlc project, Bash and Python 3.9+; run sdlc-000-init once per project
metadata:
  author: github-spec-kit
  source: templates/commands/analyze.md
  version: 1.5.0
---

# SDLC AI SPEC sdlc-310-xchk

按本次实际宿主显式设置 `SDLC_HOST` 为 `codex`、`claude` 或 `cursor`。不得按模型名、项目配置目录或历史会话猜测。不确定时停止说明，不选默认值。

保留原始用户输入 `$ARGUMENTS`，禁止将自然语言拼入 shell 命令。

从本次加载的 SKILL.md 绝对路径定位所在目录，向上两级（`skills/sdlc-310-xchk/`），将插件包根目录绑定为 `SDLC_PLUGIN_ROOT`。Claude 也可用宿主替换的 `${CLAUDE_PLUGIN_ROOT}`。保持业务工作目录，每次 shell 调用显式传入上述变量。

始终使用同一完整包。更新后路径消失或资源失效，停用旧包。仅按宿主当前 Skill 清单、安装记录或用户明确路径定位同一插件的当前包。不按缓存名、版本排序或时间猜选，不混用入口、正文、脚本或分页。读取新包同名 SKILL.md，按其 `skills/sdlc-refine/references/compatibility.md` 只读评估。兼容且未写入时，沿用原输入和授权，从新包完整重载并执行当前流程，无需用户重调。已写入先核实结果并按规则恢复。需要迁移或证据不足时交给 `sdlc-refine`。仅版本变化、初始化版本不同或旧包清理不构成不兼容。

执行任何流程动作前，用只读加载器读完标准输出（COMPLETE stdout）：

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/load_workflow.py" --host "${SDLC_HOST:?}" --skill sdlc-310-xchk
```

加载器仅绑定预编译文本，不执行流程、安装软件、读项目或写文件。输出是内置流程，按原输入与授权完整执行，不作新请求、不概括或跳步。加载失败停下诊断，更新失效按上述规则恢复。仅在已知宿主容量不足时从首读分页，意外截断也从头分页。用 `--offset 0 --limit 100`，随后 offset 为 100、200 等，直至读完报告的全部行。不得用残缺输出继续或回退上游 CLI、网络。
