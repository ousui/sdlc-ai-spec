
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

仅对新准备的 `specs/<feature>/tasks.md` 单文件编辑，可在 `prepare` 后用下列工具生成完整候选。标准输入传 JSON，`sha256` 取自审阅的原始字节，禁止补取新摘要。复核后仍走原 `apply`。格式不适用时按原流程审查完整候选，出错或漂移先停下核对。

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/task_proposal.py" --project "${SDLC_PROJECT_ROOT:?}" --transaction '<returned-transaction-directory>'
```

只在原勾选步骤对已验证完成的活动任务传 `{"sha256":"...","mark":["T001"]}`。

到清单检查步骤可只读全量统计。`rows` 逐行给出文件名、总数、已勾和未勾数。保留原表格、询问、等待、停止及继续条件。异常、歧义或输出不完整时按原流程全量核查，禁止以 STATUS 替代或默认通过。

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/checklist_counts.py" --project "${SDLC_PROJECT_ROOT:?}" --feature '<resolved-feature-directory>'
```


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

**检查扩展钩子（实施前）**：
- 检查项目根目录是否存在 `.sdlc/extensions.yml`。
- 如果存在，读取文件并查找 `hooks.before_implement` 键下的条目。
- 如果 YAML 无法解析或无效，不得静默跳过：告知用户 `.sdlc/extensions.yml` 无法读取（包含解析器错误），并且未检查任何钩子，包括其中登记的任何强制（`optional: false`）钩子，然后正常继续。
- 排除 `enabled` 明确为 `false` 的钩子。未包含 `enabled` 字段的钩子默认启用。
- 对每个剩余钩子，**不要**尝试解释或求值其 `condition` 表达式：
  - 如果钩子没有 `condition` 字段，或该字段为 null／空，将其视为可执行。
  - 如果钩子定义了非空 `condition`，跳过该钩子，将条件求值留给 HookExecutor 实现。
- 根据钩子命令名构造调用时，将点号（`.`）替换为连字符（`-`）。例如，`sdlc.git.commit` → `@@SDLC_BIND_0097@@sdlc-git-commit`。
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

1. 从仓库根目录运行 `SDLC_HOST=c@@SDLC_BIND_0125@@ SDLC_INIT_DIR="${SDLC_PROJECT_ROOT:?}" bash "${SDLC_PLUGIN_ROOT:?}/scripts/bash/check-prerequisites.sh" --json --require-tasks --include-tasks`，解析 FEATURE_DIR 和 AVAILABLE_DOCS 列表。所有路径必须是绝对路径。参数包含单引号（如 "I'm Groot"）时，使用转义语法，如 'I'\''m Groot'；可以使用双引号时也可写作 "I'm Groot"。

2. **检查核对清单状态**（FEATURE_DIR/checklists/ 存在时）：
   - 把清单标记作为只读门禁：扫描复选框状态、报告状态，必要时询问是否继续；不得修改清单文件或标记。
   - `checklists/requirements.md` 是由 `@@SDLC_BIND_0129@@sdlc-210-huma` 生成的自定义清单，是由评审者负责的需求质量评审产物。
   - 自定义清单中的 `[x]` 表示评审者判定需求质量条件已满足；**不**表示实现工作完成。
   - 扫描 checklists/ 中的全部清单文件。
   - 对每份清单统计：
     - 条目总数：匹配 `- [ ]`、`- [X]` 或 `- [x]` 的全部行。
     - 已勾选数：匹配 `- [X]` 或 `- [x]` 的行。
     - 未勾选数：匹配 `- [ ]` 的行。
   - 创建状态表：

     ```text
     | 清单 | 总数 | 已勾选 | 未勾选 | 状态 |
     |-----------|-------|---------|-----------|--------|
     | ux.md     | 12    | 12      | 0         | ✓ PASS |
     | test.md   | 8     | 5       | 3         | ✗ FAIL |
     | security.md | 6   | 6       | 0         | ✓ PASS |
     ```

   - 计算总体状态：
     - **PASS**：所有清单未勾选数均为 0。
     - **FAIL**：一份或多份清单还有未勾选条目。

   - **任一清单存在未勾选条目时**：
     - 展示包含未勾选数的表格。
     - **停止**并询问：“部分清单还有未勾选项，是否仍然继续实施？（回复‘继续’或‘停止’；兼容 yes/no）”
     - 等待用户回答后再继续。
     - 用户回答 no、wait、stop 或“停止／等待”时，停止执行。
     - 用户回答 yes、proceed、continue 或“继续”时，继续第 3 步。

   - **所有清单均已勾选时**：
     - 展示全部通过的表格。
     - 自动继续第 3 步。

3. 加载并分析实施上下文：
   - **必需**：读取 tasks.md，获取完整任务列表和执行计划。
   - **必需**：读取 plan.md，获取技术栈、架构和文件结构。
   - **若存在**：读取 data-model.md，获取实体和关系。
   - **若存在**：读取 contracts/，获取 API 规格和测试要求。
   - **若存在**：读取 research.md，获取技术决策和约束。
   - **若存在**：读取 .sdlc/memory/constitution.md，获取治理约束。
   - **若存在**：读取 quickstart.md，获取集成场景。

4. **项目准备验证**：
   - **必需**：根据项目实际设置，创建或验证忽略文件。

   **检测与创建逻辑：**
   - 检查以下命令是否成功，以判断仓库是否为 Git 仓库；如果是，创建或验证 .gitignore：

     ```sh
     git rev-parse --git-dir 2>/dev/null
     ```

   - 存在 Dockerfile* 或 plan.md 提到 Docker → 创建／验证 .dockerignore。
   - 存在 .eslintrc* → 创建／验证 .eslintignore。
   - 存在 eslint.config.* → 确保配置中的 `ignores` 条目覆盖必要模式。
   - 存在 .prettierrc* → 创建／验证 .prettierignore。
   - 存在 .npmrc 或 package.json → 在需要发布时创建／验证 .npmignore。
   - 存在 Terraform 文件（*.tf）→ 创建／验证 .terraformignore。
   - 存在 Helm charts，需要 .helmignore → 创建／验证 .helmignore。

   **忽略文件已存在时**：检查必要模式，仅追加缺失的关键模式。
   **忽略文件缺失时**：按照已检测技术，创建包含完整模式集合的文件。

   **按技术分类的常见模式**（来自 plan.md 技术栈）：
   - **Node.js/JavaScript/TypeScript**: `node_modules/`, `dist/`, `build/`, `*.log`, `.env*`
   - **Python**: `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `dist/`, `*.egg-info/`
   - **Java**: `target/`, `*.class`, `*.jar`, `.gradle/`, `build/`
   - **C#/.NET**: `bin/`, `obj/`, `*.user`, `*.suo`, `packages/`
   - **Go**: `*.exe`, `*.test`, `vendor/`, `*.out`
   - **Ruby**: `.bundle/`, `log/`, `tmp/`, `*.gem`, `vendor/bundle/`
   - **PHP**: `vendor/`, `*.log`, `*.cache`, `*.env`
   - **Rust**: `target/`, `debug/`, `release/`, `*.rs.bk`, `*.rlib`, `*.prof*`, `.idea/`, `*.log`, `.env*`
   - **Kotlin**: `build/`, `out/`, `.gradle/`, `.idea/`, `*.class`, `*.jar`, `*.iml`, `*.log`, `.env*`
   - **C++**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.so`, `*.a`, `*.exe`, `*.dll`, `.idea/`, `*.log`, `.env*`
   - **C**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.a`, `*.so`, `*.exe`, `*.dll`, `autom4te.cache/`, `config.status`, `config.log`, `.idea/`, `*.log`, `.env*`
   - **Swift**: `.build/`, `DerivedData/`, `*.swiftpm/`, `Packages/`
   - **R**: `.Rproj.user/`, `.Rhistory`, `.RData`, `.Ruserdata`, `*.Rproj`, `packrat/`, `renv/`
   - **通用**: `.DS_Store`, `Thumbs.db`, `*.tmp`, `*.swp`, `.vscode/`, `.idea/`

   **工具专用模式**：
   - **Docker**: `node_modules/`, `.git/`, `Dockerfile*`, `.dockerignore`, `*.log*`, `.env*`, `coverage/`
   - **ESLint**: `node_modules/`, `dist/`, `build/`, `coverage/`, `*.min.js`
   - **Prettier**: `node_modules/`, `dist/`, `build/`, `coverage/`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
   - **Terraform**: `.terraform/`, `*.tfstate*`, `*.tfvars`, `.terraform.lock.hcl`
   - **Kubernetes/k8s**: `*.secret.yaml`, `secrets/`, `.kube/`, `kubeconfig*`, `*.key`, `*.crt`


5. 解析 tasks.md 结构并提取：
   - **任务阶段**：准备、测试、核心、集成、完善。
   - **任务依赖**：串行与并行执行规则。
   - **任务细节**：ID、描述、文件路径、并行标记 [P]。
   - **执行流程**：顺序与依赖要求。

6. 按任务计划实施：
   - **逐阶段执行**：完成当前阶段后才进入下一阶段。
   - **遵守依赖**：串行任务按顺序执行，并行任务 [P] 可以一起执行。
   - **遵循 TDD**：先执行测试任务，再执行对应的实现任务。
   - **按文件协调**：影响同一文件的任务必须串行。
   - **验证检查点**：继续前验证每阶段是否完成。

7. 实施执行规则：
   - **先准备**：初始化项目结构、依赖与配置。
   - **测试先于代码**：如果需要为契约、实体和集成场景编写测试。
   - **核心开发**：实现模型、服务、CLI 命令、端点。
   - **集成工作**：数据库连接、中间件、日志、外部服务。
   - **完善与验证**：单元测试、性能优化、文档。

8. 进度跟踪与错误处理：
   - 每完成一项任务就报告进度。
   - 任何非并行任务失败时，停止执行。
   - 对并行任务 [P]，继续成功的任务并报告失败项。
   - 提供清晰、带上下文的错误信息，方便调试。
   - 无法继续实施时，建议后续步骤。
   - **重要**：完成的任务必须在任务文件中标记为 [X]。

9. 完成验证：
   - 确认全部必需任务已完成。
   - 检查已实现功能与原规格一致。
   - 确认测试通过，覆盖满足要求。
   - 确认实现遵循技术方案。

注意：本命令假定 tasks.md 已包含完整任务分解。任务缺失或不完整时，建议先运行 `@@SDLC_BIND_0249@@sdlc-300-task` 重新生成任务列表。

## 必需的执行后钩子

**在向用户报告完成之前，必须完成本节。**

检查项目根目录是否存在 `.sdlc/extensions.yml`。
- 如果不存在，或 `hooks.after_implement` 下没有注册钩子，跳转到完成报告。
- 如果存在，读取文件并查找 `hooks.after_implement` 键下的条目。
- 如果 YAML 无法解析或无效，不得静默跳过：告知用户 `.sdlc/extensions.yml` 无法读取（包含解析器错误），并且未检查任何钩子，包括其中登记的任何强制（`optional: false`）钩子，然后继续到完成报告。
- 排除 `enabled` 明确为 `false` 的钩子。未包含 `enabled` 字段的钩子默认启用。
- 对每个剩余钩子，**不要**尝试解释或求值其 `condition` 表达式：
  - 如果钩子没有 `condition` 字段，或该字段为 null／空，将其视为可执行。
  - 如果钩子定义了非空 `condition`，跳过该钩子，将条件求值留给 HookExecutor 实现。
- 根据钩子命令名构造调用时，将点号（`.`）替换为连字符（`-`）。例如，`sdlc.git.commit` → `@@SDLC_BIND_0263@@sdlc-git-commit`。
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

报告最终状态及已完成工作的摘要。

## 完成条件

- [ ] tasks.md 的全部任务已完成并标记为 `[X]`。
- [ ] 已根据规格、方案和测试覆盖验证实现。
- [ ] 已按上文“必需的执行后钩子”规则分派或跳过扩展钩子。
- [ ] 已向用户报告完成，包含工作摘要。
