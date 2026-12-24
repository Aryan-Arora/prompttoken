import { Code, PageLink } from "./GuideParts.jsx";
import { CLAUDE_MCP_COMMAND } from "../brand.js";

export const sections = [
  ["what-it-does", "What it does"],
  ["before-you-start", "Before you start"],
  ["claude-code", "Claude Code"],
  ["claude-desktop", "Claude Desktop"],
  ["cursor", "Cursor"],
  ["vscode", "VS Code"],
  ["other-tools", "Other tools"],
  ["check-it-works", "Check it works"],
  ["tools", "Tools"],
  ["allowed-files", "Which files it can read"],
  ["privacy-cost", "Privacy and cost"],
  ["update-remove", "Update, turn off, remove"],
  ["troubleshooting", "Fix problems"],
];

const UVX_JSON = `{
  "mcpServers": {
    "toksnip": {
      "command": "uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"]
    }
  }
}`;

const VSCODE_JSON = `{
  "servers": {
    "toksnip": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"]
    }
  }
}`;

const DESKTOP_ENV_JSON = `{
  "mcpServers": {
    "toksnip": {
      "command": "uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"],
      "env": {
        "TOKSNIP_ALLOWED_DIRS": "/Users/you/Documents:/Users/you/Projects"
      }
    }
  }
}`;

const DESKTOP_WINDOWS_JSON = `{
  "mcpServers": {
    "toksnip": {
      "command": "uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"],
      "env": {
        "TOKSNIP_ALLOWED_DIRS": "C:\\\\Users\\\\you\\\\Documents;C:\\\\Users\\\\you\\\\Projects"
      }
    }
  }
}`;

const DESKTOP_FULLPATH_JSON = `{
  "mcpServers": {
    "toksnip": {
      "command": "/Users/you/.local/bin/uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"]
    }
  }
}`;

const PIP_JSON = `{
  "mcpServers": {
    "toksnip": {
      "command": "toksnip-mcp"
    }
  }
}`;

const MERGED_JSON = `{
  "mcpServers": {
    "some-other-server": {
      "command": "..."
    },
    "toksnip": {
      "command": "uvx",
      "args": ["--from", "toksnip", "toksnip-mcp"]
    }
  }
}`;

const CLAUDE_USER_ENV_COMMAND =
  "claude mcp add --scope user toksnip -e TOKSNIP_ALLOWED_DIRS=/Users/you/Documents:/Users/you/Projects -- uvx --from toksnip toksnip-mcp";

const CLAUDE_WINDOWS_ENV_COMMAND =
  'claude mcp add --scope user toksnip -e "TOKSNIP_ALLOWED_DIRS=C:\\Users\\you\\Documents;C:\\Users\\you\\Projects" -- uvx --from toksnip toksnip-mcp';

export default function McpGuide({ navigate }) {
  return (
    <>
      <section id="what-it-does">
        <h2>What it does</h2>
        <p>
          Toksnip's MCP server adds Toksnip to your AI tool. Claude Code, Claude Desktop, Cursor, VS Code and
          other MCP-capable tools can then use Toksnip's tools when you ask. You do not type <code>/prompts</code>{" "}
          or any other slash command. You ask in plain words, and your AI tool decides when to call a Toksnip tool.
        </p>
        <p>Examples of requests you can type:</p>
        <dl className="info-details">
          <div>
            <dt>Logs</dt>
            <dd>“Read logs/app.log with Toksnip and tell me why the payments failed.”</dd>
          </div>
          <div>
            <dt>Documents</dt>
            <dd>“Use Toksnip to read the files in docs/ and give me the main points.”</dd>
          </div>
          <div>
            <dt>Prompt preview</dt>
            <dd>
              “Preview a shorter version of this prompt with Toksnip and show the token counts. Do not use it yet.”
            </dd>
          </div>
          <div>
            <dt>Tokenizers</dt>
            <dd>“Which tokenizers does Toksnip have?”</dd>
          </div>
        </dl>
        <p>
          The MCP server does not add a keyboard shortcut. Mac users who want a shortcut that previews and copies a
          shortened prompt can install the Toksnip Mac app: <PageLink href="/download" navigate={navigate}>Get the app</PageLink>.
          The app is a separate program.
        </p>
      </section>

      <section id="before-you-start">
        <h2>Before you start</h2>
        <p>
          The easiest way to run Toksnip is with <strong>uv</strong>, a small tool that fetches and runs Python
          programs. Install it once.
        </p>
        <h3>macOS and Linux</h3>
        <Code>{"curl -LsSf https://astral.sh/uv/install.sh | sh"}</Code>
        <p>If <code>curl</code> is not available, use:</p>
        <Code>{"wget -qO- https://astral.sh/uv/install.sh | sh"}</Code>
        <h3>Windows (PowerShell)</h3>
        <Code>{'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'}</Code>
        <p>
          Homebrew users can run <code>brew install uv</code> instead. The official instructions are at{" "}
          <a href="https://docs.astral.sh/uv/getting-started/installation/">docs.astral.sh/uv</a>.
        </p>
        <p>Close the terminal and open a new one, so the <code>uvx</code> command is found. Then check it:</p>
        <Code>{"uvx --version"}</Code>
        <p>It prints a version number such as <code>uvx 0.11.25</code>. If it says the command is not found, see Fix problems.</p>
        <h3>Alternative: pip (Python 3.11 or later)</h3>
        <p>
          If you already use Python 3.11 or later and prefer pip, install Toksnip once. This adds a{" "}
          <code>toksnip-mcp</code> command. Check your version with <code>python --version</code> first. On Windows
          you may need <code>py</code> instead of <code>python</code>.
        </p>
        <Code>{"python -m pip install toksnip"}</Code>
        <p>
          With pip, the examples below use <code>toksnip-mcp</code> as the command, with no arguments. Use one method
          or the other, not both in the same config.
        </p>
      </section>

      <section id="claude-code">
        <h2>Claude Code</h2>
        <p>Claude Code stores MCP servers in one of three scopes. The scope decides which projects can see Toksnip:</p>
        <dl className="info-details">
          <div>
            <dt>User (recommended)</dt>
            <dd>
              Available in all your projects. Stored on your computer, not in project files. Use this for a tool
              you want everywhere.
            </dd>
          </div>
          <div>
            <dt>Local</dt>
            <dd>
              Available only in the project folder where you ran the command, and private to you. This is what Claude
              Code uses if you leave out <code>--scope</code>.
            </dd>
          </div>
          <div>
            <dt>Project</dt>
            <dd>
              Writes a <code>.mcp.json</code> file in the project folder, so teammates who open the project get Toksnip
              too. Claude Code asks you to approve project servers before it uses them.
            </dd>
          </div>
        </dl>
        <p>Add Toksnip for all your projects. Run this in a terminal:</p>
        <Code>{CLAUDE_MCP_COMMAND}</Code>
        <p>
          The <code>--</code> separates Claude Code's options from the command it starts. Keep it.
        </p>
        <p>To add Toksnip to the current project only, leave out <code>--scope user</code>:</p>
        <Code>{"claude mcp add toksnip -- uvx --from toksnip toksnip-mcp"}</Code>
        <p>
          To share Toksnip with your team through the project, use <code>--scope project</code>. That writes{" "}
          <code>.mcp.json</code> in the project root, which you can commit.
        </p>
        <p>Check the server:</p>
        <Code>{"claude mcp get toksnip"}</Code>
        <p>
          A working setup shows <code>Scope: User config</code>, <code>Type: stdio</code>, the command, and{" "}
          <code>Status: ✔ Connected</code>. A failed one shows <code>✘ Failed to connect</code>; see Fix problems.
        </p>
        <p>
          Inside Claude Code, type <code>/mcp</code> to open the server panel. It shows the status and the number of
          tools, and lets you reconnect or turn the server off.
        </p>
        <p>To give Toksnip a folder limit, add an environment variable (details in Which files it can read):</p>
        <Code>{CLAUDE_USER_ENV_COMMAND}</Code>
        <p>
          If you use pip instead of uvx, the command is <code>claude mcp add --scope user toksnip -- toksnip-mcp</code>.
          Both forms were accepted by Claude Code 2.1 in testing. The bare <code>toksnip-mcp</code> command only
          connects when that program is on your PATH, which is the case after <code>pip install toksnip</code>.
        </p>
      </section>

      <section id="claude-desktop">
        <h2>Claude Desktop</h2>
        <p>
          Claude Desktop reads its MCP servers from a JSON file. Open it from the app: click <strong>Claude</strong> in
          the menu bar (or the app menu on Windows), choose <strong>Settings</strong>, go to <strong>Developer</strong>,
          and click <strong>Edit Config</strong>.
        </p>
        <p>The file is at:</p>
        <dl className="info-details">
          <div>
            <dt>macOS</dt>
            <dd>
              <code>~/Library/Application Support/Claude/claude_desktop_config.json</code>
            </dd>
          </div>
          <div>
            <dt>Windows</dt>
            <dd>
              <code>%APPDATA%\Claude\claude_desktop_config.json</code>
            </dd>
          </div>
        </dl>
        <p>
          If the file is empty or does not exist, paste this whole block and save it as plain text, UTF-8, with the
          name <code>claude_desktop_config.json</code>.
        </p>
        <Code>{UVX_JSON}</Code>
        <p>
          <strong>Merging with servers you already have.</strong> If the file already contains{" "}
          <code>"mcpServers"</code>, do not add a second one. Add only the <code>"toksnip"</code> entry inside the
          existing braces, with a comma after the entry before it. For example:
        </p>
        <Code>{MERGED_JSON}</Code>
        <p>
          The JSON must be valid. Trailing commas and missing quotes stop every server from loading. Paste the file into
          a JSON checker before you save it if you are unsure.
        </p>
        <p>
          <strong>Restart completely.</strong> Quit Claude Desktop fully: on macOS choose <strong>Claude, Quit
          Claude</strong> (closing the window is not enough). On Windows, right-click the Claude icon in the system tray
          and choose Quit. Then open it again.
        </p>
        <p>
          To see the tools, use the tools or connectors control in the chat box, then choose Manage connectors and
          select <code>toksnip</code>. The official Claude Desktop guide describes this path; the exact menu labels may
          change between versions.
        </p>
        <p>
          To pass a folder limit, add an <code>env</code> entry. On macOS and Linux separate folders with{" "}
          <code>:</code>. On Windows use <code>;</code> and double the backslashes in JSON.
        </p>
        <Code>{DESKTOP_ENV_JSON}</Code>
        <Code>{DESKTOP_WINDOWS_JSON}</Code>
        <p>
          <strong>If Claude Desktop says <code>uvx</code> is not found</strong>, the app does not see the same{" "}
          <code>PATH</code> as your terminal. Use the full path to <code>uvx</code>. Find it with{" "}
          <code>which uvx</code> on macOS or Linux, or <code>where uvx</code> on Windows, then put that path in the{" "}
          <code>command</code> field. The path below is an example:
        </p>
        <Code>{DESKTOP_FULLPATH_JSON}</Code>
        <p>
          On Windows the path ends in <code>uvx.exe</code>, and backslashes must be doubled in the JSON. Use the path
          your terminal printed.
        </p>
        <p>
          If you use pip, set <code>"command": "toksnip-mcp"</code> and leave out <code>args</code>:
        </p>
        <Code>{PIP_JSON}</Code>
        <p>
          Claude Desktop writes MCP logs. On macOS they are in <code>~/Library/Logs/Claude</code>, and on Windows in{" "}
          <code>%APPDATA%\Claude\logs</code>. Files named <code>mcp-server-toksnip.log</code> hold what the server
          printed.
        </p>
      </section>

      <section id="cursor">
        <h2>Cursor</h2>
        <p>Cursor reads MCP servers from JSON files. There are two places:</p>
        <dl className="info-details">
          <div>
            <dt>Global (all projects)</dt>
            <dd>
              <code>~/.cursor/mcp.json</code> in your home folder.
            </dd>
          </div>
          <div>
            <dt>Project</dt>
            <dd>
              <code>.cursor/mcp.json</code> in the project folder. If both files name the same server, the project file
              wins.
            </dd>
          </div>
        </dl>
        <p>
          Create the file if it does not exist, or merge the <code>"toksnip"</code> entry into the{" "}
          <code>"mcpServers"</code> object you already have:
        </p>
        <Code>{UVX_JSON}</Code>
        <p>
          To see that Toksnip is on, open Cursor Settings and go to its MCP section (it may be listed under Tools and
          MCP). The <code>toksnip</code> entry should show as enabled, with its tools. If you changed the file while
          Cursor was open, turn the server off and on again, or restart Cursor. The exact menu names depend on the
          Cursor version.
        </p>
      </section>

      <section id="vscode">
        <h2>VS Code</h2>
        <p>
          VS Code uses a different layout: the top-level key is <code>"servers"</code>, and each stdio entry names its{" "}
          <code>"type"</code>.
        </p>
        <p>
          <strong>For one project</strong>, create <code>.vscode/mcp.json</code> in the project folder:
        </p>
        <Code>{VSCODE_JSON}</Code>
        <p>
          <strong>For all projects</strong>, open the user file from the Command Palette (Cmd+Shift+P on macOS,
          Ctrl+Shift+P on Windows and Linux) with <strong>MCP: Open User Configuration</strong>. Paste the entry there.
        </p>
        <p>
          The first time the server starts, VS Code asks you to trust it. Read the request, and accept only if you trust
          Toksnip. Then ask a question that needs a Toksnip tool and check that the tool call appears in the chat. If
          the server is not running, find <code>toksnip</code> in the MCP servers list and start it from there.
        </p>
      </section>

      <section id="other-tools">
        <h2>Any other tool</h2>
        <p>
          Most MCP tools ask for the same things: a name, a command, and arguments. Toksnip uses the{" "}
          <strong>stdio</strong> transport, which means the tool starts Toksnip as a local program and talks to it
          through standard input and output. You do not need a URL or a web server.
        </p>
        <dl className="info-details">
          <div>
            <dt>Name</dt>
            <dd>
              <code>toksnip</code>
            </dd>
          </div>
          <div>
            <dt>Command</dt>
            <dd>
              <code>uvx</code> (or the full path to it), or <code>toksnip-mcp</code> after a pip install.
            </dd>
          </div>
          <div>
            <dt>Arguments</dt>
            <dd>
              <code>--from toksnip toksnip-mcp</code> with uvx. Leave arguments empty with pip.
            </dd>
          </div>
          <div>
            <dt>Transport</dt>
            <dd>
              <code>stdio</code>. If the tool asks for a type field, write <code>"type": "stdio"</code>.
            </dd>
          </div>
          <div>
            <dt>Environment</dt>
            <dd>Optional. Variables such as <code>TOKSNIP_ALLOWED_DIRS</code> go in an env map.</dd>
          </div>
        </dl>
        <p>
          The tool starts Toksnip from its own working folder. That folder decides which files Toksnip can read by
          default; see Which files it can read.
        </p>
      </section>

      <section id="check-it-works">
        <h2>Check it works</h2>
        <p>Restart your AI tool, then send this request in a new chat:</p>
        <Code>{"Use Toksnip's list_tokenizers tool and tell me which tokenizers it lists."}</Code>
        <p>
          A good result names the Toksnip tool it used and lists tokenizers such as <code>gpt-4o</code>,{" "}
          <code>openai-harmony</code>, <code>gpt-3.5-4</code>, <code>llama</code>, <code>qwen3</code>,{" "}
          <code>mistral-v3</code>, <code>bert</code> and <code>gpt2</code>. If the tool is not used, or the answer does
          not mention Toksnip, see Fix problems.
        </p>
        <p>Then test a prompt preview:</p>
        <Code>
          {
            "Use Toksnip to preview a shorter version of “Please kindly summarize the report in order to save time.” Show the original and compressed text and the token counts. Do not use the compressed text until I approve it."
          }
        </Code>
        <p>
          A good result shows the shorter text <code>Summarize the report to save time.</code> with a count before and
          after. In testing, 11 tokens became 9 with the GPT-4o tokenizer; counts differ by tokenizer. The reply says
          the text needs your approval before use.
        </p>
        <p>
          For a file, put a small text file in a project folder and ask: “Read notes.txt with Toksnip and summarize
          it.” The reply starts with a summary line, for example{" "}
          <code>[toksnip] …/notes.txt: 2 -&gt; 1 tokens (50% saved; cleanup)</code>, then the shortened text.
        </p>
      </section>

      <section id="tools">
        <h2>Tools</h2>
        <p>
          The list below comes from the published package, <strong>toksnip 0.2.1</strong>, and from its source code.
          Five tools are always there. Three more appear only when you set the environment variable named under them.
        </p>
        <dl className="info-details">
          <div>
            <dt>list_tokenizers (0.2.1, always)</dt>
            <dd>
              Lists the tokenizer IDs Toksnip can count with. No inputs.
              <br />
              Example: “Which tokenizers does Toksnip have?”
            </dd>
          </div>
          <div>
            <dt>analyze_prompt (0.2.1, always)</dt>
            <dd>
              Shows token boundaries and lint findings for a prompt. It does not change the prompt.
              <br />
              Inputs: <code>text</code> (required), <code>tokenizers</code> (optional list; default <code>gpt-4o</code>).
              <br />
              Example: “Analyze this prompt with Toksnip and show which parts cost the most tokens: …”
            </dd>
          </div>
          <div>
            <dt>compress_prompt (0.2.1, always)</dt>
            <dd>
              Returns a compressed <em>preview</em>, risks and token counts. Set <code>detail</code> to <code>full</code> to
              also get the changed parts. It never inserts,
              sends or applies the text. The reply needs your approval before you use it.
              <br />
              Inputs: <code>text</code> (required). Optional: <code>protected_spans</code> (character ranges that must
              stay exactly as written), <code>tokenizers</code>, <code>method</code> (<code>rules</code> by default,
              or <code>auto</code>, <code>logs</code>, <code>query</code>), <code>level</code> (<code>light</code>,{" "}
              <code>medium</code>, <code>aggressive</code>), <code>keep_risky</code>, <code>query</code> (a question
              the compressed text should answer), <code>stable_prefix_chars</code> (keeps the first N characters
              unchanged so a provider's prompt cache still hits), and <code>detail</code> (<code>summary</code> by
              default; <code>full</code> adds the word-by-word comparison).
              <br />
              The <code>lm</code>, <code>question_lm</code> and <code>hybrid</code> methods need optional machine
              learning packages from a source checkout. In the PyPI install, <code>lm</code> returns an error that names
              a requirements file, and <code>auto</code> falls back to rule cleanup.
              <br />
              Example: “Preview a compressed version of this text with Toksnip, keep the refund rules unchanged, and show
              the counts.”
            </dd>
          </div>
          <div>
            <dt>read_file_compressed (0.2.1, always)</dt>
            <dd>
              Reads one file in the allowed folders and returns a shortened version, so the full text does not enter
              the chat. Text, logs, Markdown, CSV, JSON, PDF and .docx are supported.
              <br />
              Inputs: <code>path</code> (required; relative paths start in the first allowed folder). Optional:{" "}
              <code>query</code> (keep only the parts that answer it), <code>level</code>, and <code>tail_lines</code>{" "}
              (read only the last N lines; 0 means the whole file).
              <br />
              Example: “Read logs/app.log with Toksnip, only the last 500 lines, and tell me why the payments failed.”
            </dd>
          </div>
          <div>
            <dt>read_files_compressed (0.2.1, always)</dt>
            <dd>
              Reads up to 20 files at once, each shortened, with one summary line for the total.
              <br />
              Inputs: <code>paths</code> (required list, 1 to 20 items). Optional: <code>query</code> and{" "}
              <code>level</code>.
              <br />
              Example: “Read these three log files with Toksnip and list every error they share.”
            </dd>
          </div>
          <div>
            <dt>loki_logs_compressed (0.2.1, only when Loki is set up)</dt>
            <dd>
              Fetches log lines from Grafana Loki and returns them compacted, keeping each distinct warning and error.
              Needs <code>LOKI_URL</code> and either <code>LOKI_TOKEN</code>, or <code>LOKI_USER</code> with{" "}
              <code>LOKI_PASSWORD</code>, in the server's environment.
              <br />
              Inputs: <code>query</code> (required, a LogQL search such as <code>{'{app="api"} |= "error"'}</code>).
              Optional: <code>since</code> (for example <code>15m</code>, <code>1h</code>, <code>2d</code>; default 1h),{" "}
              <code>limit</code> (default 5000) and <code>level</code>.
              <br />
              Example: “Fetch the Loki errors from the api app in the last 15 minutes with Toksnip and summarize them.”
            </dd>
          </div>
          <div>
            <dt>datadog_logs_compressed (0.2.1, only when Datadog is set up)</dt>
            <dd>
              Fetches logs from Datadog and returns them compacted. Needs <code>DD_API_KEY</code> and{" "}
              <code>DD_APP_KEY</code> in the server's environment. <code>DD_SITE</code> selects the Datadog site.
              <br />
              Inputs: <code>query</code> (required, for example <code>service:api status:error</code>). Optional:{" "}
              <code>since</code>, <code>limit</code> and <code>level</code>.
              <br />
              Example: “Fetch Datadog errors for service api from the last hour with Toksnip.”
            </dd>
          </div>
          <div>
            <dt>run_command_compressed (0.2.1, only when commands are on)</dt>
            <dd>
              Runs one command in an allowed folder (no shell, so pipes and redirects do not work) and returns its output
              compacted, with every error kept. It is off unless you set <code>TOKSNIP_ENABLE_COMMANDS=1</code>, because
              the tool runs programs with your permissions.
              <br />
              Inputs: <code>command</code> (required, for example <code>npm test</code>). Optional: <code>cwd</code> (a
              folder inside the allowed folders), <code>timeout_seconds</code> (default 120, up to 900) and{" "}
              <code>level</code>.
              <br />
              Example: “Run pytest -q with Toksnip and tell me which tests failed.”
            </dd>
          </div>
        </dl>
        <p>
          Benchmark tools (<code>list_benchmark_results</code>, <code>get_benchmark_result</code>,{" "}
          <code>start_benchmark</code>, <code>get_benchmark_run</code>) exist only in a source checkout with{" "}
          <code>TOKSNIP_ENABLE_BENCHMARKS=1</code>. They are not in the published 0.2.1 package.
        </p>
        <p>
          Every tool costs some tokens in each conversation, because its name and description are sent along. That is
          why the optional tools are off by default.
        </p>
      </section>

      <section id="allowed-files">
        <h2>Which files it can read</h2>
        <p>
          Toksnip only reads files inside the folders you allow. Set them with the environment variable{" "}
          <code>TOKSNIP_ALLOWED_DIRS</code>:
        </p>
        <dl className="info-details">
          <div>
            <dt>Separator</dt>
            <dd>
              Put several folders in one value. Use <code>:</code> on macOS and Linux, and <code>;</code> on Windows.
            </dd>
          </div>
          <div>
            <dt>Default folder</dt>
            <dd>
              If the variable is not set, Toksnip uses the folder your AI tool started it in. If that folder is the top of
              the disk (<code>/</code>), it uses your home folder instead. Relative paths start in the first allowed
              folder.
            </dd>
          </div>
          <div>
            <dt>Secret files are never read</dt>
            <dd>
              Files named <code>.env</code> or <code>.env.*</code>, keys and certificates (<code>.pem</code>,{" "}
              <code>.key</code>, <code>.p12</code>, <code>.pfx</code>, <code>.keystore</code>, <code>.jks</code>,{" "}
              <code>.kdbx</code>), SSH keys (<code>id_rsa</code>, <code>id_ed25519</code> and similar), <code>.netrc</code>,{" "}
              <code>.pgpass</code>, <code>.npmrc</code>, <code>.pypirc</code>, files named <code>credentials</code> or
              containing <code>secret</code>, and anything inside <code>.ssh</code>, <code>.aws</code>,{" "}
              <code>.gnupg</code>, <code>.kube</code>, <code>.docker</code>, <code>.git</code> or a keychain folder.
            </dd>
          </div>
          <div>
            <dt>Other limits</dt>
            <dd>
              Symbolic links that point outside the allowed folders are refused. Files over 50 MB are refused; use{" "}
              <code>tail_lines</code> for the end of a large log. Binary files are refused.
            </dd>
          </div>
        </dl>
        <p>Claude Code, with two folders (macOS or Linux):</p>
        <Code>{CLAUDE_USER_ENV_COMMAND}</Code>
        <p>Claude Code, with two folders (Windows; the quotes keep the semicolon together):</p>
        <Code>{CLAUDE_WINDOWS_ENV_COMMAND}</Code>
        <p>JSON config, macOS or Linux (the same <code>env</code> field works in Claude Desktop, Cursor and VS Code):</p>
        <Code>{DESKTOP_ENV_JSON}</Code>
        <p>JSON config, Windows:</p>
        <Code>{DESKTOP_WINDOWS_JSON}</Code>
        <p>
          A file outside the allowed folders gets an error that names the allowed folders. Add the folder to{" "}
          <code>TOKSNIP_ALLOWED_DIRS</code> and reconnect, or ask again with a path inside them.
        </p>
      </section>

      <section id="privacy-cost">
        <h2>Privacy and cost</h2>
        <dl className="info-details">
          <div>
            <dt>What runs on your computer</dt>
            <dd>
              The Toksnip server reads files, compresses text and counts tokens on your computer. The server does not
              store or forward the prompt text it is given.
            </dd>
          </div>
          <div>
            <dt>What your AI tool sends</dt>
            <dd>
              Your AI tool sends each tool call and its reply to its own model, as it does with any tool. A shortened
              file or log still goes to that model, but much less text than the whole file. Check your tool's data
              settings for what it stores.
            </dd>
          </div>
          <div>
            <dt>First-run downloads</dt>
            <dd>
              The first <code>uvx</code> run downloads Toksnip and its Python packages from PyPI. This can take a minute
              or more. Some tokenizers download their vocabulary once from the provider when first used; the tokenizer
              list shows them. These downloads contain no prompt text.
            </dd>
          </div>
          <div>
            <dt>Compressing text that is already in the chat saves nothing</dt>
            <dd>
              The model has already read and billed that text, and pasting it into Toksnip afterwards costs more. Let
              Toksnip read the file instead, with <code>read_file_compressed</code>, so the full text never enters the
              chat.
            </dd>
          </div>
          <div>
            <dt>Tool descriptions use tokens</dt>
            <dd>
              The tools are described to your AI tool in each conversation. That costs some tokens even when you do not
              use them.
            </dd>
          </div>
          <div>
            <dt>Sensitive text</dt>
            <dd>
              Compression does not remove secrets. Remove keys and personal data before you compress a prompt, and do not
              allow folders that contain them.
            </dd>
          </div>
        </dl>
      </section>

      <section id="update-remove">
        <h2>Update, turn off, remove</h2>
        <p>
          <strong>Update Toksnip.</strong> <code>uvx</code> keeps the version it downloaded and reuses it. To refresh
          the cached package, run this in a terminal, then restart your AI tool:
        </p>
        <Code>{"uvx --refresh-package toksnip --from toksnip toksnip-mcp"}</Code>
        <p>
          This starts the server and waits for input, so stop it with Ctrl+C once it is running. The other way is to
          clear the cached copy; the next start then fetches the newest one:
        </p>
        <Code>{"uv cache clean toksnip"}</Code>
        <p>
          With pip: <code>python -m pip install --upgrade toksnip</code>.
        </p>
        <p>
          <strong>Claude Code.</strong> To turn it off for now, use <code>/mcp</code>, which keeps the setup. To remove
          it:
        </p>
        <Code>{"claude mcp remove toksnip --scope user"}</Code>
        <p>
          Afterwards, <code>claude mcp get toksnip</code> reports that no server named toksnip exists. For a project or
          local setup, use <code>--scope project</code> or leave out the scope flag.
        </p>
        <p>
          <strong>Claude Desktop.</strong> Delete the <code>"toksnip"</code> entry from{" "}
          <code>claude_desktop_config.json</code> (Settings, Developer, Edit Config), save, then quit and reopen the app.
        </p>
        <p>
          <strong>Cursor.</strong> Remove the <code>"toksnip"</code> entry from <code>~/.cursor/mcp.json</code> or{" "}
          <code>.cursor/mcp.json</code>, or turn the server off in Cursor's MCP settings.
        </p>
        <p>
          <strong>VS Code.</strong> Remove the <code>"toksnip"</code> entry from <code>.vscode/mcp.json</code> or from
          the user configuration.
        </p>
        <p>
          <strong>pip.</strong> <code>python -m pip uninstall toksnip</code>. Cached uvx files can be deleted with{" "}
          <code>uv cache clean toksnip</code>.
        </p>
      </section>

      <section id="troubleshooting">
        <h2>Fix problems</h2>
        <dl className="info-details">
          <div>
            <dt>uvx: command not found</dt>
            <dd>
              Close the terminal and open a new one. If it still fails, run the installer again. For Claude Desktop, use
              the full path to <code>uvx</code> as shown in its section.
            </dd>
          </div>
          <div>
            <dt>The server failed to start</dt>
            <dd>
              Run the same command in a terminal, <code>uvx --from toksnip toksnip-mcp</code>. It should keep running and
              wait for input; a line about PyTorch may appear, and you can ignore it. Press Ctrl+C. An error message
              there shows the cause. For Claude Code, check <code>claude mcp get toksnip</code>. For Claude Desktop, read
              the MCP log files.
            </dd>
          </div>
          <div>
            <dt>The first start is slow or times out</dt>
            <dd>
              The first run downloads packages, so it can be slow. Run the command once in a terminal and let the download
              finish, then restart your AI tool. If the tool has a startup timeout setting, raise it.
            </dd>
          </div>
          <div>
            <dt>No Toksnip tools are listed</dt>
            <dd>
              Restart the AI tool completely, not only the chat. Check the JSON is valid (see Invalid JSON). For Claude
              Code, run <code>/mcp</code> and reconnect the server.
            </dd>
          </div>
          <div>
            <dt>A file is outside the allowed folders</dt>
            <dd>
              The error names the folders Toksnip may read. Add the folder to <code>TOKSNIP_ALLOWED_DIRS</code>, using{" "}
              <code>:</code> on macOS and Linux or <code>;</code> on Windows, then reconnect. Relative paths start in the
              first folder in the list.
            </dd>
          </div>
          <div>
            <dt>Invalid JSON</dt>
            <dd>
              Common causes: a trailing comma after the last entry, a missing quote, or a single backslash in a Windows
              path (write two). Paste the file into a JSON checker and fix the line it names.
            </dd>
          </div>
          <div>
            <dt>Wrong Python</dt>
            <dd>
              The pip route needs Python 3.11 or later. Check with <code>python --version</code>. If the{" "}
              <code>toksnip-mcp</code> command is not found after installing, the Python that installed it is not on your
              PATH; use the uvx route instead.
            </dd>
          </div>
          <div>
            <dt>Offline</dt>
            <dd>
              The first run needs internet to download Toksnip. Tokenizers that download their vocabulary also need
              internet the first time they are used. Offline use after the first run was not tested for this page.
            </dd>
          </div>
        </dl>
      </section>
    </>
  );
}
