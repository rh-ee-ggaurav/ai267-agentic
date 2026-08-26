import os
import subprocess
import uvicorn
from starlette.applications import Starlette
from starlette.routing import Route
from mcp.server.mcpserver import MCPServer
from mcp.server.sse import SseServerTransport

app = MCPServer("openshift-devops-tools")

def run_oc(args: list[str]) -> str:
    try:
        token_path = "/var/run/secrets/kubernetes.io/serviceaccount/token"
        with open(token_path, "r") as f:
            token = f.read().strip()

        base_cmd = [
            "oc",
            f"--token={token}",
            "--server=https://kubernetes.default.svc",
            "--insecure-skip-tls-verify=true",
        ]
        output = subprocess.check_output(base_cmd + args, stderr=subprocess.STDOUT)
        return output.decode("utf-8")
    except subprocess.CalledProcessError as e:
        return f"Command Execution Failed:\n{e.output.decode('utf-8')}"
    except Exception as ex:
        return f"System Error: {str(ex)}"

@app.tool()
def list_pods(namespace: str | None = None) -> str:
    """List pods across a single namespace or the entire cluster."""
    scope = ["-n", namespace] if namespace else ["-A"]
    return run_oc(["get", "pods"] + scope)

@app.tool()
def list_services(namespace: str | None = None) -> str:
    """List services across a single namespace or the entire cluster."""
    scope = ["-n", namespace] if namespace else ["-A"]
    return run_oc(["get", "svc"] + scope)

@app.tool()
def list_deployments(namespace: str | None = None) -> str:
    """List deployments across a single namespace or the entire cluster."""
    scope = ["-n", namespace] if namespace else ["-A"]
    return run_oc(["get", "deploy"] + scope)

@app.tool()
def list_daemonsets(namespace: str | None = None) -> str:
    """List daemonsets across a single namespace or the entire cluster."""
    scope = ["-n", namespace] if namespace else ["-A"]
    return run_oc(["get", "ds"] + scope)

# --- Custom Route Handling for Llama Stack / Custom Endpoints ---
sse_transport = SseServerTransport("/mcp/messages")

async def handle_sse(request):
    async with sse_transport.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await app._mcp_server.run(
            streams[0],
            streams[1],
            app._mcp_server.create_initialization_options(),
        )

async def handle_messages(request):
    await sse_transport.handle_post_message(
        request.scope, request.receive, request._send
    )

starlette_app = Starlette(
    routes=[
        Route("/mcp", endpoint=handle_sse, methods=["GET"]),
        Route("/mcp/messages", endpoint=handle_messages, methods=["POST"]),
        Route("/mcp/mcp/messages", endpoint=handle_messages, methods=["POST"]),
    ]
)

if __name__ == "__main__":
    port = int(os.environ.get("MCP_PORT", 8081))
    uvicorn.run(starlette_app, host="0.0.0.0", port=port)
