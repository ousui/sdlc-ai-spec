# SDLC AI SPEC 命名与迁移契约

本文件定义生成层与运行入口的名称、上下文映射和上游升级约束。
名称一致性不代表原生客户端兼容性已通过验证。

## 1. 权威映射与原则

完整 Skill 表在 [README](../README.md#skill-命名与含义)。
[命名映射](naming-map.json) 是同一约定的机器可读表示。修改约定时必须同时更新
这两个文件及本契约；不能由升级程序自行推导新名字。

**改名不改行为。** 方法、变量、目录和文案可以变化，但调用方、被调用方、
路径解析、返回字段与模板引用必须在同一迁移中保持对应。不得借命名迁移新增
流程、修改检查责任、放宽写入权限或把未执行的验证写为通过。

| 场景 | 目标名称 | 说明 |
| --- | --- | --- |
| 产品显示名称、文档标题 | SDLC AI SPEC | 使用该大小写 |
| 插件机器标识、包身份 | `sdlc-ai-spec` | 已同步 namespace 与 marketplace；旧插件需按安装说明处理 |
| 项目数据目录 | `.sdlc` | 保留，不为品牌统一移动已有项目数据 |
| 环境变量与常量前缀 | `SDLC_` | 大写、下划线 |
| 内部函数等程序简称 | `sdlc` | 遵循对应语言命名风格 |
| 编号 Skill | `sdlc-<三位编号>-<四字母代号>` | 以命名映射为准，不猜测缩写 |
| 非阶段导航 | `sdlc-status` | 本地 utility，已实现 |
| 独立需求拆分 | `sdlc-cut` | 本地公开 Skill，不占用编号或上游命令 ID |
| 资料梳理与修订 | `sdlc-refine` | 本地公开 Skill，整理、校正和重梳资料，也支持版本适配与调用恢复 |
| 实施与收敛循环 | `sdlc-410-loop` | 本地公开 Skill，按用户策略编排 IMPL 与 CONV |

000–099 表示项目级前置能力，其余已定义编号表示需求级能力。编号不是
状态机，也不表示阶段只能调用一次。`xchk`、`huma` 是本项目代号，不宣称为
行业标准缩写。

## 2. 转换必须按上下文分类

### 2.1 程序标识

已确认的示例映射：

```text
SPECIFY_INIT_DIR          -> SDLC_INIT_DIR
SPECIFY_FEATURE          -> SDLC_FEATURE
SPECIFY_FEATURE_DIRECTORY -> SDLC_FEATURE_DIRECTORY
SPECIFY_FEATURE_NO_PERSIST -> SDLC_FEATURE_NO_PERSIST
SPECKIT_PYTHON_EXECUTABLE  -> SDLC_PYTHON_EXECUTABLE
SPECKIT_PYTHON            -> SDLC_PYTHON
SPECKIT_SECTION_ENGINE    -> SDLC_SECTION_ENGINE
find_specify_root         -> find_sdlc_root
resolve_specify_init_dir  -> resolve_sdlc_init_dir
```

程序可以执行批量转换，但必须基于明确的标识边界和适用文件分类。实际实施前
先清点完整的声明与引用；示例不是“除此之外都可以忽略”的清单。新上游出现
未识别的运行标识时，升级候选必须报告待审项，而不是猜一个目标名称后继续。

`FEATURE_NO_PERSIST` 只投影名称，不改变上游仅接受 `1` / `true` 的条件和默认
持久化行为。Python 覆盖保留上游 `${SPECKIT_PYTHON_EXECUTABLE:-${SPECKIT_PYTHON:-}}`
的优先级、空值回退及解释器检测，仅将变量名投影为对应 `SDLC_*`。
当上游使用 Markdown 章节处理器时，Bash 在调用 Python 子进程时设置
`SDLC_SECTION_ENGINE`，指向随脚本分发的 `markdown_sections.py`。其值由脚本确定。
脚本优先查找同目录的处理器；从派生源码执行时，备用路径指向本仓库保存的
`src/upstream/src/specify_cli/markdown_sections.py`。此处的上游包名用于定位原始文件。
这些映射只作用于实际锁定来源中已存在的逻辑，不向 Runtime 注入其他版本行为。
旧 `SPECIFY_*` / `SPECKIT_*` 名称不因此成为运行时输入别名。

若保留旧环境变量兼容性，必须另行记录别名范围、优先级和冲突处理；新旧值
冲突不能悄悄选一个。不得在普通产品提示中继续推荐旧变量。

### 2.2 能力与宿主调用引用

`specify` 作为上游能力 ID 时映射到 `sdlc-100-spec`，不是 `sdlc-sdlc`。
其余能力严格使用 `naming-map.json`；目录名、SKILL.md 的 name、工作流引用、
提示文本、宿主命令引用与测试期望必须同步。宿主调用前缀和插件 namespace
仍按各自真实契约处理，不因共享名称就假定参数替换或调用策略完全相同。

旧入口到当前入口的映射示例：

```text
sdlc-specify        -> sdlc-100-spec
sdlc-analyze        -> sdlc-310-xchk
sdlc-checklist      -> sdlc-210-huma
sdlc-converge       -> sdlc-500-conv
/sdlc:sdlc-plan     -> /sdlc-ai-spec:sdlc-200-plan
```

最后一项是 Claude 插件调用身份随机器标识一起迁移的示例，不是三个宿主
通用的调用字符串。产品显示名不能直接充当包含空格的机器标识。

### 2.2.1 HUMA 的编号与语义

上游 `checklist` 的公共 ID 为 `sdlc-210-huma`，替代历史入口 `sdlc-320-huma`。
210 表达 PLAN 后、TASK 前的推荐位置，不是新增前置条件，也不改变锁定的上游
命令集合和执行契约。只同步名称、入口路径、调用引用和展示顺序；不支持旧编号
作为运行时别名，也不新增 510 后置验收能力。

中文职责为“需求质量评审清单生成”。“Human”表示评审责任归属，不表示在实现后
人工测试产品。HUMA 检查需求质量；XCHK 只读分析规格/方案/任务；CONV 检查实际
实现并仅追加差距任务。三者不能相互替代为同一种验收。HUMA 不依赖完整任务清单，
但继续遵守原版前置脚本；不强制 TASK 等待 HUMA。生成或追加的新条目保持未勾选；
评审者明确要求后 Agent 才协助评估。IMPL 读取清单并在存在未勾选项时询问是否继续，
不得改成自动打勾或不可人工决定继续的硬阻断。

已有 `.sdlc`、自定义清单与模板、任务和历史文档不因改名自动改写；显式审查历史
自定义覆盖中的命令引用。安装方式与版本/缓存核验见 [INSTALLATION.md](INSTALLATION.md)。
推荐路径与后续评审边界见 [USAGE.md](USAGE.md)。

### 2.3 产品文案与英文正文

我们交付的入口、生成流程、模板、帮助、错误提示和常规使用文档统一使用
本项目名称。诸如 `Spec Kit project` 的产品性称呼应换成 `SDLC AI SPEC project`。
普通英文动词需按语义改写，例如 `specify the requirements` 可改为
`define the requirements`，不能机械替换成产品名称。

规范性词语（MUST、SHOULD、只读、追加等）、检查对象、责任归属、任务编号
以及输入输出契约不得因此改变。正文改写需要可审查的明确映射，不通过删除
段落、任意空白归一化或宽泛忽略规则来让独立比较通过。

### 2.4 路径与正式产物

`.sdlc` 已是本产品简称，继续保留。`spec.md`、`plan.md`、`tasks.md`、
`memory/constitution.md`、`checklists/requirements.md` 等是既有产物路径契约，
不属于旧产品品牌，不因 Skill 名变化而自动改名。产出物名称或正文中包含的
旧产品/能力标记则必须同步转换。

未来确需为正式产物增加编号或更改路径，应先给出完整路径映射，并一并更新
解析器、模板、覆盖模板和引用；不能只改标题或生成文件。CLAR 更新已有规格，
XCHK 是只读分析，CONV 追加已有任务，不为凑齐阶段文件而改变这些行为。

## 3. 保留真实来源，但不把来源 ID 当作产品入口

以下资料中的上游名称具有来源意义，不执行产品化替换：

- `src/upstream/`：保持与锁定上游逐字节一致，包括原始命令名和源码路径。
- `upstream.lock.json`：保留真实仓库、提交、文件路径和哈希，不伪造来源。
- `LICENSE`、`NOTICE`、生成包的 `UPSTREAM.json`：保留版权、许可与真实引用。
- 独立基线验证中确实调用的上游 CLI、来源差异账本和明确的旧数据检测案例：
  必须标明这是上游验证或兼容性资料，不是本产品使用方式。

`source_id: specify` 等映射值是上游来源 ID，不是生成后的公开 Skill 名。
上游源码可以不动来降低升级成本，但这不允许构建出的产品继续泄漏旧调用
名称、未替换占位符或让用户误用上游命令。不要以“上游原文不能改”为理由，
把应转换的生成文案保留下来；应在生成层显式转换。

例外必须按文件、字段或用途可解释地列出，不能笼统把整个 dist 排除出检查。
已有版权不因产品作者为 Blade 而被删除。实际 Git author/committer 与产品作者
分开记录，不把元数据更新描述成仓库转移或提交身份修复。

## 4. 升级迁移流程

后续维护 `tools/port.py`、`tools/render.py`、`tools/build.py`、`tools/upgrade.py`
及独立验证时，必须先读取本文件。适用原则也应在修改的转换函数附近注明，
引用本契约，避免未来仅照搬上游生成器把旧名字重新带回来。

1. 在独立候选中读取锁定的上游原文；保留原始来源资料，禁止覆盖已接受目录。
2. 使用确定性、按上下文分类的映射生成自己的源码投影和安装包；不在安装时
   临时改名，也不手工修改已经生成的 wrappers、bindings 或 workflows。
3. 同步全部引用、三个宿主清单、根 marketplace、程序变量、用户提示和文档。
   生成层与运行层职责不混淆；迁移不能改变包根/项目根隔离及路径安全规则。
4. 独立核对上游实际输出与转换后的行为；名称映射是有限、可审查的差异，
   不是跳过正文比较、脚本差分测试或失败对照的理由。
5. 重复生成必须字节确定；输出中残留的旧产品标记、悬空引用和未知命令必须
   报告。检查整个调用链，而不只搜索 README 或 SKILL.md 文件名。
6. 验证证据保存在 checkout 之外，绑定准确 source SHA、生成树/包摘要、命令、
   结果和未执行项；只有对应版本的证据可用于接受。

## 5. 行为边界

INIT 保留现有幂等补全行为，不覆盖已有数据。RULE 保留项目规则维护职责；
XCHK 严格只读；HUMA 生成评审者拥有的需求质量清单；CONV 仅追加差距任务，
不直接实现代码，无发现时不产生空的收敛章节。

命名映射不授权 RULE 自动初始化、改变宿主调用策略或自动迁移旧项目数据。
不能把预留名称写成已经安装，也不能把命名测试通过写成行为兼容性通过。

## 6. 实现与精确例外

生成实现集中在 `tools/naming.py`，消费本目录的映射；`port.py` 在保留原始
锚点校验后转换程序声明与调用，`render.py` 先复现原文再转换产品名称，
`build.py` 使用编号 ID 生成 Skill、工作流文件及 binding 键。loader 接收
完整公开 Skill ID，不再接收上游 capability ID。11 个 loader 入口与独立 CUT、REFINE、LOOP 共用
`dist/skills/`；独立入口来源于 `src/skills/` 对应目录，不进入上游命令映射或 loader 绑定。
所有入口均使用宿主默认展示和调用选择策略，
不增加执行后的写入或跨阶段授权。

除前文示例，运行标识还包括 `format_speckit_command -> format_sdlc_command`、
`SPECKIT_EXTENSIONS/REGISTRY/MANIFEST/TMPL -> SDLC_EXTENSIONS/REGISTRY/MANIFEST/TMPL`；
这些只是现有模板解析逻辑的标识投影，不启用扩展或预设子系统。生成正文中的
`before_specify/after_specify` 是事件键，保持原名，不因品牌清理修改机器契约。

安装包旧标记允许范围为：LICENSE、NOTICE、UPSTREAM.json 的真实来源信息；
BUILD.json 的原始输入路径；SKILL.md 元数据中的 `author` 与 `source` 来源字段；
README 的版权与来源段；初始化器中 `.specify` 旧数据检测与
`speckit_version` 既有来源键；原始 `before_specify/after_specify` 事件键。
这些例外按字段/代码位置验证，不把整个 scripts、adapters 或 dist 排除。

旧环境变量不作为别名保留；也不增加整类 `SPECIFY_*` 拒绝条件。不相关
变量沿用上游忽略行为，正式调用明确使用 SDLC_*。现有 `.sdlc` 数据、
已有模板覆盖和已生成文档不被安装动作或重复 INIT 擅自改写。

## 7. 统一入口与本地 STATUS

所有入口位于 `dist/skills`；不生成宿主私有包装。三个 UI/选择字段不交付，
宿主默认行为不在业务等价范围，流程内授权仍受约束。元数据未知的新执行语义
仍须审查，不可随 UI 字段一起删除。

`source_id: null, local_id: status` 表示本地只读辅助能力；公开 ID 固定为
`sdlc-status`。编号入口遵循四字母代号约定。`sdlc-410-loop` 是本地需求级编排入口，
其独立映射位于 `independent_skills`。
STATUS 不加入上游核心 COMMANDS，也不接受伪造的上游 STATUS 占位符。
运行时 Bash 核心诊断清单保持既有十项；STATUS 通过只读采集器输出建议，不
借该核心脚本执行或注册流程。loader 的显式能力清单为 11 项。
