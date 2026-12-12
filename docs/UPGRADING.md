# 可重复的上游升级

## 开发工具环境

通过仓库锁定的 uv 项目运行升级工具：先执行 `uv sync --locked`，再使用
`uv run --locked ...`。候选上游 CLI 仍按 DEVELOPMENT.md 在独立的
`uv venv` / `uv pip` 环境中创建。uv 不进入安装后的 `dist` 运行时。
`pyproject.toml`、`uv.lock` 和 `.python-version` 是需审查的构建输入，必须保持同步。

## 锁定范围

`upstream.lock.json` 记录准确 Spec Kit 提交、所选 Bash/仅核心能力配置、复制的
源码标识，以及受监视渲染器/集成标识。`src/upstream/` 保留原始字节和许可证。
派生源码位于 `src/templates/` 和 `src/scripts/`；九项命令直接读取
`src/upstream/templates/commands/`。`src/adapters/` 保存已审查的适配变更，
`tools/port.py` 使用严格锚点应用这些变更。`dist` 由生成器产生，不手工编辑。

受监视文件包含 `integrations/base.py`、`agents.py`、Codex/Claude/Cursor 集成、
调用风格、init、共享基础设施和 events。即使补丁仍能应用，受监视文件变化也必须
审查。若这些文件开始依赖其他生成器模块，还需审查传递导入。
固定监视清单不能保证检测未来所有上游架构变化。复核时沿核心安装的实际调用检查
`base.py` 的 `_render_core_skill_frontmatter` 和各宿主后处理，区分 Claude 的其他生成入口。
还要检查 `presets/_manager.py` 导入的 `_manager_commands.py`、`_manager_skills.py`
是否开始参与核心安装。清单外的辅助模块变化不一定出现在候选差异里。

`tools/upstream_watch.py` 只登记已审查的来源路径组：`commands/init.py` 与
`command_init.py`，以及 `events.py` 与 `events/__init__.py`（均位于上游
`src/specify_cli/` 下）。每组必须恰好存在一个文件；双路径并存、全部缺失和未知
迁移都停止。候选锁保存实际来源路径和准确摘要，路径移动即使字节未变也以旧路径
删除、新路径新增分别要求审查，不把重命名归一化成无变化。

核心命令的现有清单与历史退役记录分开维护。对于已审查的 `taskstoissues`
兼容入口，第一次观察到它从核心目录消失时，核对目标提交和原有 GitHub 扩展
的精确来源，并用 `retired_core_commands` 保留这次退役的证据。扩展本身继续
排除在产品之外。其他核心增删、退役命令重新出现仍须重新审查。

重组后的来源还会纳入工具内有限列出的 FileHelper、初始化配置、集成生命周期、
注册及输出捕获依赖；仅记录实际存在的新增输入，并全部要求审查。这不启用这些
模块对应的完整 CLI 能力，也不表示其新行为已接受。已进入锁文件的监视输入不得
因后续缺失而静默丢弃。旧布局保持原监视集合；未知的新依赖仍需源码审查，不能
把有限清单当作通用传递依赖发现器。已接受锁和 `src/upstream` 仍按实际路径逐字节
验证，不在构建时回退到另一条路径。

核心初始化即使没有 presets/extensions，也会经过 `presets` 包的宪法物化器、
模板解析器、空注册表读取及包内资源定位器；因此显式监视包入口、`_assets.py`、
`_utils.py`、相关集成加载器，以及 `presets/_manager.py`、`_resolver.py`、
`_registry.py`、`_manifest.py` 和提供 ExtensionRegistry 的模块。不因这些实现位于
可选生态目录而排除核心调用链。回归必须证明：核心来源内容变化逐路径进入审查，
已锁定来源消失仍拒绝，核心宪法生成行为变化不能得到空的 `changes`。

若所选上游将文件写入和安装忽略逻辑拆到 `_file_handles.py`、`_install_ignore.py`，
或在枚举已启用扩展前加载 `extensions/_skill_resources.py`，这些实际依赖也进入
监视清单。Bash 调用的独立章节处理器 `markdown_sections.py` 则是需要分发的源文件；
验证时逐宿主与已安装上游 CLI 放在脚本旁的文件比对。

初始化通过 `integrations/_commands.py` 的实际导出绑定调用配置解析及状态写入；
该入口也必须监视，不能因为实现位于 `_helpers.py` 或文件同时注册其他 CLI 命令而
排除。回归覆盖入口重绑定导致状态文件不再生成，以及入口已锁定后的消失。

## 准备候选：不覆盖、不下载

使用本仓库干净 checkout 和单独获取的干净上游 Git checkout。维护者显式获取并
选择版本；不得自动跟随 `main`，也不得删除已接受的锁文件来绕过验证。
跨版本准备还需写好 Unreleased 条目并设置 `SDLC_RELEASE_TIME`。下例默认沿用本地迭代号，历史补记的参数见[版本与回退](#版本与回退)。

```sh
uv sync --locked
uv run --locked python -B tools/upgrade.py prepare \
  --upstream /absolute/path/to/spec-kit \
  --ref <EXACT_COMMIT_OR_TAG> \
  --out /absolute/path/outside/this-repo/sdlc-candidate
```

所选 ref 必须等于上游 HEAD。候选位置按解析后的文件系统路径检查，因此父目录
符号链接不能将候选放回任一源码 checkout。命令从当前已接受提交创建 detached
Git worktree，写入候选锁文件、生成派生源码、构建单包并生成 Marketplace。
同级文件 `sdlc-candidate.upgrade.json` 记录来源/基线身份、所有变化的受监视或
复制路径、就绪状态，以及准确内容/权限指纹。活动工作树、分支和已接受 dist 不变。
失败时保留 BLOCKED 候选供检查，不留下更新一半的已接受产品。

新增核心命令、补丁锚点变化、宿主行结构差异、受监视模块缺失或未知来源清单都需要
审查。不得静默排除或放宽等价检查。若必须变更适配代码，先审查并提交该变更，再准备新候选。

## 本地文件系统噪声与摘要边界

构建输入、升级源码摘要、翻译目录摘要及非翻译冻结摘要共用
`tools/source_files.py` 的窄范围规则：仅忽略名为 `.DS_Store` 的普通文件。
打包复制脚本、模板和资源时也排除这类文件；忽略不会删除原工作目录中的文件。
同名目录、符号链接、相似文件名、实际代码、配置和可执行权限仍按原规则检查，
不得扩大为忽略全部隐藏文件，也不根据 `.gitignore` 自动放宽候选摘要。

本地化子树中的真实译文或 catalog 变化仍会改变翻译摘要；非翻译源码变化仍会
阻止 `refresh-localization`。摘要算法或工具变更后须重新准备候选、重新验证，
不得重写旧候选记录或复用旧 PASS 证据。

## 独立验证

在隔离工具环境安装候选的准确上游版本，使用 Codex、Claude、Cursor、Bash、
`--events=false` 且无 presets/extensions，初始化三个新的空目录。使用候选自身的
`tools/verify.py` 对照这些输出验证，证据保存在两个工作树之外。
详见 [DEVELOPMENT.md](DEVELOPMENT.md)。不得从初始化目录构建；它们仅是独立比较基准。

验证契约 v2 要求在同一外部证据目录保留 `result.json`、`unit-tests.txt` 和
`differential-tests.json`。报告的 `source_sha` 对应候选起点，`source_digest`
覆盖包括 dist 在内的完整候选字节与可执行权限。接受时重新核对实际包内的路径、
摘要和权限，逐项比对三宿主检查、差分用例、测试方法和跳过记录，并检查两份日志的
SHA-256。只保留检查组名或数量、缺失日志、重复条目、沿用旧版报告都会被拒绝。
更换验证契约后需重新验证，不能手工补齐旧报告。

同版本重放属于工程回归，不是新版本接受。既有合成项目夹具覆盖现行 `.sdlc` 格式
的持续使用。真实格式不兼容需单独显式迁移项目数据；更新/安装插件不得重写用户项目。

## 审查并接受

检查全部变化的原始代码，尤其是被移植补丁整体替换的函数：上游函数可能名称不变，
但增加了必要修正。也要检查新增的原始英文指令；不得归一化掉行为、权限、清单所有权
或停止条件变化。

完成审查后，在外部创建审查 JSON：

```json
{
  "decision": "accept",
  "reviewer": "<maintainer>",
  "candidate_digest": "<from the candidate record and verifier>",
  "reviewed_paths": ["<every changed upstream path, exactly once>"]
}
```

```sh
uv run --locked python -B tools/upgrade.py accept \
  --record /absolute/path/sdlc-candidate.upgrade.json \
  --evidence /absolute/path/candidate-evidence/result.json \
  --review /absolute/path/review.json --check
```

检查成功后，同一命令去掉 `--check`，仅使用维护者 Git 身份提交候选 detached
worktree。它不推送、不合并、不改变当前分支，也不创建或移动 tag。通过正常审查的
Git 流程集成该准确候选提交；此前成员继续安装已接受的 dist。`accept` 拒绝候选
字节变化、过期报告、不完整审查、来源 HEAD 移动或来源工作树不干净的情况。
仅正式接受时会暂存候选并核对 Git 树中的路径、文件字节和可执行位。被 Git 忽略或
经 Git 转换后与审查摘要不符的内容会阻止提交。若提交钩子等造成最终提交树不同，
工具会报告该 detached 提交，保留现场供检查，不记录为已接受。`--check` 不暂存或提交。
JSON 审查是显式本地流程记录，不是加密身份证明，也不是防范控制本机开发者的安全边界。

## 版本与回退

产品版本与锁定的上游 package version 对齐，格式固定为 `<上游版本>-sdlc.<本地迭代号>`。`plugin-metadata.json` 是机器版本来源，构建时必须与 `upstream.lock.json.version` 匹配；不匹配直接失败。具体发布版本与时间记录在 `CHANGELOG.md`。

| 场景 | 操作 | 本地迭代号 |
| --- | --- | --- |
| 普通上游升级 | `tools/upgrade.py prepare` | 从已接受源码的 `plugin-metadata.json` 读取并沿用当前值 |
| 跨上游版本时一次性补记历史迭代 | 经维护者明确批准，在同一命令追加 `--local-revision N` | `N` 为补记后的最终正整数，须严格大于当前值 |
| 同一上游版本内发布本地迭代 | `tools/version-tool.sh sdlc.N` | 由维护者显式提高迭代号并重新生成构建产物 |
| 同一上游版本演练 | `tools/upgrade.py prepare` | 沿用完整产品版本，不接受 `--local-revision` |

例如，当前迭代号为 4，维护者批准补记 2 次历史迭代，跨版本准备时传入 `--local-revision 6`。
从同一已接受源码重做这次候选，仍传入 6。该候选被接受后，后续普通上游升级省略此参数即沿用 6。
历史条目保留原版本号。工具从已接受的当前版本和本次显式目标确定迭代号，不扫描历史求和，也不从环境变量取值。

跨版本准备前，已接受源码的工作树须干净，`CHANGELOG.md` 的 Unreleased 须含本次发布说明。
补记时在说明中记录历史依据、补记数和最终迭代号。缺少说明时需先独立授权补写并提交。
设置 `SDLC_RELEASE_TIME`（`YYYY-MM-DD HH:MM:SS +08:00`）后，`prepare` 将
Unreleased 提升为候选版本的首条发布记录，使机器版本、变更记录和构建身份进入同一 `candidate_digest`。
同版本演练保留 Unreleased，且无需设置发布时间。具体构建仍以准确提交 SHA 和 `BUILD.json.build_id` 标识。

回退时选择较早的已接受源码/分发提交，再按客户端流程重新加载缓存或重装并验证。不得删除项目数据。

## 来源映射

| 上游 | 本地派生 | 验证 |
| --- | --- | --- |
| templates/commands/*.md | 原始源码 → 源码渲染器 → 宿主公共片段提取 | 完整解析正文与三个已安装 CLI 基线比较 |
| templates/*-template.md | 默认需求路径和逻辑能力 ID | 除显式路径/引用映射外文本精确相等 |
| scripts/bash/*.sh | 严格移植锚点及全局资源绑定 | 源码差异及夹具上的返回码、输出和文件 |
| integrations/base.py, agents.py, three integrations | 受监视原始源码 → 已审查渲染器/适配器 | 各宿主元数据和原始生成正文 |
| LICENSE | 源码及 dist 中保持原样 | 字节相等 |

源码复制、渲染、公共片段提取、清单和比较均为确定性过程，工具不调用 AI。
未来不受支持的上游变化会阻止候选，不触发无控制的 AI 重写。

## 升级中的本地初始化器

`init` 是本地命令，不属于上游命令清单。候选生成必须保留 `src/adapters/INIT.md`、
`src/scripts/python/init_project.py` 及其测试。受监视上游 `src/specify_cli/command_init.py`
变化时，审查项目数据映射（模板初始化和默认值），不盲目复制安装器。
重复初始化不将已有项目重写为新上游版本，也不重置文档；布局不兼容需单独迁移，
绝不是插件安装的隐式动作。

上游包版本从受监视的 `pyproject.toml` 读取，与 tag/ref 分别记录。按准确 SHA
准备升级时，不得把该 SHA 写入项目 `speckit_version`。INIT 保留已有项目默认值，
不会在包更新后静默执行数据迁移。

## 必须应用的命名映射

变更上游版本前，阅读 [NAMING.md](NAMING.md) 和 [naming-map.json](naming-map.json)。
`tools/naming.py` 在原始源码渲染后应用已审查映射；`tools/naming_check.py` 是独立
维护的有限比较基准。构建身份包含命名映射。上游锁与复制的源码路径保留原名，
生成工作流使用 `references/workflows/<full-skill-id>.md`，loader 调用使用相同公共 ID。
未知来源引用必须阻止准备；不得猜测新缩写，也不得削弱完整正文等价检查来接受候选。

## 共享入口与本地化候选恢复

当前分发包在 `dist/skills/` 中提供全部公共入口，包含本地 INIT、STATUS、CUT、REFINE 和 LOOP，
不保留宿主私有包装入口。原始英文源码渲染仍独立检查；中文来源资源在
`src/locales/zh-CN` 中绑定版本。构建和安装不运行翻译服务。原始英文模板映射
继续供独立比较。已审查中文默认模板呈现会重新生成，已有项目数据保持不变。

上游输入变化可能以 `LOCALIZATION_REQUIRED` 阻止准备。此状态下仅可编辑候选
翻译子树。补译后先运行候选自身的 `tools/localize.py precheck`；该步骤只读，只验证
当前机器/结构与本地关键职责边界，不更新旧摘要，也不代表语义审批。随后独立完成
源文/译文语义复核，再执行 `record` 和全量 `check`。

显式完成翻译审查后，`tools/upgrade.py refresh-localization --record ... --review ...`
验证已冻结的非翻译输入，重新检查中文并构建候选，生成新候选摘要，而不是新的已接受
版本。旧测试证据不得复用。完整命令和审查记录格式见 [LOCALIZATION.md](LOCALIZATION.md)。
审查字符串是流程记录，不是身份认证。任何机器契约、关键职责或新结构检查失败都必须
先审查原因；不得在升级候选中修改 checker、测试或忽略规则来把失败改成通过。

在这一明确、狭窄的翻译恢复路径之外，仍适用“不得编辑候选”规则。
适配器/代码变化需要已审查的源码更新和重新准备候选，不能直接编辑摘要。

## 统一公共入口与 STATUS

九项上游核心与所有本地入口共用 `dist/skills`。所有公共入口省略 `user-invocable`、
`disable-model-invocation` 和 `argument-hint`，使用宿主默认行为。INIT 保留已有项目数据。
Claude 默认发现 `skills/`，不重复配置自定义路径；其他清单选择 `./skills/`。
原有 11 个包装入口向上两级解析包根目录；CUT 从自身 Skill 目录定位随附程序。

STATUS 是可选本地只读辅助能力，不是额外生命周期阶段或上游命令。它容忍未完成/
未初始化状态，不持久化需求切换、不初始化、不执行建议的下一项 Skill。
详见 [STATUS.md](STATUS.md)。不为 STATUS 保存历史而修改现有核心正文、模板或运行行为。

升级必须保留 src/adapters/STATUS.md、src/locales/zh-CN/status.md 及其本地资源
目录记录、src/scripts/python/project_status.py 和测试。这些是本地源码，不是
复制的上游命令。派生源码生成保留本地辅助能力。CUT、REFINE 与 LOOP 的
原始源码来自 `src/skills/` 对应目录，不参与上游命令改名或本地化候选刷新。影响字段
解释的源码变化需进行 STATUS 兼容性审查和测试；不得静默迁移业务数据。
既有本地化刷新路径仍仅限已审查的本地化资源变化。
已安装插件的业务项目适配由独立 `sdlc-refine` 处理，见 [既有需求升级](REFINEMENT.md)；
上游源码候选通过不等于业务项目已完成迁移。

模板、固定响应及需求示例的新鲜度参与 LOCALIZATION_REQUIRED 检查。Localization Contract v2 把自然语言呈现与机器契约分开：英文标题/标签可以映射为 canonical 中文，但命令、路径、ID、配置 token、状态枚举和结构层级仍必须通过机器契约检查。`catalog.json` 同时保存 canonical 结构映射、历史英文/双语读取别名和已审查输入别名；升级不得把未知标题或新机器 token 静默当作普通文案。

`localize.py export` 包含这些英文输入；`record --presentation NAME` 在既有本地化专用刷新前记录已完成的来源审查。未变化译文可以复用；来源发生变化时只允许对候选本地化子树做受控补译。新本地化模板位于已授权的本地化子树；刷新不允许修改其他位置或手工编辑候选摘要。
