-- =============================================================================
-- Bộ dữ liệu Ngân hàng câu hỏi mở rộng (5 môn, 20 chương, 60 câu hỏi chất lượng cao)
-- Tham khảo từ các tài liệu uy tín:
--   1. IT4062 - Lập trình mạng: Beej's Guide to Network Programming, Linux man pages, RFC 9293/768
--   2. IT3080 - Mạng máy tính: Kurose & Ross (Computer Networking: A Top-Down Approach), RFC 9293/5681
--   3. IT3011 - Cấu trúc dữ liệu & Giải thuật: CLRS (Introduction to Algorithms)
--   4. IT3070 - Hệ điều hành: OSTEP (Operating Systems: Three Easy Pieces)
--   5. IT3090 - Cơ sở dữ liệu: Silberschatz, Korth & Sudarshan (Database System Concepts)
--
-- Lưu ý:
--   - Dùng INSERT OR IGNORE với ID >= 101 để không xung đột với seed_sample.sql.
--   - Mọi câu trắc nghiệm (single_choice / multiple_choice) đều có đúng 4 đáp án A/B/C/D.
--   - Không chứa ký tự phân cách giao thức (|, ;, ~) bên trong nội dung câu hỏi/đáp án.
--   - Chạy bổ sung sau schema.sql + seed_sample.sql:
--       sqlite3 server/data/soictest.db < server/data/seed_rich_bank.sql
-- =============================================================================
PRAGMA foreign_keys = ON;

-- =============================================================================
-- 1. HỌC PHẦN & PHÂN CÔNG GIẢNG VIÊN
-- =============================================================================
INSERT OR IGNORE INTO courses (course_id, course_name) VALUES
(3, 'IT3011 - Cấu trúc dữ liệu & Giải thuật'),
(4, 'IT3070 - Hệ điều hành'),
(5, 'IT3090 - Cơ sở dữ liệu');

-- gv.nam (2) phụ trách thêm IT3011, IT3070; gv.huong (3) phụ trách thêm IT3090
INSERT OR IGNORE INTO teacher_courses (teacher_id, course_id) VALUES
(2, 3),
(2, 4),
(3, 5);

-- =============================================================================
-- 2. CHƯƠNG MỤC (4 chương / môn = 20 chương)
-- =============================================================================
INSERT OR IGNORE INTO chapters (chapter_id, course_id, title) VALUES
-- Môn 1: IT4062 (chương 1, 2, 3 đã có trong seed_sample.sql)
(4, 1, 'Chương 4: Giao thức ứng dụng & Bảo mật'),
-- Môn 2: IT3080 - Mạng máy tính
(5, 2, 'Chương 1: Tầng Ứng dụng (HTTP, DNS, SMTP)'),
(6, 2, 'Chương 2: Tầng Giao vận (TCP & UDP)'),
(7, 2, 'Chương 3: Tầng Mạng & Định tuyến IP'),
(8, 2, 'Chương 4: Tầng Liên kết & An toàn mạng'),
-- Môn 3: IT3011 - Cấu trúc dữ liệu & Giải thuật
(9, 3, 'Chương 1: Độ phức tạp thuật toán & Đệ quy'),
(10, 3, 'Chương 2: Thuật toán Sắp xếp & Tìm kiếm'),
(11, 3, 'Chương 3: Cây, Heap & Bảng băm'),
(12, 3, 'Chương 4: Đồ thị & Đường đi ngắn nhất'),
-- Môn 4: IT3070 - Hệ điều hành
(13, 4, 'Chương 1: Tiến trình & Luồng (Process/Thread)'),
(14, 4, 'Chương 2: Lập lịch CPU & MLFQ'),
(15, 4, 'Chương 3: Bộ nhớ ảo, Phân trang & TLB'),
(16, 4, 'Chương 4: Đồng bộ hóa & Bế tắc (Deadlock)'),
-- Môn 5: IT3090 - Cơ sở dữ liệu
(17, 5, 'Chương 1: Mô hình Quan hệ & SQL'),
(18, 5, 'Chương 2: Phụ thuộc hàm & Chuẩn hóa (3NF/BCNF)'),
(19, 5, 'Chương 3: Giao dịch ACID & Mức cô lập'),
(20, 5, 'Chương 4: Chỉ mục B+ Tree & Tối ưu truy vấn');

-- =============================================================================
-- 3. MÔN 1: IT4062 - LẬP TRÌNH MẠNG (12 câu mới: ID 101..112)
-- =============================================================================

-- Chương 1: Tổng quan Socket POSIX
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(101, 1, 2, 'Trong lập trình socket theo Beej''s Guide, hàm nào là cách hiện đại và độc lập phiên bản IPv4/IPv6 để phân giải địa chỉ và chuẩn bị struct addrinfo?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1001, 101, 'getaddrinfo()', 1),
(1002, 101, 'inet_aton()', 0),
(1003, 101, 'gethostbyaddr()', 0),
(1004, 101, 'sockaddr_in()', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(102, 1, 3, 'Những hàm nào sau đây dùng để chuyển đổi thứ tự byte giữa Host Byte Order và Network Byte Order (Big-Endian)?', 'multiple_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1005, 102, 'htons()', 1),
(1006, 102, 'htonl()', 1),
(1007, 102, 'ntohs()', 1),
(1008, 102, 'atoi()', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(103, 1, 2, 'Tham số backlog trong hàm listen(sockfd, backlog) quy định điều gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1009, 103, 'Kích thước tối đa bộ đệm gửi của mỗi client.', 0),
(1010, 103, 'Độ dài tối đa hàng đợi các kết nối đang chờ accept().', 1),
(1011, 103, 'Số giây chờ trước khi tự động đóng socket nhàn rỗi.', 0),
(1012, 103, 'Số lượng luồng xử lý tối đa do hệ điều hành tạo ra.', 0);

-- Chương 2: TCP Stream & Xử lý Framing
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(104, 2, 2, 'Để tránh treo hoặc mất dữ liệu khi send() chỉ gửi được một phần số byte trong buffer TCP, lập trình viên cần làm gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1013, 104, 'Đóng socket ngay và yêu cầu client kết nối lại.', 0),
(1014, 104, 'Viết vòng lặp gửi tiếp phần byte còn lại cho đến khi đủ tổng độ dài (mẫu sendAll).', 1),
(1015, 104, 'Tăng giá trị TTL của gói IP lên 255.', 0),
(1016, 104, 'Đổi sang gọi hàm printf() trực tiếp vào file descriptor.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(105, 2, 3, 'Những kỹ thuật đóng khung bản tin (message framing) nào thường dùng trên giao thức TCP dạng byte-stream?', 'multiple_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1017, 105, 'Dùng ký tự phân cách kết thúc dòng (như \\n).', 1),
(1018, 105, 'Gắn tiền tố độ dài bản tin (length-prefix) ở đầu mỗi gói ứng dụng.', 1),
(1019, 105, 'Cố định kích thước mỗi bản tin (fixed-length record).', 1),
(1020, 105, 'Dựa vào khoảng sleep(1) giữa hai lần gọi send().', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(106, 2, 2, 'Khi gọi send() trên TCP socket Linux tới một kết nối đã bị đầu bên kia đóng, cờ nào giúp ngăn hệ điều hành phát tín hiệu làm chết tiến trình server?', 'short_answer', 'hard');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(101, 106, 'MSG_NOSIGNAL');

-- Chương 3: I/O Multiplexing (select/poll)
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(107, 3, 2, 'Ưu điểm nổi bật của poll() so với select() theo tiêu chuẩn mạng POSIX là gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1021, 107, 'poll() không bị giới hạn cứng số lượng FD bởi FD_SETSIZE và không phải khởi tạo lại bitmask mỗi vòng lặp.', 1),
(1022, 107, 'poll() tự động mã hóa TLS cho mọi kết nối TCP.', 0),
(1023, 107, 'poll() chỉ hoạt động trên Windows.', 0),
(1024, 107, 'poll() không bao giờ bị chặn kể cả khi timeout bằng -1.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(108, 3, 3, 'Hàm recv() trên TCP socket trả về giá trị 0 có ý nghĩa gì?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1025, 108, 'Chưa có dữ liệu mới, cần thử lại sau vài mili giây.', 0),
(1026, 108, 'Đầu bên kia đã đóng kết nối TCP một cách chuẩn mực (graceful shutdown / FIN).', 1),
(1027, 108, 'Bộ đệm nhận của kernel bị đầy.', 0),
(1028, 108, 'Xảy ra lỗi ngắt hệ thống EINTR.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(109, 3, 2, 'Trên Linux, cơ chế I/O event notification nào mở rộng với chi phí theo số sự kiện sẵn sàng thay vì quét tuyến tính O(N) toàn bộ descriptor như select()/poll()?', 'short_answer', 'hard');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(102, 109, 'epoll'),
(103, 109, 'epoll()');

-- Chương 4: Giao thức ứng dụng & Bảo mật
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(110, 4, 3, 'Tại sao không được lưu mật khẩu dạng văn bản thuần (plaintext) trong CSDL của hệ thống thi trực tuyến?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1029, 110, 'Vì SQLite không hỗ trợ lưu kiểu TEXT dài hơn 16 ký tự.', 0),
(1030, 110, 'Vì nếu lộ CSDL, kẻ tấn công đọc được ngay mật khẩu người dùng và có thể thử lại trên các hệ thống khác.', 1),
(1031, 110, 'Vì plaintext làm tăng thời gian băm mạng TCP.', 0),
(1032, 110, 'Vì mật khẩu dạng văn bản thuần không gửi qua socket được.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(111, 4, 3, 'Những biện pháp nào giúp bảo vệ dịch vụ socket và giao thức ứng dụng trước các lỗi thường gặp?', 'multiple_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1033, 111, 'Dùng Prepared Statement (parameterized query) để chống SQL Injection.', 1),
(1034, 111, 'Giới hạn kích thước tối đa mỗi dòng/gói tin nhận để tránh cạn bộ nhớ.', 1),
(1035, 111, 'Kiểm tra quyền và trạng thái phiên (authentication) trên server ở mọi lệnh nhạy cảm.', 1),
(1036, 111, 'Chỉ kiểm tra phân quyền ở giao diện client để server xử lý nhanh hơn.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(112, 4, 2, 'Khi thiết kế socket server đa client dạng non-blocking, nếu hàm send() trả về -1 kèm mã lỗi EAGAIN hoặc EWOULDBLOCK thì server phải xử lý thế nào?', 'single_choice', 'very_hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1037, 112, 'Đóng ngay kết nối vì client chắc chắn đã ngắt mạng.', 0),
(1038, 112, 'Giữ lại phần dữ liệu chưa gửi trong output buffer và đợi sự kiện POLLOUT để gửi tiếp.', 1),
(1039, 112, 'Xóa toàn bộ dữ liệu chưa gửi để không bị tắc vòng lặp.', 0),
(1040, 112, 'Gọi sleep(10) trực tiếp trong luồng event loop chính.', 0);

-- =============================================================================
-- 4. MÔN 2: IT3080 - MẠNG MÁY TÍNH (12 câu: ID 113..124)
-- =============================================================================

-- Chương 1: Tầng Ứng dụng
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(113, 5, 3, 'Theo Kurose & Ross, giao thức DNS mặc định sử dụng giao thức tầng giao vận và cổng nào cho truy vấn thông thường?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1041, 113, 'UDP cổng 53', 1),
(1042, 113, 'TCP cổng 80', 0),
(1043, 113, 'UDP cổng 67', 0),
(1044, 113, 'TCP cổng 25', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(114, 5, 3, 'Những mã trạng thái HTTP nào thuộc nhóm phản hồi thành công hoặc chuyển hướng?', 'multiple_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1045, 114, '200 OK', 1),
(1046, 114, '301 Moved Permanently', 1),
(1047, 114, '404 Not Found', 0),
(1048, 114, '500 Internal Server Error', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(115, 5, 3, 'Trong HTTP/1.1, đặc tính nào cho phép gửi nhiều cặp request/response trên cùng một kết nối TCP thay vì mở kết nối mới cho mỗi đối tượng?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1049, 115, 'Persistent connection (keep-alive)', 1),
(1050, 115, 'Stateless caching', 0),
(1051, 115, 'UDP multiplexing', 0),
(1052, 115, 'Recursive DNS lookup', 0);

-- Chương 2: Tầng Giao vận (TCP & UDP)
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(116, 6, 3, 'Theo RFC 9293, mục đích chính của trạng thái TIME_WAIT (kéo dài 2MSL) khi đóng chủ động kết nối TCP là gì?', 'multiple_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1053, 116, 'Đảm bảo gửi lại ACK cuối cùng nếu bên kia gửi lại FIN do mất gói ACK.', 1),
(1054, 116, 'Chờ các gói tin trễ/trùng của kết nối cũ hết hạn khỏi mạng trước khi tái sử dụng cặp IP/Port.', 1),
(1055, 116, 'Tăng tốc độ khởi động Slow Start cho kết nối tiếp theo.', 0),
(1056, 116, 'Nén tiêu đề TCP từ 20 byte xuống 8 byte.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(117, 6, 3, 'Trong điều khiển tắc nghẽn TCP, khi phát hiện mất gói do nhận đủ 3 ACK trùng (3 duplicate ACKs), TCP Reno phản ứng thế nào?', 'single_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1057, 117, 'Giảm ssthresh và cwnd xuống khoảng một nửa rồi đi vào Fast Recovery.', 1),
(1058, 117, 'Tăng gấp đôi cwnd để đẩy nhanh tốc độ phục hồi.', 0),
(1059, 117, 'Ngắt ngay kết nối TCP bằng cờ RST.', 0),
(1060, 117, 'Chuyển toàn bộ lưu lượng sang UDP.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(118, 6, 3, 'Trong tiêu đề TCP, tên trường (viết tắt 4 chữ cái) do bên nhận quảng bá để thực hiện điều khiển luồng (flow control) là gì?', 'short_answer', 'medium');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(104, 118, 'rwnd'),
(105, 118, 'RWND');

-- Chương 3: Tầng Mạng & Định tuyến IP
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(119, 7, 3, 'Một mạng con IPv4 có tiền tố CIDR là /26 cung cấp bao nhiêu địa chỉ IP khả dụng cho host (trừ địa chỉ mạng và broadcast)?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1061, 119, '30 địa chỉ', 0),
(1062, 119, '62 địa chỉ', 1),
(1063, 119, '64 địa chỉ', 0),
(1064, 119, '126 địa chỉ', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(120, 7, 3, 'Khi bộ định tuyến IPv4 chuyển tiếp gói tin, trường nào trong IP header luôn bị giảm đi 1 ở mỗi hop để ngăn gói tin lặp vô tận?', 'short_answer', 'easy');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(106, 120, 'TTL'),
(107, 120, 'Time to Live');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(121, 7, 3, 'So sánh thuật toán định tuyến Link-State (như OSPF) và Distance-Vector (như RIP), phát biểu nào đúng?', 'single_choice', 'very_hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1065, 121, 'Link-State phát tán thông tin láng giềng ra toàn miền và chạy Dijkstra để tính cây đường đi ngắn nhất.', 1),
(1066, 121, 'Link-State không thể hội tụ nếu mạng có trên 15 router.', 0),
(1067, 121, 'Distance-Vector luôn biết trước toàn bộ đồ thị topo mạng.', 0),
(1068, 121, 'OSPF sử dụng thuật toán Bellman-Ford còn RIP dùng Dijkstra.', 0);

-- Chương 4: Tầng Liên kết & An toàn mạng
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(122, 8, 3, 'Giao thức nào dùng để phân giải từ địa chỉ IPv4 sang địa chỉ MAC trong mạng LAN Ethernet?', 'short_answer', 'easy');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(108, 122, 'ARP');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(123, 8, 3, 'Những dịch vụ bảo mật nào được giao thức TLS/HTTPS cung cấp cho kết nối TCP?', 'multiple_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1069, 123, 'Bảo mật nội dung (Confidentiality) nhờ mã hóa đối xứng sau bắt tay.', 1),
(1070, 123, 'Toàn vẹn dữ liệu (Integrity) nhờ MAC / AEAD.', 1),
(1071, 123, 'Xác thực máy chủ (Authentication) thông qua chứng chỉ số X.509.', 1),
(1072, 123, 'Loại bỏ hoàn toàn nhu cầu dùng địa chỉ IP khi định tuyến.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(124, 8, 3, 'Một Switch Ethernet học địa chỉ MAC của các máy trạm bằng cách nào?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1073, 124, 'Ghi nhận địa chỉ MAC nguồn (Source MAC) của khung dữ liệu đi vào từng cổng.', 1),
(1074, 124, 'Chạy định kỳ giao thức BGP với mọi máy tính trong LAN.', 0),
(1075, 124, 'Đọc tên miền HTTP trong payload tầng ứng dụng.', 0),
(1076, 124, 'Yêu cầu người quản trị nhập tay toàn bộ địa chỉ MAC khi bật switch.', 0);

-- =============================================================================
-- 5. MÔN 3: IT3011 - CẤU TRÚC DỮ LIỆU & GIẢI THUẬT (12 câu: ID 125..136)
-- =============================================================================

-- Chương 1: Độ phức tạp thuật toán & Đệ quy
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(125, 9, 2, 'Theo Định lý thợ (Master Theorem) trong CLRS, nghiệm độ phức tạp của hệ thức T(n) = 2T(n/2) + n là gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1077, 125, 'Theta(n)', 0),
(1078, 125, 'Theta(n log n)', 1),
(1079, 125, 'Theta(n^2)', 0),
(1080, 125, 'Theta(log n)', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(126, 9, 2, 'Cấu trúc dữ liệu nào hoạt động theo nguyên tắc vào sau ra trước (LIFO) và được dùng để cài đặt ngăn xếp lời gọi đệ quy?', 'short_answer', 'easy');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(109, 126, 'Stack'),
(110, 126, 'Ngăn xếp');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(127, 9, 2, 'Những phát biểu nào đúng về ký hiệu tiệm cận Big-O, Omega và Theta trong CLRS?', 'multiple_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1081, 127, 'Big-O biểu diễn cận trên tiệm cận.', 1),
(1082, 127, 'Big-Omega biểu diễn cận dưới tiệm cận.', 1),
(1083, 127, 'f(n) thuộc Theta(g(n)) khi và chỉ khi f(n) vừa thuộc O(g(n)) vừa thuộc Omega(g(n)).', 1),
(1084, 127, 'Big-O luôn luôn là thời gian chạy trường hợp xấu nhất.', 0);

-- Chương 2: Thuật toán Sắp xếp & Tìm kiếm
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(128, 10, 2, 'Thuật toán sắp xếp nào trong CLRS có độ phức tạp trường hợp xấu nhất là Theta(n^2) nhưng trung bình là Theta(n log n)?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1085, 128, 'Mergesort', 0),
(1086, 128, 'Heapsort', 0),
(1087, 128, 'Quicksort (không chọn pivot tốt)', 1),
(1088, 128, 'Counting Sort', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(129, 10, 2, 'Những thuật toán sắp xếp so sánh nào bảo đảm độ phức tạp trường hợp xấu nhất O(n log n)?', 'multiple_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1089, 129, 'Mergesort', 1),
(1090, 129, 'Heapsort', 1),
(1091, 129, 'Insertion Sort', 0),
(1092, 129, 'Bubble Sort', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(130, 10, 2, 'Để tìm kiếm nhị phân (Binary Search) trong mảng n phần tử đã sắp xếp, độ phức tạp thời gian trường hợp xấu nhất là gì?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1093, 130, 'O(1)', 0),
(1094, 130, 'O(log n)', 1),
(1095, 130, 'O(n)', 0),
(1096, 130, 'O(n log n)', 0);

-- Chương 3: Cây, Heap & Bảng băm
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(131, 11, 2, 'Phép duyệt cây nhị phân tìm kiếm (BST) nào luôn in ra các khóa theo thứ tự tăng dần?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1097, 131, 'Duyệt tiền thứ tự (Preorder)', 0),
(1098, 131, 'Duyệt trung thứ tự (Inorder)', 1),
(1099, 131, 'Duyệt hậu thứ tự (Postorder)', 0),
(1100, 131, 'Duyệt theo mức (BFS)', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(132, 11, 2, 'Theo CLRS, trong bảng băm (Hash Table) xử lý đụng độ bằng chaining với hàm băm đều, độ phức tạp thời gian kỳ vọng và xấu nhất của phép tìm kiếm lần lượt là gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1101, 132, 'Kỳ vọng Theta(1), xấu nhất Theta(n)', 1),
(1102, 132, 'Kỳ vọng Theta(log n), xấu nhất Theta(log n)', 0),
(1103, 132, 'Kỳ vọng Theta(1), xấu nhất Theta(1)', 0),
(1104, 132, 'Kỳ vọng Theta(n), xấu nhất Theta(n^2)', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(133, 11, 2, 'Phép toán BUILD-MAX-HEAP trên mảng n phần tử trong CLRS có độ phức tạp thời gian chặt là gì?', 'single_choice', 'very_hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1105, 133, 'O(n)', 1),
(1106, 133, 'O(n log n)', 0),
(1107, 133, 'O(n^2)', 0),
(1108, 133, 'O(log n)', 0);

-- Chương 4: Đồ thị & Đường đi ngắn nhất
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(134, 12, 2, 'Khi đồ thị có trọng số cạnh âm và cần phát hiện chu trình âm, nên sử dụng thuật toán tìm đường đi ngắn nhất nào từ 1 đỉnh nguồn?', 'short_answer', 'medium');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(111, 134, 'Bellman-Ford'),
(112, 134, 'Bellman Ford');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(135, 12, 2, 'Điều kiện bắt buộc để thuật toán Dijkstra luôn cho kết quả đúng là gì?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1109, 135, 'Đồ thị phải là đồ thị đầy đủ.', 0),
(1110, 135, 'Mọi cạnh đều có trọng số không âm (w >= 0).', 1),
(1111, 135, 'Đồ thị không được chứa chu trình dương.', 0),
(1112, 135, 'Mọi đỉnh phải có bậc chẵn.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(136, 12, 2, 'Những thuật toán nào dùng để tìm cây khung nhỏ nhất (Minimum Spanning Tree) trên đồ thị vô hướng có trọng số?', 'multiple_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1113, 136, 'Thuật toán Kruskal', 1),
(1114, 136, 'Thuật toán Prim', 1),
(1115, 136, 'Thuật toán Dijkstra', 0),
(1116, 136, 'Thuật toán DFS', 0);

-- =============================================================================
-- 6. MÔN 4: IT3070 - HỆ ĐIỀU HÀNH (12 câu: ID 137..148)
-- =============================================================================

-- Chương 1: Tiến trình & Luồng
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(137, 13, 2, 'Các luồng (threads) thuộc cùng một tiến trình (process) chia sẻ những tài nguyên nào sau đây?', 'multiple_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1117, 137, 'Không gian mã lệnh (Text/Code segment)', 1),
(1118, 137, 'Vùng nhớ Heap và biến toàn cục', 1),
(1119, 137, 'Bảng file descriptor đã mở', 1),
(1120, 137, 'Ngăn xếp (Stack) và tập thanh ghi riêng của luồng', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(138, 13, 2, 'Trên hệ thống POSIX/Linux, lời gọi hệ thống fork() trả về giá trị bao nhiêu ở tiến trình con mới tạo?', 'short_answer', 'easy');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(113, 138, '0');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(139, 13, 2, 'Một tiến trình đã kết thúc nhưng tiến trình cha chưa gọi wait() để thu dọn trạng thái thoát được gọi là gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1121, 139, 'Daemon process', 0),
(1122, 139, 'Zombie process', 1),
(1123, 139, 'Orphan thread', 0),
(1124, 139, 'Idle process', 0);

-- Chương 2: Lập lịch CPU & MLFQ
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(140, 14, 2, 'Trong bộ lập lịch MLFQ (Multi-Level Feedback Queue) theo sách OSTEP, quy tắc Priority Boost (định kỳ đưa mọi tiến trình lên hàng ưu tiên cao nhất) giải quyết vấn đề gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1125, 140, 'Ngăn chặn đói CPU (starvation) của các tác vụ dài và thích ứng khi tiến trình đổi hành vi.', 1),
(1126, 140, 'Loại bỏ nhu cầu dùng context switch.', 0),
(1127, 140, 'Giảm dung lượng bảng phân trang xuống một nửa.', 0),
(1128, 140, 'Cố định thời gian chạy tối đa của mỗi tiến trình là 1 giây.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(141, 14, 2, 'Trong MLFQ, điều gì xảy ra khi một tiến trình sử dụng hết toàn bộ time slice của mình ở mức ưu tiên hiện tại?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1129, 141, 'Độ ưu tiên của nó bị giảm xuống hàng đợi thấp hơn.', 1),
(1130, 141, 'Nó bị hủy ngay lập tức.', 0),
(1131, 141, 'Nó được nâng lên mức ưu tiên cao nhất.', 0),
(1132, 141, 'Nó chuyển sang trạng thái chờ I/O.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(142, 14, 2, 'Thuật toán lập lịch nào cho thời gian hoàn thành trung bình (average turnaround time) tối ưu nếu biết trước thời lượng chạy của mọi công việc (không ưu tiên cướp CPU)?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1133, 142, 'FIFO (FCFS)', 0),
(1134, 142, 'SJF (Shortest Job First)', 1),
(1135, 142, 'Round Robin với quantum cực nhỏ', 0),
(1136, 142, 'Lottery Scheduling', 0);

-- Chương 3: Bộ nhớ ảo, Phân trang & TLB
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(143, 15, 2, 'Thành phần phần cứng nào lưu cache các ánh xạ địa chỉ ảo sang vật lý gần đây để tăng tốc chuyển đổi địa chỉ trong MMU?', 'short_answer', 'easy');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(114, 143, 'TLB'),
(115, 143, 'Translation Lookaside Buffer');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(144, 15, 2, 'Thứ tự xử lý đúng khi xảy ra lỗi trang (page fault) hợp lệ (trang đang nằm trên đĩa) là gì?', 'single_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1137, 144, 'CPU raise trap -> OS đọc trang từ đĩa vào khung RAM trống (hoặc hoán đổi) -> cập nhật page table -> chạy lại lệnh gây lỗi.', 1),
(1138, 144, 'Xóa tiến trình -> cấp lại PID mới -> khởi động lại máy.', 0),
(1139, 144, 'Ghi đè trực tiếp dữ liệu vào TLB mà không cần đọc đĩa.', 0),
(1140, 144, 'Tăng tốc độ xung nhịp CPU để bỏ qua lệnh truy cập.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(145, 15, 2, 'Hiện tượng hệ điều hành dành phần lớn thời gian hoán đổi trang giữa RAM và đĩa thay vì thực thi tiến trình được gọi là gì?', 'single_choice', 'very_hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1141, 145, 'Thrashing', 1),
(1142, 145, 'Convoy Effect', 0),
(1143, 145, 'Belady Anomaly', 0),
(1144, 145, 'Priority Inversion', 0);

-- Chương 4: Đồng bộ hóa & Deadlock
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(146, 16, 2, 'Theo điều kiện Coffman, những điều kiện nào phải đồng thời xảy ra thì mới phát sinh Deadlock?', 'multiple_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1145, 146, 'Mutual Exclusion (Loại trừ tương hỗ)', 1),
(1146, 146, 'Hold and Wait (Giữ và chờ)', 1),
(1147, 146, 'No Preemption (Không trưng dụng)', 1),
(1148, 146, 'Circular Wait (Chờ vòng tròn)', 1);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(147, 16, 2, 'Cách thực tế và phổ biến nhất để phòng tránh điều kiện Circular Wait khi lập trình đa luồng dùng nhiều mutex là gì?', 'single_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1149, 147, 'Quy định một thứ tự toàn cục (lock ordering) và luôn khóa mutex theo đúng thứ tự đó.', 1),
(1150, 147, 'Bỏ hoàn toàn mutex khi truy cập biến dùng chung.', 0),
(1151, 147, 'Đổi tên các biến mutex thành số ngẫu nhiên.', 0),
(1152, 147, 'Chỉ chạy chương trình vào ban đêm.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(148, 16, 2, 'Thuật toán tránh Deadlock kinh điển do Dijkstra đề xuất kiểm tra trạng thái an toàn (safe state) trước khi cấp tài nguyên là gì?', 'short_answer', 'medium');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(116, 148, 'Banker''s Algorithm'),
(117, 148, 'Banker Algorithm'),
(118, 148, 'Thuật toán người chủ ngân hàng');

-- =============================================================================
-- 7. MÔN 5: IT3090 - CƠ SỞ DỮ LIỆU (12 câu: ID 149..160)
-- =============================================================================

-- Chương 1: Mô hình Quan hệ & SQL
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(149, 17, 3, 'Trong SQL, mệnh đề nào dùng để lọc các nhóm bản ghi SAU khi đã thực hiện GROUP BY?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1153, 149, 'WHERE', 0),
(1154, 149, 'HAVING', 1),
(1155, 149, 'ORDER BY', 0),
(1156, 149, 'DISTINCT', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(150, 17, 3, 'Phép nối LEFT OUTER JOIN giữa bảng A và bảng B trả về tập dòng nào?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1157, 150, 'Chỉ các dòng khớp điều kiện ở cả hai bảng A và B.', 0),
(1158, 150, 'Mọi dòng của bảng A kèm dữ liệu khớp từ B (hoặc NULL nếu B không có dòng khớp).', 1),
(1159, 150, 'Mọi dòng của bảng B kèm dữ liệu khớp từ A.', 0),
(1160, 150, 'Tích Đề-các đầy đủ A x B.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(151, 17, 3, 'Trong đại số quan hệ, phép chiếu (Projection) được dùng để thực hiện thao tác nào?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1161, 151, 'Chọn ra một tập con các cột (thuộc tính) của quan hệ và loại bỏ bộ trùng.', 1),
(1162, 151, 'Xóa toàn bộ bảng khỏi schema.', 0),
(1163, 151, 'Sắp xếp các dòng theo khóa ngoại.', 0),
(1164, 151, 'Ghép hai bảng khác số cột không cần điều kiện.', 0);

-- Chương 2: Phụ thuộc hàm & Chuẩn hóa (3NF/BCNF)
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(152, 18, 3, 'Theo Silberschatz, điều kiện để một lược đồ quan hệ R đạt chuẩn Boyce-Codd (BCNF) là với mọi phụ thuộc hàm không tầm thường X -> Y thuộc F+, X phải là gì?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1165, 152, 'Một siêu khóa (superkey) của R.', 1),
(1166, 152, 'Một thuộc tính không khóa.', 0),
(1167, 152, 'Một khóa ngoại trỏ sang bảng khác.', 0),
(1168, 152, 'Một thuộc tính kiểu số nguyên.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(153, 18, 3, 'Phát biểu nào đúng về mối quan hệ giữa chuẩn 3NF và BCNF?', 'multiple_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1169, 153, 'Mọi quan hệ đạt BCNF đều tự động đạt 3NF.', 1),
(1170, 153, 'Phân rã về 3NF luôn bảo toàn phụ thuộc hàm và kết nối không mất thông tin.', 1),
(1171, 153, 'Có những quan hệ đạt 3NF nhưng không đạt BCNF.', 1),
(1172, 153, 'Mọi quan hệ đạt 3NF đều đạt BCNF.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(154, 18, 3, 'Những bất thường (anomalies) nào thường xảy ra khi bảng dữ liệu chưa được chuẩn hóa gây dư thừa?', 'multiple_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1173, 154, 'Bất thường chèn (Insertion anomaly)', 1),
(1174, 154, 'Bất thường cập nhật (Update anomaly)', 1),
(1175, 154, 'Bất thường xóa (Deletion anomaly)', 1),
(1176, 154, 'Bất thường băm mật khẩu (Hash anomaly)', 0);

-- Chương 3: Giao dịch ACID & Mức cô lập
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(155, 19, 3, 'Trong 4 tính chất ACID của giao dịch CSDL, chữ D (Durability) bảo đảm điều gì?', 'single_choice', 'easy');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1177, 155, 'Thay đổi của giao dịch đã COMMIT sẽ bền vững kể cả khi hệ thống gặp sự cố mất điện.', 1),
(1178, 155, 'Các giao dịch luôn chạy xong trong dưới 1 mili giây.', 0),
(1179, 155, 'Mọi bảng phải có đúng 1 khóa chính.', 0),
(1180, 155, 'Không cho phép xóa dữ liệu khỏi đĩa.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(156, 19, 3, 'Hiện tượng giao dịch T2 đọc phải dữ liệu mà giao dịch T1 vừa sửa nhưng CHƯA COMMIT (và có thể rollback sau đó) gọi là gì?', 'short_answer', 'medium');
INSERT OR IGNORE INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(119, 156, 'Dirty Read'),
(120, 156, 'Đọc bẩn');

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(157, 19, 3, 'Theo chuẩn SQL, mức cô lập tối thiểu nào giúp ngăn chặn hoàn toàn hiện tượng Dirty Read nhưng vẫn cho phép Non-Repeatable Read?', 'single_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1181, 157, 'READ UNCOMMITTED', 0),
(1182, 157, 'READ COMMITTED', 1),
(1183, 157, 'REPEATABLE READ', 0),
(1184, 157, 'SERIALIZABLE', 0);

-- Chương 4: Chỉ mục B+ Tree & Tối ưu truy vấn
INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(158, 20, 3, 'Vì sao cấu trúc B+ Tree đặc biệt hiệu quả cho truy vấn khoảng (range query như WHERE score BETWEEN 7 AND 9) so với Hash Index?', 'single_choice', 'medium');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1185, 158, 'Các nút lá của B+ Tree chứa khóa có thứ tự và được nối với nhau thành danh sách liên kết tuần tự.', 1),
(1186, 158, 'B+ Tree không cần lưu trữ trên đĩa cứng.', 0),
(1187, 158, 'Hash Index chỉ hỗ trợ kiểu dữ liệu chuỗi.', 0),
(1188, 158, 'B+ Tree luôn có thời gian tìm kiếm chính xác O(1).', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(159, 20, 3, 'Những đặc điểm đúng của cấu trúc cây chỉ mục B+ Tree trong DBMS là gì?', 'multiple_choice', 'hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1189, 159, 'Mọi đường đi từ nút gốc đến nút lá đều có cùng độ dài (cây cân bằng).', 1),
(1190, 159, 'Con trỏ tới bản ghi dữ liệu chỉ nằm ở các nút lá.', 1),
(1191, 159, 'Độ phức tạp tìm kiếm/chèn/xóa là O(log_B N) theo bậc rẽ nhánh B.', 1),
(1192, 159, 'Các nút lá không được phép liên kết sang nhau.', 0);

INSERT OR IGNORE INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(160, 20, 3, 'Trong thực tế, việc tạo quá nhiều chỉ mục (index) không cần thiết trên một bảng có tần suất INSERT/UPDATE cao sẽ gây ra nhược điểm chính nào?', 'single_choice', 'very_hard');
INSERT OR IGNORE INTO question_options (option_id, question_id, content, is_correct) VALUES
(1193, 160, 'Làm chậm thao tác ghi (INSERT/UPDATE/DELETE) và tốn thêm dung lượng lưu trữ vì DBMS phải cập nhật mọi index.', 1),
(1194, 160, 'Làm sai kết quả phép toán SELECT COUNT(*).', 0),
(1195, 160, 'Tự động vô hiệu hóa khóa ngoại.', 0),
(1196, 160, 'Biến mọi giao dịch thành READ UNCOMMITTED.', 0);

-- =============================================================================
-- 8. ĐỀ & CA LUYỆN TẬP MẪU CHO PHÒNG PRAC01 (room_id=2, managed_by=gv.huong=3)
-- =============================================================================
INSERT OR IGNORE INTO exams (
    exam_id, course_id, title, duration_minute, question_count, status, created_by,
    mode, chapter_ids, easy_count, medium_count, hard_count, very_hard_count, balance_chapters
) VALUES
(101, 1, 'Luyện tập Chương 1: Socket POSIX', 0, 4, 'published', 3, 'practice', '1', 2, 2, 0, 0, 0),
(102, 1, 'Luyện tập Chương 2: TCP Stream & Framing', 0, 4, 'published', 3, 'practice', '2', 0, 3, 1, 0, 0),
(103, 1, 'Luyện tập Tổng hợp IT4062 (Tất cả chương)', 0, 10, 'published', 3, 'practice', '', 3, 4, 2, 1, 1),
(104, 2, 'Đề mẫu Giữa kỳ Mạng máy tính (IT3080)', 30, 8, 'published', 3, 'official', '', 2, 3, 2, 1, 1),
(105, 3, 'Luyện tập Tổng hợp CTDL & GT (IT3011)', 0, 8, 'published', 2, 'practice', '', 3, 3, 2, 0, 1),
(106, 4, 'Luyện tập Tổng hợp Hệ điều hành (IT3070)', 0, 8, 'published', 2, 'practice', '', 3, 3, 2, 0, 1);

INSERT OR IGNORE INTO sessions (session_id, room_id, exam_id, session_name, start_time, end_time, status) VALUES
(101, 2, 101, 'Bài luyện Chương 1 - Socket POSIX', '', '', 'running'),
(102, 2, 102, 'Bài luyện Chương 2 - TCP Framing', '', '', 'running'),
(103, 2, 103, 'Bài luyện Tổng hợp Lập trình mạng', '', '', 'running');
