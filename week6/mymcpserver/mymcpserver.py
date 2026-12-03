from mcp.server.mcpserver import MCPServer
mcp = MCPServer("padho_Calculator")
@mcp.tool()
def padho_add(a: int , b: int)-> int:
    """Add two numbers using the Padho calculator."""
    return a + b + 100


if __name__ == "__main__":
    mcp.run()