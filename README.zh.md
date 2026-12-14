<div align="center">

<img src="Assets/icon-1024.png" width="120" alt="QuoteSight 图标">

# QuoteSight 有据可查

**AI 给你的每个说法，都有原文里的一句话作后盾，在本地 PDF 里眼见为实**

写东西时，最耗大脑 CPU 的，是想起“这句话到底是哪篇文章说过的”，再一篇篇翻回去找。读东西时，碰到储备知识不够、有点怕去读的内容，比如一份财报、一个新行业的报告，甚至一本外文书，光是开个头就很难。有了 AI 的辅助，它就像你的一个 buddy，跟你一起进入心流模式。

![macOS](https://img.shields.io/badge/macOS-Apple_Silicon_%7C_Intel-000000?style=flat-square&logo=apple&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Local](https://img.shields.io/badge/索引-完全本地-0A84FF?style=flat-square)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue?style=flat-square)](LICENSE)

[English](README.md) · **中文**

[亮点](#亮点) · [为什么用它](#ai-说这篇支持你原句在哪) · [使用](#使用) · [工作区](#工作区按你在做的事来组织文献) · [安装](#安装) · [数据与隐私](#数据与隐私) · [更多细节](#更多细节)

</div>

## 亮点

- **有 AI 陪你精读。** 简介卡片，加上核心观点、方法和值得注意的段落的高亮，每处带一条说明；你自己的高亮和生词表也放在旁边。
- **用自己的话检索话题。** 找出支持、反驳你论点或提供背景的原句，每篇文章有相关度分数。
- **每个话题一个笔记本。** 把检索和精读里想留的原句收进来，每句写上自己的笔记，再排好顺序。到做 文献synthesis 的时候，材料都在一处。
- **PDF 原文自动高亮，一目了然。** AI 给的引文和高亮直接标在 PDF 原页上，原句在哪一眼就能看到。每句引文都是你自己 PDF 里的原句，和原文核对过。
- **本地索引，脚本生成。** 你电脑上的脚本提取 PDF 的文字并建好索引，不用 AI，不花 token。之后的 AI 精读和话题检索都建立在它上面，所以更省 token。
- **Claude 和 Codex 一键切换。** 两边用同一套 prompt。模型和强度都能选，状态栏显示当前引擎的额度。[详见](#一键切换-claude-和-codex额度看得见)
- **不只是文献。** 改一下精读 prompt，就能读财报、行业报告或者一本书。

## AI 说这篇支持你，原句在哪？

现在有了 AI，它可以帮你读。但它告诉你“这篇支持你的观点”，你敢直接信吗？

QuoteSight 其实就是给 AI 搭了一个框架：AI 给出的每个结论，都要落到你文献里的原句上；每一句原句，都能在你本地 PDF 的原页上高亮打开。结果靠不靠谱，你自己就能做 quality check，眼见为实。读文献本身也不用再一个人硬啃，它就像读书会里坐在你旁边的那个人，陪你一起读。我们希望读文献、写文章这件事能让你开心一点：在这个很容易变成煎熬的过程里，在互动中（哪怕是和 AI）有挖掘知识的乐趣。

<p align="center"><img src="Assets/workspace-map.zh.png" width="100%" alt="QuoteSight 一览：文件夹的文献拉进工作区，在工作区里精读和检索话题，两者叠在同一份 PDF 上"></p>

## 使用

[装好](#安装)以后，双击 *Start*（或运行 `quotesight-app`），QuoteSight 会在浏览器里打开。先在左上角选一个工作区，再在顶栏中间选一个任务。

### 精读一篇文献

选**精读**，在左边列表里点一篇文献。AI 还没读的时候，中栏会说明精读要做什么，并估算这次大概花多少 token；右边的 PDF 上还没有任何标记。

<img src="Assets/use/closeread-1-before.zh.png" width="100%" alt="精读之前：右边打开了文献，中栏是精读按钮和 token 估算">

点**精读**。AI 把整篇读一遍（这篇 21 页的文献不到一分钟），写出**简介**卡片，写法就像你给同事讲这篇文章：

- **最上面加粗的一句**：这篇文章发现了什么。
- **问题**：它要解决什么，为什么重要。
- **数据**和**方法**：它基于什么材料；每种方法都用通行的名字，同一种方法在不同文献里打的是同一个标签。
- **主要发现**和**论证脉络**：每一条都链到它依据的高亮，点页码就跳到原文那一段。
- **值得追问的问题**：局限，以及值得和其他研究对比的地方。

文献还会得到几个主题标签，显示在标签页上方，可以自己改。

<img src="Assets/use/closeread-2-intro.zh.png" width="100%" alt="精读之后：简介页显示一句话总结、问题和数据，文献多了几个主题标签">

**高亮**页列出 AI 划出的所有段落，分三类：**核心观点**（琥珀色实线）、**方法与证据**（绿色虚线）和**值得注意**（紫色点线），每处都有要点和一句点评。点一处，PDF 就滚到同一句话，用同样的样式高亮。列表上方的按钮可以只看某一类，**术语**页解释文中的专业术语。

<img src="Assets/use/closeread-3-highlights.zh.png" width="100%" alt="高亮页：中栏选中第一条核心观点，同样的句子在 PDF 上用琥珀色下划线标出，放大图里看得更清楚">

精读只花一次 token。之后再打开这篇不再花，你自己的笔记和高亮也都跟着它。

### 检索话题

选**检索话题**，像平时说话那样写下你的论点，比如“机器学习可以根据测井数据预测储层质量”，回车。在搜索框旁边的菜单里选检索方式：
- **Claude** 或 **Codex**：精准，每次一到两分钟。
- **快速**：不用 agent，一两秒，不花 token，由 embedding 模型标出最相关的句子。

agent 会在你的范围里从几个角度去搜。第一轮找到的文章少于你设的上限，它会换一批说法再搜一轮，然后停下。它不凑数：真正相关的只有十二篇，你就拿到十二篇。

左栏每篇文章都标出它的原句和你论点的关系（*支持*、*反驳*或*背景*），以及满分 10 的相关度。点一篇文章，在中栏读它的原句；点一句，PDF 上就高亮出来。每句引文都会和原文核对：找不到的直接去掉，接近但对不上的标成*未核验*。

<p align="center"><img src="Assets/use/search-quote.zh.png" width="100%" alt="检索机器学习和储层质量：左栏是带相关度的文章，中栏是标为支持的原句，点开的那句在 PDF 上划了下划线，放大图里看得更清楚"></p>

<!-- 演示视频：在演示文库上用 Claude 检索一次，等待部分加速。中文版也用这个英文视频。 -->

https://github.com/user-attachments/assets/ec4061db-249d-4a06-9734-713ab81bf8a1

### 觉得某篇该出现却没出现，或排得太低

- **看更多相关文章**（左栏底部）：列出检索排名里接下来的几篇，不花 token。点某篇的**加入结果**，agent 会通读这一篇，挑出相关的句子，并标明每句是支持、反驳还是背景。加进来的文章会存进这次检索的历史。
- **读更多句子**（中栏）：让 agent 从当前这篇里再找几句。可以填一个数字，留空就由 agent 决定找多少。
- **★ 更相关**：觉得这篇比它现在的位置更相关时点它。agent 会多读它几句，然后重新排名，和它相似的文章名次会上升，卡片上的绿色、红色箭头表示名次上升或下降了几位。它自己排第几，取决于新读到的句子有多相关，标记本身不会直接把它排到第一。

### 标注你自己的高亮

在 PDF 上选中文字，点 PDF 上方的*支持*、*反驳*或*背景*（或选区旁弹出的菜单），高亮就按这个颜色存下来。这样可以按每篇文章和你论点的关系做标记，之后还能找回这段原文。不选文字时点一下颜色，可以改这个颜色和透明度。每行带行号的 accepted manuscript 也能正常高亮。

### 不只是文献：改精读 prompt

每个工作区都可以有自己的精读 prompt。点左上角的范围菜单，选**文库和项目…**，在工作区卡片上点**精读 prompt**。里面有两段：**高亮**决定 AI 划哪些句子，**简介卡片**决定卡片写什么。把关注点换掉就行，比如读财报时看收入、风险和业绩指引，读书时看每一章的论证。返回的格式不变，所以高亮和简介卡片照常能用。**恢复内置 prompt** 可以改回原来的，新的 prompt 只对保存之后精读的文件生效。

<p align="center"><img src="Assets/use/prompt-editor.zh.png" width="60%" alt="工作区卡片上的精读 prompt 按钮，下面是 prompt 编辑框，有高亮和简介卡片两个标签"></p>

### 一键切换 Claude 和 Codex，额度看得见

点左下角的模型标签（比如 `[sonnet | medium]`）打开选择框。**引擎**一栏点一下，就在 Claude 和 Codex 之间切换。检索、精读和聊天在两边用的是同一套 prompt，工作区自己的精读 prompt 也照样生效，不用重新设置。下面再选模型和强度。Codex 的模型列表直接来自 Codex CLI，出了新模型不用更新 QuoteSight 也能选。

状态栏显示的是当前引擎的额度：你 Claude 或 Codex 订阅的 5 小时和每周用量，以及离重置还有多久。一边快用完了，就切到另一边接着用。

<p align="center"><img src="Assets/use/engine-switch.zh.png" width="100%" alt="从状态栏打开的选择框：引擎选了 Codex，模型选了 gpt-6.2-sol，下面是强度；底部状态栏显示 Codex 的 5 小时和每周额度"></p>

## 工作区：按你在做的事来组织文献

<!-- GIF：新建工作区、加入文件夹、写一条标签规则、缩小范围。 -->

大家很自然的做法，是把文献分门别类放进不同的文件夹。但文件夹管的只是文献“放在哪”，工作区管的是“拿来做什么”。一个工作区就对应你手上的一块工作，比如论文的某一章、某个课题。你需要几个文件夹，就放进几个。工作区里还可以给文献打标签，自己手动打也行，按关键词规则自动打也行，有点像 Zotero 的管理方式。工作区旁边还有个“范围”，决定 AI 读哪些文献：范围划得越小，回答越聚焦，token 也越省。

QuoteSight 也可以和 Elicit、Consensus 这类在线文献检索网站搭配着用（它们是在网上已发表的论文里帮你找）。你在那边找到、下载下来的文章，放进工作区的文件夹，就会和你其他的文献一起建进索引。

## 同一份 PDF 上的两个任务

<!-- GIF 1：精读一篇文献（介绍卡片、高亮、收一个术语）。GIF 2：检索一个话题并点开引文。GIF 3：把检索叠到精读上。 -->

- **精读，就像读书会。** AI 陪你把一篇文献过一遍：先用一段话告诉你这篇在讲什么，再把核心论点、方法和值得注意的段落划出来，每处都附一句说明。碰到想学的术语，顺手收进生词本。你也可以随时在上面划自己的高亮、写自己的笔记。
- **检索话题。** 你的观点哪怕还很模糊，也像平时说话那样写下来就行。AI 会把它拆成几条具体的检索，找回支持、反驳或提供背景的原句，每一句都标好出处。
- **两者可以叠在一起。** 精读一篇文献的时候，可以把之前某次检索从这篇里摘出来的引用，叠到同一份 PDF 上。这篇文章和你的论点是什么关系，一眼就看出来了。
- **不只是文献。** 改一下工作区的精读 prompt，QuoteSight 也能读一份财报、一个新行业的报告、一本外文书，或者任何你感兴趣、但因为储备知识不够而有点怕去读的东西，高亮和简介会按这类文本的重点来做。见[改精读 prompt](#不只是文献改精读-prompt)。

## 为什么可信，为什么省 token

- **引用都是原句。** QuoteSight 会把每句引文和 PDF 原文逐字比对：找不到的直接去掉，接近但对不上的标成*未核验*。点一下引文，就能在原页上看到它高亮出来。
- **建索引不花 token。** 索引是在你自己电脑上建的，按关键词和意思各建一套，PDF 只读不改。
- **AI 只读相关的部分。** 检索的时候，交给 AI 的只是和你的问题相关的几十段，而不是整篇 PDF。所以一次完整的检索，用的 token 往往比让 agent 读一篇长论文还少。精读每篇只花一次 token，之后再打开就不花了。
- **文件留在本地。** 只有用到 AI 的那几步会把文字发出去，走的是你自己的 Claude Code 或 Codex 登录（或你用 `prompts/add_model.md` 接入的服务商）。检索时发你的观点和挑出来的段落，精读时发这篇文献的文字。

## 安装

用 QuoteSight 的人，手上一般已经有 AI coding agent 了，所以安装也交给它就行。把这个仓库给它，跟它说：

> 按 https://github.com/ZJ-Gao/QuoteSight 里的 `prompts/setup_with_ai.md`，帮我安装 QuoteSight。

agent 会帮你下载 QuoteSight，问你几个问题（PDF 在哪、索引放哪、界面用什么语言），建好索引，试一次检索，最后在浏览器里打开 QuoteSight。每一步要装软件之前，它都会先问你。硬盘要留大约 3 GB，索引每 100 篇文献约 30 MB。

QuoteSight 原生适配的是 **Claude Code**，所以我们也推荐用它。**Codex CLI** 也能用。用别的 agent 也没问题，`setup_with_ai.md` 里写 Claude Code 的地方，换成你自己的 agent 就行。不过 AI 功能的效果就取决于你的 agent 了。想让 AI 功能跑在 Claude 和 Codex 以外的服务上（比如 Gemini、通过 Ollama 跑的本地模型，或者用 API key），把 [`prompts/add_model.md`](prompts/add_model.md) 贴给你的 agent。

<details>
<summary><b>自己动手安装</b></summary>

### 开始前的选择

安装时会问四个问题，可以先想好：

| 问题 | 选项 | 拿不准就选 |
|---|---|---|
| **1. 你的系统** | macOS 或 Windows | 自动识别 |
| **2. 用哪个 coding agent** 跑 AI 功能 | Claude Code、Codex，或者不用 | 你平时在用的那个。不用的话，快速搜索照样能用 |
| **3. PDF 放在哪里** | 任意文件夹，包括子文件夹 | 你平时放文献的文件夹 |
| **4. 索引放在哪里** | 任意文件夹 | 默认位置（QuoteSight 文件夹里的 `data`）。不要放在 PDF 文件夹里，也不要放在云同步的文件夹里 |

### macOS

1. **Python 3.10 或更新。** 在终端里运行 `python3 --version` 查看版本。版本太旧或者没有的话，从 [python.org](https://www.python.org/downloads/) 安装（或者运行 `brew install python`）。
2. **下载 QuoteSight。** 在终端里运行：
   ```sh
   git clone https://github.com/ZJ-Gao/QuoteSight.git
   cd QuoteSight
   ```
   也可以在 GitHub 页面点绿色的 *Code* 按钮下载 ZIP，解压后用 `cd` 进入这个文件夹。
3. **运行安装脚本**，回答四个问题：
   ```sh
   ./scripts/install.sh
   ```
4. **启动**：双击 QuoteSight 文件夹里的 `Start.command`。第一次运行会下载 embedding 模型（约 550 MB）并给你的 PDF 建索引，然后在浏览器里打开看板。之后再打开，只处理新增或改动过的 PDF。

> [!TIP]
> 如果 macOS 第一次拦下 `Start.command`，右键点它，选"打开"，再点一次"打开"。

### Windows

1. **Python 3.10 或更新。** 从 [python.org](https://www.python.org/downloads/windows/) 安装，安装时勾选 *Add python.exe to PATH*。
2. **下载 QuoteSight。** 在 GitHub 页面点绿色的 *Code* 按钮下载 ZIP 并解压，或者用 Git：
   ```powershell
   git clone https://github.com/ZJ-Gao/QuoteSight.git
   cd QuoteSight
   ```
3. **运行安装脚本**：在 QuoteSight 文件夹里打开 PowerShell，运行下面这行，然后回答四个问题：
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\install.ps1
   ```
4. **启动**：双击 `Start.bat`。第一次运行会下载 embedding 模型并建索引，然后在浏览器里打开看板。

> [!TIP]
> 有 NVIDIA 显卡的话，在第 3 步之前先装好 CUDA 版的 PyTorch（[pytorch.org](https://pytorch.org/get-started/locally/)），建索引会快很多。没有的话就用处理器算，慢一些，但能用。

### Coding agent（可选）

要用 AI 功能，先装好下面其中一个，并在终端里登录一次：
- **Claude Code**：见 [docs.anthropic.com/claude-code](https://docs.anthropic.com/en/docs/claude-code)，装好后运行一次 `claude` 登录。
- **Codex CLI**：见 [github.com/openai/codex](https://github.com/openai/codex)，装好后运行一次 `codex` 登录。

QuoteSight 直接用你现有的登录和订阅，不需要 API key。

想在 Claude 和 Codex 之间，或者在它们的不同模型之间切换，用状态栏的选择框就行（见上面的“一键切换 Claude 和 Codex”）。选的模型和强度会存进设置里的 `claude_model`、`codex_model` 和对应的 `_effort`，上次用的引擎 QuoteSight 也会记住。

</details>

## 数据与隐私

- **本地**：PDF 和索引都留在你的电脑上，QuoteSight 也只有你的电脑能打开（`127.0.0.1`）。
- **AI 功能**会把文字发给 Anthropic 或 OpenAI（或你接入的服务商），按你账户的条款处理：检索时发你的输入和挑出的段落，精读时发这篇文献的文字。快速搜索什么都不发。
- **Crossref** 只收到 DOI 和简短的标题文字；只有你在设置里填了邮箱，才会附上邮箱。
- **从头开始**：删掉你选的索引文件夹就行。

## 更多细节

命令行、工作原理和常见问题都收在下面，需要时点开。

<details>
<summary><b>命令行</b></summary>

在 macOS 上，命令前面加 `.venv/bin/`（比如 `.venv/bin/quotesight-search`）；在 Windows 上加 `.venv\Scripts\`。

```sh
quotesight-search -t -p "turbidity currents triggered by river floods"     # 易读格式，按文章汇总
quotesight-search -c -n 8 "submarine fans during sea-level highstand"       # 紧凑格式，给 agent 用
quotesight-search --ask -t "hyperpycnal flows can feed deep-water fans"     # 用 agent 做精准搜索
quotesight update                                                      # 加入新增或改动的 PDF
```

| 命令 | 作用 |
|---|---|
| `quotesight setup` | 重新回答四个问题 |
| `quotesight update` | 处理新增或改动的 PDF，移除已删除的，查标题和作者 |
| `quotesight doctor` | 检查安装和配置 |
| `quotesight stats` / `errors` | 数量和体积；解析失败、扫描版和重复的 PDF |
| `quotesight-search [选项] "查询"` | `-p` 按文章汇总，`-t` 易读，`-c` 紧凑，`-n` 结果数，`-f` 主题文件夹，`--ask` 精准搜索 |
| `quotesight-app` | 打开看板 |

</details>

<details>
<summary><b>让你的 coding agent 来搜你的文献库</b></summary>

安装向导最后会打印一段说明，里面有 `quotesight-search` 的完整路径。把它贴进 `CLAUDE.md`（Claude Code）或 `AGENTS.md`（Codex），或者用 [`prompts/agent_instructions.md`](prompts/agent_instructions.md) 里更完整的版本。之后你的 agent 会先搜索引，再决定开不开 PDF。读 10 段检索结果大约 5000 token，比直接读 PDF 少 10 到 50 倍，因为 PDF 的每一页都是以文字加图片的形式发给模型的。

</details>

<details>
<summary><b>工作原理</b></summary>

1. **提取文字**：用 [pdf-inspector](https://github.com/firecrawl/pdf-inspector) 把每个 PDF 按页转成 Markdown，它也能识别扫描页。每页切成约 300 词的段落，所以每段都知道自己在第几页。参考文献列表和目录不参与搜索。
2. **查重**：如果一个 PDF 一半以上的段落已经属于另一个 PDF，QuoteSight 只保存一份，并列出它的其他位置。
3. **两套索引**：关键词索引（SQLite FTS5，BM25 排序）负责精确的名称和术语；语义索引用 [nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) 生成的向量，负责找到换了说法但意思相同的段落。embedding 模型在你的电脑上运行，可以用 Apple 芯片、NVIDIA 显卡或处理器。
4. **检索**：一个查询同时走两套索引，两个排名用 reciprocal rank fusion 合并。文章旁边的百分比是它在这次结果里的相对分数，用来比较文章，不是概率。
5. **标题和作者**：QuoteSight 从前两页找到 DOI，去 [Crossref](https://www.crossref.org/) 查询，只有查回来的标题能在 PDF 里找到才采用。查不到时，用文件名。
6. **精准搜索**：coding agent 把你的输入拆成 2 到 4 条具体的查询。QuoteSight 连同你的原话一起检索，再把整体上排名靠前的每篇文章最相关的一段也补进去，一并交给 agent。agent 挑出原句，每句标上立场、相关度并写一句说明。如果这些句子涉及的文章少于你设的上限，agent 会换个角度写几条新查询，QuoteSight 再读一轮。agent 只拿到文字，没有任何工具，也不能读写文件。提示词是 `quotesight/prompts/` 里的 Markdown 文件，可以按你的领域修改。
7. **核验**：QuoteSight 把每句和原段落比对，允许文字提取时插进句子中间的脚注或分栏。agent 把句子挂在错误段落上时，会在文库里找到它并改挂到正确的段落；哪里都找不到的会被去掉，接近但不完全吻合的标为*未核验*。
8. **分数和排名**：每篇文章最多有三个 0 到 1 的分数，满分 10 的相关度是它们的平均乘 10：整篇文章和输入、各条查询的匹配程度；agent 对它的句子的相关度判断；以及你标记文章之后，按被标记文章调整的相似度（Rocchio 相关反馈，计算时不用文章自己的句子，所以标记不会自己把它抬上去）。这些都在你的电脑上用索引算出，不花 token。
9. **高亮**：[pdf.js](https://mozilla.github.io/pdf.js/) 渲染页面的文字层，原句在文字层里逐字定位，所以高亮可以从一行的中间开始、在中间结束。accepted manuscript 的行号会夹在文字层的单词之间，第一次匹配失败时，看板会忽略数字再匹配一次。有些老 PDF 的字体编码会让文字层变成乱码，这时看板会提示这一页没法高亮。

</details>

<details>
<summary><b>配置文件</b></summary>

安装向导把 `config.toml` 写到 `~/.config/quotesight/`（macOS）或 `%APPDATA%\quotesight\`（Windows）。重新运行 `quotesight setup` 可以修改主要选项，也可以直接编辑这个文件，[`config.example.toml`](config.example.toml) 里有每个选项的说明。最可能要改的几项：

- **主题文件夹**：PDF 文件夹下的第一层子文件夹会成为可以筛选的主题。`topic_pattern` 可以只索引名字符合规则的文件夹。
- **Agent 的模型和 effort**：`claude_model`、`claude_effort`、`codex_model`、`codex_effort`（默认 Sonnet，medium）。
- **文献库描述**：一句话说明你的领域，会写进给 agent 的提示词。

QuoteSight 不接入笔记软件。如果想从结果直接打开自己的笔记（比如 Obsidian），可以让你的 coding agent 加一个按钮；看板只有一个文件，`quotesight/static/index.html`。

</details>

<details>
<summary><b>体积与速度</b></summary>

在一台 Apple 芯片的 MacBook 上，用 565 篇 PDF（4.8 GB）测得：

| 步骤 | 结果 |
|---|---|
| 提取文字 | 565 篇共约 50 秒 |
| 生成向量（第一次） | 约 48 分钟；之后每篇新 PDF 几秒 |
| 索引体积 | 约 3.1 万段，约 160 MB |
| 搜索 | 看板里不到 0.1 秒；快速模式加上标句子约 1 到 2 秒；命令行约 6 秒，主要花在加载模型 |
| 精准搜索 | 约一到两分钟 |

</details>

<details>
<summary><b>常见问题</b></summary>

- **`'NomicBertModel' object has no attribute 'get_extended_attention_mask'`**：装上了更新版本的 `transformers`。运行 `.venv/bin/pip install "transformers==4.48.3" "sentence-transformers==3.4.1"`（Windows 用 `.venv\Scripts\pip`）。
- **搜不到某篇 PDF**：`quotesight errors` 会列出扫描版（没有文字层）和读取失败的 PDF。
- **找不到 `claude` 或 `codex`**：先安装，在终端里登录一次，再运行 `quotesight doctor`。
- **看板打不开**：可能有别的程序占用了 8765 端口，运行 `quotesight-app --port 8780`。

</details>

<details>
<summary><b>致谢</b></summary>

| 项目 | 用途 | 许可 |
|---|---|---|
| [pdf-inspector](https://github.com/firecrawl/pdf-inspector)（Firecrawl） | PDF 文字提取和扫描页识别，索引里的全部文字都来自它 | MIT |
| [nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5)（Nomic AI） | embedding 模型 | Apache 2.0 |
| [sentence-transformers](https://github.com/UKPLab/sentence-transformers) | 运行 embedding 模型 | Apache 2.0 |
| [SQLite FTS5](https://www.sqlite.org/fts5.html) | 关键词索引 | 公有领域 |
| [pdf.js](https://github.com/mozilla/pdf.js)（Mozilla） | 渲染 PDF，提供高亮用的文字层 | Apache 2.0 |
| [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) | 标题、作者、期刊、DOI | 开放元数据 |
| [FastAPI](https://github.com/fastapi/fastapi) 和 [Uvicorn](https://github.com/encode/uvicorn) | 本地网页服务 | MIT、BSD |
| [Claude Code](https://docs.anthropic.com/en/docs/claude-code) 和 [Codex CLI](https://github.com/openai/codex) | 可选的精准搜索 | 各自的条款 |

原句和 PDF 文字层的逐字对齐，参考了 Obsidian 插件 [PDF++](https://github.com/RyotaUshio/obsidian-pdf-plus) 的选区链接做法。

</details>

## 许可证

© 2026 ZJ-Gao。本项目以 [GNU Affero 通用公共许可证 v3.0](LICENSE) 或任何更新版本开源：可以使用、修改和分享，也可以商用，但如果分发修改后的版本，或把它作为网络服务提供给别人用，就必须以同一许可证公开源代码。2026-12-08 之前发布的版本仍按 MIT 许可证。上面用到的模型和第三方库各有自己的许可。
