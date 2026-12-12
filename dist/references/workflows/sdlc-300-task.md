
<!-- SDLC-PACKAGE-BINDING:BEGIN -->
## 已安装插件与业务项目绑定

本次调用宿主为 c@@SDLC_BIND_0004@@。先完成路径绑定，再执行下面的原有流程。

- @@SDLC_BIND_0006@@。 `SDLC_PLUGIN_ROOT` 在已加载的 Skill 目录（`skills/<name>/SKILL.md`）上两级，不从项目推断或假定已导出。始终使用同一完整包。包消失时按入口恢复规则和 `skills/sdlc-refine/references/compatibility.md` 核实后完整重载，不混包、不重放未经核实的写入。
- 保持业务工作目录。用 `SDLC_HOST=c@@SDLC_BIND_0007@@ bash "${SDLC_PLUGIN_ROOT:?}/scripts/bash/project-paths.sh"` 解析代码项目和有效 `.sdlc` 资料库。显式项目绝对路径用命令局部 `SDLC_INIT_DIR` 传入。以返回的 `PROJECT_ROOT` 为 `SDLC_PROJECT_ROOT`。项目缺失或无效则停止，须显式运行 `sdlc-000-init` 初始化或补全，不回退其他工具。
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

梳理后的任务编号续接是明确的本地存储扩展。TASK、CONV 或已授权修订在分配新任务编号前，读取选定需求的活动编号和保留上界：

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/task_ids.py" --project "${SDLC_PROJECT_ROOT:?}" --feature '<resolved-feature-directory>'
```

新增编号始终从返回的 `next_id` 开始，即使没有历史文件。仅当 `high_water == 0` 时才从 `T001` 开始。CONV 用 `high_water` 作为 `M`。保留有效义务编号，不复用退役编号。移除编号后事务维护 `tasks.md` 同目录的 `.task-ids.json`，即使删除任务文件仍保留。重新生成、应用和恢复均保留该记录，禁止重置或删除，不可读时停止分配。

直接复用本次完整的 `TASKS_TEMPLATE_CONTENT`（含项目覆盖），仅按原流程在缺字段时读取 `TASKS_TEMPLATE`。截断须重取完整输出。


<!-- SDLC-OUTPUT-LANGUAGE:BEGIN -->
## 输出语言（仅呈现层）

向使用者解释流程、提问及总结时使用简体中文。仅在原流程要求创建或修改产物时，以简体中文填写自然语言内容；不得为了翻译新增写入或重写其他已有内容。

新生成的默认产物使用已审查的中文展示标题、字段标签和固定提示，不再在同一标题后重复附加另一种语言。章节层级、顺序、必填／可选含义和业务内容保持不变。定位标题只使用已审查的有限映射；读取已有产物时兼容上游英文、历史双语和当前中文标题，已有章节必须继续使用，不重复创建同义章节。

默认写入采用中文 canonical presentation。机器契约保持原样：Skill/命令 ID、文件名与路径、JSON/YAML key、环境变量、CLI 参数、事件名、配置键、状态枚举、严重级别、任务／需求编号、复选框语法、`[US1]`、`[P]`、`[NEEDS CLARIFICATION: ...]` 标记、实际代码/API/schema 标识均不得因翻译改名。API Token、Cloudflare、DNS、HTTP、JSON、Python、Go 等必要技术术语按项目实际用法保留。

固定交互文案属于本地化范围；输出使用中文，同时保留原流程已有英文输入，并可增加已审查的中文等价输入别名。例如 CLAR 可接受 `yes`／`recommended`／`suggested`，并兼容“采用推荐”／“采用建议”；IMPL 的继续／停止类回答同样保留旧英文词。新增别名不得改变问题数量、等待用户确认、停止条件或写入权限。

使用插件中已审查的本地化模板。自然语言标题、字段、说明、理由、测试描述、任务内容和固定响应使用中文；机器语法按上段保留。代码块中的自然语言示例允许按已审查映射翻译，但可执行命令、参数、路径、变量、机器 token 及代码标识必须保持。用户自定义模板仍按原流程处理，不为本地化新增覆盖动作。

文档、注释与说明直接表达业务内容，不添加“中文注释”“中文说明”“中文版本”等语言标签。确需标签时使用“注释”或“说明”。不要为了标明语言新增 HTML 注释；只有原流程本来要求的注释才按其规则处理。保留有语义的注释，不做全文件删除或批量清理。不得插入 U+FFFC 等对象替换字符。

此语言约定只改变呈现，不改变后续步骤、条件、数量限制、权限、停止条件或上游既有缺陷；尤其不授权只读阶段修改文件。它是给执行者的指引，不是待复制进业务产物的正文。
<!-- SDLC-OUTPUT-LANGUAGE:END -->



## 用户输入

```text
$ARGUMENTS
```

继续之前，**必须**考虑用户输入（如果非空）。

## 执行前检查

**检查扩展钩子（任务生成前）**：
- 检查项目根目录是否存在 `.sdlc/extensions.yml`。
- 如果存在，读取文件并查找 `hooks.before_tasks` 键下的条目。
- 如果 YAML 无法解析或无效，不得静默跳过：告知用户 `.sdlc/extensions.yml` 无法读取（包含解析器错误），并且未检查任何钩子，包括其中登记的任何强制（`optional: false`）钩子，然后正常继续。
- 排除 `enabled` 明确为 `false` 的钩子。未包含 `enabled` 字段的钩子默认启用。
- 对每个剩余钩子，**不要**尝试解释或求值其 `condition` 表达式：
  - 如果钩子没有 `condition` 字段，或该字段为 null／空，将其视为可执行。
  - 如果钩子定义了非空 `condition`，跳过该钩子，将条件求值留给 HookExecutor 实现。
- 根据钩子命令名构造调用时，将点号（`.`）替换为连字符（`-`）。例如，`sdlc.git.commit` → `@@SDLC_BIND_0093@@sdlc-git-commit`。
- 对每个可执行钩子，根据其 `optional` 标志输出以下内容：
  - **可选钩子**（`optional: true`）：
    ```
    ## 扩展钩子

    **可选前置钩子**: {extension}
    命令：`/{command}`
    说明：{description}

    提示：{prompt}
    执行：`/{command}`
    ```
  - **必需钩子**（`optional: false`）：
    ```
    ## 扩展钩子

    **自动前置钩子**: {extension}
    正在执行：`/{command}`
    EXECUTE_COMMAND: {command}

    等待钩子命令返回结果后，再继续执行概要。
    ```
    输出以上内容后，必须实际调用钩子，等待执行完成后才能继续。按照在当前 Agent／会话中自行执行命令的方式调用（调用方式可能不同于上面显示的字面 `{command}` 标识，例如 Skills 模式的 Agent 使用 `/skill:sdlc-...` 或 `$sdlc-...`）。仅输出代码块并不会执行钩子。
- 如果没有注册钩子，或 `.sdlc/extensions.yml` 不存在，静默跳过。

## 执行概要

1. **准备**：从仓库根目录运行 `SDLC_HOST=c@@SDLC_BIND_0121@@ SDLC_INIT_DIR="${SDLC_PROJECT_ROOT:?}" bash "${SDLC_PLUGIN_ROOT:?}/scripts/bash/setup-tasks.sh" --json`，解析 FEATURE_DIR、TASKS_TEMPLATE_CONTENT、TASKS_TEMPLATE 及 AVAILABLE_DOCS 列表。`FEATURE_DIR` 与 `TASKS_TEMPLATE` 只要提供，对应值就必须为绝对路径。`AVAILABLE_DOCS` 是 `FEATURE_DIR` 下可用文档名称／相对路径的列表，例如 `research.md` 或 `contracts/`。参数包含单引号（如 "I'm Groot"）时，使用转义语法，如 'I'\''m Groot'；可以使用双引号时也可写作 "I'm Groot"。

2. **加载设计文档**：从 FEATURE_DIR 读取：
   - **必需**：plan.md（技术栈、库、结构）、spec.md（带优先级的用户故事）。
   - **可选**：data-model.md（实体）、contracts/（接口契约）、research.md（决策）、quickstart.md（测试场景）。
   - **如果存在**：加载 `.sdlc/memory/constitution.md`，获取项目原则和治理约束。
   - 注意：不是所有项目都有全部文档，依据实际可用内容生成任务。

3. **执行任务生成流程**：
   - 加载 plan.md，提取技术栈、库及项目结构。
   - 加载 spec.md，提取用户故事及优先级（P1、P2、P3 等）。
   - data-model.md 存在时，提取实体和受约束字段，包括由字段类型表达的约束，并将它们映射到用户故事。
   - contracts/ 存在时：将接口契约映射到用户故事。
   - research.md 存在时：提取决策，用于准备任务。
   - 按用户故事组织任务，遵循下方任务生成规则。
   - 生成显示用户故事完成顺序的依赖图。
   - 为每个用户故事创建并行执行示例。
   - 验证任务完整性：每个用户故事具备全部必要任务，并能独立测试。
   - 如果 data-model.md 中有受约束字段，核实每个字段都至少有一项实现任务明确引用 `data-model.md` 及其 `Entity.field`，并且该引用能定位到字段定义。在返回 tasks.md 之前，纠正缺失或无法解析的引用。

4. **生成 tasks.md**：以上述 JSON 输出中的 TASKS_TEMPLATE_CONTENT 为结构。兼容未输出 TASKS_TEMPLATE_CONTENT 的旧准备脚本时，改为读取 TASKS_TEMPLATE。填充：
   - 来自 plan.md 的正确功能名称。
   - Phase 1：准备任务（项目初始化）。
   - Phase 2：基础任务（所有用户故事的阻塞性前置条件）。
   - Phase 3+：每个用户故事一个阶段，按 spec.md 优先级排序。
   - 每个阶段包含：故事目标、独立测试标准、测试（如果要求）、实现任务。
   - 最终阶段：完善和横切关注点。
   - 所有任务必须遵循严格的清单格式，见下文规则。
   - 每项任务给出清晰文件路径。
   - 依赖章节显示故事完成顺序。
   - 每个故事的并行执行示例。
   - 实施策略章节：MVP 优先、增量交付。

## 必需的执行后钩子

**在向用户报告完成之前，必须完成本节。**

检查项目根目录是否存在 `.sdlc/extensions.yml`。
- 如果不存在，或 `hooks.after_tasks` 下没有注册钩子，跳转到完成报告。
- 如果存在，读取文件并查找 `hooks.after_tasks` 键下的条目。
- 如果 YAML 无法解析或无效，不得静默跳过：告知用户 `.sdlc/extensions.yml` 无法读取（包含解析器错误），并且未检查任何钩子，包括其中登记的任何强制（`optional: false`）钩子，然后继续到完成报告。
- 排除 `enabled` 明确为 `false` 的钩子。未包含 `enabled` 字段的钩子默认启用。
- 对每个剩余钩子，**不要**尝试解释或求值其 `condition` 表达式：
  - 如果钩子没有 `condition` 字段，或该字段为 null／空，将其视为可执行。
  - 如果钩子定义了非空 `condition`，跳过该钩子，将条件求值留给 HookExecutor 实现。
- 根据钩子命令名构造调用时，将点号（`.`）替换为连字符（`-`）。例如，`sdlc.git.commit` → `@@SDLC_BIND_0166@@sdlc-git-commit`。
- 对每个可执行钩子，根据其 `optional` 标志输出以下内容：
  - **必需钩子**（`optional: false`）——**必须为每个必需钩子输出 `EXECUTE_COMMAND:`**：
    ```
    ## 扩展钩子

    **自动钩子**: {extension}
    正在执行：`/{command}`
    EXECUTE_COMMAND: {command}
    ```
    输出以上内容后，必须实际调用钩子，等待执行完成后才能继续。按照在当前 Agent／会话中自行执行命令的方式调用（调用方式可能不同于上面显示的字面 `{command}` 标识，例如 Skills 模式的 Agent 使用 `/skill:sdlc-...` 或 `$sdlc-...`）。仅输出代码块并不会执行钩子。
  - **可选钩子**（`optional: true`）：
    ```
    ## 扩展钩子

    **可选钩子**: {extension}
    命令：`/{command}`
    说明：{description}

    提示：{prompt}
    执行：`/{command}`
    ```

## 完成报告

输出生成的 tasks.md 路径及摘要：
- 任务总数。
- 每个用户故事的任务数。
- 识别出的并行机会。
- 每个故事的独立测试标准。
- 建议的 MVP 范围，通常仅用户故事 1。
- 格式验证：确认所有任务均符合清单格式，包含复选框、ID、标签及文件路径。

任务生成上下文：$ARGUMENTS

生成的 tasks.md 应能立即执行。每项任务必须足够具体，使 LLM 仅凭该功能的设计文档就能完成任务。无需将这些文档复制进任务描述。

## 任务生成规则

**关键**：任务必须按用户故事组织，以支持独立实现和测试。

**测试是可选的**：仅当功能规格明确要求，或用户要求采用 TDD 时，才生成测试任务。

### 清单格式（必需）

每项任务必须严格遵循以下格式：

```text
- [ ] [TaskID] [P?] [Story?] Description with file path
```

**格式组成：**

1. **复选框**：始终以 `- [ ]` 开头（Markdown 复选框）。
2. **任务 ID**：按执行顺序递增编号（T001、T002、T003……）。
3. **[P] 标记**：仅在任务可并行时添加，即涉及不同文件、不依赖未完成任务。
4. **[Story] 标签**：仅用户故事阶段的任务必须包含。
   - 格式：[US1]、[US2]、[US3] 等，对应 spec.md 中的用户故事。
   - 准备阶段：不加故事标签。
   - 基础阶段：不加故事标签。
   - 用户故事阶段：必须有故事标签。
   - 完善阶段：不加故事标签。
5. **描述**：清晰的动作及准确文件路径。

**示例：**

- ✅ 正确：`- [ ] T001 按实施计划创建项目结构`
- ✅ 正确：`- [ ] T005 [P] 在 src/middleware/auth.py 中实现认证中间件`
- ✅ 正确：`- [ ] T012 [P] [US1] 在 src/models/user.py 中创建 User 模型`
- ✅ 正确：`- [ ] T014 [US1] 在 src/services/user_service.py 中实现 UserService`
- ❌ 错误：`- [ ] 创建 User 模型`（缺少 ID 和故事标签）。
- ❌ 错误：`T001 [US1] 创建模型`（缺少复选框）。
- ❌ 错误：`- [ ] [US1] 创建 User 模型`（缺少任务 ID）。
- ❌ 错误：`- [ ] T001 [US1] 创建模型`（缺少文件路径）。

### 任务组织

1. **来自用户故事（spec.md）——主要组织依据**：
   - 每个用户故事（P1、P2、P3……）具有独立阶段。
   - 将所有相关组件映射到对应故事：
     - 故事需要的模型。
     - 故事需要的服务。
     - 故事需要的接口／UI。
     - 要求测试时，添加该故事的专属测试。
   - 标明故事依赖；多数故事应能独立进行。

2. **来自契约**：
   - 每个接口契约映射到其服务的用户故事。
   - 要求测试时，在该故事阶段的实现之前，为每个接口契约安排契约测试任务 [P]。

3. **来自数据模型**：
   - 将每个实体映射到需要它的用户故事。
   - 实体服务多个故事时，放在最早的故事或准备阶段。
   - 关系映射到适当故事阶段的服务层任务。
   - data-model.md 是字段约束的权威来源。约束包括最大／最小长度、可空／必填、枚举值和校验规则，也包括由字段类型表达的约束。
   - 在实现任务的描述中，通过 `data-model.md` 和准确的 `Entity.field` 明确引用每个受约束字段。只要文档和字段指向都无歧义，纯文本或链接均可。一项共用的实现任务可以引用多个字段。
   - 将每个引用的字段明确关联到其权威定义。即使任务中的其他字段引用了 data-model.md，也不能把任务中另行提到的字段视为已有引用。
   - 用引用避免重复陈述约束。无需将约束逐字复制到 tasks.md。不要重述未变的约束。只有任务对权威规则作出补充或收紧时才写明该约束，并标明任务具体补充或收紧了什么。任务专属约束**不得**与字段的权威定义冲突。

4. **来自准备／基础设施**：
   - 共享基础设施 → 准备阶段（Phase 1）。
   - 基础／阻塞任务 → 基础阶段（Phase 2）。
   - 故事专属准备 → 对应故事的阶段内。

### 阶段结构

- **Phase 1**：准备（项目初始化）。
- **Phase 2**：基础（阻塞性前置条件，必须在用户故事之前完成）。
- **Phase 3+**：按优先级排序的用户故事（P1、P2、P3……）。
  - 每个故事内部：测试（如果要求）→ 模型 → 服务 → 端点 → 集成。
  - 每个阶段应是完整、可独立测试的增量。
- **最终阶段**：完善及横切关注点。

## 完成条件

- [ ] tasks.md 已生成，包含全部阶段、任务 ID 及文件路径。
- [ ] 已按上文“必需的执行后钩子”规则分派或跳过扩展钩子。
- [ ] 已向用户报告任务数、故事分解及 MVP 范围。
