
<!-- SDLC-PACKAGE-BINDING:BEGIN -->
## 已安装插件与业务项目绑定

本次调用宿主为 @HOST@。先完成路径绑定，再执行下面的原有流程。

- @ROOT_DETAIL@ `SDLC_PLUGIN_ROOT` 在已加载的 Skill 目录（`skills/<name>/SKILL.md`）上两级，不从项目推断或假定已导出。始终使用同一完整包。包消失时按入口恢复规则和 `skills/sdlc-refine/references/compatibility.md` 核实后完整重载，不混包、不重放未经核实的写入。
- 保持业务工作目录。用 `SDLC_HOST=@HOST@ bash "${SDLC_PLUGIN_ROOT:?}/scripts/bash/project-paths.sh"` 解析代码项目和有效 `.sdlc` 资料库。显式项目绝对路径用命令局部 `SDLC_INIT_DIR` 传入。以返回的 `PROJECT_ROOT` 为 `SDLC_PROJECT_ROOT`。项目缺失或无效则停止，须显式运行 `sdlc-000-init` 初始化或补全，不回退其他工具。
- shell 状态未必保留，每次显式传入所用变量的绝对值。`${VAR:?}` 在未解析时失败。非 shell 工具用实际绝对路径，禁传 `${VAR}` 字面量或切换到插件目录修复定位。
- 创建或更新需求文件前，以命令局部 `SDLC_INIT_DIR` 调用只读 `project-paths.sh --feature <resolved-feature-directory>`，检查显式路径和符号链接不指向插件。该脚本不初始化。项目状态、当前需求和宪法禁写入插件。
- 仅支持核心 profile（无 Preset、Extension 或事件）。不得安装或调用扩展、上游 CLI。项目存在 `.sdlc/extensions.yml`、已安装预设或扩展状态时，停止并说明不支持。保留条件钩子只为上游等价，不授权启用。
- `$ARGUMENTS` 为本次用户输入。宿主未替换时从当前对话取本次输入，禁用占位符作需求描述。
<!-- SDLC-PACKAGE-BINDING:END -->

## 工作区存储扩展

代码项目为 `SDLC_PROJECT_ROOT`。解析器另返回 `SDLC_DIR`、`AUTHORITY_DIR`、`FEATURE_JSON`、`mode` 和 `can_collect`。优先使用独立本地 `.sdlc`，无本地时正常读写权威库。只有 main（主工作区，与分支名无关）可归拢副本。不得指定权威库绕过本地资料或无效选择。

main 登记不可用时，有效独立本地工作可继续。`AUTHORITY_DIR` 和 `authority_exists` 为 null，原因见 `authority_error`。禁猜权威路径。导入权威资料、无法核实的外部需求目标或本地别名仍须停止。

`.sdlc/` 相对于 `SDLC_DIR`，`.sdlc/feature.json` 指 `FEATURE_JSON`。代码、实施、测试等非资料路径相对于 `SDLC_PROJECT_ROOT`。显式需求用 `project-paths.sh --feature` 返回的 `FEATURE_DIR`。有效库有 `memory/long-term.md` 则读取作上下文，不覆盖宪法或用户指令。禁止复制其他工作区的当前选择。

显式需求优先。仅解析资料库、建需求或编辑指定文件时，不要求未使用的旧选择有效。需要选择记录时只用本工作区记录，不回退其他库。沿用持久化和只读规则。显式 `.` 或 `./` 指代码项目目录，仍校验路径。本地与权威资料根不得重叠。

沿用原流程授权和外部需求路径检查。有本地副本时不得将外部需求指向权威库。只读阶段不准备、应用或恢复编辑。`tasks.md` 只计活动任务，禁从快照恢复废弃内容或将保留编号视为缺口或完成证据。

<!-- SDLC-BINDING edit -->
模型编写有效库内的文件时，在编辑文档前准备候选：

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/store_changes.py" prepare --project "${SDLC_PROJECT_ROOT:?}" --kind edit --path '<store-relative-file>'
```

本次涉及多个文件时重复传入 `--path`。只编辑返回的 `proposal.json`：每个已准备文件使用 `{"action":"replace","text":"complete candidate text"}`、`{"action":"skip"}`，或对已明确授权废弃的文档使用 `{"action":"delete"}`。删除移除普通文档，不删除控制文件或末级软链接；空文本替换仍会保留文件。把活动引用纳入同一项已审查变更。导入和归拢不因来源缺文件推导删除。随后通过程序发布：

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/store_changes.py" apply --project "${SDLC_PROJECT_ROOT:?}" --transaction '<returned-transaction-directory>'
```

编辑只监视目标文件、相关任务编号记录、`init-options.json` 和本工作区的 `FEATURE_JSON`。导入和归拢仍检查来源与目标。

包内写入共用资料库锁。未决事项或输入变化阻止发布，复核后重新准备。应用中断先诊断，再按需用 `recover` 恢复。不得删除其他操作的锁或覆盖后续编辑。

INIT 或准备过程停止后若遗留锁，以选定项目使用 `sdlc_store.py recover-lock --project`。它只释放已记录进程不再运行的锁；中断的资料应用仍须使用 `store_changes.py recover`。归属信息不完整或进程仍存活时停止恢复。

<!-- SDLC-BINDING allocate -->
梳理后的任务编号续接是明确的本地存储扩展。TASK、CONV 或已授权修订在分配新任务编号前，读取选定需求的活动编号和保留上界：

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/task_ids.py" --project "${SDLC_PROJECT_ROOT:?}" --feature '<resolved-feature-directory>'
```

新增编号始终从返回的 `next_id` 开始，即使没有历史文件。仅当 `high_water == 0` 时才从 `T001` 开始。CONV 用 `high_water` 作为 `M`。保留有效义务编号，不复用退役编号。移除编号后事务维护 `tasks.md` 同目录的 `.task-ids.json`，即使删除任务文件仍保留。重新生成、应用和恢复均保留该记录，禁止重置或删除，不可读时停止分配。

<!-- SDLC-BINDING tasks -->
直接复用本次完整的 `TASKS_TEMPLATE_CONTENT`（含项目覆盖），仅按原流程在缺字段时读取 `TASKS_TEMPLATE`。截断须重取完整输出。

<!-- SDLC-BINDING proposal -->
仅对新准备的 `specs/<feature>/tasks.md` 单文件编辑，可在 `prepare` 后用下列工具生成完整候选。标准输入传 JSON，`sha256` 取自审阅的原始字节，禁止补取新摘要。复核后仍走原 `apply`。格式不适用时按原流程审查完整候选，出错或漂移先停下核对。

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/task_proposal.py" --project "${SDLC_PROJECT_ROOT:?}" --transaction '<returned-transaction-directory>'
```

<!-- SDLC-BINDING implement -->
只在原勾选步骤对已验证完成的活动任务传 `{"sha256":"...","mark":["T001"]}`。

到清单检查步骤可只读全量统计。`rows` 逐行给出文件名、总数、已勾和未勾数。保留原表格、询问、等待、停止及继续条件。异常、歧义或输出不完整时按原流程全量核查，禁止以 STATUS 替代或默认通过。

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/checklist_counts.py" --project "${SDLC_PROJECT_ROOT:?}" --feature '<resolved-feature-directory>'
```

<!-- SDLC-BINDING converge -->
先输出发现摘要。有可执行缺口才传 `{"sha256":"...","append":"..."}`，追加内容含分隔换行和一个完整新收敛章节。零缺口不准备、不写入。

同轮同文件同版本的重叠代码可合并读取（行号从 1 开始，含两端）。保留路径、摘要、原行号、各义务对应证据和零命中记录。已知摘要用 `--sha256` 固定。失败、截断或版本变化按原流程重查，不复用旧内容。

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/code_ranges.py" --project "${SDLC_PROJECT_ROOT:?}" --path '<project-relative-code-file>' 1-60 21-80
```
