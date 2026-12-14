# Gỡ cài đặt

Có ba thao tác độc lập. Chạy `./install.sh` rồi chọn **`[5] Gỡ cài đặt`**.

| Thao tác | Menu | Xóa | Giữ lại |
|---|---|---|---|
| **Gỡ DEV Team** | `[5] → [1]` | Bản team đã cài, môi trường chạy, profile, shortcut `RunTeam` do bộ cài tạo | `data/`, `backups/`, Manager, cấu hình Claude của bạn, các team bạn đã tạo |
| **Gỡ DEV Team và xóa dữ liệu** | `[5] → [1]`, gõ `purge` | Như trên, cộng `data/` và `backups/` | Manager, cấu hình Claude, các team bạn đã tạo |
| **Gỡ bộ cài đặt** | `[5] → [2]` | Chỉ thư mục bộ cài này (thư mục `CPP`) | Manager, team đã cài, các team bạn đã tạo |

## Gỡ DEV Team

1. `./install.sh` → `[5]` → `[1]`.
2. Bộ cài hiện bản xem trước những gì sẽ bị xóa và hỏi: *"Gõ 'purge' để XÓA luôn data/backup của Factory (Enter để giữ lại)"*.
   - Bấm **Enter** để giữ `data/` và `backups/` (khuyên dùng).
   - Gõ **`purge`** để xóa luôn cả hai.
3. Bộ cài xóa theo sổ ghi những file nó đã tạo, đối chiếu mã băm. **File bạn đã sửa sau khi cài được giữ lại và liệt kê** như xung đột, không bị xóa.

Cũng làm được bằng lệnh:

```bash
~/.claude/agent-team/manager/bin/agent-team uninstall dev-factory            # giữ data/ và backups/
~/.claude/agent-team/manager/bin/agent-team uninstall dev-factory --purge    # xóa cả data/ và backups/
```

Không gỡ được khi đang có một phiên team chạy. Đóng cửa sổ team trước. Một cửa sổ team chỉ bị đóng chứ chưa thoát hẳn thì không chặn việc gỡ (bản ghi của nó được đánh dấu là cũ).

Sau khi gỡ, trạng thái là `NOT_INSTALLED` kèm ghi nhận dữ liệu còn lại. Nếu cài lại, bộ cài phát hiện dữ liệu cũ và hỏi: `[R]` dùng lại hoặc `[S]` giữ riêng.

**Gỡ team không động tới:** `~/.claude/settings.json`, Agent và Skill có sẵn của bạn, các team bạn đã tạo bằng Team Builder (chúng là source độc lập).

## Gỡ bộ cài đặt

1. `./install.sh` → `[5]` → `[2]`.
2. Bộ cài in đường dẫn thư mục sẽ bị xóa và yêu cầu gõ **`remove-setup`**.

Chỉ thư mục `CPP` này bị xóa. Manager và team đã cài vẫn chạy bình thường, và bạn vẫn quản lý được bằng lệnh `agent-team`. Sau này muốn cài, cập nhật hay gỡ team, hãy clone lại repo.

Bộ cài từ chối xóa nếu đường dẫn là thư mục home, nằm trong `.claude`, hoặc không phải là một thư mục bộ cài thật.

## Gỡ sạch mọi thứ

Làm lần lượt: gỡ DEV Team với `purge`, rồi gỡ bộ cài đặt. Manager (`~/.claude/agent-team/manager/`) còn lại rất nhỏ; xóa tay nếu bạn không dùng nữa, sau khi đã gỡ team.

## Nguồn

- Menu gỡ và việc xóa thư mục bộ cài: [setup/uninstall_menu.py](../setup/uninstall_menu.py), [setup/update_menu.py](../setup/update_menu.py) (hàm `remove_installer`)
- Quy tắc gỡ, sổ ghi file, `purge`: [manager/uninstall.py](../manager/uninstall.py), [manager/broker.py](../manager/broker.py)
- Lệnh `uninstall` và cờ `--purge`: [manager/cli.py](../manager/cli.py)
- Lời nhắc bằng tiếng Việt: [locales/vi.json](../locales/vi.json)
