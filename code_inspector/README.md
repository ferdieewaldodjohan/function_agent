# Code Inspector

An AI-powered Python code analysis agent using MCP (Model Context Protocol) and LangGraph.

## Project Structure

```
code_inspector_final/
├── server.py           # MCP Server - exposes code analysis tools
├── agent_runner.py     # CLI Client - LangGraph agent with chat interface
├── sample.py           # Sample Python file for testing
├── requirements.txt    # Python dependencies
└── README.md           # This file
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    agent_runner.py                          │
│  ┌───────────────────────────────────────────────────────┐ │
│  │  LangGraph ReAct Agent                                 │ │
│  │  - Receives user questions                            │ │
│  │  - Decides which tool to call                         │ │
│  │  - Processes tool results                             │ │
│  │  - Generates responses                                │ │
│  └───────────────────────────────────────────────────────┘ │
└─────────────────────────┬───────────────────────────────────┘
                          │ HTTP (streamable-http)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                      server.py                              │
│  ┌───────────────────────────────────────────────────────┐ │
│  │  MCP Server (FastMCP)                                 │ │
│  │  Tools:                                               │ │
│  │    - load_file(filename)    Load a Python file       │ │
│  │    - list_functions()       List all functions       │ │
│  │    - search(query)          Search by keyword        │ │
│  │    - get_details(name)      Get source code          │ │
│  └───────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

### 1. Install Dependencies

```bash
cd code_inspector_final
pip install -r requirements.txt
```

### 2. Start Ollama (if using local LLM)

```bash
# Start Ollama server
ollama serve

# Pull a model (choose one)
ollama pull llama3.2          # Small, may hallucinate
ollama pull llama3.1:8b       # Better, recommended
ollama pull qwen2.5:7b        # Good at tool calling
```

### 3. Start the MCP Server

```bash
python server.py
```

Expected output:
```
INFO:code-inspector:============================================================
INFO:code-inspector:CODE INSPECTOR MCP SERVER
INFO:code-inspector:============================================================
INFO:code-inspector:Host: 0.0.0.0
INFO:code-inspector:Port: 8051
INFO:code-inspector:Transport: streamable-http
INFO:code-inspector:Available Python files to analyze: ['sample.py']
INFO:code-inspector:============================================================
```

### 4. Start the Agent (in another terminal)

```bash
python agent_runner.py
```

### 5. Start Analyzing Code

```
You: Load sample.py and list all functions

⏳ Processing...

AI: I've loaded sample.py. Here are all the functions:

## TOP-LEVEL FUNCTIONS:

1. authenticate_user
   Signature: def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]
   Description: Validate user credentials and return user information if valid.

2. validate_session_token
   Signature: def validate_session_token(token: str) -> bool
   Description: Check if a session token is valid and not expired.

... (more functions listed)
```

## Available Tools

| Tool | Parameters | Description |
|------|------------|-------------|
| `load_file` | `filename: str` | Load a Python file for analysis. Must be called first. |
| `list_functions` | (none) | List all functions and classes in the loaded file. |
| `search` | `query: str` | Search for functions by keyword in name or docstring. |
| `get_details` | `name: str` | Get complete source code of a specific function. |

## Example Queries

```
# Basic workflow
Load sample.py and list all functions

# Searching
Search for functions related to authentication
Find all functions that handle data processing

# Getting details
Show me the source code of authenticate_user
Get details for DataProcessor.filter_records

# Analysis
What functions are available for statistics calculation?
Which function should I use to format currency?
```

## Model Selection

The quality of results depends heavily on the LLM model used.

### Problem: Model Hallucination

Small models like `llama3.2` (3B parameters) often:
- Make up function names instead of calling tools
- Return incorrect results
- Fail to follow the tool-calling workflow

### Solution: Use a Better Model

Edit `agent_runner.py` and change the model:

```python
# Option 1: Larger Ollama model (recommended)
LLM_MODEL = "llama3.1:8b"

# Option 2: Qwen (excellent at tool calling)
LLM_MODEL = "qwen2.5:7b"

# Option 3: OpenAI (most reliable)
LLM_BASE_URL = None
LLM_API_KEY = "sk-your-api-key"
LLM_MODEL = "gpt-4o-mini"
```

Then pull the model:
```bash
ollama pull llama3.1:8b
# or
ollama pull qwen2.5:7b
```

## How It Works

1. **User sends query** → Agent receives the message
2. **Agent decides** → Based on system prompt, agent chooses a tool
3. **Tool executes** → MCP server runs the tool and returns results
4. **Agent processes** → Agent reads tool output and may call more tools
5. **Response generated** → Agent formats the final response for user

### System Prompt

The server provides a strict system prompt that instructs the LLM to:
- Always execute tools before responding
- Never make up or guess function names
- Display actual tool results to the user
- Follow a specific workflow order

### Tool Descriptions

Each tool has detailed docstrings that help the LLM understand:
- What the tool does
- What parameters it needs
- What it returns
- When to use it

## Troubleshooting

### "Connection refused" error

Make sure the server is running:
```bash
python server.py
```

### "Model not found" error

Pull the model first:
```bash
ollama pull llama3.2
```

### Model returns made-up function names

This is hallucination. Solutions:
1. Use a larger model (`llama3.1:8b`, `qwen2.5:7b`)
2. Use OpenAI (`gpt-4o-mini`)
3. Check that server logs show "TOOL CALLED" messages

### Tools not being called

Check server terminal for logs like:
```
INFO:code-inspector:TOOL CALLED: load_file(filename='sample.py')
INFO:code-inspector:TOOL CALLED: list_functions()
```

If you don't see these, the LLM is not calling tools properly. Use a better model.

## Files Explained

### server.py
- Creates MCP server on port 8051
- Defines 4 tools for code analysis
- Parses Python files using AST
- Provides system prompt for the agent

### agent_runner.py
- Connects to MCP server
- Creates LangGraph ReAct agent
- Loads tools dynamically from server
- Provides CLI chat interface

### sample.py
- Example Python file for testing
- Contains functions: `authenticate_user`, `calculate_statistics`, etc.
- Contains class: `DataProcessor`
- Run directly to test: `python sample.py`

## License

MIT
