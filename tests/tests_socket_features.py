#!/usr/bin/env python3
import argparse
import concurrent.futures
import socket
import time
import uuid


def connect_sock(host: str, port: int, timeout: float = 3.0) -> socket.socket:
    # Mở kết nối TCP và đặt timeout chung cho connect/recv/send để tránh treo vĩnh viễn.
    s = socket.create_connection((host, port), timeout=timeout)
    s.settimeout(timeout)
    return s


def send_line(s: socket.socket, line: str) -> str:
    # Gửi 1 bản tin theo giao thức dòng (\n), sau đó đọc dồn cho tới khi gặp \n hoặc EOF.
    s.sendall((line.rstrip("\r\n") + "\n").encode("utf-8"))
    buf = bytearray()
    while not buf.endswith(b"\n"):
        chunk = s.recv(4096)
        if not chunk:
            break
        buf.extend(chunk)
    return buf.decode("utf-8", errors="replace").strip()


def test_timeout_incomplete(host: str, port: int, wait_sec: float) -> bool:
    # Kiểm chứng IDLE_LONGEST_TIMEOUT (60s): server chỉ ngắt khi recv_len > 0 và quá hạn im lặng.
    print(f"[1] TIMEOUT (recv_len > 0): gửi mảnh thiếu \\n rồi chờ tối đa {wait_sec}s...")
    s = connect_sock(host, port, timeout=wait_sec + 5)
    t0 = time.monotonic()
    buf = bytearray()
    try:
        # Cố tình thiếu '\n' để giữ bản tin ở trạng thái chưa hoàn chỉnh trên recv_buf.
        s.sendall(b"PING_PARTIAL")
        while time.monotonic() - t0 < wait_sec:
            try:
                data = s.recv(1024)
                if data == b"":
                    # Đạt khi server gửi ERR|TIMEOUT (nếu kịp) rồi đóng fd; đối chiếu log "Timeout incompleted packet".
                    msg = buf.decode("utf-8", errors="replace").strip()
                    elapsed = time.monotonic() - t0
                    ok = "ERR|TIMEOUT" in msg
                    print(f"    {'PASS' if ok else 'WARN'}: đóng sau {elapsed:.1f}s, nhận={msg!r}")
                    return ok
                buf.extend(data)
            except socket.timeout:
                continue
        print("    FAIL: chưa bị timeout trong cửa sổ chờ.")
        return False
    finally:
        s.close()


def test_sigpipe_disconnect(host: str, port: int) -> bool:
    # Kiểm chứng SIG_IGN / khả năng sống sót khi client ngắt thô bằng TCP RST.
    print("[2] SIGPIPE / RST: gửi PING rồi ngắt đột ngột...")
    s = connect_sock(host, port)
    try:
        s.sendall(b"PING\n")
        # SO_LINGER bật + linger=0 ép đóng socket bằng RST thay vì FIN thông thường.
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\x01\x00\x00\x00\x00\x00\x00\x00")
        s.close()
    except OSError:
        pass

    time.sleep(0.2)
    # Kết nối mới phải vẫn phản hồi PONG -> chứng tỏ server không sập do SIGPIPE hay lỗi fd cũ.
    check = connect_sock(host, port)
    try:
        resp = send_line(check, "PING")
        ok = resp.startswith("PONG")
        print(f"    {'PASS' if ok else 'FAIL'}: PING sau RST -> {resp!r}")
        return ok
    finally:
        check.close()


def _reg_and_login_one(host: str, port: int, idx: int, run_id: str) -> tuple[bool, str]:
    # Tạo tài khoản duy nhất theo run_id để tránh đụng DB giữa các lần chạy test.
    email = f"u_{run_id}_{idx}@sis.hust.edu.vn"
    pwd = "Pass123!@#Test"
    fullname = f"User {idx}"
    try:
        s = connect_sock(host, port, timeout=6.0)
        try:
            reg = send_line(s, f"REGISTER|{email}|{pwd}|{fullname}|student")
            if not (reg.startswith("OK") or "EXIST" in reg or "DUPLICATE" in reg):
                return False, f"idx={idx} REGISTER={reg}"
            login = send_line(s, f"LOGIN|{email}|{pwd}")
            # Tài khoản mới đăng ký chờ Admin duyệt nên ACCOUNT_PENDING vẫn là phản hồi hợp lệ của luồng này.
            if not (login.startswith("OK") or "ACCOUNT_PENDING" in login):
                return False, f"idx={idx} LOGIN={login}"
            return True, "OK"
        finally:
            s.close()
    except OSError as e:
        return False, f"idx={idx} ERR={e}"


def test_500_clients(host: str, port: int, total: int, workers: int) -> bool:
    # Kiểm tra tải đăng ký + đăng nhập đồng thời qua vòng lặp poll() đơn luồng.
    print(f"[3] 500 CLIENTS: REGISTER + LOGIN {total} kết nối (workers={workers})...")
    run_id = uuid.uuid4().hex[:8]
    t0 = time.monotonic()
    ok_count = 0
    errors = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_reg_and_login_one, host, port, i, run_id) for i in range(total)]
        for f in concurrent.futures.as_completed(futs):
            ok, msg = f.result()
            if ok:
                ok_count += 1
            elif len(errors) < 8:
                errors.append(msg)

    dt = time.monotonic() - t0
    print(f"    Kết quả: {ok_count}/{total} OK trong {dt:.2f}s")
    if errors:
        print("    Mẫu lỗi:", " ; ".join(errors))
    return ok_count == total


def test_nonblock_and_outbuf(host: str, port: int) -> bool:
    # Kiểm chứng O_NONBLOCK + out_buf/POLLOUT: client đọc chậm không làm đứng client khác.
    print("[4] O_NONBLOCK + out_buf / POLLOUT: slow reader vs fast client...")
    slow = connect_sock(host, port, timeout=3.0)
    try:
        # Thu nhỏ RCVBUF phía client để tăng khả năng dồn backlog và ép send() gặp EAGAIN.
        slow.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024)
    except OSError:
        pass

    fast = connect_sock(host, port, timeout=3.0)
    try:
        # Bắn dồn 400 lệnh nhưng không gọi recv() ngay để tạo áp lực lên bộ đệm gửi của server.
        slow.sendall(b"PING\n" * 400)

        # Đạt khi fast vẫn nhận PONG nhanh; đối chiếu thêm log SEND_FLUSH nếu có.
        t0 = time.monotonic()
        resp = send_line(fast, "PING")
        ms = (time.monotonic() - t0) * 1000
        ok = resp.startswith("PONG")
        print(f"    {'PASS' if ok else 'FAIL'}: fast PING -> {resp!r} ({ms:.1f} ms)")

        # Xả dữ liệu còn lại ở slow để xác nhận phần dư đã được lưu và đẩy hết ra socket.
        slow.settimeout(1.0)
        drained = 0
        while True:
            try:
                chunk = slow.recv(65536)
                if not chunk:
                    break
                drained += len(chunk)
            except socket.timeout:
                break
        print(f"    Slow reader xả được {drained} bytes.")
        return ok
    finally:
        slow.close()
        fast.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9000)
    ap.add_argument("--clients", type=int, default=500)
    ap.add_argument("--workers", type=int, default=32)
    # Mặc định 68s để bù nhịp poll(5000ms) cho ngưỡng IDLE_LONGEST_TIMEOUT = 60s.
    ap.add_argument("--timeout-wait", type=float, default=68.0)
    args = ap.parse_args()

    results = {
        "timeout": test_timeout_incomplete(args.host, args.port, args.timeout_wait),
        "sigpipe": test_sigpipe_disconnect(args.host, args.port),
        "clients_500": test_500_clients(args.host, args.port, args.clients, args.workers),
        "nonblock_outbuf": test_nonblock_and_outbuf(args.host, args.port),
    }
    print("\nRESULT:", results)


if __name__ == "__main__":
    main()