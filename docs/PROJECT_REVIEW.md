# Project-level review receipts / Xác nhận từng project

The review CLI is **audit-only**. It never mutates agent history. Plan and receipt digests detect accidental changes; they are not signatures or identity authentication and must never serve as deletion authorization.

Set the existing audit configuration, then run (use a private local directory and restrictive permissions):

```sh
umask 077
python3 src/approval_plan.py plan > review-plan.json
python3 src/approval_plan.py confirm --plan review-plan.json --project PROJECT_ID > review-receipt.json
python3 src/approval_plan.py verify --plan review-plan.json --receipt review-receipt.json
```

The plan groups eligible observations by exact project path. Explicit IDs select only those projects; repeat `--project` for several projects. A plan expires after one hour. A changed selected observation, reappearing path, relocation candidate, unavailable mount, changed config, unknown ID, or tampered digest is refused. Paths that are protected or too fresh are excluded. No approval enables apply. Keep JSON private, because it contains local paths.

Tiện ích chỉ lập và xác minh biên nhận xét duyệt, không xoá lịch sử. Mỗi ID đại diện một đường dẫn project chính xác; chọn rõ ID cần xét duyệt. Kế hoạch hết hạn sau một giờ và phải được lập lại nếu quan sát đã đổi, project xuất hiện lại, có khả năng di chuyển, hoặc NFS không sẵn sàng. Mã băm không phải chữ ký xác thực. Giữ JSON trong thư mục riêng tư. Giai đoạn thực thi dọn thật cần cơ chế xác thực, khóa vòng đời và nghiệm thu độc lập riêng.
