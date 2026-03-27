# process-intelligence-mcp ⚙️

> The open-source Process Intelligence MCP Server — connect any AI agent to your business process data.

[![MCP](https://img.shields.io/badge/MCP-compatible-blue)](https://modelcontextprotocol.io)
[![pm4py](https://img.shields.io/badge/process%20mining-pm4py-orange)](https://pm4py.fit.fraunhofer.de)
[![LangGraph](https://img.shields.io/badge/simulation-LangGraph-green)](https://github.com/langchain-ai/langgraph)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue)](https://python.org)

---

## What Is This?

In November 2025, Celonis launched what they called "the world's first Process Intelligence MCP Server" — a way for AI agents to query live process data from the Celonis platform. It requires a Celonis enterprise subscription.

**This is the open-source equivalent.** Load any CSV event log (SAP, Oracle, Salesforce, ServiceNow — anything), and instantly give Claude Desktop, Cursor, or any MCP-compatible agent access to 10 process intelligence tools backed by real pm4py algorithms.

---

## Why an MCP Server and Not Just "Upload CSV to Claude"?

| Capability | Claude + CSV | This MCP Server |
|---|---|---|
| Basic stats (avg cycle time) | ✅ | ✅ |
| Large logs (millions of events) | ❌ context window | ✅ pm4py runs natively |
| Process discovery (Petri net / BPMN) | ❌ | ✅ Inductive Miner |
| **Conformance checking** | ❌ | ✅ token-based replay |
| **Fitness & precision scores** | ❌ | ✅ |
| Rework loop detection | ❌ | ✅ |
| What-if simulation | ❌ | ✅ LangGraph agent |
| Persistent — survives across conversations | ❌ | ✅ |
| Other agents call it mid-workflow | ❌ | ✅ |
| Multi-process comparison | ❌ | ✅ |

The key differentiator is **conformance checking** — a formal process mining technique that measures how closely the actual observed process follows the intended design. This requires token-based replay against a Petri net model. It cannot be replicated with SQL or LLM reasoning alone.

---

## Tools

| Tool | Description |
|------|-------------|
| `list_processes` | List all loaded event logs with key metrics |
| `get_process_stats` | Full KPI summary: cycle time, throughput, rework rate |
| `get_bottlenecks` | Top N bottlenecks ranked by avg wait time |
| `get_process_variants` | Most frequent activity sequences |
| `get_activity_detail` | Deep stats for one activity |
| `compare_processes` | Side-by-side comparison of two processes |
| `load_process` | Load a new CSV event log at runtime |
| `check_conformance` | pm4py token-based conformance check (fitness + precision) |
| `find_deviations` | Rework loops, skipped steps, position variance |
| `simulate_process_change` | LangGraph what-if simulation with projected €savings |

---

## Quickstart

```bash
git clone https://github.com/wahabali/process-intelligence-mcp
cd process-intelligence-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add ANTHROPIC_API_KEY
python server.py       # loads sample P2P, O2C, H2R datasets
```

---

## Connect to Claude Desktop

Add this to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "process-intelligence": {
      "command": "/path/to/process-intelligence-mcp/.venv/bin/python3",
      "args": ["/path/to/process-intelligence-mcp/server.py"],
      "env": {
        "ANTHROPIC_API_KEY": "your_key_here"
      }
    }
  }
}
```

Config file location:
- **Mac:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

Then restart Claude Desktop. You'll see the 🔌 tools icon — click it to confirm the 10 tools are loaded.

---

## Load Your Own Event Logs

### Option A — at startup
```bash
python server.py --data ./my_event_logs/
```
Loads all `.csv` files from the directory. Required columns: `case_id`, `activity`, `timestamp`.

### Option B — at runtime via Claude
> "Load my P2P log from /Users/me/data/p2p_2025.csv and call it P2P 2025"

Claude calls `load_process("P2P 2025", "/Users/me/data/p2p_2025.csv")` automatically.

### Supported event log formats
Works with exports from: **SAP ECC / S/4HANA**, **Oracle EBS**, **Salesforce**, **ServiceNow**, **Microsoft Dynamics**, **Workday**, or any system that logs business events with case IDs and timestamps.

---

## Example Conversations

**Bottleneck analysis:**
> "What are the top 3 bottlenecks in our Purchase-to-Pay process and how do they compare to Order-to-Cash?"

**Conformance check:**
> "Run a conformance check on P2P — what percentage of cases follow the intended process?"

**What-if simulation:**
> "What would happen to our P2P cycle time if we automated the 3-Way Match step?"

**Deviation hunting:**
> "Which activities are most often repeated in our H2R process, and in how many cases?"

**Cross-process comparison:**
> "Compare our P2P and O2C processes. Which has higher rework and worse cycle time?"

---

## Architecture

```
Claude Desktop / Cursor / AI Agent
         │  MCP (stdio)
         ▼
    server.py  (mcp Python SDK)
         │
         ├── tools/discovery_tools.py    ← pandas-based statistics
         ├── tools/conformance_tools.py  ← pm4py conformance checking
         └── tools/simulation_tools.py   ← LangGraph what-if agent
                    │
              core/registry.py           ← in-memory process store
              core/discovery.py          ← process mining + KPIs
              core/simulation_agent.py   ← 4-node LangGraph graph
```

---

## vs. Celonis PI MCP Server

| | Celonis PI MCP Server | process-intelligence-mcp |
|---|---|---|
| Cost | Enterprise contract (€200k+/yr) | Free, open-source (MIT) |
| Data source | Celonis platform only | Any CSV event log |
| Conformance checking | ✅ | ✅ (pm4py) |
| What-if simulation | ✅ | ✅ (LangGraph) |
| Self-hosted | ❌ | ✅ |
| Open-source | ❌ | ✅ |
| Requires Celonis subscription | ✅ | ❌ |

---

## Related Project

**[process-sim](https://github.com/wahabali/process-sim)** — Streamlit UI version of the same capabilities. If you prefer a visual interface over an AI conversation, start there.

---

## About

Built by **Ali Syed** — AI Engineer and Data Engineering leader.
- [LinkedIn](https://linkedin.com/in/ali-syed-munich)
- [process-sim (Streamlit UI)](https://github.com/wahabali/process-sim)

---

## License

MIT
