# Getting started with AIxCoding-CLI

This tutorial shows how to install AIxCoding-CLI and use agents to complete a development task in a working directory.

Enter `/workspace new <name>` to create a workspace for related folders and conversations. The bottom status bar shows the current workspace, and the sidebar **Workspace** page groups conversations by workspace.

## 1. Install AIxCoding-CLI

The CLI ships six installers. Before installing, download the matching one for your operating system from the download page `http://aicoding.s.bocsys.cn/#/homeDown/index`:

| Platform | Installer |
|---|---|
| Windows (x64) | `AIxCoding-cli-windows-x64-v<version>.exe` |
| Windows (ARM64) | `AIxCoding-cli-windows-arm64-v<version>.exe` |
| macOS (Intel) | `AIxCoding-cli-macos-x64-v<version>.pkg` |
| macOS (Apple silicon) | `AIxCoding-cli-macos-arm64-v<version>.pkg` |
| Kylin OS / UnionTech OS (x64) | `AIxCoding-cli-linux-x64-v<version>.deb` |
| Kylin OS / UnionTech OS (ARM64) | `AIxCoding-cli-linux-arm64-v<version>.deb` |

### Windows

1. Double-click the downloaded installer and run it. If your system blocks installation or cannot verify the publisher, stop: check the package signature, or compare its SHA256 digest with one obtained independently from a trusted release channel (see [Build information](../guides/daily-use/build-info.md)); if you cannot verify the source or the installer is still blocked, contact support.
2. The setup wizard is in English. Follow the prompts and click **Install** to start; the installation offers no choices for the install location or other options. After you click **Install**, if an earlier version is installed the wizard may ask whether to replace the existing commands; choose **Yes**. Your settings and sessions are kept.
3. When the installation completes, click **Finish** to close the wizard, and then open a new terminal.

### macOS

1. Double-click the downloaded `.pkg` package to open the Install AIxCoding-CLI wizard, which walks through the Introduction, Destination Select and Installation Type pages.
2. If macOS says the package cannot be verified, stop and handle it as above: check the package signature or its SHA256 digest; if you cannot verify the source or the installer is still blocked, contact support.
3. On the Installation Type page click Install, and click Close once the installer reports that the installation succeeded.

### Kylin OS / UnionTech OS

1. Double-click the downloaded `.deb` package to open the installer.
2. When the installer says that authentication is required to install the package, select your user, enter your password, and click Authorize.
3. Click Install and wait until it reports that the installation succeeded; if it says the same version is already installed, you can click Reinstall.

### Verify the installation

```shell
aixcoding-cli --version
```

The command should print the AIxCoding-CLI version number. The installer configures the command entry automatically.

- Kylin OS / UnionTech OS (Linux): the program is installed to `/opt/aixcoding-cli`; open a new terminal and the `aixcoding-cli` command is ready to use.
- Windows: open a new terminal after installation; if the installer reported that updating the user PATH failed, add `%LOCALAPPDATA%\chrys\bin` to your user `PATH` manually.
- macOS: the program is installed to `/usr/local/lib/aixcoding-cli`; open a new terminal and the `aixcoding-cli` command is ready to use.

On Kylin OS / UnionTech OS or macOS, if the version shown does not match the one you just installed, an old installation's command is most likely still in `~/.local/bin`: run `command -v aixcoding-cli` first to confirm the path actually being hit and check which old command it is before deleting — verify with `/usr/bin/aixcoding-cli --version` (Kylin OS / UnionTech OS) or `/usr/local/bin/aixcoding-cli --version` (macOS) to compare versions.

> **Start instructions**: after installation, start AIxCoding-CLI from a terminal with the `aixcoding-cli` command; you can also open it from the Start menu (Windows), the Applications folder (macOS) or the app menu (Kylin OS / UnionTech OS).

### Uninstall AIxCoding-CLI

Uninstall by install method:

- Windows: open Settings → Apps → Installed apps (Apps & features on Windows 10), find AIxCoding CLI and uninstall it, like any regular Windows program.
- Kylin OS / UnionTech OS (Linux): run `sudo apt remove aixcoding-cli`.
- macOS: delete AIxCoding-CLI from Applications, then delete the `/usr/local/lib/aixcoding-cli` folder and the `aixcoding-cli` and `aixcoding` command files in `/usr/local/bin`; the last two deletions require administrator permission.

Do not use the `aixcoding-cli uninstall` command for any of these three installs: on Kylin OS / UnionTech OS and macOS it does not remove the files the package wrote to system directories, and on Windows it leaves the entry in Installed apps and the Start-menu shortcut behind.

AIxCoding-CLI keeps its data in `~/.chrys` (`%APPDATA%\chrys` on Windows): your settings, API keys, model profiles, agents, skills, sessions and more. Uninstalling keeps this folder; delete it manually if you want to remove everything in it as well.

## 2. Start AIxCoding-CLI in a working directory

Open a terminal (PowerShell on Windows) and enter the `aixcoding-cli` command to start AIxCoding-CLI.

To start it in a specific working directory, first go to that directory (replace `<working-directory>` with the actual path of your working directory):

```shell
cd <working-directory>
```

then enter the start command:

```shell
aixcoding-cli
```

To switch directories after startup, enter `/chdir`; see [Working directory](../guides/daily-use/workspaces.md) for details.

AIxCoding-CLI first prints `Starting AIxCoding-CLI...` and shows a loading screen while it gets ready. When the main screen appears, it keeps showing that it is loading until the agent is ready.

## 3. Use agents

### Select an agent

AIxCoding-CLI provides two main agents by default: Q&A Agent and Code Agent. Both can read the project, analyze code, and discuss approaches, but they have different roles and tools. Q&A Agent primarily provides read-only capabilities for understanding projects, explaining code, and analyzing problems. Code Agent can modify files and run commands, making it suitable for writing, reviewing, refactoring, debugging, and validating code.

You can switch agents when no agent task is running. Type `#` in the input field to display the agent list above it. Select an agent by clicking it, or use the up and down arrow keys and press Enter. You can also click the agent name in the status bar above the input field to switch agents in the agent selection dialog.

### Use Q&A Agent

Q&A Agent helps you understand a project, analyze code, trace implementations, and discuss approaches **without modifying the project**. It answers based on the project contents and aims to provide evidence you can trace back to its source.

After switching to **Q&A Agent**, type `/new` in the input field and press Enter to start a new session.

The following examples assume the current project is a to-do app and illustrate how to use the agents. Adapt the questions and tasks to your own project.

```text
Analyze the task list implementation and propose a plan for adding a "Clear completed tasks" feature. Explain which files need to change and the implementation steps.
```

Q&A Agent may search for files, read their contents, or run read-only commands. Open the work process to see them. Tool calls appear as cards, grouped under one header while the agent works through them. While they run, the header shows what the agent is doing; once they are done, it says what the calls did, by kind, for example `▸ Read 3 files · searched for 2 patterns · ran 1 command`, and ends with how many failed or were interrupted, if any, which stay in view when the window is too narrow for the whole line. When the agent made a single call there and it succeeded, the header says what that call did instead, for example `▸ Read src/app.py` or `▸ Ran zsh command: Run the tests`; a path inside the folder you work in is shown relative to it. While the agent waits with `sleep`, the header shows why and counts down the time left, for example `Sleeping: Waiting for CI · 29s left`; to stop waiting, open the work process and the cards, then click **Skip**. Once done, it says how long the agent slept and why, for example `▸ Slept 23s: Waiting for CI`. Click the header to show or hide the cards. After completing its analysis, the agent presents an implementation plan.

### Use Code Agent

Code Agent handles tasks that require **modifying files, running commands, and validating results**. It reads the relevant code first, then implements, debugs, or refactors it as requested.

After Q&A Agent provides an implementation plan, you can switch to **Code Agent** in the same session. Switching agents preserves the current session's context, so Code Agent can continue the development task using the existing plan:

```text
Implement the "Clear completed tasks" feature using the plan we just discussed. Modify the code and run the necessary tests.
```

If an approval dialog appears, review the tool call before approving it. Pay particular attention to the command, target files, and scope of its effects, and approve only when they match your expectations. For the behavior of each approval mode, see [Configure approval modes](../guides/configuration/approval.md).

When the task is complete, review the agent's final response and use `/diff` to browse the file changes recorded in the current session. Then use Git or another version control tool to inspect the complete working directory changes. Confirm that the feature works correctly, the necessary tests pass, and there are no unrelated changes. Once you have verified the changes, you can commit them.

### Ask about AIxCoding-CLI itself

You can ask the agent about AIxCoding-CLI in the input field, for example:

- "What features does AIxCoding-CLI offer?"
- "How do I configure an MCP server in AIxCoding-CLI?"
- "How does AIxCoding-CLI's context compaction work?"

The agent looks up the answer in the user guide that comes with your installed version and tells you which pages it used. If a feature described in the guide is not turned on for the current agent, the answer says so. If the agent cannot read files, it tells you that it could not check the guide.

To read the guide yourself, type `/help` or press **F8**.

### Write multi-line messages

Press **Enter** to send a message, and **Shift+Enter**, **Ctrl+Enter** or **Ctrl+J** to start a new line. Press **Ctrl+O** to write in a larger editor.

Some terminals, including macOS's built-in Terminal and some tmux setups, can't tell Shift+Enter or Ctrl+Enter apart from Enter and send the message instead. Use Ctrl+J there.

In other multi-line fields, **Enter** and **Shift+Enter** start a new line. In the Ctrl+O editor, press **Ctrl+O** or **Ctrl+Enter** to commit.

### Attach images, quote the conversation and paste long text

Paste a screenshot or an image, or drop an image file into the message box, and it shows as **[Image #1]**. Select part of the conversation with the mouse to show **Quote │ Copy**. Click **Quote** to insert **[Quote #1]** at the cursor, or click **Copy** to put the selected text on the clipboard. Opening prompt history with **Ctrl+R** hides the buttons and keeps the selection. Long pasted text, more than 800 characters or six lines or more (fewer in a very short terminal), shows as **[Pasted text #1 +5 lines]**. Keep typing around them as usual; each message numbers each kind from 1. In `/diff`, point at a line to reveal 💬, click its number to write a comment (Shift+Enter for a new line), then press Enter to add it to the message box; click 💬 to edit, and return to chat to send. The quote also carries the line before and after it; click the label to preview it, with 💬 on the quoted line.

Click an image or quote label for a read-only preview. A label is edited as one piece: the cursor steps over it, and Backspace or Delete removes all of it. Click a pasted-text label to edit that text in the prompt editor; it stays folded while it is still long. Press **Ctrl+O** to open the prompt editor on the full text to be sent: save without changes to keep the labels; after any change, the message box shows the full text. Press **Ctrl+Z** to undo a save that changed the message.

When you send, each label is replaced by what it stands for: the images go to the model with your message, pasted text goes back where its label was, and a quote goes on lines of its own as a block quote, so any headings, lists or code in it stay inside the quote. A quote is what someone else said, so an `@file` or `` !`command` `` in it does nothing: it is sent with a backslash in front so it stays plain text. Pasted text counts as your own words and works like typed text. Your message, and what you bring back with the Up arrow or from prompt history, shows that full text rather than the labels. After you send a message, press **Ctrl+Z** in the empty message box to get the whole message back, labels included.

### Read and copy replies

All agents' replies support Markdown, formulas and Mermaid diagrams. Formulas in your own messages are not rendered as math.

Lists and quotes can contain headings, tables, code and formulas.

Single-line math is written with `$...$` or `\(...\)`. Display formulas in `math` code blocks, `$$...$$` or `\[...\]` can show fractions, matrices and aligned equations. Ordinary text, prices and shell variables keep their Markdown formatting. Formulas that are unsupported or too wide are shown as complete, wrapped source.

For example, `$x^{n+1}$` displays as xⁿ⁺¹ and `$90^\circ$` displays as 90°.

Mermaid code blocks appear as diagrams; choose **Open full diagram** to view and scroll the full result. Some diagrams are simplified with a notice; unsupported diagrams stay as source.

AIxCoding-CLI folds thinking, text between tool calls and tool groups into one line while the agent works. The line shows the latest activity, then summarizes the process when the agent starts its reply after the steps finish. Click it to see each step, then click the heading or the vertical line along the left to fold the process again. If a tool asks a question or a sub-agent pauses for your input, its tool group appears below the folded line. When the turn ends with a reply, an interruption or an error, the process folds again and the heading summarizes any tool calls.

When the model service returns readable thinking, a folded row above the reply shows **Thinking**. As text arrives, the row adds an estimated token count and then the recent speed, for example `Thinking (3.2k tokens · 70 tok/s)`. The figures appear in muted text and update once a second. When thinking ends, the row shows **Thought:** followed by the opening words. After opening the process, click it at any time, even while the model is still writing, to unfold it and read it in full, or to fold it again (`/fold` folds or unfolds all complete thinking, tool groups, text between tool calls and compaction summaries at once). Once the model moves on to a tool call or its reply, the thinking folds, as tool groups do; so does text the model writes before a tool call, to one line showing how it begins. Thinking has no **Copy** button, and copying replies leaves it out.

While the agent writes, a muted **Replying…** row in the transcript shows the current segment’s estimated token count and recent speed. Click it to read the reply as it streams, and click the header again to collapse it. Text between tool calls keeps its place and becomes an expandable row showing its opening words. When the turn finishes, the full reply replaces the progress row and appears at the end of the turn with a thick green bar. It stays below any messages you sent during the turn when you reopen the session. Once the final reply arrives, clicking **Interrupt** leaves the completed turn intact. When you open the process, a short guide marks the start of its first step. A blank row below the last folded step carries the outer guide to the bottom.

Mouse selection copies what is displayed, without adding newlines for screen wrapping. Use **Copy** beside the message header to copy the original Markdown and LaTeX. Reopening an older conversation uses the current rendering.

## 4. End the session

To finish using AIxCoding-CLI, type `/exit` or press `Ctrl+Q` to exit.

## 5. Next steps

You have installed AIxCoding-CLI and learned the basics of Q&A Agent and Code Agent, including how to use them together in the same session to complete a development task.

You can continue exploring:

- [Configure models](../guides/configuration/models.md) to create, clone, and manage the models you use; models assigned by the administrator are ready to use as they are
- [Configure agents](../guides/configuration/agents.md) to create or modify agents and set their instructions, models, tools, and sub-agents
- [Working directory](../guides/daily-use/workspaces.md)
- [Configure approval modes](../guides/configuration/approval.md)
- Extend AIxCoding-CLI with skills and MCP

---
