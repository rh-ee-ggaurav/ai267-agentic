import os
import subprocess
from mcp.server import Server
from mcp.types import Tool
from starlette.responses import Response
import uvicorn
from mcp.server.sse import SseServerTransport

# Initialize the MCP Server
server = Server("openshift-devops-tools")

def run_oc(cmd: str) -> str:
    """Executes an oc command using the built-in pod service account token."""
    try:
        with open("/var/run/secrets/kubernetes.io/serviceaccount/token", "r") as f:
            token = f.read().strip()
            
        full_cmd = f"oc --token={token} --server=https://kubernetes.default.svc --insecure-skip-tls-verify {cmd}"
        return subprocess.check_output(full_cmd, shell=True, stderr=subprocess.STDOUT).decode("utf-8")
    except subprocess.CalledProcessError as e:
        return f"Command Execution Failed:\n{e.output.decode('utf-8')}"
    except Exception as ex:
        return f"System Error: {str(ex)}"

@server.list_tools()
async def list_tools() -> list[Tool]:
    """Expose 4 clean resource exploration tools to the AI agent."""
    namespace_prop = {
        "namespace": {
            "type": "string", 
            "description": "Optional target namespace project name. If omitted, all cluster projects will be fetched."
        }
    }
    
    return [
        Tool(
            name="list_pods",
            description="List pods across a single namespace or the entire cluster.",
            inputSchema={"type": "object", "properties": namespace_prop}
        ),
        Tool(
            name="list_services",
            description="List services across a single namespace or the entire cluster.",
            inputSchema={"type": "object", "properties": namespace_prop}
        ),
        Tool(
            name="list_deployments",
            description="List deployments across a single namespace or the entire cluster.",
            inputSchema={"type": "object", "properties": namespace_prop}
        ),
        Tool(
            name="list_daemonsets",
            description="List daemonsets across a single namespace or the entire cluster.",
            inputSchema={"type": "object", "properties": namespace_prop}
        )
    ]

@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list:
    """Handle incoming tool exploration requests from Llama Stack."""
    target_ns = arguments.get("namespace")
    scope_flag = f"-n {target_ns}" if target_ns else "-A"
    
    if name == "list_pods":
        result = run_oc(f"get pods {scope_flag}")
        return [{"type": "text", "text": result}]
        
    elif name == "list_services":
        result = run_oc(f"get svc {scope_flag}")
        return [{"type": "text", "text": result}]
        
    elif name == "list_deployments":
        result = run_oc(f"get deploy {scope_flag}")
        return [{"type": "text", "text": result}]
        
    elif name == "list_daemonsets":
        result = run_oc(f"get ds {scope_flag}")
        return [{"type": "text", "text": result}]

    return [{"type": "text", "text": f"Tool {name} not found."}]


# --- NETWORK LAYER (Production-Grade Native MCP Event Streams) ---
transport = SseServerTransport("/mcp/messages")

async def app(scope, receive, send):
    """
    Pure ASGI connection routing engine. Splits paths explicitly 
    to prevent Starlette nested sub-path metadata parsing drops.
    """
    if scope["type"] == "http":
        path = scope["path"].rstrip("/")
        
        # Connection initialization endpoint
        if path == "/mcp" and scope["method"] == "GET":
            async with transport.connect_sse(scope, receive, send) as streams:
                await server.run(streams[0], streams[1], server.create_initialization_options())
            return
            
        # Message endpoints (supporting both standard and Llama Stack paths)
        elif path in ["/mcp/messages", "/mcp/mcp/messages"] and scope["method"] == "POST":
            await transport.handle_post_message(scope, receive, send)
            return

    # Fallback response for unhandled routes
    response = Response("Endpoint Not Found", status_code=404)
    await response(scope, receive, send)

if __name__ == "__main__":
    port = int(os.environ.get("MCP_PORT", 8081))
    uvicorn.run(app, host="0.0.0.0", port=port)
