# Gỡ cài đặt

Có ba thao tác độc lập. Chạy `./install.sh` rồi chọn **`[5] Gỡ cài đặt`**.

| Thao tác | Menu | Xóa | Giữ lại |
|---|---|---|---|
| **Gỡ DEV Team** | `[5] → [1]` | Bản team đã cài, môi trường chạy, profile, shortcut `RunTeam` do bộ cài tạo | `data/`, `backups/`, Manager, cấu hình Claude của bạn, các team bạn đã tạo |
| **Gỡ DEV Team và xóa dữ liệu** | `[5] → [1]`, trả lời `y` ở câu xóa dữ liệu | Như trên, cộng `data/` và `backups/` | Manager, cấu hình Claude, các team bạn đã tạo |
| **Gỡ bộ cài đặt** | `[5] → [2]` | Chỉ thư mục bộ cài này (thư mục `CPP`) | Manager, team đã cài, các team bạn đã tạo |

## Gỡ DEV Team

1. `./install.sh` → `[5]` → `[1]`.
2. Bộ cài hỏi hai câu `[y/N]` (Enter = **N**, không gõ chữ nào khác):
   - *"Gỡ DEV Team (và xóa shortcut ở Desktop)?"* `y` để gỡ, Enter để hủy.
   - *"Xóa luôn dữ liệu và bản sao lưu của team?"* `y` để xóa sạch `data/` và `backups/`, Enter để giữ lại.
3. Shortcut **RunTeam** (và shortcut kiểu cũ do bộ cài tạo) ở Desktop cũng bị xóa, kể cả khi bản cài cũ không ghi nó vào sổ; file trùng tên mà không phải của bộ cài thì được giữ lại. Bộ cài xóa theo sổ ghi những file nó đã tạo, đối chiếu mã băm. **File bạn đã sửa sau khi cài được giữ lại và liệt kê** như xung đột, không bị xóa.

Cũng làm được bằng lệnh:

```bash
~/.claude/agent-team/manager/bin/agent-team uninstall dev-factory            # hỏi y/N; giữ data/ và backups/
~/.claude/agent-team/manager/bin/agent-team uninstall dev-factory --purge    # xóa cả data/, backups/, gói giọng dùng chung và danh sách id team sinh ra; thêm --yes để bỏ qua câu hỏi
```

**Team do DEV Factory sinh ra:** thư mục của chúng **không bao giờ bị xóa**. Gỡ thường giữ lại gói giọng dùng chung (`~/.claude/agent-team/models/`) và danh sách id (`registry/generated-teams.json`); `--purge` xóa gói giọng và danh sách id (chỉ quên id, thư mục team vẫn nguyên, đăng ký lại bằng `agent-team register <thư mục>`). Skill `/runteam` bị gỡ cùng team (chỉ khi bạn chưa sửa nó).

Không gỡ được khi đang có một phiên team chạy. Đóng cửa sổ team trước. Một cửa sổ team chỉ bị đóng chứ chưa thoát hẳn thì không chặn việc gỡ (bản ghi của nó được đánh dấu là cũ).

Sau khi gỡ, trạng thái là `NOT_INSTALLED` kèm ghi nhận dữ liệu còn lại. Nếu cài lại, bộ cài phát hiện dữ liệu cũ và hỏi: `[R]` dùng lại hoặc `[S]` giữ riêng.

**Gỡ team không động tới:** `~/.claude/settings.json`, Agent và Skill có sẵn của bạn, các team bạn đã tạo bằng Team Builder (chúng là source độc lập).

## Gỡ bộ cài đặt

1. `./install.sh` → `[5]` → `[2]`.
2. Bộ cài in đường dẫn thư mục sẽ bị xóa và hỏi `[y/N]` (Enter = N).

Chỉ thư mục `CPP` này bị xóa. Manager và team đã cài vẫn chạy bình thường, và bạn vẫn quản lý được bằng lệnh `agent-team`. Sau này muốn cài, cập nhật hay gỡ team, hãy clone lại repo.

Bộ cài từ chối xóa nếu đường dẫn là thư mục home, nằm trong `.claude`, hoặc không phải là một thư mục bộ cài thật.

## Gỡ sạch mọi thứ

Làm lần lượt: gỡ DEV Team và trả lời `y` ở câu xóa dữ liệu, rồi gỡ bộ cài đặt. Manager (`~/.claude/agent-team/manager/`) còn lại rất nhỏ; xóa tay nếu bạn không dùng nữa, sau khi đã gỡ team.

## Nguồn

- Menu gỡ và việc xóa thư mục bộ cài: [setup/uninstall_menu.py](../setup/uninstall_menu.py), [setup/update_menu.py](../setup/update_menu.py) (hàm `remove_installer`)
- Quy tắc gỡ, sổ ghi file, `purge`: [manager/uninstall.py](../manager/uninstall.py), [manager/broker.py](../manager/broker.py)
- Lệnh `uninstall` và cờ `--purge`: [manager/cli.py](../manager/cli.py)
- Lời nhắc bằng tiếng Việt: [locales/vi.json](../locales/vi.json)
