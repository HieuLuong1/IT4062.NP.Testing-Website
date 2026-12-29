import json
import os
import sys
from dotenv import load_dotenv
from network import NetworkClient

load_dotenv()


def print_help():
    print("""
=== DANH SÁCH LỆNH CLI ===
  HELP
  EXIT

-- Xác thực & Tài khoản --
  LOGIN|<email>|<password>
  REGISTER|<email>|<password>|<fullname>|<student|teacher>
  LOGOUT

-- Quản trị (Admin) --
  ADMIN_LIST_USERS|[all|pending|approved|blocked|rejected]
  ADMIN_APPROVE|<user_id>
  ADMIN_REJECT|<user_id>
  ADMIN_LOCK|<user_id>
  ADMIN_UNLOCK|<user_id>

-- Phòng thi & Tham gia --
  CREATE_ROOM|<name>|<official|practice>|<public|private>
  LIST_ROOMS|<OFFICIAL|PRACTICE>|[cursor]
  JOIN_ROOM_BY_CODE|<code>|[expected_room_id]
  JOIN_ROOM|<room_id>
  LIST_TEACHER_ROOMS|[cursor]
  GET_ROOM_DETAILS|<room_id>

-- Kết quả & Xuất CSV --
  LIST_RESULT_ROOMS
  EXPORT_ROOM_DETAIL|<room_code>|[out_dir]

-- Ảnh (Binary Mode) --
  UPLOAD_IMAGE|<file_path>
  GET_IMAGE|<image_name>|[out_dir]

-- Môn học / Chương / Ngân hàng câu hỏi (Giảng viên) --
  LIST_COURSES
  CREATE_COURSE|<course_name>
  TOGGLE_TEACHER_COURSE|<course_id>|<0|1>
  LIST_MY_CHAPTERS
  CREATE_CHAPTER|<course_id>|<title>
  LIST_QUESTIONS|[course_id]|[q_type]|[difficulty]|[keyword]
  GET_QUESTION|<question_id>
  DELETE_QUESTION|<question_id>
  (CREATE_QUESTION / UPDATE_QUESTION: gửi raw theo cú pháp server)

-- Đề thi & Ca thi (Giảng viên) --
  LIST_EXAMS|[course_id]
  CREATE_EXAM|<course_id>|<title>|<duration>|<q_count>|[status]|[mode]|[chapter_ids]|[easy]|[medium]|[hard]|[very_hard]|[balance_0_or_1]
  LIST_MY_SESSIONS|[room_id]
  CREATE_SESSION|<room_id>|<exam_id>|<session_name>|[start_time]|[end_time]
  UPDATE_SESSION_STATUS|<session_id>|<running|completed|cancelled>
  GET_SESSION_PROGRESS|<session_id>|[cursor]

-- Làm bài thi & Luyện tập (Sinh viên) --
  START_ATTEMPT|<session_id>
  SAVE_ANSWER|<attempt_question_id>|<json_payload>
  SUBMIT_EXAM|<attempt_id>
  LIST_PRACTICE_ATTEMPTS|<session_id>|[before]
  GET_ATTEMPT_RESULT|<attempt_id>
  GET_ATTEMPT_REVIEW|<attempt_id>
""")


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else os.getenv("NETWORK_HOST", "127.0.0.1")
    port = int(sys.argv[2]) if len(sys.argv) > 2 else int(os.getenv("NETWORK_PORT", "9090"))

    client = NetworkClient(host=host, port=port)
    if not client.connect():
        print(f"Không thể kết nối tới {host}:{port}")
        sys.exit(1)

    print(f"Đã kết nối tới {host}:{port}. Gõ HELP để xem danh sách lệnh, EXIT để thoát.")
    try:
        for line in sys.stdin:
            cmd = line.strip()
            if not cmd:
                continue

            parts = cmd.split("|")
            action = parts[0].upper()

            if action == "EXIT":
                print(client.logout())
                break
            if action == "HELP":
                print_help()
                continue

            if action == "LOGIN":
                if len(parts) == 3:
                    print(client.login(parts[1], parts[2]))
                else:
                    print("Cú pháp: LOGIN|<email>|<password>")

            elif action == "REGISTER":
                if len(parts) == 5:
                    print(client.register(parts[1], parts[2], parts[3], parts[4]))
                else:
                    print("Cú pháp: REGISTER|<email>|<password>|<fullname>|<student|teacher>")

            elif action == "LOGOUT":
                print(client.logout())

            elif action == "ADMIN_LIST_USERS":
                status_filter = parts[1] if len(parts) >= 2 and parts[1] else "all"
                print(client.admin_list_users(status_filter))

            elif action in ("ADMIN_APPROVE", "ADMIN_REJECT", "ADMIN_LOCK", "ADMIN_UNLOCK"):
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.admin_user_action(action, int(parts[1])))
                else:
                    print(f"Cú pháp: {action}|<user_id>")

            elif action == "CREATE_ROOM":
                if len(parts) == 4:
                    print(client.create_room(parts[1], parts[2], parts[3]))
                else:
                    print("Cú pháp: CREATE_ROOM|<name>|<official|practice>|<public|private>")

            elif action == "LIST_ROOMS":
                scope = parts[1].upper() if len(parts) >= 2 and parts[1] else "OFFICIAL"
                cursor = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
                print(client.list_rooms(scope, cursor))

            elif action == "JOIN_ROOM_BY_CODE":
                if len(parts) == 2:
                    print(client.join_room_by_code(parts[1]))
                elif len(parts) == 3 and parts[2].isdigit():
                    print(client.join_room_by_code(parts[1], int(parts[2])))
                else:
                    print("Cú pháp: JOIN_ROOM_BY_CODE|<code>|[expected_room_id]")

            elif action == "JOIN_ROOM":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.join_public_room(int(parts[1])))
                else:
                    print("Cú pháp: JOIN_ROOM|<room_id>")

            elif action == "LIST_TEACHER_ROOMS":
                cursor = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
                print(client.list_teacher_rooms(cursor))

            elif action == "GET_ROOM_DETAILS":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.get_room_details(int(parts[1])))
                else:
                    print("Cú pháp: GET_ROOM_DETAILS|<room_id>")

            elif action == "LIST_RESULT_ROOMS":
                print(client.list_result_rooms())

            elif action == "EXPORT_ROOM_DETAIL":
                if len(parts) >= 2 and parts[1].strip():
                    room_code = parts[1].strip()
                    out_dir = parts[2].strip() if len(parts) >= 3 and parts[2].strip() else "."
                    res = client.export_room_detail(room_code, auto_save=True, out_dir=out_dir)
                    if res.get("success"):
                        print(f"Đã lưu CSV tại: {res['csv_path']} ({len(res['records'])} bản ghi)")
                    else:
                        print(f"Lỗi: {res.get('message')}")
                else:
                    print("Cú pháp: EXPORT_ROOM_DETAIL|<room_code>|[out_dir]")

            elif action == "UPLOAD_IMAGE":
                if len(parts) >= 2:
                    print(client.upload_image(cmd.split("|", 1)[1].strip()))
                else:
                    print("Cú pháp: UPLOAD_IMAGE|<file_path>")

            elif action == "GET_IMAGE":
                if len(parts) >= 2 and parts[1].strip():
                    image_name = parts[1].strip()
                    out_dir = parts[2].strip() if len(parts) >= 3 and parts[2].strip() else "."
                    res = client.get_image(image_name)
                    if res.get("success"):
                        os.makedirs(out_dir, exist_ok=True)
                        save_path = os.path.abspath(os.path.join(out_dir, image_name))
                        with open(save_path, "wb") as f:
                            f.write(res["data"])
                        print(f"Đã lưu ảnh tại: {save_path} ({len(res['data'])} bytes)")
                    else:
                        print(res)
                else:
                    print("Cú pháp: GET_IMAGE|<image_name>|[out_dir]")

            elif action == "LIST_COURSES":
                print(client.list_courses())

            elif action == "CREATE_COURSE":
                if len(parts) >= 2:
                    print(client.create_course(parts[1]))
                else:
                    print("Cú pháp: CREATE_COURSE|<course_name>")

            elif action == "TOGGLE_TEACHER_COURSE":
                if len(parts) == 3 and parts[1].isdigit() and parts[2] in ("0", "1"):
                    print(client.toggle_teacher_course(int(parts[1]), parts[2] == "1"))
                else:
                    print("Cú pháp: TOGGLE_TEACHER_COURSE|<course_id>|<0|1>")

            elif action == "LIST_MY_CHAPTERS":
                print(client.list_my_chapters())

            elif action == "CREATE_CHAPTER":
                if len(parts) == 3 and parts[1].isdigit():
                    print(client.create_chapter(int(parts[1]), parts[2]))
                else:
                    print("Cú pháp: CREATE_CHAPTER|<course_id>|<title>")

            elif action == "LIST_QUESTIONS":
                course_id = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
                q_type = parts[2] if len(parts) >= 3 and parts[2] else "all"
                difficulty = parts[3] if len(parts) >= 4 and parts[3] else "all"
                keyword = parts[4] if len(parts) >= 5 else ""
                print(client.list_questions(course_id, q_type, difficulty, keyword))

            elif action == "GET_QUESTION":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.get_question(int(parts[1])))
                else:
                    print("Cú pháp: GET_QUESTION|<question_id>")

            elif action == "DELETE_QUESTION":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.delete_question(int(parts[1])))
                else:
                    print("Cú pháp: DELETE_QUESTION|<question_id>")

            elif action == "LIST_EXAMS":
                course_id = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
                print(client.list_exams(course_id))

            elif action == "CREATE_EXAM":
                if len(parts) >= 5 and parts[1].isdigit() and parts[3].isdigit() and parts[4].isdigit():
                    print(client.create_exam(
                        course_id=int(parts[1]),
                        title=parts[2],
                        duration_minute=int(parts[3]),
                        question_count=int(parts[4]),
                        status=parts[5] if len(parts) >= 6 and parts[5] else "published",
                        mode=parts[6] if len(parts) >= 7 and parts[6] else "official",
                        chapter_ids=parts[7] if len(parts) >= 8 else "",
                        easy_count=int(parts[8]) if len(parts) >= 9 and parts[8].isdigit() else 0,
                        medium_count=int(parts[9]) if len(parts) >= 10 and parts[9].isdigit() else 0,
                        hard_count=int(parts[10]) if len(parts) >= 11 and parts[10].isdigit() else 0,
                        very_hard_count=int(parts[11]) if len(parts) >= 12 and parts[11].isdigit() else 0,
                        balance_chapters=(parts[12] == "1") if len(parts) >= 13 else False,
                    ))
                else:
                    print("Cú pháp: CREATE_EXAM|<course_id>|<title>|<duration>|<q_count>|[status]|[mode]|[chapter_ids]|[easy]|[medium]|[hard]|[very_hard]|[balance_0_or_1]")

            elif action == "LIST_MY_SESSIONS":
                room_id = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
                print(client.list_my_sessions(room_id))

            elif action == "CREATE_SESSION":
                if len(parts) >= 4 and parts[1].isdigit() and parts[2].isdigit():
                    start_t = parts[4] if len(parts) >= 5 else ""
                    end_t = parts[5] if len(parts) >= 6 else ""
                    print(client.create_session(int(parts[1]), int(parts[2]), parts[3], start_t, end_t))
                else:
                    print("Cú pháp: CREATE_SESSION|<room_id>|<exam_id>|<session_name>|[start_time]|[end_time]")

            elif action == "UPDATE_SESSION_STATUS":
                if len(parts) == 3 and parts[1].isdigit():
                    print(client.update_session_status(int(parts[1]), parts[2]))
                else:
                    print("Cú pháp: UPDATE_SESSION_STATUS|<session_id>|<running|completed|cancelled>")

            elif action == "GET_SESSION_PROGRESS":
                if len(parts) >= 2 and parts[1].isdigit():
                    cursor = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
                    print(client.get_session_progress(int(parts[1]), cursor))
                else:
                    print("Cú pháp: GET_SESSION_PROGRESS|<session_id>|[cursor]")

            elif action == "START_ATTEMPT":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.start_attempt(int(parts[1])))
                else:
                    print("Cú pháp: START_ATTEMPT|<session_id>")

            elif action == "SAVE_ANSWER":
                p = cmd.split("|", 2)
                if len(p) == 3 and p[1].isdigit():
                    try:
                        ans_obj = json.loads(p[2])
                        print(client.save_answer(int(p[1]), ans_obj))
                    except json.JSONDecodeError:
                        print("Lỗi: <json_payload> không phải JSON hợp lệ.")
                else:
                    print("Cú pháp: SAVE_ANSWER|<attempt_question_id>|<json_payload>")

            elif action == "SUBMIT_EXAM":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.submit_exam(int(parts[1])))
                else:
                    print("Cú pháp: SUBMIT_EXAM|<attempt_id>")

            elif action == "LIST_PRACTICE_ATTEMPTS":
                if len(parts) >= 2 and parts[1].isdigit():
                    before = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
                    print(client.list_practice_attempts(int(parts[1]), before))
                else:
                    print("Cú pháp: LIST_PRACTICE_ATTEMPTS|<session_id>|[before]")

            elif action == "GET_ATTEMPT_RESULT":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.get_attempt_result(int(parts[1])))
                else:
                    print("Cú pháp: GET_ATTEMPT_RESULT|<attempt_id>")

            elif action == "GET_ATTEMPT_REVIEW":
                if len(parts) == 2 and parts[1].isdigit():
                    print(client.get_attempt_review(int(parts[1])))
                else:
                    print("Cú pháp: GET_ATTEMPT_REVIEW|<attempt_id>")

            else:
                print(client.send_command(cmd))
    finally:
        client.close()


if __name__ == "__main__":
    main()