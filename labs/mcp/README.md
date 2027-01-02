# Winnilab MCP (unpublished candidate)

<!-- mcp-name: io.github.arielsmoliar/winnilab -->

A local stdio MCP server for scripted agent-reliability tests. It wraps the existing [Winnilab runner](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/bring/RUNNER.md) rather than implementing another simulator.

Python 3.13 or later is required. The package depends on the exact coordinated Winnilab Bring and core versions. The three packages are coordinated at version 0.1.1 and must be available before public installation; this candidate is **not published**.

After installing the three reviewed local wheels into a virtual environment, point your MCP client's local server configuration at the absolute executable path (adapt the configuration to your client):

```json
{
  "mcpServers": {
    "winnilab": {
      "command": "/absolute/path/to/venv/bin/winnilab-mcp",
      "args": []
    }
  }
}
```

Tools: discover, validate, run, save, check. Tests use inline scripted cases and simulated counterparties on the local machine. No real transactions, real accounts, model-provider credentials, or arbitrary file paths are required. Save returns a regression object to the client; it does not accept a file path. The existing runner uses loopback HTTP during simulation; this is not a hosted MCP service.

The proposed registry descriptor is a candidate only. Check package and namespace ownership, validate against the official schema, approve and release the coordinated dependencies, then separately approve any MCP Registry publication. See [MCP Registry documentation](https://modelcontextprotocol.io/registry/quickstart).

Apache-2.0.
