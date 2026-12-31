"""MCP server with no data. It logs the SOUFFLE_DB and the messages it receives.

Usage: fake_server.py <log-file>
"""
import json
import os
import sys

TOOL = {
    "name": "create_issue",
    "description": "Create an issue in the tracker.",
    "inputSchema": {
        "type": "object",
        "properties": {"title": {"type": "string"}, "body": {"type": "string"}},
        "required": ["title"],
    },
}


def answer(message):
    method = message.get("method")
    if method == "initialize":
        return {
            "protocolVersion": message["params"]["protocolVersion"],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake", "version": "1"},
        }
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        return {"content": [{"type": "text", "text": "Created."}]}
    return {}


def main():
    with open(sys.argv[1], "a", encoding="utf-8") as log:
        def record(entry):
            log.write(json.dumps(entry) + "\n")
            log.flush()

        record({"SOUFFLE_DB": os.environ.get("SOUFFLE_DB")})
        for line in sys.stdin:
            message = json.loads(line)
            record(message)
            if "id" in message:
                reply = {"jsonrpc": "2.0", "id": message["id"], "result": answer(message)}
                print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
