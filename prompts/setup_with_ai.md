# Prompt: set up QuoteSight with an AI coding agent

Give your coding agent the repository link and ask it to follow this file, or paste everything below the line into it. QuoteSight is built for Claude Code; Codex CLI works too. With another agent, read "Claude Code" below as your own agent. Fill in the answers at the top first, or leave them blank and the agent will ask.

---

Set up QuoteSight on my computer. Show me each command before you run anything that installs software or writes outside the QuoteSight folder.

My answers (ask me for any that are blank):
- Where to put the QuoteSight folder (skip if you are already in it):
- Coding agent for the AI features, close reading and topic search (claude, codex or none):
- Folder that holds my PDFs:
- Folder for the index (blank = `data` inside this folder):
- Board language (en, or zh for Chinese and English):

Steps:
0. If the current folder is not a QuoteSight checkout, clone https://github.com/ZJ-Gao/QuoteSight.git into the folder I chose (or download and unzip the ZIP if Git is missing), and work from there.
1. Detect the system (macOS or Windows) and check that Python 3.10 or newer is installed. If not, tell me how to install it and stop.
2. Install into `.venv` in this folder: on macOS `python3 -m venv .venv` then `.venv/bin/python -m pip install -e .`; on Windows `py -m venv .venv` then `.venv\Scripts\python.exe -m pip install -e .`. On Windows with an NVIDIA GPU, offer to install the CUDA build of PyTorch first.
3. Run `quotesight setup` from `.venv` and give it my answers.
4. List the first two levels of folder names in my PDF folder (names only, no file contents). If some first-level folders are not topics, propose a `topic_pattern` for the config file that setup printed, and ask me before changing it.
5. Run `quotesight doctor` and fix anything marked MISSING.
6. Run `quotesight update`. The first run downloads the embedding model (about 550 MB); expect several minutes per 100 papers for the vectors on a laptop. Report `quotesight stats` and anything listed by `quotesight errors`.
7. Test `quotesight-search -t -p "<a topic from my library>"`, and, if I chose an agent, `quotesight-search --ask -t "<a claim from my field>"`. Show me the output.
8. Offer to add the instruction that setup printed (or `prompts/agent_instructions.md`) to my global `CLAUDE.md` or `AGENTS.md`. Show me the text before writing it.
9. Start QuoteSight with `.venv/bin/quotesight-app` (macOS) or `.venv\Scripts\quotesight-app.exe` (Windows); it opens in the browser. Tell me that later I can double-click `Start.command` (macOS) or `Start.bat` (Windows), which also brings the index up to date.
10. Walk me through my first workspace: in the scope button at the top left, choose *Library and projects…*, then *+ New workspace*, give it a name and a short description of the papers, and add my PDF folder (or some of its subfolders). Then show me the two tasks in the middle of the top bar, *Close read* and *Search a topic*.

Do not move, rename or delete any of my PDFs. QuoteSight only reads them.
