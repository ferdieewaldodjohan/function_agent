from typing import List
from typing_extensions import TypedDict
from typing import Annotated
import asyncio
import os
from dotenv import load_dotenv

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import AnyMessage, add_messages
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import ToolNode, tools_condition

from langchain_mcp_adapters.tools import load_mcp_tools
from langchain_mcp_adapters.prompts import load_mcp_prompt
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()


# =============================================================================
# CONFIGURATION - CHANGE THESE AS NEEDED
# =============================================================================

# MCP Server URL
MCP_SERVER_URL = "http://localhost:8051/mcp"

# LLM Configuration
LLM_BASE_URL = "http://localhost:11434/v1"
LLM_API_KEY = "ollama"
LLM_MODEL = "llama3.2" 


# =============================================================================
# State Definition
# =============================================================================

class State(TypedDict):
    messages: Annotated[List[AnyMessage], add_messages]


# =============================================================================
# Graph Builder
# =============================================================================

async def create_graph(session: ClientSession):
    """
    Create a LangGraph ReAct agent with tools loaded from MCP server.
    
    The agent will:
    1. Receive user message
    2. Decide which tool to call (if any)
    3. Execute the tool via MCP server
    4. Process the result
    5. Either call another tool or respond to user
    """
    
    # Initialize LLM
    if LLM_BASE_URL:
        llm = ChatOpenAI(
            base_url=LLM_BASE_URL,
            api_key=LLM_API_KEY,
            model=LLM_MODEL,
            temperature=0
        )
    else:
        llm = ChatOpenAI(
            api_key=LLM_API_KEY,
            model=LLM_MODEL,
            temperature=0
        )
    
    # Load tools dynamically from MCP server
    tools = await load_mcp_tools(session)
    
    # Bind tools to LLM - this enables tool calling
    llm_with_tools = llm.bind_tools(tools)
    
    # Load system prompt from MCP server
    try:
        prompt_result = await load_mcp_prompt(session, "system_prompt")
        system_prompt = prompt_result[0].content
    except Exception as e:
        print(f"Warning: Could not load system prompt from server: {e}")
        system_prompt = """You are Code Inspector AI. You MUST use tools to analyze Python code.
        
RULES:
1. Call load_file(filename="xxx.py") first
2. Then call list_functions() to see all functions
3. Report ONLY what the tools return - never make up function names"""
    
    # Create prompt template
    prompt_template = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder("messages")
    ])
    
    # Chain: prompt -> LLM with tools
    chat_chain = prompt_template | llm_with_tools
    
    # Define the chat node
    def chat_node(state: State) -> State:
        """Process user message and potentially call tools."""
        response = chat_chain.invoke({"messages": state["messages"]})
        return {"messages": [response]}
    
    # Build the graph
    graph_builder = StateGraph(State)
    
    # Add nodes
    graph_builder.add_node("chat_node", chat_node)
    graph_builder.add_node("tool_node", ToolNode(tools=tools))
    
    # Add edges
    graph_builder.add_edge(START, "chat_node")
    graph_builder.add_conditional_edges(
        "chat_node",
        tools_condition, 
        {"tools": "tool_node", "__end__": END}
    )
    graph_builder.add_edge("tool_node", "chat_node")  # After tool execution, go back to chat
    
    # Compile with memory for conversation history
    graph = graph_builder.compile(checkpointer=MemorySaver())
    
    return graph


# =============================================================================
# Main Application
# =============================================================================

async def main():
    """Main entry point - connects to MCP server and runs chat loop."""
    
    config = {"configurable": {"thread_id": "inspector-session-1"}}
    
    # Print banner
    print()
    print("=" * 65)
    print("  CODE INSPECTOR - Python Code Analysis Agent")
    print("=" * 65)
    print(f"  MCP Server: {MCP_SERVER_URL}")
    print(f"  LLM Model:  {LLM_MODEL}")
    print()
    
    # Warn about small models
    if "llama3.2" in LLM_MODEL.lower() or "3b" in LLM_MODEL.lower():
        print("WARNING: Small models may hallucinate and not execute tools")
        print("properly. Consider using 'llama3.1:8b' or 'gpt-4o-mini'")
        print()
    
    try:
        # Connect to MCP server
        async with streamablehttp_client(MCP_SERVER_URL) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                
                # Load and display available tools
                tools = await load_mcp_tools(session)
                tool_names = [t.name for t in tools]
                
                print(f"  Connected to MCP server")
                print(f"  Available tools: {tool_names}")
                print()
                print("=" * 65)
                print("  Commands:")
                print("    - Type your question to analyze code")
                print("    - Type 'quit' or 'exit' to quit")
                print("    - Type 'clear' to clear conversation history")
                print()
                print("  Example queries:")
                print("    - Load sample.py and list all functions")
                print("    - Search for functions related to authentication")
                print("    - Show me the source code of calculate_statistics")
                print("=" * 65)
                print()
                
                # Create the agent graph
                agent = await create_graph(session)
                
                # Main chat loop
                while True:
                    try:
                        # Get user input
                        user_input = input("You: ").strip()
                        
                        # Handle empty input
                        if not user_input:
                            continue
                        
                        # Handle exit commands
                        if user_input.lower() in ['quit', 'exit', 'q']:
                            print("\nGoodbye!")
                            break
                        
                        # Handle clear command
                        if user_input.lower() == 'clear':
                            config = {"configurable": {"thread_id": f"session-{id(config)}"}}
                            print("✓ Conversation history cleared.\n")
                            continue
                        
                        # Process the message
                        print("\n Processing...\n")
                        
                        # Invoke the agent
                        response = await agent.ainvoke(
                            {"messages": [("user", user_input)]},
                            config=config
                        )
                        
                        # Extract and display the final response
                        final_message = response["messages"][-1]
                        print(f"AI: {final_message.content}")
                        print()
                        print("-" * 65)
                        print()
                        
                    except KeyboardInterrupt:
                        print("\n\nGoodbye!")
                        break
                    except Exception as e:
                        print(f"\n Error: {e}")
                        print("Please try again.\n")
                        
    except ConnectionRefusedError:
        print("Connection refused!")
        print("\nMake sure the MCP server is running:")
        print("  python server.py")
        
    except Exception as e:
        print(f"\n Failed to connect: {e}")
        print("\nTroubleshooting:")
        print("  1. Make sure server.py is running: python server.py")
        print("  2. Make sure Ollama is running: ollama serve")
        print(f"  3. Make sure model is available: ollama pull {LLM_MODEL}")


# =============================================================================
# Entry Point
# =============================================================================

if __name__ == "__main__":
    asyncio.run(main())
