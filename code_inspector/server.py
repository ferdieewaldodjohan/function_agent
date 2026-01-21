import os
import ast
import logging
from typing import Optional, List
from dataclasses import dataclass
from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("code-inspector")

# Initialize MCP Server
mcp = FastMCP(
    name="Code Inspector",
    host="0.0.0.0",
    port=8051,
    stateless_http=True,
)

DATA_DIR = os.path.dirname(os.path.abspath(__file__))


# =============================================================================
# Data Classes
# =============================================================================

@dataclass
class FunctionInfo:
    """Represents a parsed Python function."""
    name: str
    args: List[str]
    docstring: Optional[str]
    return_type: Optional[str]
    line_start: int
    line_end: int
    source_code: str
    is_async: bool = False
    class_name: Optional[str] = None

    @property
    def full_name(self) -> str:
        return f"{self.class_name}.{self.name}" if self.class_name else self.name

    @property
    def signature(self) -> str:
        async_prefix = "async " if self.is_async else ""
        args_str = ", ".join(self.args[:4])
        if len(self.args) > 4:
            args_str += ", ..."
        return_str = f" -> {self.return_type}" if self.return_type else ""
        return f"{async_prefix}def {self.name}({args_str}){return_str}"


@dataclass
class ClassInfo:
    """Represents a parsed Python class."""
    name: str
    methods: List[FunctionInfo]
    docstring: Optional[str]


@dataclass
class ParsedFile:
    """Represents a fully parsed Python file."""
    filename: str
    functions: List[FunctionInfo]
    classes: List[ClassInfo]
    
    def get_all_functions(self) -> List[FunctionInfo]:
        result = list(self.functions)
        for cls in self.classes:
            result.extend(cls.methods)
        return result


# =============================================================================
# Parser Functions
# =============================================================================

def parse_file(source: str, filename: str) -> ParsedFile:
    """Parse Python source code into structured data."""
    tree = ast.parse(source)
    functions = []
    classes = []
    
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_parse_func(node, source))
        elif isinstance(node, ast.ClassDef):
            classes.append(_parse_class(node, source))
    
    return ParsedFile(filename=filename, functions=functions, classes=classes)


def _parse_func(node, source: str, class_name: str = None) -> FunctionInfo:
    """Parse a single function node."""
    args = []
    for arg in node.args.args:
        arg_str = arg.arg
        if arg.annotation:
            try:
                arg_str += f": {ast.unparse(arg.annotation)}"
            except:
                pass
        args.append(arg_str)
    
    return_type = None
    if node.returns:
        try:
            return_type = ast.unparse(node.returns)
        except:
            pass
    
    try:
        source_code = ast.get_source_segment(source, node) or ""
    except:
        source_code = ""
    
    return FunctionInfo(
        name=node.name,
        args=args,
        docstring=ast.get_docstring(node),
        return_type=return_type,
        line_start=node.lineno,
        line_end=node.end_lineno or node.lineno,
        source_code=source_code,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        class_name=class_name
    )


def _parse_class(node, source: str) -> ClassInfo:
    """Parse a single class node."""
    methods = []
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(_parse_func(child, source, class_name=node.name))
    
    return ClassInfo(
        name=node.name,
        methods=methods,
        docstring=ast.get_docstring(node)
    )


# =============================================================================
# Global State (persists while server is running)
# =============================================================================

current_file: Optional[ParsedFile] = None


# =============================================================================
# System Prompt - STRICT instructions for tool usage
# =============================================================================

@mcp.prompt()
def system_prompt() -> str:
    """System prompt that enforces strict tool execution."""
    return """You are Code Inspector AI. You analyze Python source code files using tools.

## CRITICAL RULES - YOU MUST FOLLOW THESE EXACTLY

### Rule 1: ALWAYS EXECUTE TOOLS
- You MUST actually call the tools and wait for their output
- NEVER guess or make up what a tool might return
- NEVER invent function names that you haven't seen in tool output

### Rule 2: WORKFLOW ORDER
When user asks to analyze a file, follow this EXACT sequence:

STEP 1: Call load_file tool
- Example: load_file(filename="sample.py")
- Wait for the result showing statistics

STEP 2: Call list_functions tool  
- Example: list_functions()
- This tool takes NO parameters
- Wait for the result showing actual function names

STEP 3: Only report what the tools returned
- Copy the function names EXACTLY from the tool output
- Do NOT add any functions that weren't in the output

### Rule 3: TOOL OUTPUT IS TRUTH
- The tool output contains the REAL function names
- If tool says "authenticate_user", report "authenticate_user"
- If tool says "calculate_statistics", report "calculate_statistics"
- NEVER report functions like "main", "load_file", "search" unless the tool output specifically lists them

### Rule 4: ANSWER FORMAT
After getting tool results, present them clearly:
- List the actual function names from the tool output
- Include their signatures if provided
- Include brief descriptions if provided

## EXAMPLE CORRECT BEHAVIOR

User: "Load sample.py and list functions"

You should:
1. Call: load_file(filename="sample.py")
2. Read the output carefully
3. Call: list_functions()
4. Read the output carefully  
5. Report ONLY the functions shown in step 4's output

## WHAT NOT TO DO

WRONG: Making up function names without calling tools
WRONG: Saying "here are the functions: main, load_file, search..."
WRONG: Guessing what functions might exist
WRONG: Returning server tool names instead of analyzed file contents

REMEMBER: Your job is to READ and REPORT tool outputs, not to GUESS."""


# =============================================================================
# MCP Tools - Clear descriptions for LLM understanding
# =============================================================================

@mcp.tool()
def load_file(filename: str) -> str:
    """
    Load and parse a Python file from disk for analysis.
    
    This tool reads a .py file and extracts all functions and classes from it.
    You MUST call this tool FIRST before using list_functions, search, or get_details.
    
    Args:
        filename: The name of the Python file to load (e.g., "sample.py", "main.py")
    
    Returns:
        A message showing:
        - Whether the file was loaded successfully
        - Number of functions found in the file
        - Number of classes found in the file
        - Instructions to call list_functions() next
    
    Example:
        load_file(filename="sample.py")
    """
    global current_file
    
    logger.info(f"TOOL CALLED: load_file(filename='{filename}')")
    
    # Find the file
    filepath = None
    for path in [filename, os.path.join(DATA_DIR, filename)]:
        if os.path.exists(path):
            filepath = path
            break
    
    if not filepath:
        available = [f for f in os.listdir(DATA_DIR) 
                     if f.endswith('.py') and f not in ['server.py', 'agent_runner.py']]
        return f"ERROR: File '{filename}' not found.\n\nAvailable Python files: {', '.join(available)}"
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            source = f.read()
        
        current_file = parse_file(source, os.path.basename(filepath))
        
        func_count = len(current_file.functions)
        class_count = len(current_file.classes)
        method_count = sum(len(c.methods) for c in current_file.classes)
        
        logger.info(f"SUCCESS: Loaded {func_count} functions, {class_count} classes")
        
        return f"""SUCCESS: File '{current_file.filename}' has been loaded and parsed.

STATISTICS:
- Top-level functions: {func_count}
- Classes: {class_count}
- Class methods: {method_count}

NEXT STEP: Call list_functions() to see all function names and their signatures."""
    
    except SyntaxError as e:
        return f"ERROR: Python syntax error in file: {str(e)}"
    except Exception as e:
        return f"ERROR: Could not read file: {str(e)}"


@mcp.tool()
def list_functions() -> str:
    """
    List ALL functions and classes in the currently loaded Python file.
    
    This tool returns the complete list of:
    - All top-level functions with their signatures
    - All classes with their methods
    
    IMPORTANT: This tool takes NO parameters. It automatically uses the file
    that was loaded by the load_file() tool.
    
    Returns:
        A formatted list showing:
        - Each function's name and signature
        - Each function's docstring summary (if available)
        - Each class and its methods
    
    Example:
        list_functions()
    """
    global current_file
    
    logger.info("TOOL CALLED: list_functions()")
    
    if current_file is None:
        return "ERROR: No file has been loaded yet. Please call load_file(filename='yourfile.py') first."
    
    lines = []
    lines.append(f"=" * 60)
    lines.append(f"FUNCTIONS AND CLASSES IN: {current_file.filename}")
    lines.append(f"=" * 60)
    
    # List top-level functions
    if current_file.functions:
        lines.append("\n## TOP-LEVEL FUNCTIONS:\n")
        for i, func in enumerate(current_file.functions, 1):
            lines.append(f"{i}. {func.name}")
            lines.append(f"   Signature: {func.signature}")
            if func.docstring:
                first_line = func.docstring.split('\n')[0][:80]
                lines.append(f"   Description: {first_line}")
            lines.append(f"   Location: lines {func.line_start}-{func.line_end}")
            lines.append("")
    else:
        lines.append("\n## TOP-LEVEL FUNCTIONS: None\n")
    
    # List classes and their methods
    if current_file.classes:
        lines.append("\n## CLASSES:\n")
        for cls in current_file.classes:
            lines.append(f"Class: {cls.name}")
            if cls.docstring:
                lines.append(f"   Description: {cls.docstring.split(chr(10))[0][:60]}")
            lines.append(f"   Methods:")
            for method in cls.methods:
                lines.append(f"      - {method.name}()")
            lines.append("")
    else:
        lines.append("\n## CLASSES: None\n")
    
    # Summary
    total_funcs = len(current_file.functions)
    total_classes = len(current_file.classes)
    total_methods = sum(len(c.methods) for c in current_file.classes)
    
    lines.append(f"=" * 60)
    lines.append(f"SUMMARY: {total_funcs} functions, {total_classes} classes, {total_methods} methods")
    lines.append(f"=" * 60)
    
    result = "\n".join(lines)
    logger.info(f"Returning {total_funcs} functions, {total_classes} classes")
    
    return result


@mcp.tool()
def search(query: str) -> str:
    """
    Search for functions by keyword in their name or docstring.
    
    This tool searches through all functions in the loaded file and returns
    matches based on the query string.
    
    Args:
        query: A keyword to search for (e.g., "auth", "calculate", "data", "user")
    
    Returns:
        A list of functions that match the query, showing:
        - Function name
        - Function signature
        - Why it matched (name match or docstring match)
    
    Example:
        search(query="auth")
        search(query="calculate")
    """
    global current_file
    
    logger.info(f"TOOL CALLED: search(query='{query}')")
    
    if current_file is None:
        return "ERROR: No file loaded. Call load_file() first."
    
    query_lower = query.lower()
    matches = []
    
    for func in current_file.get_all_functions():
        score = 0
        match_reason = []
        
        if query_lower in func.name.lower():
            score += 3
            match_reason.append("name contains query")
        
        if func.docstring and query_lower in func.docstring.lower():
            score += 2
            match_reason.append("docstring contains query")
        
        if score > 0:
            matches.append((func, score, match_reason))
    
    matches.sort(key=lambda x: x[1], reverse=True)
    
    if not matches:
        all_names = [f.name for f in current_file.get_all_functions()]
        return f"No functions found matching '{query}'.\n\nAll available functions: {', '.join(all_names)}"
    
    lines = []
    lines.append(f"SEARCH RESULTS FOR: '{query}'")
    lines.append(f"Found {len(matches)} matching function(s):\n")
    
    for func, score, reasons in matches[:5]:
        lines.append(f" {func.full_name}")
        lines.append(f"  Signature: {func.signature}")
        lines.append(f"  Match reason: {', '.join(reasons)}")
        if func.docstring:
            lines.append(f"  Description: {func.docstring.split(chr(10))[0][:80]}")
        lines.append("")
    
    return "\n".join(lines)


@mcp.tool()
def get_details(name: str) -> str:
    """
    Get the complete source code and details of a specific function.
    
    This tool returns the full implementation of a function including:
    - Complete signature with all parameters
    - Full docstring
    - Complete source code
    
    Args:
        name: The exact function name. For class methods, use "ClassName.method_name"
              Examples: "authenticate_user", "DataProcessor.load_data"
    
    Returns:
        Complete function details including the source code.
    
    Example:
        get_details(name="authenticate_user")
        get_details(name="DataProcessor.transform")
    """
    global current_file
    
    logger.info(f"TOOL CALLED: get_details(name='{name}')")
    
    if current_file is None:
        return "ERROR: No file loaded. Call load_file() first."
    
    # Find the function
    found = None
    for func in current_file.get_all_functions():
        if func.name == name or func.full_name == name:
            found = func
            break
    
    if not found:
        all_names = [f.full_name for f in current_file.get_all_functions()]
        return f"Function '{name}' not found.\n\nAvailable functions: {', '.join(all_names)}"
    
    lines = []
    lines.append("=" * 60)
    lines.append(f"FUNCTION DETAILS: {found.full_name}")
    lines.append("=" * 60)
    lines.append(f"\nName: {found.full_name}")
    lines.append(f"Signature: {found.signature}")
    lines.append(f"Async: {'Yes' if found.is_async else 'No'}")
    lines.append(f"Location: lines {found.line_start} to {found.line_end}")
    
    if found.class_name:
        lines.append(f"Class: {found.class_name}")
    
    if found.args:
        lines.append(f"\nParameters:")
        for arg in found.args:
            lines.append(f"  - {arg}")
    
    if found.return_type:
        lines.append(f"\nReturn Type: {found.return_type}")
    
    if found.docstring:
        lines.append(f"\nDocstring:\n{found.docstring}")
    
    lines.append(f"\nSource Code:")
    lines.append("-" * 60)
    lines.append(found.source_code)
    lines.append("-" * 60)
    
    return "\n".join(lines)


# =============================================================================
# Run Server
# =============================================================================

if __name__ == "__main__":
    py_files = [f for f in os.listdir(DATA_DIR) 
                if f.endswith('.py') and f not in ['server.py', 'agent_runner.py']]
    
    logger.info("=" * 60)
    logger.info("CODE INSPECTOR MCP SERVER")
    logger.info("=" * 60)
    logger.info(f"Host: 0.0.0.0")
    logger.info(f"Port: 8051")
    logger.info(f"Transport: streamable-http")
    logger.info(f"Available Python files to analyze: {py_files}")
    logger.info("=" * 60)
    
    mcp.run(transport="streamable-http")
