import socket
import hashlib

class NetworkClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        self.host = host
        self.port = port
        self.sock = None
        self._recv_buffer = b""  # Giữ byte chưa dùng hết giữa các lần đọc bản tin.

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
            message = raw_cmd.strip() + "\n"  # LF đánh dấu hết một bản tin trên luồng TCP.
            print(f"[Client -> Server] {message.strip()}", flush=True)
            self.sock.sendall(message.encode("utf-8"))  # Mã hóa tiếng Việt thành byte, gửi đủ toàn bộ yêu cầu.

            # 2. Nhận dòng phản hồi từ Server
            while b"\n" not in self._recv_buffer:  # Một lần recv có thể chưa nhận đủ bản tin.
                chunk = self.sock.recv(1024)
                if not chunk:
                    raise ConnectionResetError("Server đã đóng kết nối")
                self._recv_buffer += chunk  # Ghép byte trước; tránh giải mã giữa một ký tự UTF-8.
                if len(self._recv_buffer) > 65536:
                    raise ValueError("Phản hồi vượt giới hạn 64 KiB")

            line, self._recv_buffer = self._recv_buffer.split(b"\n", 1)  # Lấy một dòng, giữ phần dư.
            print(f"[Server -> Client] {line.decode('utf-8').rstrip(chr(13))}", flush=True)
            return line.decode("utf-8").rstrip("\r")  # Chỉ giải mã khi đã nhận đủ dòng; chấp nhận CRLF.
        except socket.timeout:
            # Bỏ kết nối để phản hồi đến muộn không bị nhận nhầm cho lệnh sau.
            self.close()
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
        self._recv_buffer = b""  # Xóa dữ liệu phiên cũ để không lẫn vào kết nối tiếp theo.
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
    def create_room(self, name: str, room_type: str, visibility: str) -> dict:
        """Gửi CREATE_ROOM; ID giáo viên được server lấy từ phiên đăng nhập.

        Tên tối đa 200 byte UTF-8; không cho ký tự điều khiển hoặc dấu | vì
        giao thức dùng | chia trường và LF kết thúc bản tin.
        """
        name = name.strip()  # Bỏ khoảng trắng hai đầu trước khi kiểm tra và gửi.
        if (not name or len(name.encode("utf-8")) > 200  # Giới hạn theo BYTE giống buffer C, không theo số chữ.
                or "|" in name or any(ord(c) < 32 or ord(c) == 127 for c in name)):
            return {"success": False, "message": "Tên phòng phải có 1–200 byte UTF-8, không chứa | hoặc ký tự điều khiển."}
        if room_type not in ("official", "practice") or visibility not in ("public", "private"):
            return {"success": False, "message": "Chế độ hoặc quyền hiển thị không hợp lệ."}

        # Không tự mở kết nối mới: socket mới chưa có phiên đăng nhập.
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        response = self.send_command(f"CREATE_ROOM|{name}|{room_type}|{visibility}")  # Không gửi ID giáo viên.
        parts = response.split("|")
        if (len(parts) == 4 and parts[:2] == ["OK", "CREATE_ROOM"]  # Chỉ chấp nhận đúng phản hồi tạo phòng.
                and parts[2].isascii() and parts[2].isdigit() and int(parts[2]) > 0
                and len(parts[3]) == 6 and parts[3].isascii() and parts[3].isalnum()):
            return {"success": True, "room_id": int(parts[2]), "room_code": parts[3]}  # Dữ liệu cho _show_result().

        messages = {
            "UNAUTHENTICATED": "Vui lòng đăng nhập trước khi tạo phòng.",
            "FORBIDDEN": "Chỉ giảng viên đã được duyệt mới được tạo phòng.",
            "INVALID_ROOM_NAME": "Tên phòng không hợp lệ hoặc quá dài.",
            "INVALID_ROOM_TYPE": "Chế độ phòng không hợp lệ.",
            "INVALID_VISIBILITY": "Quyền hiển thị không hợp lệ.",
            "INVALID_REQUEST": "Bản tin tạo phòng không hợp lệ.",
            "DATABASE_ERROR": "Server không thể lưu phòng thi.",
            "ROOM_CODE_UNAVAILABLE": "Không sinh được mã phòng, vui lòng thử lại.",
            "DISCONNECTED": "Không thể kết nối server.",
            "TIMEOUT": "Chưa nhận được kết quả. Phòng có thể đã được tạo; kiểm tra trước khi gửi lại.",
        }
        code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else ""  # Mã lỗi -> thông báo tiếng Việt bên dưới.
        return {"success": False, "message": messages.get(code, "Không nhận được phản hồi tạo phòng hợp lệ.")}
