# Connect another AI (Codex, Antigravity, ...) to Blender + V7 rules

## 1. One-time MCP setup (you do this once per tool)

**Codex** (terminal):
```
codex mcp add blender -- uvx mcp-for-blender
```

**Antigravity**: Agent panel `...` > MCP Servers > Manage MCP Servers > View raw config, add inside `"mcpServers"`:
```json
"blender": {
  "command": "uvx",
  "args": ["mcp-for-blender"]
}
```
If it cannot find `uvx`, use the full path:
`C:\\Users\\Hitansh Gogri\\AppData\\Local\\Microsoft\\WinGet\\Links\\uvx.exe`. Then restart Antigravity.

Live Blender work only: open **Blender 4.2** (not 5.3), press N > MCP for Blender > **Connect**.
Only one AI should drive Blender at a time (they share the same add-on connection).
Headless stages (most of the pipeline) need none of this.

## 2. Bootstrap prompt (paste once at the start of a session)

```
You are joining the AI-Vid V7.0 project (Blender 4.2 LTS Eevee Roblox-style Shorts) in C:\AI-Vid,
git branch v7. You are one of several AIs that hand work to each other; follow the same rules as everyone.

Before doing anything, read in this order:
1. C:\AI-Vid\CLAUDE.md and C:\AI-Vid\CORE.md and C:\AI-Vid\config.yaml (project rules; they apply to you too)
2. C:\AI-Vid\blender_v7\PROJECT_RULES.md (V7 rules, render targets, lean storage, handoff protocol)
3. C:\AI-Vid\blender_v7\RIG_FACTS.md (rigs face +Y, 5.1 studs, Head bone not Head.001, face node names)
4. C:\AI-Vid\blender_v7\prompts\README.md (the 7 stage prompts)
5. The current episode's C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md, if one exists

Hard rules:
- Never edit pipeline/, engines/roblox/, assets/, templates/, secrets/, ledger/, and never delete/move files
  unless the owner says so. Reuse the helpers in blender_v7/engine/ instead of writing new ones.
- Every scene change goes into the episode's scripts/01-04 (reproducible, runnable headless:
  blender -b --factory-startup --python-exit-code 1 --python <script>). If you use the Blender MCP tools
  for live work, write the final code back into those scripts.
- Blender exe: C:\Program Files\Blender Foundation\Blender 4.2\blender.exe (never 5.3).
- No paid API calls, no YouTube uploads, never run daemon.py --mode produce|full or vision_qa.py.
  Nothing is published until the owner says "approve".
- Inspect every QA contact sheet and render yourself; fix flaws before handing off.
- At the end of every stage, update HANDOFF.md (a: status + exact paths, b: shot-by-shot findings,
  c: the next stage prompt from blender_v7\prompts\ with <EP> filled in), then stop.
- Verify nothing broke: python pipeline/test_v6_suite.py and python blender_v7/tests/test_v7_blender.py.

When you have read everything, reply with: the current episode, its stage from HANDOFF.md, and what you
will do next. Then wait for me to say go (or paste a stage prompt).
```
