"""Quick smoke test for the C TCP server. Start the server before running this file."""
import json
import socket
from concurrent.futures import ThreadPoolExecutor

HOST = "127.0.0.1"
PORT = 9090


def check_client(index: int) -> bool:
    request = {"version": 1, "requestId": f"smoke-{index}", "type": "HEARTBEAT", "payload": {}}
    with socket.create_connection((HOST, PORT), timeout=3) as sock:
        # Split one request across writes to check that TCP reads are framed by newline,
        # not by assuming one recv() equals one message.
        raw = (json.dumps(request, separators=(",", ":")) + "\n").encode()
        midpoint = max(1, len(raw) // 2)
        sock.sendall(raw[:midpoint])
        sock.sendall(raw[midpoint:])
        reader = sock.makefile("rb")
        response = json.loads(reader.readline().decode())
        return response.get("type") == "HEARTBEAT_ACK" and response.get("requestId") == request["requestId"]


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(check_client, range(10)))
    print(f"Passed: {sum(results)}/{len(results)} clients")
    raise SystemExit(0 if all(results) else 1)
