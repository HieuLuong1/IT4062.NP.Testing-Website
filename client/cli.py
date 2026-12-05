import os
import sys
from dotenv import load_dotenv
from network import NetworkClient

load_dotenv()


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else os.getenv("NETWORK_HOST", "127.0.0.1")
    port = int(sys.argv[2]) if len(sys.argv) > 2 else int(os.getenv("NETWORK_PORT", "9090"))

    client = NetworkClient(host=host, port=port)
    if not client.connect():
        print(f"Không thể kết nối tới {host}:{port}")
        sys.exit(1)

    print(f"Đã kết nối tới {host}:{port}. Nhập lệnh (gõ EXIT để thoát):")
    try:
        for line in sys.stdin:
            cmd = line.strip()
            if not cmd:
                continue
            if cmd.upper() == "EXIT":
                client.logout()
                break

            upper_cmd = cmd.upper()
            if upper_cmd.startswith("LOGIN|"):
                parts = cmd.split("|")
                if len(parts) == 3:
                    print(client.login(parts[1], parts[2]))
                else:
                    print("Cú pháp: LOGIN|<email>|<password>")
            elif upper_cmd.startswith("EXPORT_ROOM_DETAIL|"):
                parts = cmd.split("|", 1)
                room_code = parts[1].strip() if len(parts) > 1 else ""
                res = client.export_room_detail(room_code, auto_save=True, out_dir=".")
                if res.get("success"):
                    print(f"Đã lưu file CSV tại: {res['csv_path']} ({len(res['records'])} bản ghi)")
                else:
                    print(f"Lỗi: {res.get('message')}")
            else:
                print(client.send_command(cmd))
    finally:
        client.close()


if __name__ == "__main__":
    main()
