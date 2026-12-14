<div align="center">

<img src="Assets/icon-1024.png" width="120" alt="QuoteSight icon">

# QuoteSight

**Every answer the AI gives you, backed by a sentence you can see in your own PDFs**

When you write, the draining part is remembering which paper said what and digging back through your PDFs to find the sentence. When you read something you lack the background for, like a financial report, a report on an industry new to you or a book in another language, just getting started can feel daunting. Either way, having the AI alongside is like working with a buddy who gets into a flow state with you.

![macOS](https://img.shields.io/badge/macOS-Apple_Silicon_%7C_Intel-000000?style=flat-square&logo=apple&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Local](https://img.shields.io/badge/index-fully_local-0A84FF?style=flat-square)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue?style=flat-square)](LICENSE)

**English** · [中文](README.zh.md)

[Highlights](#highlights) · [Why QuoteSight](#the-ai-says-a-paper-supports-your-point-show-me-where) · [Use](#use) · [Workspaces](#workspaces-organize-papers-by-the-work-you-use-them-for) · [Install](#install) · [Privacy](#data-and-privacy) · [More details](#more-details)

</div>

## Highlights

- **Close read with an AI beside you.** An introduction card and highlights of the core claims, methods and notable passages, each with a note, next to your own highlights and a vocabulary list.
- **Search a topic in your own words.** Quotes that support your argument, refute it or give context, with a relevance score for each paper.
- **A notebook for each topic.** Keep the quotes you want from a search or a close read, add your own note to each and put them in order, so the material is in one place when you come to the synthesis.
- **The original sentence, highlighted in the PDF.** The AI's quotes and highlights are marked on the PDF page itself, so you see the original text at a glance. Each quote is a sentence from your own PDFs, matched against the text.
- **A local index, built by a script.** A script on your computer extracts and indexes the text of your PDFs, with no AI and no tokens. Later close reads and topic searches build on it, so they use fewer tokens.
- **Claude code or Codex, one click apart.** Both use the same prompts. Pick the model and effort, and the status bar shows the usage of the engine you picked. [More](#switch-between-claude-and-codex-and-watch-your-usage)
- **Not only papers.** Change the close-read prompt to read a financial report, an industry report or a book.

## The AI says a paper supports your point. Show me where.

AI can now read for you, but when it says a paper supports your point, can you take its word for it?

QuoteSight gives the AI a framework to work in. Every answer rests on original sentences from your own papers, and a click opens each one highlighted on its page of your local PDF, so you can run the quality check yourself. QuoteSight also reads papers with you, so close reading becomes more interactive and less of a chore. We want reading and writing papers to feel a little happier: in a process that can easily become a grind, the back-and-forth, even with an AI, makes digging for knowledge fun.

<p align="center"><img src="Assets/workspace-map.en.png" width="100%" alt="QuoteSight at a glance: folders feed a workspace, where you close read papers and search a topic, and see both on one PDF"></p>

## Use

Once it is [installed](#install), double-click *Start* (or run `quotesight-app`), and QuoteSight opens in your browser. Pick a workspace at the top left, then one of the two tasks in the middle of the top bar.

### Close read a paper

Choose **Close read** and click a paper in the list on the left. Before the AI has read it, the middle column says what a close read does and estimates the tokens it will use, and the PDF on the right has no marks yet.

<img src="Assets/use/closeread-1-before.en.png" width="100%" alt="Before a close read: the paper is open on the right, and the middle column shows the Close read button with a token estimate">

Click **Close read**. The AI reads the whole paper once (this 21-page paper took under a minute) and writes the **Intro** card, laid out the way you would brief a colleague:

- **The bold line at the top**: what the paper finds, in one sentence.
- **Question**: the problem it takes on and why it matters.
- **Data** and **Methods**: what it works from, with each method under its standard name, so the same method carries the same tag across papers.
- **Main findings** and **How it builds its case**: each item links to the highlights it rests on. Click a page link to jump to the passage.
- **Questions to check**: limitations and points worth comparing with other work.

The paper also gets topic tags, shown above the tabs, which you can edit.

<img src="Assets/use/closeread-2-intro.en.png" width="100%" alt="After a close read: the Intro tab shows the one-line summary, the question and the data; the paper has new topic tags">

The **Highlights** tab lists every passage the AI marked, in three kinds: **core claim** (amber, solid underline), **method and evidence** (green, dashed) and **notable** (purple, dotted), each with a key point and a note. Click one, and the PDF scrolls to the same sentence, highlighted in the same style. The buttons above the list show one kind at a time, and the **Terms** tab explains the technical terms in the paper.

<img src="Assets/use/closeread-3-highlights.en.png" width="100%" alt="The Highlights tab: the first core claim is selected in the middle, and the same sentences are underlined in amber on the PDF page, enlarged in the inset">

A close read costs tokens once. Opening the paper again is free, and your own notes and highlights stay with it.

### Search a topic

Choose **Search a topic**, type your argument the way you would say it, for example "machine learning can predict reservoir quality from well data", and press Enter. Pick how the search runs in the menu next to the search box:
- **Claude** or **Codex**: precise, about one to two minutes per search.
- **Quick**: no agent, one to two seconds and no tokens. The embedding model marks the most relevant sentences instead.

The agent searches your scope from several angles. If the first round finds fewer papers than your limit, it runs a second round with new wording and then stops. It does not pad the list: if only twelve papers bear on the argument, you get twelve.

Each paper on the left shows how its quotes bear on your argument (*supports*, *refutes* or *context*) and a relevance score out of 10. Click a paper to read its quotes in the middle, and click a quote to see it highlighted on the PDF. Every quote is checked against the original text: a quote that cannot be found there is removed, and a close but imperfect match is marked *unverified*.

<p align="center"><img src="Assets/use/search-quote.en.png" width="100%" alt="A search for machine learning and reservoir quality: papers with relevance scores on the left, quotes labeled supports in the middle, and the clicked quote underlined on the PDF page, enlarged in the inset"></p>

<!-- Demo video: a Claude search on the demo library, with the waiting sped up. -->

https://github.com/user-attachments/assets/ec4061db-249d-4a06-9734-713ab81bf8a1

### When a paper you expected is missing, or too low

- **More related papers** (bottom of the left column) lists the next papers in the search ranking and uses no tokens. Choose **Add to results** on one and the agent reads the whole paper, picks its relevant quotes and labels each as supports, refutes or context. Papers added this way stay in that search's history.
- **Read more quotes** (middle column) asks the agent for more quotes from the open paper. Enter a number, or leave it empty and the agent decides how many.
- **★ More relevant**: click it when a paper is more relevant than its place suggests. The agent reads more quotes from it, then the ranking is recalculated. Papers similar to it move up, and a green or red arrow on each card shows how many places it moved. The paper's own place depends on how relevant its new quotes are, so the mark does not put it first by itself.

### Mark your own highlights

Select text on the PDF page, then click *supports*, *refutes* or *context* in the bar above the PDF (or in the menu at the selection). The highlight is saved in that color, so you can mark passages by how they bear on your argument and find them again later. With nothing selected, click a color to change that color and its opacity. Highlights also work on accepted manuscripts, where line numbers run through the text.

### Not only papers: change the close-read prompt

Each workspace can have its own close-read prompt. Open the scope menu at the top left, choose **Library and projects…**, and click **Close-read prompt** on the workspace. It has two texts: **Highlights** decides what the AI marks, and **Introduction card** decides what the card covers. Change the focus, for example to revenue, risk and guidance in a financial report, or to the argument of each chapter in a book. The format of the answer stays the same, so the highlights and the card work as before. **Built-in prompt** brings back the original, and a new prompt applies to the files you close-read after you save it.

<p align="center"><img src="Assets/use/prompt-editor.en.png" width="60%" alt="The workspace card with its Close-read prompt button, and the prompt editor below it with the Highlights and Introduction card tabs"></p>

### Switch between Claude and Codex, and watch your usage

Click the model label at the bottom left (for example `[sonnet | medium]`) to open the picker. **Engine** switches between Claude and Codex in one click. Search, close reading and chat use the same prompts on both, including a workspace's own close-read prompt, so nothing needs setting up again. Below it, pick the model and the effort. The Codex models come from the Codex CLI itself, so a new model shows up without updating QuoteSight.

The status bar shows the usage of the engine you picked: the 5-hour and weekly windows of your Claude or Codex plan, and the time until each resets. When one engine is close to its limit, switch to the other and keep working.

<p align="center"><img src="Assets/use/engine-switch.en.png" width="100%" alt="The picker opened from the status bar: Engine with Codex selected, the Codex models with gpt-6.2-sol selected, and the effort levels; the status bar below shows the Codex 5-hour and weekly usage"></p>

## Workspaces: organize papers by the work you use them for

<!-- GIF: create a workspace, add a folder, write a tag rule, narrow the scope. -->

Folders are where your papers are stored, and a workspace is where you use them. Set up one workspace for each piece of work, such as a thesis chapter or a project, and add as many of your folders as it needs. Inside a workspace you can tag papers yourself or let keyword rules tag them, much as you would in Zotero. The scope next to the workspace then decides which papers the AI reads. A narrower scope gives more focused answers and uses fewer tokens.

QuoteSight also works alongside search tools such as Elicit or Consensus, which find published papers across the web. Download the papers you find there into a workspace folder, and they are indexed with the rest of your library.

## Two tasks on the same PDF

<!-- GIF 1: close read a paper (introduction card, highlights, add a term). GIF 2: search a topic and click a quote. GIF 3: overlay the search on the close read. -->

- **Close read, like a reading group.** The AI writes a short introduction to the paper and highlights its core claims, its methods and the passages worth noticing, each with a note. Terms you want to learn go into a vocabulary list. Feel free to make your own highlights and notes there too.
- **Search a topic.** Type your idea the way you would say it. The AI turns it into a few precise searches and returns verbatim quotes that support it, refute it or give context, each with its source.
- **Both at once.** While close reading a paper, overlay the quotes an earlier search took from it, and see at a glance how the paper bears on your argument.
- **Not only papers.** Rewrite a workspace's close-read prompt, and QuoteSight can read a financial report, a report on an industry new to you, a book in another language or anything else you are curious about but hesitant to start, with highlights and an introduction that focus on what matters in that kind of text. See [Change the close-read prompt](#not-only-papers-change-the-close-read-prompt).

## Why you can trust it, and why it saves tokens

- **Quotes are original sentences.** QuoteSight matches each quote against the PDF text. A quote it cannot find is dropped, and a close but imperfect match is marked *unverified*. Click a quote to see it highlighted on its page.
- **The index costs no tokens.** It is built on your computer, by keyword and by meaning. Your PDFs are only read, not changed.
- **The AI reads only what is relevant.** A search hands the AI only the few dozen passages that bear on your question. As a result, a full search often uses fewer tokens than an agent reading one long paper. A close read costs tokens once per paper, and opening it again is free.
- **Your files stay local.** Only the AI features send text out, through your own Claude Code or Codex login (or the provider you added with `prompts/add_model.md`): your idea and the selected passages for a search, and the paper's text for a close read.

## Install

The AI coding agent you already use can install QuoteSight for you. Paste this into it:

> Install QuoteSight for me from https://github.com/ZJ-Gao/QuoteSight, following its `prompts/setup_with_ai.md`.

The agent downloads QuoteSight, asks you a few questions (where your PDFs are, where to keep the index, the interface language), builds the index, tests a search and opens QuoteSight in your browser. It asks before each step that installs software. Plan on about 3 GB of free disk space and roughly 30 MB per 100 papers for the index.

QuoteSight is built for **Claude Code**, which we recommend, and **Codex CLI** works as well. Another agent can follow the same setup prompt if it reads its own name wherever the prompt says Claude Code. How well the AI features then work depends on that agent. To run them on a provider other than Claude or Codex (for example Gemini, a local model through Ollama, or an API key), paste [`prompts/add_model.md`](prompts/add_model.md) into your agent.

<details>
<summary><b>Install by hand</b></summary>

### Before you start

The installer asks four questions. Decide these first:

| Question | Options | If unsure |
|---|---|---|
| **1. Your system** | macOS or Windows | detected automatically |
| **2. Your coding agent** for the AI features | Claude Code, Codex, or none | the one you already use. With none, the quick search still works |
| **3. Where your PDFs are** | any folder, including its subfolders | the folder you already keep papers in |
| **4. Where to keep the index** | any folder | the default (`data` inside the QuoteSight folder). Avoid the PDF folder and cloud-synced folders |

### macOS

1. **Python 3.10 or newer.** In Terminal, `python3 --version` shows the version. If it is older or missing, install Python from [python.org](https://www.python.org/downloads/) (or run `brew install python`).
2. **Get QuoteSight.** In Terminal:
   ```sh
   git clone https://github.com/ZJ-Gao/QuoteSight.git
   cd QuoteSight
   ```
   Or download the ZIP from the green *Code* button on GitHub, unzip it, and `cd` into the folder.
3. **Run the installer** and answer the four questions:
   ```sh
   ./scripts/install.sh
   ```
4. **Start**: double-click `Start.command` in the QuoteSight folder. The first run downloads the embedding model (about 550 MB) and indexes your PDFs before the board opens in your browser. Later runs only index new or changed PDFs.

> [!TIP]
> If macOS blocks `Start.command` the first time, right-click it, choose *Open*, then *Open* again.

### Windows

1. **Python 3.10 or newer.** Install it from [python.org](https://www.python.org/downloads/windows/) and tick *Add python.exe to PATH* in the installer.
2. **Get QuoteSight.** Download the ZIP from the green *Code* button on GitHub and unzip it, or with Git:
   ```powershell
   git clone https://github.com/ZJ-Gao/QuoteSight.git
   cd QuoteSight
   ```
3. **Run the installer** in PowerShell from the QuoteSight folder and answer the four questions:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\install.ps1
   ```
4. **Start**: double-click `Start.bat`. The first run downloads the embedding model and indexes your PDFs before the board opens in your browser.

> [!TIP]
> With an NVIDIA graphics card, indexing is much faster if you install the CUDA build of PyTorch before step 3 ([pytorch.org](https://pytorch.org/get-started/locally/)). Without one, indexing runs on the processor, which is slower but works.

### Coding agent (optional)

For the AI features, install one of these and log in once from a terminal:
- **Claude Code**: [docs.anthropic.com/claude-code](https://docs.anthropic.com/en/docs/claude-code), then run `claude` once to log in.
- **Codex CLI**: [github.com/openai/codex](https://github.com/openai/codex), then run `codex` once to log in.

QuoteSight uses your existing login or subscription, so you need no API key.

To switch between Claude and Codex or between their models, use the picker in the status bar (see [Switch between Claude and Codex](#switch-between-claude-and-codex-and-watch-your-usage)). The model and effort you pick are saved as `claude_model`, `codex_model` and their `_effort` settings, and QuoteSight remembers the engine you used last.

</details>

## Data and privacy

- **Local**: your PDFs and the index stay on your computer, and only your computer can open QuoteSight (`127.0.0.1`).
- **AI features** send text to Anthropic or OpenAI (or the provider you added), under your account's terms: your input and the selected passages for a search, and the paper's text for a close read. Quick search sends nothing.
- **Crossref** receives DOIs and short title text, and an email address only if you add one in the settings.
- **Start over**: delete the index folder you chose.

## More details

For the command line, the inner workings and troubleshooting, open the sections below.

<details>
<summary><b>Command line</b></summary>

On macOS, run the commands with `.venv/bin/` in front (for example `.venv/bin/quotesight-search`); on Windows, with `.venv\Scripts\` in front.

```sh
quotesight-search -t -p "turbidity currents triggered by river floods"     # readable, grouped by paper
quotesight-search -c -n 8 "submarine fans during sea-level highstand"       # compact, for agents
quotesight-search --ask -t "hyperpycnal flows can feed deep-water fans"     # precise search with your agent
quotesight update                                                      # add new or changed PDFs
```

| Command | What it does |
|---|---|
| `quotesight setup` | answer the four questions again |
| `quotesight update` | index new or changed PDFs, drop deleted ones, fetch titles and authors |
| `quotesight doctor` | check the setup |
| `quotesight stats` / `errors` | counts and size; PDFs that failed, are scanned, or are duplicates |
| `quotesight-search [options] "query"` | `-p` group by paper, `-t` readable, `-c` compact, `-n` number of results, `-f` topic folder, `--ask` precise search |
| `quotesight-app` | open the board |

</details>

<details>
<summary><b>Let your coding agents search your library</b></summary>

At the end of setup, QuoteSight prints a short instruction with the full path to `quotesight-search`. Paste it into your `CLAUDE.md` (Claude Code) or `AGENTS.md` (Codex), or use the longer version in [`prompts/agent_instructions.md`](prompts/agent_instructions.md). Your agents then search the index before opening PDFs. Reading ten returned passages costs about 5,000 tokens, ten to fifty times less than reading the PDFs, because each PDF page is sent as text plus an image.

</details>

<details>
<summary><b>How it works</b></summary>

1. **Text**: each PDF is converted to Markdown page by page with [pdf-inspector](https://github.com/firecrawl/pdf-inspector), which also detects scanned pages. Every page is split into passages of about 300 words, so each passage keeps its page number. Reference lists and tables of contents are left out of searches.
2. **Duplicates**: when more than half of a PDF's passages already belong to another PDF, QuoteSight stores the paper once and lists its other file locations with it.
3. **Two indexes**: a keyword index (SQLite FTS5, BM25 ranking) for exact names and terms, and a semantic index of [nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) vectors for passages that say the same thing in other words. The embedding model runs on your computer: on Apple silicon, an NVIDIA card or the processor.
4. **Search**: a query runs through both indexes, and the two rankings are merged by reciprocal rank fusion. The percentage next to a paper is its share of the scores in that result list. It is useful for comparing papers but is not a probability.
5. **Titles and authors**: QuoteSight takes a DOI from the first two pages, looks it up on [Crossref](https://www.crossref.org/) and uses the record only if its title appears in the PDF. Otherwise it falls back on the file name.
6. **Precise search**: your coding agent turns the input into two to four specific queries. QuoteSight searches with these queries and with your original wording, adds the best passage of every paper that ranks high for the whole input, and passes all of these passages to the agent. The agent returns verbatim quotes, each with a stance, a relevance and a note. If the quotes cover fewer papers than your limit, the agent writes a few new queries from a different angle and QuoteSight runs one more round with them. The agent receives only text and has no tools or file access. The prompts are plain Markdown in `quotesight/prompts/`, so you can adapt them to your field.
7. **Checking**: QuoteSight compares every quote with its passage, allowing for footnotes or column breaks that text extraction puts inside a sentence. A quote the agent attached to the wrong passage is looked up in the library and moved to the right one. A quote that exists nowhere is dropped, and a close but imperfect match is marked *unverified*.
8. **Score and ranking**: each paper gets up to three scores between 0 and 1, and its relevance out of 10 is their mean times 10. The first score is how well the whole paper matches the input and every query, and the second is how relevant the agent judged its quotes. The third appears once you mark papers and is a similarity adjusted toward the papers you marked (Rocchio relevance feedback). The adjustment leaves out a paper's own quotes, so marking cannot lift it by itself. The combination is computed on your computer from the index and uses no tokens.
9. **Highlight**: [pdf.js](https://mozilla.github.io/pdf.js/) renders the page's text layer, and the board matches the quote in it character by character, which lets the highlight start and end partway through a line. Accepted manuscripts put a line number between the words of the text layer. When the first match fails, the board matches again with digits ignored. In some older PDFs, the font encoding garbles the text layer, and the board then reports that it cannot highlight the page.

</details>

<details>
<summary><b>Settings file</b></summary>

Setup writes `config.toml` to `~/.config/quotesight/` on macOS or `%APPDATA%\quotesight\` on Windows. Run `quotesight setup` again to change the main choices, or edit the file directly. [`config.example.toml`](config.example.toml) explains every option, and these are the ones you are most likely to change:

- **Topic folders**: the first-level subfolders of your PDF folder become topics you can filter by. `topic_pattern` limits indexing to matching folder names.
- **Agent model and effort**: `claude_model`, `claude_effort`, `codex_model`, `codex_effort` (default: Sonnet, medium effort).
- **Library description**: one phrase about your field, used in the agent's prompt.

QuoteSight does not link to note-taking apps. To open results in your own notes (for example in Obsidian), ask your coding agent to add a button; the board is a single file, `quotesight/static/index.html`.

</details>

<details>
<summary><b>Size and speed</b></summary>

Measured on an Apple silicon MacBook with 565 PDFs (4.8 GB):

| Step | Result |
|---|---|
| Text extraction | about 50 seconds for all 565 PDFs |
| Embedding (first run) | about 48 minutes; afterwards seconds per new PDF |
| Index on disk | about 160 MB for about 31,000 passages |
| Search | under 0.1 seconds on the board; Quick mode about 1 to 2 seconds with sentence marking; about 6 seconds from the command line, mostly loading the model |
| Precise search | about one to two minutes |

</details>

<details>
<summary><b>Troubleshooting</b></summary>

- **`'NomicBertModel' object has no attribute 'get_extended_attention_mask'`**: a newer version of `transformers` is installed. Run `.venv/bin/pip install "transformers==4.48.3" "sentence-transformers==3.4.1"` (Windows: `.venv\Scripts\pip`).
- **Search does not find a PDF**: `quotesight errors` lists scanned PDFs, which have no text layer, and PDFs that could not be read.
- **`claude` or `codex` not found**: install it, log in once in a terminal, then run `quotesight doctor`.
- **The board does not open**: another program may be using port 8765. Run `quotesight-app --port 8780`.

</details>

<details>
<summary><b>Acknowledgements</b></summary>

| Project | Used for | License |
|---|---|---|
| [pdf-inspector](https://github.com/firecrawl/pdf-inspector) (Firecrawl) | PDF text extraction and scan detection, and the source of all indexed text | MIT |
| [nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) (Nomic AI) | embedding model | Apache 2.0 |
| [sentence-transformers](https://github.com/UKPLab/sentence-transformers) | running the embedding model | Apache 2.0 |
| [SQLite FTS5](https://www.sqlite.org/fts5.html) | keyword index | public domain |
| [pdf.js](https://github.com/mozilla/pdf.js) (Mozilla) | PDF rendering and the text layer for highlights | Apache 2.0 |
| [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) | titles, authors, journals, DOIs | open metadata |
| [FastAPI](https://github.com/fastapi/fastapi) and [Uvicorn](https://github.com/encode/uvicorn) | the local web server | MIT, BSD |
| [Claude Code](https://docs.anthropic.com/en/docs/claude-code) and [Codex CLI](https://github.com/openai/codex) | optional precise search | their own terms |

The character-level matching of quotes to the PDF text layer follows the selection links of the [PDF++](https://github.com/RyotaUshio/obsidian-pdf-plus) Obsidian plugin.

</details>

## License

© 2026 ZJ-Gao. Released under the [GNU Affero General Public License v3.0](LICENSE) or any later version: you may use, change and share it, including commercially, but if you share a changed version, or offer one to others as a network service, you must make its source available under the same license. Versions released before 2026-12-08 remain under the MIT License. The models and libraries above have their own licenses.
