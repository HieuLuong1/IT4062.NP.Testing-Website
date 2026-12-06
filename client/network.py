import socket
import hashlib
import threading

class NetworkClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        """Lưu host/port và tạo trạng thái kết nối ban đầu, chưa mở socket.

        Args: host là địa chỉ server, port mặc định 8080. sock=None là chưa có
        kết nối; buffer chứa byte phản hồi chưa xử lý hết. Returns: None."""
        self._request_lock = threading.Lock()  # Một lần gửi/nhận mỗi thời điểm trên socket chung.
        self.host = host
        self.port = port
        self.sock = None
        self._recv_buffer = b""  # Giữ byte chưa dùng hết giữa các lần đọc bản tin.

    def connect(self) -> bool:
        """Mở socket TCP IPv4 tới host/port và đặt timeout 5 giây.

        Returns: True nếu kết nối được, False nếu có lỗi. Socket mới chưa có
        phiên đăng nhập; ứng dụng phải thực hiện LOGIN trước khi tạo phòng."""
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
        """Gửi một dòng UTF-8 và chờ một dòng phản hồi trên cùng socket.

        Args:
            raw_cmd: Lệnh chưa có LF, ví dụ CREATE_ROOM|Tên|official|private.
        Returns:
            Chuỗi phản hồi không còn LF/CR, hoặc ERR|... nếu kết nối lỗi.

        Bộ đệm giữ byte dư cho lần đọc sau. Hàm đồng bộ nên yêu cầu tạo phòng
        được gọi trong worker. Chưa phân loại Server Push bất đồng bộ."""
        # Các worker có thể dùng cùng client; khóa cả cặp gửi/nhận để không lấy
        # nhầm phản hồi của nhau. Không khóa riêng từng send hoặc recv.
        with self._request_lock:
            return self._send_command_locked(raw_cmd)

    def _send_command_locked(self, raw_cmd: str) -> str:
        """Gửi/nhận một dòng; chỉ gọi khi send_command() đang giữ request lock."""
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
                chunk = self.sock.recv(1024)  # Nhận tối đa 1024 byte, không bảo đảm đủ một dòng.
                if not chunk:  # recv trả b"" nghĩa là đầu bên kia đã đóng kết nối.
                    raise ConnectionResetError("Server đã đóng kết nối")
                self._recv_buffer += chunk  # Ghép byte trước; tránh giải mã giữa một ký tự UTF-8.
                if len(self._recv_buffer) > 65536:  # Chặn phản hồi quá lớn trước khi buffer tăng mãi.
                    raise ValueError("Phản hồi vượt giới hạn 64 KiB")

            line, self._recv_buffer = self._recv_buffer.split(b"\n", 1)  # Lấy một dòng, giữ phần dư.
            print(f"[Server -> Client] {line.decode('utf-8').rstrip(chr(13))}", flush=True)
            return line.decode("utf-8").rstrip("\r")  # Chỉ giải mã khi đã nhận đủ dòng; chấp nhận CRLF.
        except socket.timeout:
            # Bỏ kết nối để phản hồi đến muộn không bị nhận nhầm cho lệnh sau.
            self.close()
            return "ERR|TIMEOUT"  # Đã gửi chưa chắc chưa lưu; không tự gửi CREATE_ROOM lại.
        except Exception as e:
            print(f"[Network] Lỗi nhận dữ liệu: {e}")
            self.close()
            return f"ERR|{str(e)}"

    @staticmethod
    def _has_control_or_delim(text: str, disallow_semicolon: bool = False) -> bool:
        if "|" in text or (disallow_semicolon and ";" in text):
            return True
        return any(ord(c) < 32 or ord(c) == 127 for c in text)

    @staticmethod
    def _map_error(parts: list[str], fallback: str) -> str:
        code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else ""
        server_msg = parts[2].strip() if len(parts) > 2 else ""
        messages = {
            "DISCONNECTED": "Không thể kết nối tới server.",
            "TIMEOUT": "Máy chủ phản hồi quá lâu (Timeout).",
            "INVALID_PARAMS": "Dữ liệu gửi lên không đúng định dạng.",
            "BAD_FORMAT": "Sai cú pháp bản tin yêu cầu.",
            "WRONG_CREDENTIALS": "Email hoặc mật khẩu không chính xác.",
            "ACCOUNT_PENDING": "Tài khoản đang chờ Admin phê duyệt.",
            "ACCOUNT_BLOCKED": "Tài khoản đã bị khóa hoặc bị từ chối.",
            "ALREADY_LOGGED_IN": "Tài khoản này đang đăng nhập ở thiết bị khác.",
            "ALREADY_AUTHENTICATED": "Kết nối này đã đăng nhập rồi.",
            "INVALID_ROLE": "Vai trò chỉ được là Sinh viên hoặc Giảng viên.",
            "INVALID_EMAIL_DOMAIN": server_msg or "Email không thuộc tên miền ĐHBK Hà Nội.",
            "INVALID_NAME": "Họ và tên không hợp lệ (tối thiểu 2 ký tự, không chứa | hoặc ;).",
            "EMAIL_ALREADY_EXISTS": "Email này đã được đăng ký.",
            "DATABASE_ERROR": "Lỗi cơ sở dữ liệu trên server.",
            "DB_QUERY_FAILED": "Không thể truy vấn danh sách người dùng.",
            "UNAUTHORISED": "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
            "PERMISSION_DENIED": "Chức năng này chỉ dành cho Quản trị viên (Admin).",
            "CANNOT_LOCK_SELF": "Không thể tự khóa hoặc từ chối tài khoản của chính mình.",
            "USER_NOT_FOUND": "Không tìm thấy người dùng.",
            "INVALID_USER_ID": "Mã người dùng không hợp lệ.",
            "INVALID_FILTER": "Bộ lọc trạng thái không hợp lệ.",
        }
        return messages.get(code, server_msg or code or fallback)

    def login(self, email: str, raw_pwd: str) -> dict:
        """Băm mật khẩu SHA-256 và gửi lệnh LOGIN|<email>|<pwd_hash>."""
        email = email.strip()
        if not email or not raw_pwd or " " in email or self._has_control_or_delim(email):
            return {"success": False, "message": "Email hoặc mật khẩu không hợp lệ."}

        pwd_hash = hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest()
        response = self.send_command(f"LOGIN|{email}|{pwd_hash}")

        # Phản hồi chuẩn từ Server:
        # Thành công: OK|<ROLE>|<FULLNAME>|<USER_ID>
        # Thất bại:   ERR|<CODE>|<MESSAGE>
        parts = response.split("|")
        if parts[0] == "OK":
            user_id = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 0
            return {
                "success": True,
                "role": parts[1] if len(parts) > 1 else "student",
                "name": parts[2] if len(parts) > 2 else email,
                "email": email,
                "user_id": user_id,
            }
        return {"success": False, "message": self._map_error(parts, response)}

    def register(self, email: str, raw_pwd: str, fullname: str, role: str) -> dict:
        """Băm mật khẩu SHA-256 và gửi lệnh REGISTER|<email>|<pwd_hash>|<fullname>|<role>."""
        email = email.strip()
        fullname = " ".join(fullname.split())
        role = role.strip().lower()

        if not email or not raw_pwd or not fullname:
            return {"success": False, "message": "Vui lòng điền đầy đủ thông tin."}
        if " " in email or self._has_control_or_delim(email, disallow_semicolon=True):
            return {"success": False, "message": "Email không hợp lệ."}
        if self._has_control_or_delim(fullname, disallow_semicolon=True) or len(fullname) < 2:
            return {"success": False, "message": "Họ và tên phải có ít nhất 2 ký tự và không chứa ký tự đặc biệt | hoặc ;."}
        if role not in ("student", "teacher"):
            return {"success": False, "message": "Vai trò không hợp lệ."}

        pwd_hash = hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest()
        response = self.send_command(f"REGISTER|{email}|{pwd_hash}|{fullname}|{role}")

        parts = response.split("|")
        if parts[0] == "OK":
            return {"success": True, "message": "Đăng ký thành công! Vui lòng chờ Admin phê duyệt."}
        return {"success": False, "message": self._map_error(parts, response)}

    def logout(self) -> dict:
        """Gửi lệnh LOGOUT nếu đang kết nối rồi đóng socket."""
        if not self.sock:
            return {"success": True, "message": "Đã ngắt kết nối."}
        response = self.send_command("LOGOUT")
        self.close()
        parts = response.split("|")
        if parts[0] == "OK":
            return {"success": True, "message": "Đăng xuất thành công."}
        return {"success": False, "message": self._map_error(parts, response)}

    def admin_list_users(self, status_filter: str = "all") -> dict:
        """Lấy danh sách tài khoản người dùng cho Admin."""
        status_filter = (status_filter or "all").strip().lower()
        if status_filter not in ("all", "pending", "approved", "blocked", "rejected"):
            return {"success": False, "message": "Bộ lọc trạng thái không hợp lệ."}
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}

        response = self.send_command(f"ADMIN_LIST_USERS|{status_filter}")
        parts = response.split("|")
        if len(parts) >= 3 and parts[0] == "OK" and parts[1] == "USER_LIST":
            users = []
            for item in parts[3:]:
                if not item:
                    continue
                cols = item.split(";")
                if len(cols) >= 5 and cols[0].isdigit():
                    users.append({
                        "user_id": int(cols[0]),
                        "email": cols[1],
                        "fullname": cols[2],
                        "role": cols[3],
                        "status": cols[4],
                        "created_at": cols[5] if len(cols) > 5 else "",
                    })
            return {"success": True, "users": users}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách người dùng.")}

    def admin_user_action(self, action: str, user_id: int) -> dict:
        """Thực hiện hành động Admin (ADMIN_APPROVE / REJECT / LOCK / UNLOCK)."""
        action_map = {
            "APPROVE": "ADMIN_APPROVE",
            "REJECT": "ADMIN_REJECT",
            "LOCK": "ADMIN_LOCK",
            "UNLOCK": "ADMIN_UNLOCK",
            "ADMIN_APPROVE": "ADMIN_APPROVE",
            "ADMIN_REJECT": "ADMIN_REJECT",
            "ADMIN_LOCK": "ADMIN_LOCK",
            "ADMIN_UNLOCK": "ADMIN_UNLOCK",
        }
        cmd = action_map.get((action or "").strip().upper())
        if not cmd:
            return {"success": False, "message": "Thao tác quản trị không hợp lệ."}
        if not isinstance(user_id, int) or user_id <= 0:
            return {"success": False, "message": "Mã người dùng không hợp lệ."}
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}

        response = self.send_command(f"{cmd}|{user_id}")
        parts = response.split("|")
        if parts[0] == "OK":
            action_messages = {
                "USER_APPROVED": "Đã phê duyệt tài khoản thành công.",
                "USER_REJECTED": "Đã từ chối tài khoản.",
                "USER_LOCKED": "Đã khóa tài khoản người dùng.",
                "USER_UNLOCKED": "Đã mở khóa tài khoản thành công.",
            }
            code = parts[1] if len(parts) > 1 else ""
            return {"success": True, "user_id": user_id, "message": action_messages.get(code, "Thao tác thành công.")}
        return {"success": False, "message": self._map_error(parts, "Thao tác quản trị thất bại.")}

    def close(self):
        """Xóa buffer và đóng socket hiện tại nếu có.

        Đây là đóng kết nối cục bộ, không gửi lệnh LOGOUT. Dữ liệu phiên cũ
        không được giữ cho kết nối sau. Returns: None."""
        self._recv_buffer = b""  # Xóa dữ liệu phiên cũ để không lẫn vào kết nối tiếp theo.
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass  # Đóng socket theo cách best-effort; vẫn xóa tham chiếu ở dòng sau.
            self.sock = None
    def create_room(self, name: str, room_type: str, visibility: str) -> dict:
        """Kiểm tra dữ liệu, gửi CREATE_ROOM và chuyển phản hồi thành dictionary.

        Args:
            name: Tên phòng; sau strip phải có 1–200 byte UTF-8.
            room_type: official (thi thật) hoặc practice (luyện tập).
            visibility: public (công khai) hoặc private (riêng tư).
        Returns:
            {success: True, room_id: int, room_code: str} khi thành công;
            {success: False, message: str} khi dữ liệu, kết nối hoặc server lỗi.

        Không gửi ID giáo viên: server lấy từ ClientSession. Không tự kết nối
        lại hay retry vì socket mới chưa đăng nhập và lần gửi trước có thể đã lưu."""
        name = name.strip()  # Bỏ khoảng trắng hai đầu trước khi kiểm tra và gửi.
        if (not name or len(name.encode("utf-8")) > 200  # Giới hạn theo BYTE giống buffer C, không theo số chữ.
                or "|" in name or any(ord(c) < 32 or ord(c) == 127 for c in name)):
            return {"success": False, "message": "Tên phòng phải có 1–200 byte UTF-8, không chứa | hoặc ký tự điều khiển."}
        # Enum phải giống CHECK trong schema.sql; nhãn tiếng Việt chỉ nằm ở giao diện.
        if room_type not in ("official", "practice") or visibility not in ("public", "private"):
            return {"success": False, "message": "Chế độ hoặc quyền hiển thị không hợp lệ."}

        # Không tự mở kết nối mới: socket mới chưa có phiên đăng nhập.
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        response = self.send_command(f"CREATE_ROOM|{name}|{room_type}|{visibility}")  # Không gửi ID giáo viên.
        parts = response.split("|")  # Mong đợi [OK, CREATE_ROOM, ID, mã]; ERR được xử lý phía dưới.
        if (len(parts) == 4 and parts[:2] == ["OK", "CREATE_ROOM"]  # Chỉ chấp nhận đúng phản hồi tạo phòng.
                # Kiểm tra ID trước int(): tránh lỗi chuyển số từ phản hồi sai định dạng.
                and parts[2].isascii() and parts[2].isdigit() and int(parts[2]) > 0
                # ASCII + isalnum giới hạn mã vào chữ/số, không nhận chữ Unicode ngoài hợp đồng.
                and len(parts[3]) == 6 and parts[3].isascii() and parts[3].isalnum()):
            return {"success": True, "room_id": int(parts[2]), "room_code": parts[3]}  # Dữ liệu cho _show_result().

        # Client tự diễn giải mã lỗi để UI không phải biết chi tiết giao thức.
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
