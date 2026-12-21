# Project History GC

[English](README.md)

Công cụ quản lý và dọn lịch sử theo project cho các agent lập trình AI trên Linux. Mục tiêu giảm dung lượng ổ đĩa cục bộ, chỉ xem xét lịch sử của project không còn tồn tại, bảo vệ project đã di chuyển, bộ nhớ và cấu hình agent.

**Trạng thái v0.7.4 thử nghiệm, chỉ audit. Chưa bật tự động xóa.**

## Tính năng và mức hoàn thiện

- Phát hiện repository trên máy và ổ chia sẻ, chuẩn hóa Git remote, ghi nhận ứng viên di chuyển. Trùng tên không phải bằng chứng cùng repository.
- Theo dõi project biến mất: ghi nhận lần đầu và lần cuối trong SQLite, yêu cầu tối thiểu 7 ngày quan sát, đặt lại khi gián đoạn quá 36 giờ. Không phải giám sát liên tục.
- OpenCode: kiểm kê chỉ đọc và hàm xóa session thử nghiệm trên dữ liệu giả lập, chặn liên kết chéo project và bản ghi phụ thuộc.
- Codex: lập kế hoạch chỉ đọc nhiều database, kiểm tra rollout, thread liên quan, mục tiêu, bộ nhớ và hàng đợi. Phục hồi nhiều database mới kiểm thử schema giả lập.
- OMP: lập kế hoạch theo session, bảo vệ bộ nhớ dài hạn và job chưa kết thúc. Kiểm thử lịch sử prompt, recap, tiêu đề, prediction và trigger FTS.
- Claude Code: phân tích cwd trong JSONL, bảo vệ session nhiều project, file lỗi, symlink, hard link và thư mục memory.
- Transaction Journal: chỉ lưu metadata tiến độ, xác minh lại sau gián đoạn, không sao lưu hội thoại. Đã kiểm thử SIGKILL trước và sau commit.
- Khóa phối hợp shared/exclusive, launcher tùy chọn và quét tiến trình cùng tài khoản. Không ngăn được mọi tiến trình không tuân thủ khóa.
- Bộ điều phối và Safety Gate chỉ đọc: kiểm tra NFS, khóa và tiến trình trước khi lập kế hoạch. Chưa có điểm thực thi xóa tự động.

## Kiến trúc

Khảo sát lưu trữ → registry di chuyển → theo dõi project biến mất → Safety Gate → adapter → xem xét. Journal và hàm xóa thử nghiệm còn độc lập, chưa tích hợp production.

## Cài đặt và kiểm thử phát triển

Linux, Python 3.10+, SQLite FTS5, Git, findmnt và procfs. Không cần thư viện pip. Chạy các bài kiểm thử giả lập theo lệnh trong README tiếng Anh.

Trước khi audit máy thật, điều chỉnh đường dẫn `/mnt/project-storage`, danh sách bảo vệ, tài khoản và registry `/var/lib/project-history-gc` trong mã nguồn. Tạo thư mục registry riêng cho tài khoản không phải root. Chạy `gc.py` để quan sát, sau đó `safety_gate.py` để xem ứng viên. Unit systemd mẫu chỉ audit và cần tùy chỉnh thủ công. Không chạy hàm xóa thử nghiệm trên database thật.

## Bảo mật

Không có telemetry hoặc chức năng tải lịch sử lên mạng. Registry và log audit chứa đường dẫn project và Git identity, cần giữ riêng tư. Không đưa credentials, bộ nhớ agent, source project khác hoặc database thật vào repo. Journal không sao lưu nội dung hội thoại. Không coi mất mount là project bị xóa.

## Lộ trình

Xem [roadmap song ngữ](docs/ROADMAP.md). Xóa production, tương thích schema, khóa vòng đời đầy đủ, đóng gói và thu hồi dung lượng an toàn còn đang phát triển.

Tích hợp cấu hình (nhánh phát triển): đặt `PROJECT_HISTORY_GC_CONFIG` trỏ đến file JSON hợp lệ (xem `examples/config.json`) trước khi gọi planner, Safety Gate hoặc launcher. Module khảo sát project chưa tích hợp; không dùng chung registry giữa các cấu hình khác nhau.

Khảo sát project đã dùng chung cấu hình với planner và kiểm tra mọi NFS root trước khi ghi nhận quan sát. Planner loại trừ đường dẫn được bảo vệ, kể cả thư mục con của agent home. Hàm xóa thử nghiệm vẫn chưa tích hợp.

Xét duyệt từng project ở chế độ chỉ đọc: [quy trình xác nhận](docs/PROJECT_REVIEW.md). Chưa cấp quyền xóa lịch sử.
