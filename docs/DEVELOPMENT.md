# 开发与工程验证

## 元数据与目录布局

仓库根目录的 `plugin-metadata.json` 是插件名称、机器版本、作者（Blade）、声明仓库和许可证的唯一来源。`homepage` 和 `keywords` 是三个宿主
共用的发现信息；`presentation` 是构建输入，不原样写入宿主清单。生成器将其
映射为 Codex 的 `interface`、Claude 的 `displayName`、Cursor 的 `logo` 及
Marketplace 展示字段。`src/assets/` 中的图标复制到 `dist/assets/`，并纳入构建摘要。
产品版本使用 `<锁定上游版本>-sdlc.<本地迭代号>`。升级上游时默认沿用已接受的本地迭代号。跨版本补记历史迭代时，维护者在准备候选时指定最终目标值。同一上游版本内的本地发版使用 `tools/version-tool.sh sdlc.N` 显式递增，并重新生成构建产物。具体规则见[升级指南](UPGRADING.md#版本与回退)，发布历史记录在 `CHANGELOG.md`。普通代码变更不创建或移动 tag；准确提交 SHA 与 `BUILD.json.build_id` 继续标识具体构建。

根目录保存实现源码。`src/upstream/templates/commands` 保留上游英文原文；
`src/templates` 和 `src/scripts` 保存已记录的移植差异；`src/adapters/` 提供
资源绑定和宿主差异。`tools/build.py` 生成一个自包含的 `dist`，含 14 个唯一公共
入口（九项上游核心、本地 INIT、STATUS、CUT、REFINE 和 LOOP），不导入上游 CLI，也不读取已初始化的
项目。加上 `--marketplaces` 可同时重新生成根目录的三个目录清单。
根目录是源码与构建工作区，因此不放置根插件清单。

所有入口位于 `dist/skills/`。CUT、REFINE 和 LOOP 从 `src/skills/`
对应目录直接打包，原有 11 个入口继续使用既有生成路径。Claude 默认扫描 `skills/`；
Codex/Cursor 显式选择 `./skills/`。生成入口均省略三项已批准的展示/选择字段。
原始上游元数据和执行契约仍独立检查。英文源码渲染结果继续与上游输出独立比较；
完整中文正文则对照已审查、绑定来源的本地化资源验证。
增量翻译和受保护 token 见 [LOCALIZATION.md](LOCALIZATION.md)。

### 减少重复读取

入口默认完整加载。已知工具容量不足时可从第一页开始分段读取。发生意外截断时从第零行
重新分页，按行核对同一包、宿主和入口的完整输出。不得跨调用复用预检结果或省略原流程。

- TASK 直接使用本次准备结果的 `TASKS_TEMPLATE_CONTENT`，保留项目覆盖和旧脚本缺字段时的路径回退。
- IMPL 可在清单检查步骤用 `checklist_counts.py` 对已解析需求的全部清单只读计数。
  `rows` 为逐文件的文件名、总数、已勾和未勾数。目录不存在时 `exists=false`、`status=null`。
  本工具不套用 STATUS 的展示上限或示例过滤。单文件超过 8 MiB、无可判定条目、语法有歧义、
  无法完整读取或输入变化时回到原检查。非零退出或输出不全不能放行。逐文件表、询问和等待规则不变。
- CONV 对同一轮、同一文件版本的重叠证据可用 `code_ranges.py` 一次读取。
  传 `--project` 绝对路径、`--path` 项目相对路径和从 1 开始的闭区间，如 `1-60 21-80`。
  仅合并相交区间，保留原行号和原文。无区间返回空数组。复用时以 `--sha256` 校验文件，
  分别保留每项义务与行号的对应关系和零命中记录。超过 2 MiB、链接、越界、版本变化等情况
  须按原流程重查。无重叠时无需使用此工具。
- IMPL 和 CONV 可从已审阅的任务表生成完整[编辑候选](STORAGE.md)。这不会执行发布。

## 开发环境：统一使用 uv

`dist/` 之外的开发、构建、测试和验证依赖统一由 **uv** 管理。
`pyproject.toml` 声明直接开发依赖，已提交的 `uv.lock` 锁定传递依赖图。
`.python-version` 选择 Python 3.12 作为标准开发解释器，项目接受 Python 3.11–3.15。
工具项目版本 `0.0.0` 不是插件或产品版本；产品元数据以 `plugin-metadata.json` 为准。

使用 uv `0.12.13`，或 `tool.uv.required-version` 允许的其他兼容 `0.12.x` 版本：

```sh
uv sync --locked
uv run --locked python -B tools/build.py --marketplaces
uv run --locked python -B -m unittest discover -s tests -v
git diff --check
```

`uv sync` 创建并管理 `.venv`，无需激活。CI 精确锁定 uv `0.12.13` 并使用
`--locked`；锁文件过期或缺失时停止。依赖变化时，更新 `pyproject.toml`，运行
`uv lock`，审查 `uv.lock`，再一起提交。项目不提供 `tools/requirements.txt`，
不得引入第二个依赖权威来源。

`dist/` 运行时**不使用 uv**，不分发 `pyproject.toml`、`uv.lock`、
`.python-version` 或虚拟环境。安装后的插件仍只需要 Bash、Python 3.9+ 和标准
POSIX 工具。构建元数据可记录 uv 项目文件的摘要作为复现输入，这不构成运行时依赖。

## 复现派生源码

在独立 checkout 获取 `upstream.lock.json` 记录的上游提交。以下命令使用该目录的
绝对路径；工具会根据锁文件核对所选源码的摘要。

```sh
uv sync --locked
uv run --locked python -B tools/port.py --upstream "$UPSTREAM"
uv run --locked python -B tools/build.py --marketplaces
```

不得使用上游初始化产物构造移植源码；这些产物仅作为独立比较基线。
不得在运行时脚本中加入 CLI 回调。

## 使用已安装工具独立比较

在仓库和业务项目之外准备三个新的空目录，以及一个通过 uv 创建的独立上游工具
环境。先为 `UPSTREAM`、`TOOL_ENV`、`BASELINES` 和 `EVIDENCE` 设置绝对路径。
上游 checkout 必须准确匹配当前 `upstream.lock.json` 中记录的 commit。

```sh
test "$(git -C "$UPSTREAM" rev-parse HEAD)" = "$(python3 -c 'import json; print(json.load(open("upstream.lock.json"))["commit"])')"
uv sync --locked
uv venv "$TOOL_ENV" --python 3.12
uv pip install --python "$TOOL_ENV/bin/python" "$UPSTREAM"
"$TOOL_ENV/bin/specify" version
for agent in codex claude cursor-agent; do
  mkdir -p "$BASELINES/$agent"
  (cd "$BASELINES/$agent" && "$TOOL_ENV/bin/specify" init . \
    --integration "$agent" --script sh --ignore-agent-tools \
    --non-interactive --integration-options="--events=false")
done
uv run --locked python -B tools/verify.py --upstream "$UPSTREAM" \
  --baselines "$BASELINES" --evidence "$EVIDENCE"
git diff --check
```

`uv pip` 仅用于上述明确隔离的上游 CLI 环境，不替代仓库项目的锁文件。
使用 Bash，不启用 events、presets 或 extensions。这些 CLI 调用不会启动 Codex、
Claude 或 Cursor。其项目设置和宪法与本地 `sdlc-000-init` 输出独立比较；宿主注册表
和已安装工具资源明确排除在外。每次都使用新的空基线目录。

`tests/fixtures/spec-kit-maintenance/` 是带 MIT 许可证、准确来源提交及字节摘要的
离线上游 Bash 夹具，仅用于维护回归，不改变锁定上游或产品 Runtime。测试通过真实
`port_script` 生成临时脚本，与原始脚本比较返回码、stdout、stderr、需求选择写入
及生成文件，并覆盖解释器选择与失败分支。持久化字段在路径呈现投影前精确验证其
实际目标，随后移除目录覆盖变量并再次读取需求上下文；只读场景继续检查字节与
mtime 不变。Unicode 创建会执行真实脚本并记录所选解释器，其 Python 3 快速路径
不要求 PyYAML，不能与公共 helper 的 YAML 探测条件混同。

另有故意破坏不持久化开关、存储路径、后续读取、两处解释器优先级和 YAML 探测的
负向用例，证明这些偏差确实会使对应契约断言失败。

这些源码夹具不代替已安装 CLI 的独立基线。夹具来源与期望摘要在测试中分别固定，
不能用派生输出构造 oracle，不能为消除失败而改写原始夹具或重算期望。更新来源需
单独审查，许可证和 provenance 必须一并保留。

来源监视回归另使用 `tests/fixtures/upstream-maintenance/` 的固定合成 legacy/
reorganized 输入及独立锁，不读取活动 `src/upstream` 和 `upstream.lock.json`。
这些输入只验证路径、来源摘要和审查记录契约，不冒充上游 Runtime 或 CLI 基线。
产品升级不得刷新这两套夹具；旧/新布局的歧义、缺失、未知迁移、逐来源变异及
核心初始化行为负向断言均需保留。

## CI 与证据

`.github/workflows/engineering.yml` 在 Ubuntu 24.04 和 macOS 15 ARM64 执行同一
工程契约。每个任务获取触发仓库的准确提交和锁定上游，安装锁定 uv 版本，执行
`uv sync --locked`，通过 `uv venv` / `uv pip` 创建隔离上游 CLI 环境，初始化
三个空项目，再验证已提交的包。CI 不得重新生成并提交包，也不得因文件缺失静默跳过检查。

工作流对仓库只有读取权限。源码传输使用 `GITHUB_REPOSITORY`，包元数据使用单独
声明的仓库。这允许在明确的仓库转移前后验证，但不代表转移已经发生。不需要生产凭据。
当前项目通过固定提交的 `actions/checkout` 拉取触发事件的准确 SHA，自动使用当前
仓库的 `GITHUB_TOKEN`，同时支持公开与私有仓库；检出后不保留认证凭据。
push 和 PR 在两个系统各执行一次完整 verifier（包含仓库单元测试与独立脚本比较）。
手动触发还会在两个系统执行同版本隔离升级演练，其中会再次验证候选；普通提交不重复演练。
普通任务上限为 120 分钟，手动任务上限为 240 分钟，含独立基线准备及证据上传。
完整 verifier 单次上限为 105 分钟。手动演练步骤含候选验证，上限为 110 分钟。
单独限制耗时步骤，给打包和上传留出时间。超时或取消不能视为通过。
按系统和阶段查阅 `progress.jsonl` 中的耗时再调整预算。日常迭代可先定向运行，
例如 `uv run --locked python -B -m unittest tests.test_status tests.test_task_ids -v`。
完整 verifier 已包含整套仓库测试，无需在同一快照上再次单独全量运行。

证据以 `sdlc-engineering-<runner>-<source-sha>` 上传，包括已安装工具日志、基线
摘要、源码快照和验证结果。报告记录源码 SHA、实际源码仓库、声明仓库、产品版本、
环境、各项检查和分发包摘要。详见 VERIFICATION.md。

## 升级锁定上游

不得修改摘要来使检查通过。按 [UPGRADING.md](UPGRADING.md) 准备 detached 候选，
比较已安装工具输出，审查变化的原始源码，仅接受已验证的准确字节。
BUILD.json 标识可复现构建，并同时记录上游版本、产品版本和本地迭代号。

本地化维护另有记录前只读预检：`tools/localize.py precheck` 对 command、presentation、
resource 使用与正式检查相同的机器/结构底层规则，但不写 catalog、不替代语义审查。
`tests/test_localization_machine_contract.py` 包含状态值、shell 退出码、JSON 标量关联、
表格状态绑定、未闭合围栏、本地资源关键职责及预检只读性的失败对照。工程回归必须
保留这些负向用例；不能通过修改测试期望或扩大忽略规则接受未知上游变化。

## 本地项目初始化器

`src/adapters/INIT.md` 是本地工作流，不是第十项上游命令。
`src/scripts/python/init_project.py` 是仅依赖标准库的确定性实现。
构建使用与九项上游命令相同的 loader，生成一个公共 INIT 入口和一份共享初始化
正文，但不要求项目已经初始化。`COMMANDS` 和上游锁仍保留九项；`ALL_COMMANDS`
加入本地 INIT 和 STATUS，用于包清单。升级准备必须保留这些本地源码及测试。

`tests/test_init.py` 覆盖首次初始化、人工状态补全、字节/权限/mtime 幂等、安全
失败、不回退调用 CLI、本地忽略规则及下游脚本兼容性。这些是合成脚本测试，不是 Agent 执行。

## 必须应用的命名映射

变更上游版本前，阅读 [NAMING.md](NAMING.md) 和 [naming-map.json](naming-map.json)。
`tools/naming.py` 在原始源码渲染后应用已审查映射；`tools/naming_check.py` 是独立
维护的有限比较基准。构建身份包含命名映射。上游锁与复制的源码路径保留原名，
生成工作流使用 `references/workflows/<full-skill-id>.md`，loader 调用使用相同公共 ID。
未知来源引用必须阻止准备；不得猜测新缩写，也不得削弱完整正文等价检查来接受候选。

## 只读 STATUS 辅助能力

`src/adapters/STATUS.md` 定义这项本地能力（不是上游能力）；中文资源为
`src/locales/zh-CN/status.md`。`project_status.py` 仅使用 Python 3.9+ 标准库，
只向 stdout 输出。详见 [STATUS.md](STATUS.md)。本地测试使用合成目录，覆盖空数据、
格式错误、别名、只读和并发变更。比较文件内容/权限/mtime、目录清单及 Git index/config；
atime 不作为不可变性指标。
