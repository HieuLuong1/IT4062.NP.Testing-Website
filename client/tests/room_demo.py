"""Test form thật với handler C và SQLite tạm, không cần module đăng nhập.

Chạy từ thư mục gốc: .venv/bin/python client/tests/room_demo.py
Đóng cửa sổ sẽ xóa DB test. Không kết nối TCP hoặc sửa database chính.
"""
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

# Cho phép chạy trực tiếp script trong tests/ mà vẫn import được code client.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "client"))

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QLabel, QTableWidget, QTableWidgetItem
from network import NetworkClient
from ui.teacher_view import TeacherView


class LocalHandlerConnection:
    """Thay transport socket bằng tiến trình C, dùng nguyên create_room() thật.

    sendall/recv là các hàm NetworkClient sử dụng. Cầu nối này chỉ nằm trong
    tests/, không thay đổi cách ứng dụng thật kết nối hoặc xác thực.
    """

    def __init__(self, database):
        """Giữ đường dẫn SQLite tạm và buffer phản hồi cho transport demo cũ.

        Không mở socket. database là Path tới DB của launcher; response chứa byte
        stdout của chương trình C. Returns: None."""
        self.database = database
        self.response = b""

    def sendall(self, data):
        """Nhận bản tin byte từ NetworkClient và gọi handler C bằng subprocess.

        Args: data là một dòng UTF-8 có LF. Không dùng shell nên tên phòng không
        được thực thi như lệnh hệ điều hành. Timeout tối đa 5 giây. Returns: None."""
        result = subprocess.run(
            [str(ROOT / "server/bin/room_demo"), str(self.database),
             data.decode("utf-8").removesuffix("\n")],
            capture_output=True, check=True, timeout=5,
        )
        self.response = result.stdout  # Byte phản hồi OK/ERR do handler C ghi ra stdout.

    def recv(self, size):
        """Mô phỏng recv(size): lấy tối đa size byte và giữ phần dư trong buffer.

        Returns: bytes; b"" nếu hết dữ liệu. Chỉ dùng demo cũ, không dùng TCP thật."""
        chunk, self.response = self.response[:size], self.response[size:]  # Mô phỏng đọc socket theo số byte.
        return chunk

    def close(self):
        """Xóa phản hồi đang giữ; không đóng server hay xóa file database. Returns: None."""
        self.response = b""


def prepare_database(path):
    """Nạp schema thật và tạo giáo viên ID 1 trong DB tạm của demo cũ.

    Args: path là đường dẫn DB tạm. with sqlite3.connect tự commit khi thành
    công hoặc rollback khi có ngoại lệ; không dùng để ghi DB chính. Returns: None."""
    with sqlite3.connect(path) as db:
        db.executescript((ROOT / "server/data/schema.sql").read_text())  # Dùng đúng bảng/ràng buộc của dự án.
        db.execute(
            "INSERT INTO users(user_id,username,password_hash,fullname,role,status) "
            "VALUES(1,'demo@hust.edu.vn','test-only','Giảng viên test','teacher','approved')"
        )
        db.execute("INSERT INTO teachers(teacher_id) VALUES(1)")


class RoomDemoWindow(TeacherView):
    """Dùng form thật, bổ sung bảng đọc SQLite để nhìn thấy phòng đã lưu."""

    def __init__(self, network, database, connection_label="Không dùng đăng nhập/TCP"):
        """Nhúng form thật, thêm nhãn chế độ demo và bảng quan sát DB.

        Args: network là đối tượng giao tiếp, database là file DB demo,
        connection_label mô tả transport. Bảng chỉ đọc, không sửa dữ liệu. Returns: None."""
        super().__init__(network, auto_load=False)  # Tái sử dụng form thật; chỉ thêm phần quan sát DB cho test.
        self.tabs.setCurrentIndex(1)
        self.database = database
        self.setWindowTitle("TEST TẠO PHÒNG — C + SQLite tạm")
        self.resize(900, 900)
        info = QLabel(f"CHẾ ĐỘ TEST • Giáo viên mẫu ID 1 • {connection_label}\n"
                      "Dữ liệu bên dưới được đọc từ SQLite; đóng cửa sổ sẽ xóa DB test.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #64748b; font-size: 12px;")
        self.layout().insertWidget(0, info)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Mã phòng", "Tên phòng", "Chế độ", "Hiển thị"])
        self.table.setMaximumHeight(170)
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff; color: #334155; font-size: 13px;
                border: 1px solid #dcdcdc; gridline-color: #e2e8f0;
                selection-background-color: #e8eef8; selection-color: #1e3c72;
            }
            QHeaderView::section {
                background-color: #e8eef8; color: #1e3c72;
                padding: 8px; border: none; font-weight: bold;
            }
        """)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.layout().addWidget(self.table)

    def _show_result(self, result):
        """Hiển thị kết quả theo form thật rồi SELECT các phòng đã lưu.

        Args: result là dictionary từ worker. SELECT để xác minh DB thực sự có
        bản ghi, không chỉ hiển thị mã client nhận được. Returns: None."""
        super()._show_result(result)  # Hiện thông báo/mã bằng logic của giao diện thật.
        with sqlite3.connect(self.database) as db:
            rows = db.execute(
                "SELECT room_id,room_code,room_name,type,visibility FROM exam_rooms ORDER BY room_id"
            ).fetchall()
        self.table.setRowCount(len(rows))  # Bảng lấy từ SQLite, không lấy danh sách giả ở giao diện.
        for row_index, row in enumerate(rows):
            for column, value in enumerate(row):
                self.table.setItem(row_index, column, QTableWidgetItem(str(value)))
        self.table.resizeColumnsToContents()

    def closeEvent(self, event):
        """Chờ worker hoàn tất rồi đóng cửa sổ; launcher mới được xóa DB tạm.

        Args: event là sự kiện đóng Qt. Returns: None."""
        self.wait_for_request()
        super().closeEvent(event)


def main():
    """Chạy launcher demo cũ với DB tạm, không thay ứng dụng chính.

    --smoke-test tự điền form, tạo hai phòng rồi kiểm tra tên rỗng và thoát.
    Returns: mã thoát Qt; ngoại lệ được ném lại nếu smoke test thất bại."""
    subprocess.run(["make", "-C", str(ROOT / "server"), "room-demo"], check=True)
    app = QApplication(sys.argv[:1])
    with tempfile.TemporaryDirectory(prefix="soictest-room-demo-") as folder:
        database = Path(folder) / "rooms.db"
        prepare_database(database)
        network = NetworkClient()
        network.sock = LocalHandlerConnection(database)  # Chỉ test: thay socket bằng cầu nối gọi C.
        window = RoomDemoWindow(network, database)
        window.show()

        # Smoke test chạy đúng thao tác form và kiểm tra lại dữ liệu đã lưu.
        if "--smoke-test" in sys.argv:
            state = {"step": 0, "ticks": 0, "error": None}
            timer = QTimer(window)

            def check_result():
                """Mỗi nhịp timer kiểm tra worker xong chưa rồi chạy bước test kế tiếp.

                step 0/1 tạo phòng, step 2 kiểm tra DB và thử tên rỗng, bước cuối xác nhận
                không có bản ghi mới. Giới hạn ticks để không chờ vô hạn. Returns: None."""
                try:
                    state["ticks"] += 1
                    assert state["ticks"] < 200, "Handler quá thời gian chờ"
                    if window.worker is not None:
                        return
                    if state["step"] == 0:
                        window.form.name_input.setText("Phòng thi 'LTM' — test giao diện")
                        window.form.create_button.click()
                    elif state["step"] == 1:
                        assert len(window.form.code_output.text()) == 6
                        assert window.table.rowCount() == 1
                        window.form.type_input.setCurrentIndex(1)
                        window.form.visibility_input.setCurrentIndex(1)
                        window.form.name_input.setText("Luyện tập Socket")
                        window.form.create_button.click()
                    elif state["step"] == 2:
                        assert window.table.rowCount() == 2
                        with sqlite3.connect(database) as db:
                            assert db.execute("SELECT type,visibility,managed_by FROM exam_rooms WHERE room_id=2").fetchone() == ("practice", "public", 1)
                        window.grab().save(str(Path(tempfile.gettempdir()) / "soictest-room-demo.png"))
                        window.form.name_input.clear()
                        window.form.create_button.click()
                    else:
                        assert window.table.rowCount() == 2
                        assert not window.form.code_output.text()
                        assert "Tên phòng" in window.form.result_label.text()
                        timer.stop()
                        window.close()
                        print("PASS: giao diện -> client -> handler C -> SQLite; 2 phòng và tên rỗng")
                        return
                    state["step"] += 1
                except Exception as error:
                    state["error"] = error
                    timer.stop()
                    window.close()

            timer.timeout.connect(check_result)
            timer.start(50)
        result = app.exec()  # Chạy vòng lặp sự kiện Qt đến khi đóng cửa sổ.
        network.close()
        if "--smoke-test" in sys.argv and state["error"] is not None:
            raise state["error"]
        return result


if __name__ == "__main__":
    sys.exit(main())
