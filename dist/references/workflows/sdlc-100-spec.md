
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

**检查扩展钩子（规格编写前）**：
- 检查项目根目录是否存在 `.sdlc/extensions.yml`。
- 如果存在，读取文件并查找 `hooks.before_specify` 键下的条目。
- 如果 YAML 无法解析或无效，不得静默跳过：告知用户 `.sdlc/extensions.yml` 无法读取（包含解析器错误），并且未检查任何钩子，包括其中登记的任何强制（`optional: false`）钩子，然后正常继续。
- 排除 `enabled` 明确为 `false` 的钩子。未包含 `enabled` 字段的钩子默认启用。
- 对每个剩余钩子，**不要**尝试解释或求值其 `condition` 表达式：
  - 如果钩子没有 `condition` 字段，或该字段为 null／空，将其视为可执行。
  - 如果钩子定义了非空 `condition`，跳过该钩子，将条件求值留给 HookExecutor 实现。
- 根据钩子命令名构造调用时，将点号（`.`）替换为连字符（`-`）。例如，`sdlc.git.commit` → `@@SDLC_BIND_0083@@sdlc-git-commit`。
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

触发消息中，用户在 `@@SDLC_BIND_0111@@sdlc-100-spec` 后输入的文本**就是**功能描述。即使下面出现字面 `$ARGUMENTS`，也应视为本会话中已经有该输入。除非用户提交了空命令，否则不要要求重复描述。

根据该功能描述执行：

1. 为功能**生成简洁短名称**，2–4 个词：
   - 分析功能描述，提取最有意义的关键词。
   - 用 2–4 个词概括功能核心。
   - 尽量采用动作－名词形式，例如 add-user-auth、fix-payment-bug。
   - 保留技术术语及缩写，例如 OAuth2、API、JWT。
   - 简洁，同时让人能一眼理解功能。
   - 示例：
     - “添加用户认证” → user-auth。
     - “为 API 实现 OAuth2 集成” → oauth2-api-integration。
     - “创建分析看板” → analytics-dashboard。
     - “修复支付处理超时” → fix-payment-timeout。

2. **创建分支**，可选、通过钩子进行：

   如果上述执行前检查中的 `before_specify` 钩子成功运行，它会创建／切换 Git 分支，并输出包含 `BRANCH_NAME`、`FEATURE_NUM` 的 JSON。记录这些值以便引用，但分支名称**不决定**规格目录名称。

   用户明确提供 `GIT_BRANCH_NAME` 时，原样传递给钩子，让分支脚本直接使用该值，绕过所有前缀／后缀生成。

3. **创建规格功能目录**：

   除非用户明确提供 `SDLC_FEATURE_DIRECTORY`，否则规格位于默认 `.sdlc/specs/` 目录下。

   **`SDLC_FEATURE_DIRECTORY` 解析顺序**：
   1. 用户明确提供 `SDLC_FEATURE_DIRECTORY` 时（例如通过环境变量、参数或配置），原样使用。
   2. 否则在 `.sdlc/specs/` 下自动生成：
      - 读取 `.sdlc/init-options.json` 中的 `feature_numbering`（优先），或 `branch_numbering`（已弃用，仅供迁移，未来版本将移除）。
      - 为 `"timestamp"` 时：前缀是 `YYYYMMDD-HHMMSS`，使用当前时间戳。
      - 为 `"sequential"` 或缺省时：前缀是 `NNN`，扫描 `.sdlc/specs/` 下既有目录后得到下一个可用三位数。
      - 构造目录名 `<prefix>-<short-name>`，例如 `003-user-auth` 或 `20260319-143022-user-auth`。
      - 将 `SDLC_FEATURE_DIRECTORY` 设置为 `.sdlc/specs/<directory-name>`。
      - 使用了 `branch_numbering` 且没有 `feature_numbering` 时，输出一行警告：“⚠️ init-options.json 中的 `branch_numbering` 已弃用，请重命名为 `feature_numbering`。”

   **创建目录和规格文件**：
   - 从仓库根目录运行 `SDLC_HOST=c@@SDLC_BIND_0148@@ SDLC_INIT_DIR="${SDLC_PROJECT_ROOT:?}" bash "${SDLC_PLUGIN_ROOT:?}/scripts/bash/resolve-template.sh" spec-template --json`，解析返回的 `TEMPLATE_CONTENT`，作为当前生效的 `spec-template`。共享解析器在核心模板上合成项目覆盖、预设层和扩展层，支持 `append`、`prepend` 和 `wrap` 等策略。解析失败时，停止并报告解析错误，不得只取参与合成的一层模板继续。
   - `mkdir -p SDLC_FEATURE_DIRECTORY`
   - 将 `TEMPLATE_CONTENT` 写入 `SDLC_FEATURE_DIRECTORY/spec.md`，作为起点。不得改为从磁盘复制模板文件。预设参与合成 `spec-template` 时，任何单个文件都不包含完整模板。
   - 把 `SPEC_FILE` 设置为 `SDLC_FEATURE_DIRECTORY/spec.md`。
   - 将解析后的路径持久化到 `.sdlc/feature.json`：
     ```json
     {
       "feature_directory": "<resolved feature dir>"
     }
     ```
     写入实际解析的目录路径，例如 `.sdlc/specs/003-user-auth`，而不是字面字符串 `SDLC_FEATURE_DIRECTORY`。
     这样后续命令（`@@SDLC_BIND_0159@@sdlc-300-task` 等）无需依赖 Git 分支命名惯例即可定位功能目录。

   **重要**：
   - 每次 `@@SDLC_BIND_0162@@sdlc-100-spec` 调用只能创建一个功能。
   - 规格目录名称与 Git 分支名称互相独立；可以相同，但由用户选择。
   - 规格目录和文件始终由本命令创建，绝不由钩子创建。

4. 使用 `TEMPLATE_CONTENT` 了解必需章节。

5. **如果存在**：加载 `.sdlc/memory/constitution.md`，获取项目原则和治理约束。

6. 按以下流程执行：
    1. 从参数解析用户描述。
       为空时，返回 ERROR：“未提供功能描述”。
    2. 提取关键概念：角色、动作、数据、约束。
    3. 对不清楚的方面：
       - 根据上下文及行业标准作有依据的推断。
       - 仅在以下条件下标注 [NEEDS CLARIFICATION: specific question]：
         - 选择显著影响功能范围或用户体验。
         - 存在多种合理解释，且影响不同。
         - 没有合理默认值。
       - **限制：总共最多 3 个 [NEEDS CLARIFICATION] 标记。**
       - 按影响排序：范围 > 安全／隐私 > 用户体验 > 技术细节。
    4. 填写 User Scenarios & Testing。
       无法确定清晰用户流程时，返回 ERROR：“无法确定用户场景”。
    5. 生成功能需求，每项必须可测试。
       对未说明细节采用合理默认值，在 Assumptions 中记录假设。
    6. 定义 Success Criteria。
       生成可衡量、与技术无关的结果，同时包含时间、性能、数量等定量指标及用户满意度、任务完成等定性衡量。
       每条标准必须能在不了解实现细节的情况下验证。
    7. 涉及数据时，识别 Key Entities。
    8. 返回 SUCCESS：规格已准备好进入规划。

7. 按模板结构把规格写入 SPEC_FILE，用从功能描述（参数）得到的具体细节替换占位符，保留章节顺序和标题。

8. **规格质量验证**：初稿写入后，按质量标准验证：

   a. **创建规格质量清单**：在 `SDLC_FEATURE_DIRECTORY/checklists/requirements.md` 生成清单，采用清单模板结构和以下验证项：

      ```markdown
      # 规格质量清单：[FEATURE NAME]

      **用途**: 进入规划之前，验证规格的完整性与质量
      **创建日期**: [DATE]
      **功能**: [指向 spec.md 的链接]

      ## 内容质量

      - [ ] 不包含实现细节（语言、框架、API）
      - [ ] 聚焦用户价值和业务需求
      - [ ] 面向非技术利益相关方编写
      - [ ] 所有必需章节已填写

      ## 需求完整性

      - [ ] 不再残留 [NEEDS CLARIFICATION] 标记
      - [ ] 需求可测试且无歧义
      - [ ] 成功标准可衡量
      - [ ] 成功标准与技术无关，不包含实现细节
      - [ ] 所有验收场景均已定义
      - [ ] 已识别边界情况
      - [ ] 范围边界清晰
      - [ ] 已识别依赖和假设

      ## 功能准备情况

      - [ ] 所有功能需求都有明确验收标准
      - [ ] 用户场景覆盖主要流程
      - [ ] 功能满足 成功标准 中定义的可衡量结果
      - [ ] 规格没有混入实现细节

      ## 说明

      - 标记为未完成的条目必须在 `@@SDLC_BIND_0232@@sdlc-200-plan` 前通过更新规格解决
      ```

   b. **执行验证**：逐项检查规格。
      - 确定每项通过或失败。
      - 记录具体问题，并引用相关规格章节。

   c. **处理验证结果**：

      - **全部通过**：将清单标记为完成，继续“必需的执行后钩子”。

      - **条目失败，但不包括 [NEEDS CLARIFICATION]**：
        1. 列出失败条目和具体问题。
        2. 更新规格，逐项解决。
        3. 重新验证直到全部通过，最多 3 轮。
        4. 3 轮后仍失败，将剩余问题写入清单备注并警告用户。

      - **仍存在 [NEEDS CLARIFICATION] 标记**：
        1. 从规格提取全部 [NEEDS CLARIFICATION: ...]。
        2. **额度检查**：超过 3 个时，仅保留对范围／安全／UX 影响最大的 3 个；其余采用有依据的推断。
        3. 对每个待澄清项（最多 3 个），按以下格式向用户提供选项：

           ```markdown
           ## 问题 [N]：[Topic]

           **上下文**: [引用相关规格章节]

           **需要明确**: [NEEDS CLARIFICATION 标记中的具体问题]

           **建议答案**:

           | 选项 | 答案 | 影响 |
           |--------|--------|--------------|
           | A      | [First suggested answer] | [What this means for the feature] |
           | B      | [Second suggested answer] | [What this means for the feature] |
           | C      | [Third suggested answer] | [What this means for the feature] |
           | Custom | 提供自己的答案 | [说明如何提供自定义输入] |

           **你的选择**: _[等待用户回答]_
           ```

        4. **关键——表格格式**：保证 Markdown 表格有效：
           - 管道符对齐，间距一致。
           - 每个单元格内容两侧保留空格：`| Content |`，不是 `|Content|`。
           - 表头分隔线至少 3 个连字符：`|--------|`。
           - 在 Markdown 预览中检查表格能正确呈现。
        5. 问题依次编号 Q1、Q2、Q3，总计最多 3 个。
        6. 先一起展示全部问题，再等待回答。
        7. 等待用户给出全部选择，例如“Q1: A, Q2: Custom - [详情], Q3: B”。
        8. 用用户选择或提供的答案替换每个 [NEEDS CLARIFICATION] 标记，更新规格。
        9. 所有澄清解决后重新验证。

   d. **更新清单**：每轮验证后，把当前通过／失败状态更新到清单文件。

## 必需的执行后钩子

**在向用户报告完成之前，必须完成本节。**

检查项目根目录是否存在 `.sdlc/extensions.yml`。
- 如果不存在，或 `hooks.after_specify` 下没有注册钩子，跳转到完成报告。
- 如果存在，读取文件并查找 `hooks.after_specify` 键下的条目。
- 如果 YAML 无法解析或无效，不得静默跳过：告知用户 `.sdlc/extensions.yml` 无法读取（包含解析器错误），并且未检查任何钩子，包括其中登记的任何强制（`optional: false`）钩子，然后继续到完成报告。
- 排除 `enabled` 明确为 `false` 的钩子。未包含 `enabled` 字段的钩子默认启用。
- 对每个剩余钩子，**不要**尝试解释或求值其 `condition` 表达式：
  - 如果钩子没有 `condition` 字段，或该字段为 null／空，将其视为可执行。
  - 如果钩子定义了非空 `condition`，跳过该钩子，将条件求值留给 HookExecutor 实现。
- 根据钩子命令名构造调用时，将点号（`.`）替换为连字符（`-`）。例如，`sdlc.git.commit` → `@@SDLC_BIND_0298@@sdlc-git-commit`。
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

向用户报告完成，包含：
- `SDLC_FEATURE_DIRECTORY`：功能目录路径。
- `SPEC_FILE`：规格文件路径。
- 清单结果摘要。
- 是否准备好进入下一阶段（`@@SDLC_BIND_0327@@sdlc-200-plan`）。

**注意**：分支创建由 `before_specify` 钩子（Git 扩展）负责。规格目录和文件始终由本核心命令创建。

## 简要准则

- 聚焦用户需要**什么**以及**为什么**。
- 避免描述如何实现，不写技术栈、API 或代码结构。
- 面向业务相关者，而非开发者撰写。
- 不要在规格正文中嵌入核对清单。此类清单由独立命令处理。

### 章节要求

- **必需章节**：每个功能都必须完成。
- **可选章节**：仅与本功能相关时包含。
- 章节不适用时，直接删除整个章节，不保留 N/A。

### AI 生成准则

根据用户提示创建规格时：

1. **有依据地推断**：依据上下文、行业标准和常见模式填补空缺。
2. **记录假设**：在 Assumptions 中记录合理默认值。
3. **限制澄清**：最多 3 个 [NEEDS CLARIFICATION]，只用于以下关键决策：
   - 显著影响功能范围或用户体验。
   - 存在影响不同的多种合理解释。
   - 没有任何合理默认值。
4. **澄清优先级**：范围 > 安全／隐私 > 用户体验 > 技术细节。
5. **像测试者一样思考**：模糊需求应无法通过“可测试且无歧义”的清单项。
6. **常见待澄清领域**，仅无合理默认值时询问：
   - 功能范围和边界：包括／排除哪些用例。
   - 用户类型和权限：存在多种冲突解释时。
   - 安全／合规要求：具有显著法律／财务影响时。

**合理默认值示例，不要为这些提问：**

- 数据保留：采用该领域行业惯例。
- 性能目标：无特别要求时，采用常见 Web／移动应用预期。
- 错误处理：用户友好的信息及合适的回退。
- 认证方式：Web 应用采用标准会话认证或 OAuth2。
- 集成模式：选用适合项目的模式，如 Web 服务 REST／GraphQL、库函数调用、工具 CLI 参数。

### 成功标准准则

成功标准必须：

1. **可衡量**：包含具体时间、百分比、数量或速率。
2. **技术无关**：不提框架、语言、数据库或工具。
3. **以用户为中心**：从用户／业务角度描述结果，而非系统内部实现。
4. **可验证**：无需知道实现细节即可测试／验证。

**良好示例：**

- 用户完成结账用时少于 3 分钟。
- 系统支持 10,000 名并发用户。
- 95% 的搜索返回结果用时少于 1 秒。
- 任务完成率提高 40%。

**不佳示例，过于关注实现：**

- API 响应时间低于 200ms：过于技术化，改为用户能立即看到结果。
- 数据库能处理 1000 TPS：实现细节，应采用用户可感知指标。
- React 组件高效渲染：绑定具体框架。
- Redis 缓存命中率超过 80%：绑定具体技术。

## 完成条件

- [ ] 规格已写入 `SPEC_FILE`，并已按质量清单逐项核验。
- [ ] 已按上文“必需的执行后钩子”规则分派或跳过扩展钩子。
- [ ] 已向用户报告功能目录、规格文件路径及清单结果。
