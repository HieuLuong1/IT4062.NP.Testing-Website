import os
import csv
import socket
import hashlib
import json
import threading
from datetime import datetime


class NetworkClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9090):
        """Lưu host/port và tạo trạng thái kết nối ban đầu, chưa mở socket.

        Args: host là địa chỉ server, port mặc định 9090. sock=None là chưa có
        kết nối; buffer chứa byte phản hồi chưa xử lý hết. Returns: None."""
        self._request_lock = threading.Lock()  # Một lần gửi/nhận mỗi thời điểm trên socket chung.
        self.host = host
        self.port = port
        self.sock = None
        self._recv_buffer = b""
        # Tạo file log riêng cho mỗi cửa sổ client theo PID
        os.makedirs("logs", exist_ok=True)
        now = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._log_path = f"logs/client_{now}_pid{os.getpid()}.log"
        self._log_lock = threading.Lock() # Do sử dụng cơ chế đa luồng, ta đặt khóa để tránh ghi đè cùng lúc vào file log ở bên phía client 

    def _log(self, tag: str, msg: str):
        # 1. Nếu là lệnh đăng nhập hoặc đăng ký thì che mật khẩu
        if msg.startswith("LOGIN|") or msg.startswith("REGISTER|"):
            parts = msg.split("|")       # Cắt chuỗi theo dấu | thành danh sách
            if len(parts) >= 3:          # Nếu có từ 3 phần trở lên (Lệnh | Email | Mật khẩu)
                parts[2] = "***"         # Đổi phần mật khẩu (vị trí số 2) thành ***
            msg = "|".join(parts)        # Ghép các phần lại thành 1 chuỗi bằng dấu |

        # 2. Lấy thời gian hiện tại và ghép thành 1 dòng log hoàn chỉnh
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{time_str}] [{tag}] {msg}\n"

        # 3. Khóa lại để ghi nối vào cuối file log (tránh 2 luồng ghi đè nhau)
        with self._log_lock:
            with open(self._log_path, "a", encoding="utf-8") as f:
                f.write(line)

    def connect(self) -> bool:
        """Mở socket TCP IPv4 tới host/port và đặt timeout 5 giây.

        Returns: True nếu kết nối được, False nếu có lỗi. Socket mới chưa có
        phiên đăng nhập; ứng dụng phải thực hiện LOGIN trước khi tạo phòng."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5.0)
            self.sock.connect((self.host, self.port))
            self._log("CONNECT", f"OK {self.host}:{self.port}")
            return True
        except Exception as e:
            self._log("CONNECT", f"FAIL {self.host}:{self.port} - {e}")
            self.sock = None
            return False
    # Sử dụng khóa ở đa luồng để đảm bảo việc gửi nhận của cùng 1 đoạn tin được thông suốt
    # Khóa chỉ sử dụng cho các worker cần gửi lệnh lên trên socket
    # Đối với các luồng giao diện (ở đây ta chỉ có đúng 1 luồng) thì không cần chờ đợi 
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

    def _read_line_locked(self) -> str:
        """Đọc đúng 1 dòng UTF-8 kết thúc bằng '\\n' (chỉ gọi khi đang giữ _request_lock)."""
        while b"\n" not in self._recv_buffer:  # Một lần recv có thể chưa nhận đủ bản tin.
            chunk = self.sock.recv(1024)  # Nhận tối đa 1024 byte, không bảo đảm đủ một dòng.
            if not chunk:  # recv trả b"" nghĩa là đầu bên kia đã đóng kết nối.
                raise ConnectionResetError("Server đã đóng kết nối")
            self._recv_buffer += chunk  # Ghép byte trước; tránh giải mã giữa một ký tự UTF-8.
            if len(self._recv_buffer) > 65536:  # Chặn phản hồi quá lớn trước khi buffer tăng mãi.
                raise ValueError("Phản hồi vượt giới hạn 64 KiB")
        line, self._recv_buffer = self._recv_buffer.split(b"\n", 1)
        decoded = line.decode("utf-8").rstrip("\r")
        print(f"[Server -> Client] {decoded}", flush=True)
        self._log("RECV", decoded)
        return decoded

    def _send_command_locked(self, raw_cmd: str) -> str:
        """Gửi/nhận một dòng; chỉ gọi khi send_command() đang giữ request lock."""
        if not self.sock:
            if not self.connect():
                return "ERR|DISCONNECTED"

        try:
            message = raw_cmd.strip() + "\n"
            self._log("SEND", raw_cmd.strip())
            self.sock.sendall(message.encode("utf-8"))
            return self._read_line_locked()
        except socket.timeout:
            self._log("ERROR", "TIMEOUT")
            self.close()
            return "ERR|TIMEOUT"  # Đã gửi chưa chắc chưa lưu; không tự gửi CREATE_ROOM lại.
        except Exception as e:
            self._log("ERROR", f"RECV_FAIL {e}")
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
            "DB_ERROR": "Lỗi truy vấn cơ sở dữ liệu trên server.",
            "DB_QUERY_FAILED": "Không thể truy vấn danh sách người dùng.",
            "UNAUTHORISED": "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
            "PERMISSION_DENIED": "Chức năng này chỉ dành cho Quản trị viên (Admin).",
            "CANNOT_LOCK_SELF": "Không thể tự khóa hoặc từ chối tài khoản của chính mình.",
            "USER_NOT_FOUND": "Không tìm thấy người dùng.",
            "ROOM_NOT_FOUND": "Không tìm thấy phòng thi hoặc bạn không có quyền truy cập phòng này.",
            "INVALID_USER_ID": "Mã người dùng không hợp lệ.",
            "INVALID_FILTER": "Bộ lọc trạng thái không hợp lệ.",
            "FORBIDDEN": server_msg or "Bạn không có quyền thực hiện thao tác này.",
            "FORBIDDEN_COURSE": "Bạn không phụ trách môn học của chương này.",
            "QUESTION_NOT_FOUND": "Không tìm thấy câu hỏi.",
            "QUESTION_IN_USE": "Câu hỏi đã được sử dụng trong bài thi, không thể xóa.",
            "INVALID_QUESTION_TYPE": "Dạng câu hỏi không hợp lệ.",
            "INVALID_DIFFICULTY": "Mức độ khó không hợp lệ.",
            "INVALID_CONTENT": "Nội dung câu hỏi quá ngắn hoặc chứa ký tự cấm (|, ;, ~).",
            "INVALID_OPTIONS": server_msg or "Dữ liệu phương án trả lời không hợp lệ.",
            "INSUFFICIENT_QUESTIONS": server_msg or "Ngân hàng câu hỏi của môn học chưa đủ số lượng cho đề thi.",
            "INVALID_STATUS": "Trạng thái đề thi hoặc ca thi không hợp lệ.",
            "INVALID_TIME_RANGE": "Thời gian phải theo định dạng YYYY-MM-DD HH:MM:SS và bắt đầu trước kết thúc.",
            "EXAM_NOT_FOUND": "Không tìm thấy đề thi thuộc môn bạn phụ trách.",
            "EXAM_NOT_PUBLISHED": "Chỉ có thể gắn đề thi ở trạng thái published vào ca thi.",
            "SESSION_NOT_FOUND": "Không tìm thấy ca thi.",
            "INVALID_TRANSITION": server_msg or "Không thể chuyển sang trạng thái này.",
            "COURSE_EXISTS": "Tên môn học này đã tồn tại.",
            "COURSE_NOT_FOUND": "Không tìm thấy môn học.",
            "MODE_MISMATCH": server_msg or "Chế độ đề thi không khớp với loại phòng thi.",
        }
        return messages.get(code, server_msg or code or fallback)

    def login(self, email: str, raw_pwd: str) -> dict:
        email = email.strip()
        if not email or not raw_pwd or " " in email or self._has_control_or_delim(email):
            return {"success": False, "message": "Email hoặc mật khẩu không hợp lệ."}

        pwd_hash = hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest()
        response = self.send_command(f"LOGIN|{email}|{pwd_hash}")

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
        if not self.sock:
            return {"success": True, "message": "Đã ngắt kết nối."}
        response = self.send_command("LOGOUT")
        self.close()
        parts = response.split("|")
        if parts[0] == "OK":
            return {"success": True, "message": "Đăng xuất thành công."}
        return {"success": False, "message": self._map_error(parts, response)}

    def admin_list_users(self, status_filter: str = "all") -> dict:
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
            self._log("CLOSE", "Socket closed")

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

        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        # Ghép bản tin tạo phòng.
        response = self.send_command(f"CREATE_ROOM|{name}|{room_type}|{visibility}")  # Không gửi ID giáo viên.

        parts = response.split("|")  # Mong đợi [OK, CREATE_ROOM, ID, mã]; ERR được xử lý phía dưới.
        if (len(parts) == 4 and parts[:2] == ["OK", "CREATE_ROOM"]  # Chỉ chấp nhận đúng phản hồi tạo phòng.
                # Kiểm tra ID trước int(): tránh lỗi chuyển số từ phản hồi sai định dạng.
                and parts[2].isascii() and parts[2].isdigit() and int(parts[2]) > 0
                # ASCII + isalnum giới hạn mã vào chữ/số, không nhận chữ Unicode ngoài hợp đồng.
                and len(parts[3]) == 6 and parts[3].isascii() and parts[3].isalnum()):
            return {"success": True, "room_id": int(parts[2]), "room_code": parts[3]}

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
        code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else ""
        return {"success": False, "message": messages.get(code, "Không nhận được phản hồi tạo phòng hợp lệ.")}

    def _room_error(self, response: str) -> dict:
        """Đổi mã lỗi của các lệnh danh sách/tham gia thành thông báo giao diện."""
        messages = {
            "UNKNOWN_COMMAND": "Server đang chạy chưa hỗ trợ lệnh này. Hãy build và khởi động lại server.",
            "UNAUTHENTICATED": "Vui lòng đăng nhập lại.",
            "UNAUTHORISED": "Vui lòng đăng nhập lại.",
            "FORBIDDEN": "Tài khoản không có quyền thực hiện thao tác này.",
            "INVALID_REQUEST": "Yêu cầu phòng thi không hợp lệ.",
            "INVALID_ROOM_CODE": "Mã phòng phải gồm đúng 6 ký tự chữ và số.",
            "ROOM_NOT_FOUND": "Không có phòng nào với mã này.",
            "ROOM_CODE_MISMATCH": "Mã phòng không đúng với phòng bạn đã chọn.",
            "ROOM_NOT_JOINED": "Bạn cần tham gia phòng trước khi vào phòng chờ.",
            "ROOM_BANNED": "Bạn đã bị cấm tham gia phòng này.",
            "ROOM_NOT_PUBLIC": "Chỉ được tham gia trực tiếp với phòng luyện tập công khai.",
            "DATABASE_ERROR": "Server không thể xử lý dữ liệu phòng.",
            "RESPONSE_TOO_LARGE": "Dữ liệu phòng quá lớn để tải. Vui lòng báo người quản lý.",
            "TIMEOUT": "Chưa nhận được kết quả. Hãy tải lại danh sách để kiểm tra trước khi thử tiếp.",
            "DISCONNECTED": "Không thể kết nối server. Vui lòng đăng nhập lại.",
        }
        parts = response.split("|", 2)
        code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else "INVALID_RESPONSE"
        return {"success": False, "message": messages.get(code, "Phản hồi phòng thi không hợp lệ.")}

    @staticmethod
    def _valid_room_id(value, allow_zero=False):
        """ID giao thức là số nguyên SQLite 64-bit; bool không được coi là ID."""
        return type(value) is int and (0 if allow_zero else 1) <= value <= 2**63 - 1

    @staticmethod
    def _valid_room_time(value):
        """Thời gian cùng định dạng mới được UI so sánh theo thứ tự chuỗi."""
        if not isinstance(value, str):
            return False
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S") == value
        except ValueError:
            return False

    def _valid_room(self, room):
        """Các trường phòng dùng chung cho danh sách và phòng chờ."""
        return (isinstance(room, dict) and self._valid_room_id(room.get("room_id"))
                and isinstance(room.get("room_name"), str)
                and room.get("type") in ("official", "practice")
                and room.get("visibility") in ("public", "private"))

    def _valid_room_list_item(self, room, teacher):
        """Kiểm tra thêm các trường riêng của từng loại danh sách."""
        if not self._valid_room(room):
            return False
        if teacher:
            code = room.get("room_code")
            return (isinstance(code, str) and len(code) == 6 and code.isascii() and code.isalnum()
                    and type(room.get("session_count")) is int and room["session_count"] >= 0)
        return (isinstance(room.get("teacher_name"), str)
                and type(room.get("joined")) is int and room["joined"] in (0, 1))

    def _parse_room_page(self, response, command, cursor, teacher=False):
        """Đọc cùng hợp đồng phân trang cho hai vai trò: 20 phòng, ID giảm dần."""
        parts = response.split("|", 3)  # Không tách các dấu | có trong nội dung JSON.
        if len(parts) != 4 or parts[:2] != ["OK", command]:
            return self._room_error(response)
        try:
            if not parts[2].isascii() or not parts[2].isdigit():
                raise ValueError("Cursor không hợp lệ")
            next_cursor = int(parts[2])
            if not self._valid_room_id(next_cursor, allow_zero=True):
                raise ValueError("Cursor vượt giới hạn")
            rooms = json.loads(parts[3])
            if not isinstance(rooms, list) or len(rooms) > 20:
                raise ValueError("Danh sách phòng không hợp lệ")
            upper_bound = cursor if cursor else 2**63
            for room in rooms:
                if not self._valid_room_list_item(room, teacher) or room["room_id"] >= upper_bound:
                    raise ValueError("Thông tin hoặc thứ tự phòng không hợp lệ")
                upper_bound = room["room_id"]
            if next_cursor and (len(rooms) != 20 or next_cursor != upper_bound):
                raise ValueError("Cursor không trỏ tới cuối trang đầy đủ")
            return {"success": True, "rooms": rooms, "next_cursor": next_cursor}
        except (ValueError, TypeError, RecursionError):
            return self._room_error("ERR|INVALID_RESPONSE")

    def list_rooms(self, scope: str = "OFFICIAL", cursor: int = 0) -> dict:
        """OFFICIAL: thi công khai hoặc thi đã tham gia; PRACTICE: luyện tập, trừ banned."""
        if scope not in ("OFFICIAL", "PRACTICE") or not self._valid_room_id(cursor, allow_zero=True):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"LIST_ROOMS|{scope}|{cursor}")
        return self._parse_room_page(response, "LIST_ROOMS", cursor)

    def join_room_by_code(self, code: str, expected_room_id=None) -> dict:
        """Tham gia bằng mã phân biệt hoa/thường; gửi kèm expected_room_id nếu mở từ popup phòng."""
        code = code.strip()
        if len(code) != 6 or not code.isascii() or not code.isalnum():
            return self._room_error("ERR|INVALID_ROOM_CODE")
        if expected_room_id is not None:
            if not self._valid_room_id(expected_room_id):
                return self._room_error("ERR|INVALID_REQUEST")
            return self._join_room_command(f"JOIN_ROOM_BY_CODE|{code}|{expected_room_id}")
        return self._join_room_command(f"JOIN_ROOM_BY_CODE|{code}")

    def join_public_room(self, room_id: int) -> dict:
        """Tham gia theo ID; server kiểm tra lại phòng luyện tập/công khai."""
        if not self._valid_room_id(room_id):
            return self._room_error("ERR|INVALID_REQUEST")
        return self._join_room_command(f"JOIN_ROOM|{room_id}")

    def _join_room_command(self, command: str) -> dict:
        """Gửi một yêu cầu tham gia và đọc JSON {room_id, room_name, type}; không tự retry."""
        if not self.sock:
            return self._room_error("ERR|UNAUTHENTICATED")
        response = self.send_command(command)
        parts = response.split("|", 2)
        if len(parts) != 3 or parts[:2] != ["OK", "JOIN_ROOM"]:
            return self._room_error(response)
        try:
            payload = json.loads(parts[2])
            if (not isinstance(payload, dict)
                    or type(payload.get("room_id")) is not int
                    or not 0 < payload["room_id"] <= 2**63 - 1
                    or not isinstance(payload.get("room_name"), str)
                    or payload.get("type") not in ("official", "practice")):
                raise ValueError("Phản hồi tham gia không hợp lệ")
            return {
                "success": True,
                "room_id": payload["room_id"],
                "room_name": payload["room_name"],
                "type": payload["type"],
            }
        except (ValueError, TypeError):
            return self._room_error("ERR|INVALID_RESPONSE")

    def list_result_rooms(self) -> dict:
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        response = self.send_command("LIST_RESULT_ROOMS")
        parts = response.split("|")
        if len(parts) >= 3 and parts[0] == "OK" and parts[1] == "RESULT_ROOMS":
            rooms = []
            for item in parts[2].split(";"):
                if not item:
                    continue
                cols = item.split("~")
                if len(cols) >= 10:
                    rooms.append({
                        "room_code": cols[0],
                        "room_name": cols[1],
                        "course_id": int(cols[2]) if cols[2].isdigit() else 0,
                        "course_name": cols[3],
                        "session_id": int(cols[4]) if cols[4].isdigit() else 0,
                        "session_name": cols[5],
                        "submitted_count": int(cols[6]) if cols[6].isdigit() else 0,
                        "avg_score": float(cols[7]),
                        "max_score": float(cols[8]),
                        "min_score": float(cols[9]),
                    })
            return {"success": True, "rooms": rooms}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách phòng thi.")}

    def list_result_room(self, room_code: str) -> dict:
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        response = self.send_command(f"LIST_RESULT_ROOM|{room_code}")
        parts = response.split("|")
        if len(parts) >= 3 and parts[0] == "OK" and parts[1] == "RESULT_ROOM":
            records = []
            for item in parts[2].split(";"):
                if not item:
                    continue
                cols = item.split("~")
                if len(cols) >= 9:
                    records.append({
                        "session_id": int(cols[0]) if cols[0].isdigit() else 0,
                        "session_name": cols[1],
                        "user_id": int(cols[2]) if cols[2].isdigit() else 0,
                        "fullname": cols[3],
                        "email": cols[4],
                        "status": cols[5],
                        "score": float(cols[6]),
                        "violation_count": int(cols[7]) if cols[7].isdigit() else 0,
                        "submit_at": cols[8],
                    })
            return {"success": True, "records": records}
        return {"success": False, "message": self._map_error(parts, "Không thể tải kết quả phòng thi.")}
        
    def export_room_detail(self, room_code: str, auto_save: bool = True, out_dir: str = ".") -> dict:
        room_code = (room_code or "").strip()
        if not room_code or self._has_control_or_delim(room_code):
            return {"success": False, "message": "Mã phòng không hợp lệ."}
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        response = self.send_command(f"EXPORT_ROOM_DETAIL|{room_code}")
        parts = response.split("|")
        if len(parts) >= 3 and parts[0] == "OK" and parts[1] == "ROOM_DETAIL":
            records = []
            max_q_count = 0
            for item in parts[2].split(";"):
                if not item:
                    continue
                cols = item.split("~")
                if len(cols) >= 11:
                    q_count = int(cols[2]) if cols[2].isdigit() else 0
                    max_q_count = max(max_q_count, q_count)
                    answers = [a.strip() for a in cols[10].split("^")] if cols[10] else []
                    verify_status = cols[11].strip() if len(cols) >= 12 and cols[11].strip() else "none"
                    records.append({
                        "session_id": int(cols[0]) if cols[0].isdigit() else 0,
                        "session_name": cols[1],
                        "question_count": q_count,
                        "fullname": cols[3],
                        "email": cols[4],
                        "status": cols[5],
                        "correct_count": int(cols[6]) if cols[6].isdigit() else 0,
                        "score": float(cols[7]),
                        "violation_count": int(cols[8]) if cols[8].isdigit() else 0,
                        "submit_at": cols[9],
                        "answers": answers,
                        "verify_status": verify_status,
                    })

            csv_path = ""
            if auto_save:
                os.makedirs(out_dir, exist_ok=True)
                csv_path = os.path.abspath(os.path.join(out_dir, f"{room_code}_ket_qua.csv"))
                self.save_room_detail_csv(csv_path, max_q_count, records)

            return {
                "success": True,
                "max_question_count": max_q_count,
                "records": records,
                "csv_path": csv_path,
            }
        return {"success": False, "message": self._map_error(parts, "Không thể tải dữ liệu chi tiết phòng thi.")}

    def upload_image(self, file_path: str) -> dict:
        """Gửi ảnh thô lên Server: UPLOAD_IMAGE|<ext>|<size> -> raw bytes -> OK|UPLOAD_IMAGE|<name>."""
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        if not file_path or not os.path.isfile(file_path):
            return {"success": False, "message": "Không tìm thấy file ảnh."}

        ext = os.path.splitext(file_path)[1].lstrip(".").lower()
        if ext not in ("png", "jpg", "jpeg", "webp"):
            return {"success": False, "message": "Chỉ hỗ trợ ảnh png, jpg, jpeg, webp."}

        with open(file_path, "rb") as f:
            raw = f.read()
        if not raw or len(raw) > 2 * 1024 * 1024:
            return {"success": False, "message": "Ảnh phải lớn hơn 0 byte và tối đa 2MB."}

        with self._request_lock:
            old_timeout = self.sock.gettimeout()
            try:
                self.sock.settimeout(15.0)
                # 1. Gửi header báo loại ảnh & kích thước
                header_resp = self._send_command_locked(f"UPLOAD_IMAGE|{ext}|{len(raw)}")
                parts = header_resp.split("|")
                if len(parts) < 3 or parts[:2] != ["OK", "READY_FOR_IMAGE"]:
                    return {"success": False, "message": self._map_error(parts, header_resp)}

                # 2. Bắn thẳng raw bytes ảnh
                self.sock.sendall(raw)

                # 3. Đọc dòng xác nhận Server đã ghi đủ file
                done_resp = self._read_line_locked()
                done_parts = done_resp.split("|")
                if len(done_parts) >= 3 and done_parts[:2] == ["OK", "UPLOAD_IMAGE"]:
                    return {"success": True, "image_name": done_parts[2]}
                return {"success": False, "message": self._map_error(done_parts, done_resp)}
            except socket.timeout:
                self.close()
                return {"success": False, "message": "Hết thời gian chờ khi tải ảnh lên."}
            except Exception as e:
                self.close()
                return {"success": False, "message": f"Lỗi tải ảnh lên: {e}"}
            finally:
                if self.sock:
                    self.sock.settimeout(old_timeout)

    def get_image(self, image_name: str) -> dict:
        """Tải ảnh thô từ Server: GET_IMAGE|<image_name> -> OK|IMAGE|<size> -> raw bytes."""
        if not self.sock:
            return {"success": False, "message": "Kết nối đã đóng. Vui lòng đăng nhập lại."}
        if not image_name or ".." in image_name or "/" in image_name or "\\" in image_name:
            return {"success": False, "message": "Tên ảnh không hợp lệ."}

        with self._request_lock:
            old_timeout = self.sock.gettimeout()
            try:
                self.sock.settimeout(15.0)
                # 1. Gửi lệnh xin ảnh và nhận dòng header kích thước
                resp = self._send_command_locked(f"GET_IMAGE|{image_name}")
                parts = resp.split("|")
                if len(parts) != 3 or parts[:2] != ["OK", "IMAGE"] or not parts[2].isdigit():
                    return {"success": False, "message": self._map_error(parts, resp)}

                size = int(parts[2])
                if size <= 0 or size > 2 * 1024 * 1024:
                    return {"success": False, "message": "Kích thước ảnh từ server không hợp lệ."}

                # 2. Lấy đủ đúng `size` byte (ưu tiên phần byte đã nằm sẵn trong _recv_buffer)
                buf = bytearray()
                if self._recv_buffer:
                    take = min(size, len(self._recv_buffer))
                    buf.extend(self._recv_buffer[:take])
                    self._recv_buffer = self._recv_buffer[take:]

                while len(buf) < size:
                    need = min(4096, size - len(buf))
                    chunk = self.sock.recv(need)
                    if not chunk:
                        raise ConnectionResetError("Server đã đóng kết nối khi đang gửi ảnh")
                    buf.extend(chunk)

                return {"success": True, "image_name": image_name, "data": bytes(buf)}
            except socket.timeout:
                self.close()
                return {"success": False, "message": "Hết thời gian chờ khi tải ảnh."}
            except Exception as e:
                self.close()
                return {"success": False, "message": f"Lỗi tải ảnh: {e}"}
            finally:
                if self.sock:
                    self.sock.settimeout(old_timeout)

    @staticmethod
    def save_room_detail_csv(path: str, max_q: int, records: list[dict]) -> None:
        with open(path, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["BẢNG 1: CHI TIẾT CÂU TRẢ LỜI THÍ SINH"])
            writer.writerow(["Ca thi", "Họ tên", "Email"] + [f"Câu {i + 1}" for i in range(max_q)])
            for rec in records:
                ans = rec["answers"]
                q_len = rec["question_count"]
                padded_ans = [
                    ans[i] if i < len(ans) else ("No answer" if i < q_len else "")
                    for i in range(max_q)
                ]
                writer.writerow([rec["session_name"], rec["fullname"], rec["email"]] + padded_ans)

            writer.writerow([])
            writer.writerow([])
            writer.writerow(["BẢNG 2: THỐNG KÊ ĐIỂM VÀ VI PHẠM"])
            writer.writerow([
                "Ca thi", "Họ tên", "Email", "Số câu đúng", "Tổng số câu",
                "Điểm", "Số lần vi phạm", "Trạng thái", "Thời gian nộp", "Toàn vẹn"
            ])
            for rec in records:
                writer.writerow([
                    rec["session_name"],
                    rec["fullname"],
                    rec["email"],
                    rec["correct_count"],
                    rec["question_count"],
                    f"{rec['score']:.2f}",
                    rec["violation_count"],
                    rec["status"],
                    rec["submit_at"],
                    rec.get("verify_status", "none"),
                ])

    def _lobby_send(self, command):
        """Gửi lệnh phòng/kíp trên phiên thật; không tự mở socket mới chưa login."""
        if not self.sock:
            return "ERR|UNAUTHENTICATED"
        return self.send_command(command)

    def list_teacher_rooms(self, cursor=0):
        """Lấy phòng của giáo viên, mới nhất trước; cursor=0 bắt đầu danh sách."""
        if not self._valid_room_id(cursor, allow_zero=True):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"LIST_TEACHER_ROOMS|{cursor}")
        return self._parse_room_page(response, "LIST_TEACHER_ROOMS", cursor, teacher=True)

    def get_room_details(self, room_id):
        """Kiểm tra dữ liệu phòng/kíp trước khi UI đọc khóa và so sánh thời gian."""
        if not self._valid_room_id(room_id):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"GET_ROOM_DETAILS|{room_id}")
        parts = response.split("|", 2)
        if len(parts) != 3 or parts[:2] != ["OK", "GET_ROOM_DETAILS"]:
            return self._room_error(response)
        try:
            details = json.loads(parts[2])
            if not self._valid_room(details):
                raise ValueError("Thông tin phòng không hợp lệ")
            if (details["room_id"] != room_id
                    or not isinstance(details.get("teacher_name"), str)
                    or type(details.get("can_manage")) is not int or details["can_manage"] not in (0, 1)
                    or type(details.get("member_count")) is not int or details["member_count"] < 0
                    or not self._valid_room_time(details.get("server_time"))
                    or not isinstance(details.get("sessions"), list)):
                raise ValueError("Chi tiết phòng không hợp lệ")
            seen = set()
            is_practice_room = (details.get("type") == "practice")
            for session in details["sessions"]:
                if (not isinstance(session, dict) or not self._valid_room_id(session.get("session_id"))
                        or session["session_id"] in seen or not self._valid_room_id(session.get("exam_id"))
                        or not all(isinstance(session.get(key), str) for key in
                                   ("session_name", "exam_title", "course_name"))
                        or type(session.get("duration_minute")) is not int
                        or (not is_practice_room and session["duration_minute"] <= 0)
                        or (is_practice_room and session["duration_minute"] < 0)
                        or type(session.get("question_count")) is not int or session["question_count"] < 0
                        or session.get("status") not in ("scheduled", "running", "completed", "cancelled")):
                    raise ValueError("Thông tin kíp không hợp lệ")
                st_t, en_t = session.get("start_time"), session.get("end_time")
                if is_practice_room and st_t == "" and en_t == "":
                    pass
                elif not self._valid_room_time(st_t) or not self._valid_room_time(en_t) or st_t >= en_t:
                    raise ValueError("Thời gian kíp không hợp lệ")
                # Thiếu trường không đồng nghĩa chưa làm: đây có thể là server chưa build lại.
                if "attempt" not in session and not details["can_manage"]:
                    return {"success": False, "message": "Server chưa cập nhật trạng thái bài thi. Hãy build và khởi động lại server."}
                attempt = session.get("attempt")
                if attempt is not None and (not isinstance(attempt, dict)
                        or not self._valid_room_id(attempt.get("attempt_id"))
                        or attempt.get("status") not in ("in_progress", "submitted", "cancelled_cheat")):
                    raise ValueError("Lượt làm bài không hợp lệ")
                seen.add(session["session_id"])
            return {"success": True, "details": details}
        except (ValueError, TypeError, RecursionError):
            return self._room_error("ERR|INVALID_RESPONSE")

    # =========================================================================
    # NHÓM HÀM QUẢN LÝ NGÂN HÀNG CÂU HỎI (Giảng viên)
    # =========================================================================

    @classmethod
    def _has_q_forbidden(cls, text: str) -> bool:
        """Kiểm tra text có chứa ký tự phân cách giao thức ('|', ';', '~') hoặc ký tự điều khiển không.

        Args:
            text: Chuỗi người dùng nhập vào (nội dung câu hỏi, đáp án, hoặc từ khóa).
        Returns:
            True nếu có ký tự cấm, False nếu an toàn để ghép vào bản tin TCP.
        """
        return cls._has_control_or_delim(text, disallow_semicolon=True) or ("~" in text)

    def _encode_q_answers(self, q_type: str, answers: list[dict]) -> tuple[bool, str]:
        """Kiểm tra tính hợp lệ của đáp án theo từng dạng câu hỏi và đóng gói thành chuỗi gửi Server.

        Args:
            q_type:  "single_choice", "multiple_choice", hoặc "short_answer".
            answers: Danh sách dict dạng [{"is_correct": bool, "text": str}, ...].
        Returns:
            (True, payload_str) nếu hợp lệ; (False, thong_bao_loi) nếu thiếu/sai quy tắc đáp án.
        """
        if not answers:
            return False, "Vui lòng nhập ít nhất 1 đáp án."

        # Trường hợp 1: Câu điền từ ngắn -> nối các đáp án chấp nhận bằng ';'
        if q_type == "short_answer":
            texts = [(a.get("text") if isinstance(a, dict) else str(a)).strip() for a in answers]
            texts = [t for t in texts if t]
            if not texts or any(self._has_q_forbidden(t) for t in texts):
                return False, "Đáp án ngắn không được rỗng hoặc chứa |, ;, ~."
            return True, ";".join(texts)

        # Trường hợp 2: Trắc nghiệm -> kiểm tra tối thiểu 2 phương án và số phương án đúng hợp lệ
        encoded, correct = [], 0
        for a in answers:
            txt = a.get("text", "").strip()
            if not txt:
                continue
            if self._has_q_forbidden(txt):
                return False, "Nội dung phương án không được chứa |, ;, ~."
            flag = 1 if a.get("is_correct") else 0
            correct += flag
            encoded.append(f"{flag}~{txt}")

        if len(encoded) < 2:
            return False, "Câu trắc nghiệm cần ít nhất 2 phương án có nội dung."
        if q_type == "single_choice" and correct != 1:
            return False, "Câu chọn 1 đáp án phải chọn đúng 1 phương án đúng."
        if q_type == "multiple_choice" and correct < 1:
            return False, "Câu nhiều đáp án cần chọn ít nhất 1 phương án đúng."
        return True, ";".join(encoded)

    def list_my_chapters(self) -> dict:
        """Lấy danh sách môn học và chương thuộc quyền giảng dạy của Giảng viên đang đăng nhập.

        Returns:
            {"success": True, "chapters": [{"course_id", "course_name", "chapter_id", "chapter_title"}, ...]}
            hoặc {"success": False, "message": str} nếu lỗi mạng / không đủ quyền.
        """
        parts = self._lobby_send("LIST_MY_CHAPTERS").split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", "MY_CHAPTERS"]:
            chapters = [
                {"course_id": int(c[0]), "course_name": c[1], "chapter_id": int(c[2]), "chapter_title": c[3]}
                for row in parts[2].split(";") if row
                for c in [row.split("~")] if len(c) >= 4 and c[0].isdigit() and c[2].isdigit()
            ]
            return {"success": True, "chapters": chapters}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách chương học.")}

    def list_courses(self) -> dict:
        """Lấy toàn bộ môn học trong hệ thống kèm cờ phụ trách của Giảng viên hiện tại."""
        parts = self._lobby_send("LIST_COURSES").split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", "COURSES"]:
            courses = [
                {
                    "course_id": int(c[0]), "course_name": c[1],
                    "is_assigned": c[2] == "1",
                    "chapter_count": int(c[3]), "question_count": int(c[4]),
                }
                for row in parts[2].split(";") if row
                for c in [row.split("~")] if len(c) >= 5 and c[0].isdigit()
            ]
            return {"success": True, "courses": courses}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách môn học.")}

    def create_course(self, course_name: str) -> dict:
        """Tạo môn học mới và tự động gắn cho Giảng viên đang đăng nhập."""
        clean = " ".join((course_name or "").split())
        if len(clean) < 2 or len(clean) > 120 or self._has_q_forbidden(clean):
            return {"success": False, "message": "Tên môn học cần từ 2 đến 120 ký tự và không chứa |, ;, ~."}
        res = self._run_exam_cmd(f"CREATE_COURSE|{clean}", "CREATE_COURSE", "Không thể tạo môn học.")
        if not res["success"]:
            return res
        return {"success": True, "course_id": res["id"], "message": "Đã tạo môn học mới."}

    def toggle_teacher_course(self, course_id: int, assign: bool) -> dict:
        """Nhận phụ trách hoặc bỏ phụ trách một môn học sẵn có."""
        if int(course_id) <= 0:
            return {"success": False, "message": "Mã môn học không hợp lệ."}
        flag = "1" if assign else "0"
        res = self._run_exam_cmd(f"TOGGLE_TEACHER_COURSE|{int(course_id)}|{flag}", "TOGGLE_TEACHER_COURSE", "Không thể cập nhật môn phụ trách.")
        if not res["success"]:
            return res
        return {"success": True, "course_id": res["id"], "assigned": assign, "message": "Đã cập nhật danh sách môn phụ trách."}

    def create_chapter(self, course_id: int, title: str) -> dict:
        """Tạo chương mới thuộc môn học mà Giảng viên đang phụ trách."""
        clean = " ".join((title or "").split())
        if int(course_id) <= 0 or len(clean) < 2 or len(clean) > 120 or self._has_q_forbidden(clean):
            return {"success": False, "message": "Tên chương cần từ 2 đến 120 ký tự và không chứa |, ;, ~."}
        res = self._run_exam_cmd(f"CREATE_CHAPTER|{int(course_id)}|{clean}", "CREATE_CHAPTER", "Không thể tạo chương mới.")
        if not res["success"]:
            return res
        return {"success": True, "chapter_id": res["id"], "message": "Đã tạo chương học mới."}

    def list_questions(self, course_id: int = 0, q_type: str = "all", difficulty: str = "all", keyword: str = "") -> dict:
        """Lọc và tìm kiếm câu hỏi trong các môn Giảng viên phụ trách.

        Args:
            course_id:  ID môn học (0 để lấy tất cả các môn được phân công).
            q_type:     "all", "single_choice", "multiple_choice", hoặc "short_answer".
            difficulty: "all", "easy", "medium", "hard", hoặc "very_hard".
            keyword:    Từ khóa tìm trong nội dung câu hỏi (chuỗi rỗng nếu không lọc).
        Returns:
            {"success": True, "questions": [dict...]} (mỗi dict có cờ is_owner) hoặc {"success": False, "message": str}.
        """
        kw = " ".join((keyword or "").split())
        if self._has_q_forbidden(kw):
            return {"success": False, "message": "Từ khóa tìm kiếm không được chứa |, ;, ~."}
        parts = self._lobby_send(f"LIST_QUESTIONS|{int(course_id)}|{q_type}|{difficulty}|{kw}").split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", "QUESTIONS"]:
            questions = [
                {"question_id": int(c[0]), "course_name": c[1], "chapter_title": c[2], "question_type": c[3],
                 "difficulty": c[4], "is_owner": c[5] == "1", "author_name": c[6], "content": c[7]}
                for row in parts[2].split(";") if row
                for c in [row.split("~")] if len(c) >= 8 and c[0].isdigit()
            ]
            return {"success": True, "questions": questions}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách câu hỏi.")}

    def get_question(self, question_id: int) -> dict:
        if not isinstance(question_id, int) or question_id <= 0:
            return {"success": False, "message": "Mã câu hỏi không hợp lệ."}
        parts = self._lobby_send(f"GET_QUESTION|{question_id}").split("|")
        if len(parts) >= 8 and parts[:2] == ["OK", "QUESTION"]:
            q_type = parts[4]
            answers = []
            for item in parts[7].split(";"):
                if not item:
                    continue
                if q_type == "short_answer":
                    answers.append({"is_correct": True, "text": item})
                elif "~" in item:
                    flag, txt = item.split("~", 1)
                    answers.append({"is_correct": flag == "1", "text": txt})
            image_name = parts[8].strip() if len(parts) >= 9 else ""
            return {"success": True, "question": {
                "question_id": int(parts[2]), "chapter_id": int(parts[3]), "question_type": q_type,
                "difficulty": parts[5], "content": parts[6], "answers": answers,
                "image_name": image_name,
            }}
        return {"success": False, "message": self._map_error(parts, "Không thể tải chi tiết câu hỏi.")}
    def _save_question(self, cmd: str, chapter_id: int, q_type: str, difficulty: str,
                       content: str, answers: list[dict], question_id: int = 0,
                       image_name: str = "") -> dict:
        """Hàm dùng chung để kiểm tra dữ liệu và gửi lệnh CREATE_QUESTION hoặc UPDATE_QUESTION.

        Args:
            cmd:         "CREATE_QUESTION" hoặc "UPDATE_QUESTION".
            chapter_id:  ID chương chứa câu hỏi.
            q_type:      Dạng câu hỏi ("single_choice" / "multiple_choice" / "short_answer").
            difficulty:  Độ khó ("easy" / "medium" / "hard" / "very_hard").
            content:     Nội dung câu hỏi (sẽ được gom khoảng trắng về 1 dòng).
            answers:     Danh sách phương án/đáp án từ UI.
            question_id: ID câu hỏi cần sửa (bằng 0 khi tạo mới).
            image_name:  Tên file ảnh minh họa đã upload (rỗng nếu không có ảnh).
        Returns:
            {"success": True, "question_id": int, "message": str} hoặc {"success": False, "message": str}.
        """
        clean = " ".join((content or "").split())
        if len(clean) < 3 or self._has_q_forbidden(clean):
            return {"success": False, "message": "Nội dung câu hỏi cần >= 3 ký tự và không chứa |, ;, ~."}
        ok, payload = self._encode_q_answers(q_type, answers)
        if not ok:
            return {"success": False, "message": payload}
        img = (image_name or "").strip()
        if question_id:
            wire = f"{cmd}|{int(question_id)}|{int(chapter_id)}|{q_type}|{difficulty}|{clean}|{payload}|{img}"
        else:
            wire = f"{cmd}|{int(chapter_id)}|{q_type}|{difficulty}|{clean}|{payload}|{img}"
        parts = self._lobby_send(wire).split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", cmd]:
            return {"success": True, "question_id": int(parts[2]), "message": "Đã lưu câu hỏi thành công."}
        return {"success": False, "message": self._map_error(parts, "Không thể lưu câu hỏi.")}

    def create_question(self, chapter_id: int, q_type: str, difficulty: str,
                        content: str, answers: list[dict], image_name: str = "") -> dict:
        """Thêm câu hỏi mới (gọi qua _save_question). Trả về dict kết quả kèm question_id mới."""
        return self._save_question("CREATE_QUESTION", chapter_id, q_type, difficulty,
                                   content, answers, image_name=image_name)

    def update_question(self, question_id: int, chapter_id: int, q_type: str, difficulty: str,
                        content: str, answers: list[dict], image_name: str = "") -> dict:
        """Cập nhật câu hỏi thuộc sở hữu của Giảng viên (gọi qua _save_question)."""
        return self._save_question("UPDATE_QUESTION", chapter_id, q_type, difficulty,
                                   content, answers, question_id=question_id, image_name=image_name)

    def delete_question(self, question_id: int) -> dict:
        """Xóa câu hỏi thuộc sở hữu của Giảng viên (Server từ chối nếu câu hỏi đã dùng trong bài thi).

        Args:
            question_id: ID câu hỏi cần xóa.
        Returns:
            {"success": True, "question_id": int, "message": str} hoặc {"success": False, "message": str}.
        """
        if not isinstance(question_id, int) or question_id <= 0:
            return {"success": False, "message": "Mã câu hỏi không hợp lệ."}
        parts = self._lobby_send(f"DELETE_QUESTION|{question_id}").split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", "DELETE_QUESTION"]:
            return {"success": True, "question_id": int(parts[2]), "message": "Đã xóa câu hỏi."}
        return {"success": False, "message": self._map_error(parts, "Không thể xóa câu hỏi.")}

    # =========================================================================
    # NHÓM HÀM QUẢN LÝ ĐỀ THI & MỞ CA THI (Giảng viên)
    # =========================================================================

    def _run_exam_cmd(self, wire: str, ok_code: str, fallback_err: str) -> dict:
        """Hàm dùng chung gửi các lệnh tạo/cập nhật đề thi hoặc ca thi trả về ID.

        Args:
            wire:         Bản tin hoàn chỉnh đã ghép trường bằng '|'.
            ok_code:      Tên lệnh kỳ vọng trong phản hồi 'OK|<ok_code>|<id>'.
            fallback_err: Thông báo mặc định nếu server trả lỗi không rõ mã.
        Returns:
            Dict chứa {"success": True, "id": int, "extra": str} hoặc {"success": False, "message": str}.
        """
        parts = self._lobby_send(wire).split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", ok_code] and parts[2].isdigit():
            return {"success": True, "id": int(parts[2]), "extra": parts[3] if len(parts) > 3 else ""}
        return {"success": False, "message": self._map_error(parts, fallback_err)}

    def list_exams(self, course_id: int = 0) -> dict:
        """Lấy danh sách đề thi thuộc các môn Giảng viên phụ trách."""
        parts = self._lobby_send(f"LIST_EXAMS|{int(course_id)}").split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", "EXAMS"]:
            exams = []
            for row in parts[2].split(";"):
                if not row:
                    continue
                c = row.split("~")
                if len(c) < 8 or not c[0].isdigit():
                    continue
                exams.append({
                    "exam_id": int(c[0]), "course_id": int(c[1]), "course_name": c[2], "title": c[3],
                    "duration_minute": int(c[4]), "question_count": int(c[5]), "status": c[6], "bank_count": int(c[7]),
                    "mode": c[8] if len(c) > 8 and c[8] else "official",
                    "chapter_ids": c[9] if len(c) > 9 else "",
                    "easy_count": int(c[10]) if len(c) > 10 and c[10].isdigit() else 0,
                    "medium_count": int(c[11]) if len(c) > 11 and c[11].isdigit() else 0,
                    "hard_count": int(c[12]) if len(c) > 12 and c[12].isdigit() else 0,
                    "very_hard_count": int(c[13]) if len(c) > 13 and c[13].isdigit() else 0,
                    "balance_chapters": (c[14] == "1") if len(c) > 14 else False,
                    "chapter_names": c[15] if len(c) > 15 else "",
                })
            return {"success": True, "exams": exams}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách đề thi.")}

    def create_exam(self, course_id: int, title: str, duration_minute: int, question_count: int,
                    status: str = "published", mode: str = "official", chapter_ids: str = "",
                    easy_count: int = 0, medium_count: int = 0, hard_count: int = 0,
                    very_hard_count: int = 0, balance_chapters: bool = False) -> dict:
        """Tạo đề thi mới trên Server (hỗ trợ Thi thật/Luyện tập, phạm vi chương và phân bổ độ khó)."""
        clean = " ".join((title or "").split())
        if len(clean) < 3 or self._has_q_forbidden(clean):
            return {"success": False, "message": "Tên đề thi cần >= 3 ký tự và không chứa |, ;, ~."}
        if int(question_count) <= 0 or (mode == "official" and int(duration_minute) <= 0):
            return {"success": False, "message": "Số câu hỏi và thời lượng (thi thật) phải lớn hơn 0."}
        dur = 0 if mode == "practice" else int(duration_minute)
        if any(int(x) < 0 for x in (easy_count, medium_count, hard_count, very_hard_count)):
            return {"success": False, "message": "Số câu hỏi theo độ khó không được âm."}
        if int(easy_count) + int(medium_count) + int(hard_count) + int(very_hard_count) > int(question_count):
            return {"success": False, "message": "Tổng số câu phân bổ theo độ khó vượt quá tổng số câu của đề."}
        ch_clean = (chapter_ids or "").strip()
        if self._has_q_forbidden(ch_clean):
            return {"success": False, "message": "Danh sách chương không hợp lệ."}

        is_extended = (mode != "official" or ch_clean != "" or balance_chapters
                       or any(int(x) > 0 for x in (easy_count, medium_count, hard_count, very_hard_count)))
        if is_extended:
            wire = (f"CREATE_EXAM|{int(course_id)}|{clean}|{dur}|{int(question_count)}|{status}|"
                    f"{mode}|{ch_clean}|{int(easy_count)}|{int(medium_count)}|{int(hard_count)}|"
                    f"{int(very_hard_count)}|{1 if balance_chapters else 0}")
        else:
            wire = f"CREATE_EXAM|{int(course_id)}|{clean}|{dur}|{int(question_count)}|{status}"
        res = self._run_exam_cmd(wire, "CREATE_EXAM", "Không thể tạo đề thi.")
        if not res["success"]:
            return res
        return {"success": True, "exam_id": res["id"], "message": "Đã tạo đề thi thành công."}

    def list_my_sessions(self, room_id: int = 0) -> dict:
        """Lấy danh sách các ca thi thuộc phòng thi do Giảng viên quản lý."""
        parts = self._lobby_send(f"LIST_MY_SESSIONS|{int(room_id)}").split("|")
        if len(parts) >= 3 and parts[:2] == ["OK", "SESSIONS"]:
            sessions = [
                {"session_id": int(c[0]), "room_id": int(c[1]), "room_code": c[2], "room_name": c[3],
                 "exam_id": int(c[4]), "exam_title": c[5], "course_name": c[6], "session_name": c[7],
                 "start_time": c[8], "end_time": c[9], "status": c[10],
                 "room_type": c[11] if len(c) > 11 and c[11] else "official"}
                for row in parts[2].split(";") if row
                for c in [row.split("~")] if len(c) >= 11 and c[0].isdigit()
            ]
            return {"success": True, "sessions": sessions}
        return {"success": False, "message": self._map_error(parts, "Không thể tải danh sách ca thi.")}

    def create_session(self, room_id: int, exam_id: int, session_name: str, start_time: str = "", end_time: str = "") -> dict:
        """Tạo ca thi mới (phòng luyện tập có thể bỏ trống start_time/end_time)."""
        clean = " ".join((session_name or "").split())
        if len(clean) < 2 or self._has_q_forbidden(clean):
            return {"success": False, "message": "Tên ca thi cần >= 2 ký tự và không chứa |, ;, ~."}
        res = self._run_exam_cmd(f"CREATE_SESSION|{int(room_id)}|{int(exam_id)}|{clean}|{start_time}|{end_time}", "CREATE_SESSION", "Không thể tạo ca thi.")
        if not res["success"]:
            return res
        return {"success": True, "session_id": res["id"], "message": "Đã tạo ca thi (chờ mở thi)."}

    def update_session_status(self, session_id: int, new_status: str) -> dict:
        """Đổi trạng thái ca thi (Mở thi -> running, Kết thúc -> completed, hoặc Hủy -> cancelled).

        Args:
            session_id: ID ca thi thuộc phòng Giảng viên quản lý.
            new_status: Trạng thái mới ("running", "completed", hoặc "cancelled").
        Returns:
            {"success": True, "session_id": int, "status": str, "message": str} hoặc {"success": False, "message": str}.
        """
        if not isinstance(session_id, int) or session_id <= 0:
            return {"success": False, "message": "Mã ca thi không hợp lệ."}
        res = self._run_exam_cmd(f"UPDATE_SESSION_STATUS|{session_id}|{new_status}", "UPDATE_SESSION_STATUS", "Không thể cập nhật trạng thái ca thi.")
        if not res["success"]:
            return res
        return {"success": True, "session_id": res["id"], "status": res["extra"] or new_status, "message": f"Đã chuyển trạng thái ca thi sang {res['extra'] or new_status}."}

    def start_attempt(self, session_id: int) -> dict:
        """Gửi START_ATTEMPT và trả dữ liệu lượt thi từ server."""
        if type(session_id) is not int or session_id <= 0:
            return {"success": False, "message": "Mã ca thi không hợp lệ."}
        response = self._lobby_send(f"START_ATTEMPT|{session_id}")
        parts = response.split("|", 2)  # Nội dung JSON có thể chứa dấu |.
        if len(parts) != 3 or parts[:2] != ["OK", "START_ATTEMPT"]:
            messages = {
                "UNAUTHENTICATED": "Vui lòng đăng nhập lại.",
                "FORBIDDEN": "Chỉ sinh viên đã được duyệt mới được vào thi.",
                "ROOM_NOT_JOINED": "Bạn chưa tham gia phòng thi.",
                "ROOM_BANNED": "Bạn đã bị cấm trong phòng này.",
                "SESSION_NOT_FOUND": "Không tìm thấy ca thi.",
                "SESSION_NOT_RUNNING": "Ca thi chưa mở hoặc đã đóng.",
                "SESSION_NOT_DUE": "Chưa đến giờ bắt đầu theo máy chủ.",
                "SESSION_ENDED": "Ca thi đã hết giờ.",
                "EXAM_NOT_AVAILABLE": "Đề thi chưa ở trạng thái published.",
                "EXAM_HAS_NO_QUESTIONS": "Đề thi chưa có số lượng câu hỏi hợp lệ.",
                "NOT_ENOUGH_QUESTIONS": "Ngân hàng môn học không đủ câu hỏi cho đề thi.",
                "ATTEMPT_CLOSED": "Lượt thi đã nộp hoặc bị hủy, không thể mở lại.",
                "ATTEMPT_ENDED": "Lượt thi đã hết thời lượng làm bài.",
                "RESPONSE_TOO_LARGE": "Đề thi quá lớn để tải trong một bản tin.",
                "UNKNOWN_COMMAND": "Server chưa hỗ trợ vào thi. Hãy build và khởi động lại server.",
                "TIMEOUT": "Chưa nhận được đề. Vào lại ca để khôi phục lượt thi; không tự gửi lại yêu cầu.",
            }
            code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else ""
            return {"success": False, "message": messages.get(code, "Không tải được đề thi. Vui lòng kiểm tra kết nối.")}
        try:
            attempt = json.loads(parts[2])
            if not isinstance(attempt, dict):
                raise ValueError("JSON sai định dạng")
            return {"success": True, "attempt": attempt}
        except (ValueError, TypeError):
            return {"success": False, "message": "Server trả về dữ liệu đề thi không hợp lệ."}

    def save_answer(self, attempt_question_id: int, answer: dict) -> dict:
        """Lưu thay thế một câu trả lời; JSON escape LF để bản tin TCP vẫn là một dòng."""
        if "text" in answer and len(answer["text"].encode("utf-8")) > 500:
            return {"success": False, "message": "Câu trả lời ngắn vượt giới hạn 500 byte UTF-8. Hãy rút gọn rồi thử lại."}
        payload = json.dumps(answer, ensure_ascii=False, separators=(",", ":"))
        response = self._lobby_send(f"SAVE_ANSWER|{attempt_question_id}|{payload}")
        if response == f"OK|SAVE_ANSWER|{attempt_question_id}":
            return {"success": True}
        return {"success": False, "message": "Chưa lưu được đáp án. Kiểm tra kết nối, quyền vào phòng và thời hạn làm bài rồi thử lại."}

    def submit_exam(self, attempt_id: int) -> dict:
        """Gọi giao thức SUBMIT_EXAM của bộ chấm hiện có; không tự gửi lại khi timeout."""
        response = self._lobby_send(f"SUBMIT_EXAM|{attempt_id}")
        parts = response.split("|")
        if len(parts) == 5 and parts[:2] == ["OK", "SUBMIT_RESULT"]:
            try:
                return {"success": True, "score": float(parts[2]),
                        "correct": int(parts[3]), "total": int(parts[4])}
            except ValueError:
                pass
        code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else ""
        already_submitted = code == "ALREADY_SUBMITTED"
        messages = {
            "ALREADY_SUBMITTED": "Lượt thi này đã được nộp trước đó.",
            "PERMISSION_DENIED": "Bạn không có quyền nộp lượt thi này.",
            "ATTEMPT_NOT_FOUND": "Không tìm thấy lượt làm bài.",
        }
        uncertain = already_submitted or code not in (
            "PERMISSION_DENIED", "ATTEMPT_NOT_FOUND", "INVALID_ATTEMPT_ID", "NO_QUESTIONS_FOUND"
        )
        return {
            "success": False,
            "already_submitted": already_submitted,
            "uncertain": uncertain,
            "message": messages.get(code, "Chưa xác nhận được kết quả nộp bài. Hãy kiểm tra kết quả trước khi thao tác tiếp."),
        }

    def list_practice_attempts(self, session_id, before=0):
        """Mỗi trang 20 lượt của chính tài khoản; dùng ID cuối để đọc trang cũ hơn."""
        if not self._valid_room_id(session_id) or not self._valid_room_id(before, allow_zero=True):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"LIST_PRACTICE_ATTEMPTS|{session_id}|{before}")
        parts = response.split("|", 2)
        if len(parts) != 3 or parts[:2] != ["OK", "LIST_PRACTICE_ATTEMPTS"]:
            return {"success": False, "message": "Không tải được lịch sử luyện tập."}
        try:
            data = json.loads(parts[2])
            if not isinstance(data, dict) or data.get("session_id") != session_id:
                raise ValueError("Sai kíp")
            attempts = data.get("attempts")
            if not isinstance(attempts, list) or len(attempts) > 20:
                raise ValueError("Sai lịch sử")
            previous = before
            for attempt in attempts:
                if (not isinstance(attempt, dict) or not self._valid_room_id(attempt.get("attempt_id"))
                        or (previous and attempt["attempt_id"] >= previous)
                        or type(attempt.get("score")) not in (int, float) or not 0 <= attempt["score"] <= 10
                        or not self._valid_room_time(attempt.get("submit_at"))):
                    raise ValueError("Sai lượt")
                previous = attempt["attempt_id"]
            return {"success": True, "history": data}
        except (ValueError, TypeError, RecursionError):
            return self._room_error("ERR|INVALID_RESPONSE")

    def get_attempt_result(self, attempt_id):
        """Đọc điểm; chỉ luyện tập đã nộp mới được trả bản chụp bài và đáp án đúng."""
        if not self._valid_room_id(attempt_id):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"GET_ATTEMPT_RESULT|{attempt_id}")
        parts = response.split("|", 2)
        if len(parts) != 3 or parts[:2] != ["OK", "GET_ATTEMPT_RESULT"]:
            return {"success": False, "message": "Chưa có kết quả hoặc bạn không có quyền xem lượt thi này."}
        try:
            result = json.loads(parts[2])
            if (not isinstance(result, dict) or not self._valid_room_id(result.get("attempt_id"))
                    or result["attempt_id"] != attempt_id
                    or not all(isinstance(result.get(key), str) for key in ("session_name", "exam_title"))
                    or type(result.get("score")) not in (int, float) or not 0 <= result["score"] <= 10
                    or not self._valid_room_time(result.get("submit_at"))):
                raise ValueError("Kết quả không hợp lệ")
            review = result.get("review")
            if review is not None:
                if not isinstance(review, list):
                    raise ValueError("Sai bài làm")
                for question in review:
                    if (not isinstance(question, dict) or not isinstance(question.get("content"), str)
                            or question.get("question_type") not in ("single_choice", "multiple_choice", "short_answer")
                            or not isinstance(question.get("answer_text"), str)
                            or type(question.get("is_correct")) is not int
                            or not isinstance(question.get("options"), list)
                            or not isinstance(question.get("correct_texts"), list)
                            or not all(isinstance(text, str) for text in question["correct_texts"])):
                        raise ValueError("Sai câu hỏi")
                    for option in question["options"]:
                        if (not isinstance(option, dict) or not isinstance(option.get("content"), str)
                                or type(option.get("selected")) is not int
                                or type(option.get("is_correct")) is not int):
                            raise ValueError("Sai lựa chọn")
            return {"success": True, "result": result}
        except (ValueError, TypeError, RecursionError):
            return self._room_error("ERR|INVALID_RESPONSE")

    def get_attempt_review(self, attempt_id):
        """Lấy bản chụp bài làm kèm đáp án đúng/sai từ practice_reviews cho phòng luyện tập."""
        if not self._valid_room_id(attempt_id):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"GET_ATTEMPT_REVIEW|{attempt_id}")
        parts = response.split("|", 2)
        if len(parts) != 3 or parts[:2] != ["OK", "GET_ATTEMPT_REVIEW"]:
            return {"success": False, "message": self._map_error(parts, "Chưa thể xem lại bài làm này.")}
        try:
            review = json.loads(parts[2])
            if not isinstance(review, dict) or not self._valid_room_id(review.get("attempt_id")):
                raise ValueError("Dữ liệu xem lại không hợp lệ")
            items = review.get("review")
            if items is not None and not isinstance(items, list):
                raise ValueError("Danh sách câu hỏi không hợp lệ")
            return {"success": True, "review": review}
        except (ValueError, TypeError, RecursionError):
            return self._room_error("ERR|INVALID_RESPONSE")

    def get_session_progress(self, session_id, cursor=0):
        """Đọc tiến độ đã lưu của đúng kíp, tối đa 20 lượt đang làm mỗi trang."""
        if not self._valid_room_id(session_id) or not self._valid_room_id(cursor, allow_zero=True):
            return self._room_error("ERR|INVALID_REQUEST")
        response = self._lobby_send(f"GET_SESSION_PROGRESS|{session_id}|{cursor}")
        parts = response.split("|", 2)
        if len(parts) != 3 or parts[:2] != ["OK", "GET_SESSION_PROGRESS"]:
            messages = {"FORBIDDEN": "Bạn không có quyền theo dõi kíp này.",
                        "UNAUTHENTICATED": "Vui lòng đăng nhập lại.",
                        "UNKNOWN_COMMAND": "Hãy build và khởi động lại server để theo dõi kíp thi."}
            code = parts[1] if len(parts) > 1 and parts[0] == "ERR" else ""
            return {"success": False, "message": messages.get(code, "Không tải được tiến độ. Hãy kiểm tra kết nối rồi tải lại.")}
        try:
            progress = json.loads(parts[2])
            if (not isinstance(progress, dict) or not self._valid_room_id(progress.get("session_id"))
                    or progress["session_id"] != session_id or not self._valid_room_id(progress.get("room_id"))
                    or not all(isinstance(progress.get(key), str) for key in ("session_name", "exam_title"))
                    or progress.get("status") not in ("scheduled", "running", "completed", "cancelled")
                    or not self._valid_room_time(progress.get("server_time"))
                    or not self._valid_room_id(progress.get("next_cursor"), allow_zero=True)
                    or not isinstance(progress.get("participants"), list) or len(progress["participants"]) > 20):
                raise ValueError("Thông tin theo dõi không hợp lệ")
            if progress.get("room_type") is not None and progress["room_type"] not in ("official", "practice"):
                raise ValueError("Loại phòng theo dõi không hợp lệ")
            last_id = cursor
            for student in progress["participants"]:
                if (not isinstance(student, dict) or not self._valid_room_id(student.get("attempt_id"))
                        or student["attempt_id"] <= last_id or not self._valid_room_id(student.get("student_id"))
                        or not all(isinstance(student.get(key), str) for key in ("fullname", "email"))
                        or not self._valid_room_time(student.get("start_at"))
                        or any(type(student.get(key)) is not int or student[key] < 0
                               for key in ("total", "answered", "remaining_seconds"))
                        or student["answered"] > student["total"]
                        or (student.get("last_saved") is not None and not self._valid_room_time(student["last_saved"]))):
                    raise ValueError("Tiến độ sinh viên không hợp lệ")
                last_id = student["attempt_id"]
            if progress["next_cursor"] and (len(progress["participants"]) != 20 or progress["next_cursor"] != last_id):
                raise ValueError("Cursor theo dõi không hợp lệ")
            return {"success": True, "progress": progress}
        except (ValueError, TypeError, RecursionError):
            return self._room_error("ERR|INVALID_RESPONSE")