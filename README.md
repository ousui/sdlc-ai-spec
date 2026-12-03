# SDLC AI SPEC

## 上游行为等价宪法

SDLC AI SPEC 是锁定版本 Spec Kit 的产品化移植，不是独立演进的流程引擎。
必须保留已纳入能力的上游业务行为、逻辑、流程顺序、条件、默认参数、询问、
停止条件、写入对象及触发语义。原版缺陷只记录、上报或等待上游，不在移植层
自行修复；本项目引入的偏差必须纠正或回退，不能以现有测试通过为由保留。
只允许明确的产品名称、入口名、资源路径及自然语言等价映射；事件名、配置键、
数据键、参数和机器标记不是普通产品文案。保持 src/upstream 原始字节，dist
由生成器产生。中文呈现不授权新增业务写入或批量重写已有产物。
本地 INIT 是独立项目初始化能力，不冒充完整原版安装器；本项目构建和升级
工具的错误由本项目负责。执行后的业务逻辑仍保持等价。Agent 的菜单展示、hint 和调用选择策略不属于
等价契约：公共入口不声明 user-invocable、disable-model-invocation、argument-hint，
使用宿主默认行为。被模型选择不增加写入、跨阶段或发布授权；流程内权限不变。

作者：**Blade**。声明仓库：**https://github.com/goedgecloud/sdlc-ai-spec**。
这是面向用户作用域的独立源码移植，来源为 **GitHub, Inc. 的 Spec Kit**，采用 MIT 许可证。
准确上游来源、版本与提交由 `upstream.lock.json` 锁定。

产品版本格式为 `<上游版本>-sdlc.<本地迭代号>`。升级上游时默认沿用已接受产品的本地迭代号，同一上游版本内的本地发版由维护者显式递增。当前版本以机器元数据和构建产物为准。历史迭代补记见[升级指南](docs/UPGRADING.md#版本与回退)，已发布版本见 [CHANGELOG.md](CHANGELOG.md)。

## 本地资料库存储扩展

本项目显式提供 [工作区与权威资料库](docs/STORAGE.md) 定义的存储扩展：有本地副本
使用本地，无本地副本正常读写权威库，只有 main 主工作区可以归拢其他副本。
INIT 负责发现、选择与补缺；归拢为其显式动作，不增加公共 Skill 或自动收尾。
代码工作区与资料目录分别解析，共享 worktree 的当前需求选择隔离保存。
该扩展改变本地存储与绑定，不改变上游九阶段的业务顺序、询问及完成含义；
所有路径和写入适配须由生成器产生并通过差分验证，不修改原始上游字节。

## Skill 命名与含义

**状态：已迁移生成入口，三个宿主共享 11 个编号入口、STATUS、CUT 与 REFINE。** 下表名称对应当前
生成包；原生客户端发现与模型执行仍须实际验证，不能仅由工程测试推定。
`sdlc-status` 已实现为只读状态与产物导航。命名迁移背景见
[命名与迁移契约](docs/NAMING.md)。

| Skill 名称 | 英文含义 | 中文职责 | 现有能力 / 来源 ID |
| --- | --- | --- | --- |
| `sdlc-000-init` | Initialize | 项目初始化 | `init` |
| `sdlc-010-rule` | Project Rules | 项目宪法与规则 | `constitution` |
| `sdlc-100-spec` | Specification | 需求规格 | `specify` |
| `sdlc-110-clar` | Clarification | 需求澄清 | `clarify` |
| `sdlc-200-plan` | Planning | 技术方案与实施规划 | `plan` |
| `sdlc-210-huma` | Human Review Checklist | 需求质量评审清单生成 | `checklist` |
| `sdlc-300-task` | Task Breakdown | 任务分解 | `tasks` |
| `sdlc-310-xchk` | Cross-artifact Consistency Check | 跨产物一致性检查 | `analyze` |
| `sdlc-400-impl` | Implementation | 实施 | `implement` |
| `sdlc-410-loop` | Implementation and Convergence Loop | 实施与收敛循环 | 独立本地 Skill |
| `sdlc-500-conv` | Implementation Convergence | 实现结果收敛 | `converge` |
| `sdlc-status` | Status | 状态与产物导航 | 本地 utility，已实现 |
| `sdlc-cut` | Split | 需求拆分与后继材料承接 | 独立本地 Skill |
| `sdlc-refine` | Refine | 资料梳理与修订 | 独立本地 Skill |

编号入口采用 `sdlc-<三位编号>-<四字母代号>`，不要求机械截取英文单词前四个
字母。000–099 是项目级前置能力，100–599 是需求级能力；编号用于分类与排序，
不增加执行门禁或“执行一次后永远不能更新”的限制。`sdlc-status` 是跨阶段辅助
能力，不编号、不缩写。`sdlc-cut` 同样不编号；它只在明确需要拆分需求时使用，
不加入原版阶段顺序或状态映射。
`sdlc-refine` 同样独立于阶段，用于规范整理、内容校正、依据核对、补全已确认信息和结构重梳，
也承接版本适配与中断恢复。按用户范围修订资料，保留业务义务和来源；兼容时不强制迁移。
使用与判断标准见 [资料梳理与修订](docs/REFINEMENT.md)。
`sdlc-410-loop` 可接手当前需求的 IMPL，按本次策略反复实施和收敛。用户主动调用循环时
默认开启 Goal，修复后由全新子代理复核。使用方法见 [实施与收敛循环](docs/USAGE.md#7-实施与收敛循环)。

三个容易混淆的阶段必须保持以下区别：

- **XCHK**：实施前交叉检查规格、方案、任务之间的冲突、矛盾、重复、歧义与
  覆盖缺口。严格只读，不是版本 diff，不自动修复文档。
- **HUMA**：生成或追加由评审者负责的需求质量清单，检查需求是否完整、清晰、
  一致且可验证；推荐在 PLAN 后、TASK 前使用。它不是实施后的功能测试或业务
  验收。生成不等于评审完成，勾选不等于实现完成；新生成的条目保持未勾选，
  仅在评审者明确要求时 Agent 才协助评估。
- **CONV**：对照规格、方案和任务检查实际实现，发现差距时仅向 `tasks.md`
  追加剩余任务，再交回 IMPL。无差距时不改任务文件；不直接修改代码。

INIT 每个项目通常完成一次，重复执行保持幂等、保留已有数据；RULE 用于建立
和显式更新项目原则。**公共化不新增 RULE 自动初始化或自动跨阶段
执行；STATUS 是独立只读能力**。

产品名称按语境使用 **SDLC AI SPEC**（显示名）、`sdlc-ai-spec`（机器标识）、
`sdlc` / `SDLC_`（程序简称），项目目录继续使用 `.sdlc`。当前插件机器标识为
`sdlc-ai-spec`，三个原生清单、marketplace 与调用命名空间已同步。详细转换、例外与升级规则见
[命名与迁移契约](docs/NAMING.md)，机器可读映射见
[docs/naming-map.json](docs/naming-map.json)。

## 推荐使用顺序与完成边界

项目通常先执行 INIT，再建立或显式更新 RULE。需求级推荐路径如下，方括号为按
需求复杂度和风险选用的能力，不是新增的硬门禁或自动跨阶段授权：

```text
简化：SPEC → PLAN → TASK → IMPL → CONV
完整：SPEC → [CLAR] → PLAN → [210 HUMA] → TASK → [310 XCHK] → IMPL → CONV
有实现缺口：CONV 追加任务 → IMPL → 再次 CONV
无实现缺口：进入项目要求的独立评审、业务验收或 PR
```

HUMA 对应上游 checklist；编号前移不改变它的前置检查、生成/追加规则、清单路径
或评审责任。它可以在已有任务等上下文下再次使用，但始终检查需求质量，不要求
TASK 必须先经过 HUMA，也不把 HUMA 放到 CONV 之后作为功能验收阶段。
IMPL 读取已有清单：有未勾选项时先询问是否继续，并等待回答；不会自行勾选或
修改清单。内置 `checklists/requirements.md` 仍由 SPEC/CLAR 维护。

CONV 收敛表示本次对既定规格、方案、任务未发现可行动的实现缺口，不代表真实
运行测试、人工验收或发布通过。团队可以要求适用的测试、构建、评审和验收均通过
后才标记需求完成；这属于项目完成标准，不是新增的上游阶段。
详见 [使用流程与评审职责](docs/USAGE.md) 和 [HTML 快速手册](docs/quickstart.html)。

## 一个插件包，14 个公共 Skills

正式分发边界为 **dist/**，成员安装预构建插件，不运行构建、不安装上游 CLI。
九个上游核心 Skill、INIT、STATUS、CUT、REFINE 和 LOOP 均位于 `dist/skills/`，正文与摘要为简体中文。三个宿主
读取同一份入口和流程来源。宿主命令语法仍通过明确 bindings 绑定，不猜测模型身份。

所有入口均只维护一份，已删除生成包的宿主包装层。独立 CUT、REFINE 和 LOOP 的源码位于
`src/skills/` 对应目录，构建时直接复制到公开目录，不加入原版工作流绑定。
菜单、提示及隐式/显式
选择使用各宿主默认规则；不设置专用调用控制字段，不因自动选择而扩大执行授权。

```text
src/upstream/                 锁定的原始上游，逐字节保留
src/scripts/                  派生 Runtime 与本地辅助脚本
src/templates/                英文模板骨架与已批准名称/路径映射
src/locales/zh-CN/             中文正文、摘要、绑定说明及来源复核目录
src/adapters/                 英文适配源、Runtime 代码适配片段及职责说明
src/skills/sdlc-cut/          独立 CUT 的正文、规则、程序和模板
src/skills/sdlc-refine/       资料梳理与修订 Skill、内容标准与兼容恢复标准
src/skills/sdlc-410-loop/     实施与收敛循环入口
tools/                        构建、本地化检查、升级与验证工具
dist/
  .codex-plugin/plugin.json    唯一公共 skills 集合
  .claude-plugin/plugin.json   默认 skills 扫描（不重复声明）
  .cursor-plugin/plugin.json   唯一公共 skills 集合
  skills/<id>/SKILL.md         14 个公共入口（九核心 + INIT + STATUS + CUT + REFINE + LOOP）
  references/workflows/       一份完整正文 + 按需宿主文本片段
  references/TEMPLATE-LANGUAGE.md
  bindings/                   明确的宿主差异
  scripts/                    无 uv Runtime 依赖
  templates/                  canonical 中文模板与示例，机器契约不变
  BUILD.json                  确定性构建身份
```

本地化仅改变呈现。Skill 执行顺序、条件、提问数量、权限和上游既有缺陷不变。
默认模板正文、说明、示例和 SPEC 内置 requirements.md 清单均使用 canonical 简体中文呈现；新产物不再默认叠加英文标题。读取既有英文/双语产物时保持兼容，机器占位符、任务编号、路径、参数、状态枚举和事件键不变。
INIT 为新项目复制中文默认宪法并生成中文数据 README；当本次确实新建宪法时，
同时尝试记录 `.sdlc/memory/.constitution-template.json` 作为历史生成基线。该记录
只保存实际生成字节摘要与来源，不是 RULE 完成、审批、签名或自动覆盖授权；旧项目
缺记录不会补造。已有业务文档和自定义模板不因升级或重复 INIT 被覆盖。不额外
生成“中文注释／中文说明”等语言标签。详见 [LOCALIZATION.md](docs/LOCALIZATION.md)。

包内 loader 仅还原预编译全文，不运行流程、不读取项目状态、不写文件或访问网络。
必须完整读取输出，截断时分页。公共入口从当前已加载Skill 目录向上两级
定位包根，INIT 和 STATUS 使用相同规则；两者都不得把插件目录当作业务项目。

运行仍只需要 Bash、Python 3.9+ 和标准 POSIX 工具，无 uv、上游 CLI、后台服务。
原生安装、模型执行和业务验收与程序回归是不同证据。RULE 不自动执行 INIT。

## 查看当前状态

使用 `sdlc-status` 查看当前项目/需求、产物路径和任务勾选事实；可指定项目或
需求，或要求列出本项目需求。查看其他需求不保存切换，不初始化、不修复配置、
不运行其他阶段。宪法的文件状态、与历史生成基线的关系、占位符观察以及审批/
阶段结论分开说明；空/不可读文件、无活动需求与未知历史也不会伪装成完成状态。
详见 [STATUS.md](docs/STATUS.md)。

## 维护者上游升级

源码仓库提供显式维护 Skill `sdlc-maintain-upgrade`，用于把锁定 Spec Kit 上游升级整理为可审查、可验证的 detached candidate。该维护入口只在源码仓库提供。

- Codex：`$sdlc-maintain-upgrade vX.Y.Z`
- Cursor：`/sdlc-maintain-upgrade vX.Y.Z`
- Claude Code：`/sdlc-maintain-upgrade vX.Y.Z`

该能力默认完成上游获取、实际差异审查、候选生成、必要的增量中文本地化、独立三宿主 baseline 与完整 verifier，并输出最终差异；默认终点为未提交的 verified candidate，不执行正式 `accept`、提交、push、merge、tag 或 Release。维护入口与运行手册见 [maintenance/README.md](maintenance/README.md)，确定性实现位于 `tools/`。

## 开发工具

仓库开发、构建、单元测试及升级验证使用 **uv**，依赖由已提交的 `pyproject.toml`
和 `uv.lock` 管理。先执行 `uv sync --locked`，再通过 `uv run --locked` 运行
Python 工具。此工具边界位于已安装插件之外；`dist/` 仍只需要 Bash、Python 3.9+
和标准 POSIX 工具。详见 [开发说明](docs/DEVELOPMENT.md)。

## 文档

- [使用流程、评审职责与需求完成标准](docs/USAGE.md)
- [HTML 开发者快速手册](docs/quickstart.html)
- [项目初始化与安全重复调用](docs/INITIALIZATION.md)
- [安装、版本与缓存处理](docs/INSTALLATION.md)
- [资料梳理与修订、版本适配及调用恢复](docs/REFINEMENT.md)
- [构建与独立工程验证](docs/DEVELOPMENT.md)
- [命名契约与升级映射](docs/NAMING.md)
- [准确的移植差异](docs/MIGRATION.md)
- [受控上游升级候选](docs/UPGRADING.md)
- [验证边界](docs/VERIFICATION.md)
- [Codex/Cursor 对照项目与需求](docs/SMOKE-TEST.md)

安装来源须包含目标构建，并以准确提交 SHA 和 `dist/BUILD.json` 核对版本。

## 版权与来源

原始 Spec Kit 版权和 MIT 条款保留在 LICENSE 和 NOTICE 中；上游原始文件保留
其署名。每个包均包含 UPSTREAM.json。本项目不是 GitHub、OpenAI、Anthropic
或 Cursor 的官方发行版。

## 命名迁移后的使用边界

Codex 示例：`$sdlc-100-spec`；Claude Code 示例：
`/sdlc-ai-spec:sdlc-100-spec`；Cursor 示例：`/sdlc-100-spec`（以客户端菜单
实际入口为准）。Skill 名称、目录、共享工作流文件、加载参数和提示统一使用
同一编号 ID。全部公共入口共用目录。

运行变量为 `SDLC_INIT_DIR`、`SDLC_FEATURE`、`SDLC_FEATURE_DIRECTORY`。
不相关的 `SPECIFY_*` 环境变量不影响选定项目。
正式调用使用上述 `SDLC_*` 名称；没有新增旧变量别名。事件键 `before_specify` /
`after_specify` 保持原名，不属于展示性品牌。
`.sdlc`、`spec.md`、`plan.md`、`tasks.md` 等业务路径不变；旧项目的已有文档
不自动重写。插件 ID 从旧 `sdlc` 改为 `sdlc-ai-spec` 后，请按
[安装迁移说明](docs/INSTALLATION.md#插件标识迁移)处理旧安装，
避免重复入口。原始来源名称仅用于版权、来源映射和明确列出的兼容性边界。
