import socket
import hashlib

class NetworkClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        self.host = host
        self.port = port
        self.sock = None

    def connect(self) -> bool:
        """Mở kết nối TCP tới Server C."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5.0)  # Timeout 5 giây tránh treo UI nếu server sập
            self.sock.connect((self.host, self.port))
            return True
        except Exception as e:
            print(f"[Network] Không thể kết nối tới server {self.host}:{self.port} - {e}")
            self.sock = None
            return False

    def send_command(self, raw_cmd: str) -> str:
        """Gửi lệnh kết thúc bằng \\n và nhận dòng phản hồi từ Server C."""
        if not self.sock:
            if not self.connect():
                return "ERR|DISCONNECTED"

        try:
            # 1. Gửi gói tin
            message = raw_cmd.strip() + "\n"
            self.sock.sendall(message.encode("utf-8"))

            # 2. Nhận dòng phản hồi từ Server
            buffer = ""
            while "\n" not in buffer:
                chunk = self.sock.recv(1024).decode("utf-8")
                if not chunk:
                    raise ConnectionResetError("Server đã đóng kết nối")
                buffer += chunk

            return buffer.strip()
        except socket.timeout:
            return "ERR|TIMEOUT"
        except Exception as e:
            print(f"[Network] Lỗi nhận dữ liệu: {e}")
            self.close()
            return f"ERR|{str(e)}"

    def login(self, email: str, raw_pwd: str) -> dict:
        """Băm mật khẩu SHA-256 và gửi lệnh LOGIN."""
        pwd_hash = hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest()
        cmd = f"LOGIN {email} {pwd_hash}"
        response = self.send_command(cmd)

        # Phản hồi chuẩn từ Server:
        # Thành công: OK|<ROLE>|<FULLNAME>
        # Thất bại:   ERR|<LÝ DO>
        parts = response.split("|")
        if parts[0] == "OK":
            return {
                "success": True,
                "role": parts[1] if len(parts) > 1 else "STUDENT",
                "name": parts[2] if len(parts) > 2 else email,
                "email": email
            }
        else:
            err_msg = parts[1] if len(parts) > 1 else response
            return {"success": False, "message": err_msg}

    def register(self, email: str, raw_pwd: str, fullname: str, role: str) -> dict:
        """Băm mật khẩu SHA-256 và gửi lệnh REGISTER."""
        pwd_hash = hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest()
        cmd = f"REGISTER {email} {pwd_hash} {fullname} {role}"
        response = self.send_command(cmd)

        parts = response.split("|")
        if parts[0] == "OK":
            return {"success": True, "message": "Đăng ký thành công!"}
        else:
            err_msg = parts[1] if len(parts) > 1 else response
            return {"success": False, "message": err_msg}

    def close(self):
        """Đóng socket khi thoát hoặc logout."""
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None