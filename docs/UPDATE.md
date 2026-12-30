# Cập nhật, sửa chữa, quay lại bản trước

Có hai thứ có thể cập nhật, độc lập với nhau:

| Thứ cần cập nhật | Là gì | Menu |
|---|---|---|
| **DEV Team** | Nội dung team (Lead, teammate, Skill, trang web) | `[3] → [1]` |
| **Bộ cài đặt (Manager)** | Công cụ `agent-team` cài lâu dài trên máy | `[3] → [2]` |

## Cập nhật DEV Team

1. Lấy bản mới của bộ cài:
   ```bash
   cd CPP
   git pull
   ```
2. Chạy `./install.sh`, chọn **`[3] Cập nhật`** rồi **`[1] Cập nhật DEV Team`**.

Cập nhật không hỏi thêm. Bên trong, bộ cài:

- xác minh gói mới, hiện danh sách file thêm / xóa / đổi;
- dựng bản mới **cạnh** bản cũ rồi chạy kiểm tra. Chỉ khi kết quả không tệ hơn bản hiện tại thì mới chuyển sang bản mới; nếu không, mọi thứ vừa tạo bị hoàn lại và bản cũ vẫn là bản đang dùng;
- **không ghi đè `data/`**; cấu hình trong `data/config` được sao ra `backups/` trước;
- từ chối khi đang có một phiên team chạy, và từ chối **hạ cấp** về số phiên bản thấp hơn;
- trước khi cập nhật, bộ cài tự làm mới Manager theo bản trong thư mục này, để Manager cũ không chạy logic cũ.

**Về số phiên bản:** số được tăng mỗi khi phát hành bản mới (từ `1.1.0`), để thông báo cập nhật cho thấy bản đang cài và bản mới. Một gói cùng số phiên bản nhưng khác nội dung vẫn được áp dụng. Gói giống hệt thì bộ cài báo "đã mới nhất". File bạn tự sửa được giữ lại và liệt kê.

Cập nhật xong, **đóng cửa sổ team đang chạy và mở lại** để dùng bản mới. Trang web chỉ cần tải lại (Cmd+R).

## Cập nhật bộ cài đặt (Manager)

Chọn `[3] → [2]`. Bộ cài làm mới Manager đã cài (`~/.claude/agent-team/manager/`) theo bản trong thư mục này. Team không bị động tới. File Manager bạn đã sửa tay được giữ lại và báo tên.

Nếu sau khi cập nhật, lệnh `agent-team` vẫn báo lỗi kiểu `unrecognized arguments`, xem [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Sửa chữa

Chọn **`[4] Sửa chữa / Tiếp tục`** khi team thiếu file hoặc một lần cài bị dừng giữa chừng.

- Khôi phục các file **bị thiếu** theo đúng bản đã ghim, dựng lại môi trường chạy và profile.
- File có nội dung khác bản gốc được báo là **xung đột** và giữ nguyên.
- Một khóa bị kẹt chỉ được xóa khi bạn xác nhận rõ ràng.

## Quay lại bản trước

```bash
~/.claude/agent-team/manager/bin/agent-team rollback dev-factory
```

Lệnh hiện bản xem trước rồi chuyển về bản trước còn được giữ. Dữ liệu không bị động tới.

## Các lệnh Manager hay dùng

```bash
M=~/.claude/agent-team/manager/bin/agent-team
$M status dev-factory       # xem phiên bản và trạng thái đang cài
$M update dev-factory --bundle bundles/dev-factory --lock bundle.lock.json
$M repair dev-factory --bundle bundles/dev-factory --lock bundle.lock.json
$M rollback dev-factory
```

Không có `git pull` bên trong thư mục cài và không có cập nhật từ `HEAD`: bản cài chỉ đổi khi bạn chạy lệnh cập nhật với một gói đã được xác minh.

## Nguồn

- Luồng menu cập nhật và sửa chữa, việc làm mới Manager: [setup/update_menu.py](../setup/update_menu.py), [setup/main.py](../setup/main.py)
- Quy tắc cập nhật (không hạ cấp, bản mới dựng cạnh bản cũ, giữ `data/`): [manager/update.py](../manager/update.py), [manager/repair.py](../manager/repair.py), [manager/rollback.py](../manager/rollback.py)
- Lệnh và tham số: [manager/cli.py](../manager/cli.py)
- Quy ước về số phiên bản: [team/dev-factory/CHANGELOG.md](../team/dev-factory/CHANGELOG.md), [docs/ARCHITECTURE.md](ARCHITECTURE.md) (mục "Version number")
