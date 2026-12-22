# R06 — Requirement Matrix, Environment Report, Gaps

Nguồn: `AGENT_TEAM_SETUP_PROJECT_R06.md` (1172 dòng, đã đọc toàn bộ) + `CLAUDE_IMPLEMENTATION_INSTRUCTIONS_R06.txt`.
Ngày: 2026-12-11. Cập nhật theo commit `f5c96da`: code đã có; test logic chạy trên Windows (log trong `docs/evidence/`); mọi thứ cần macOS/sandbox/runtime vẫn BLOCKED hoặc NOT_RUN.

## 1. Môi trường thực tế (evidence)

| Mục | Kết quả | Hệ quả |
|---|---|---|
| OS | Windows 11 Home 10.0.26300, shell MSYS/Git Bash | Spec: MVP **chỉ macOS**; Linux/Windows/WSL chỉ công bố sau nghiệm thu (Mục 3) |
| Claude Code | 2.1.345, đăng nhập claude.ai (team plan), không đặt `CLAUDE_CONFIG_DIR` | Auth OK; cờ Agent Teams (`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`) rỗng ở môi trường người dùng; Manager đặt `=1` chỉ cho phiên Factory (profile settings + launch env), không sửa `~/.claude/settings.json` |
| Python | **Không có** (chỉ alias Microsoft Store), không có `py` | Không chạy được Setup/Manager/validator/test |
| Node | **Không có** | Không build được web-app React/TS |
| Git | 2.56.1 | OK |
| WSL | Lỗi `REGDB_E_CLASSNOTREG` (chưa cài/hỏng) | Không có môi trường Linux để thay macOS |
| Quyền | Không phải Administrator | Đúng yêu cầu (không sudo/admin) |
| Disk D: | ~33 GB trống | Đủ cho PoC |
| Repo | `D:\Project\CCP` không phải git repo, chỉ có file spec | Cần `git init` (cần user duyệt nếu muốn) |

## 2. Blocker / NEED_CONFIRM phát hiện ở P0 (chưa chạy PoC)

| ID | Vấn đề | Trạng thái |
|---|---|---|
| B-01 | Máy dev là Windows, spec nhắm macOS (`.command`, `.icns`, Keychain, Gatekeeper, `/Users/<user>`). Mọi acceptance test cần macOS (SET-*, SEC-*, DEL-*, BOOT-03) **không thể PASS trên máy này** | BLOCKED — cần người dùng quyết định |
| B-02 | Sandbox OS-level deny-by-default (điều kiện SEC-01..10, DEL-05) chưa xác lập được trên Windows native; chưa kiểm chứng với tài liệu chính thức cho Claude Code 2.1.345 | NEED_CONFIRM (đối chiếu S4/S5), mặc định BLOCKED cho strict mode |
| B-03 | Native Agent Teams cần interactive CLI, cờ experimental, tốn quota; không thể tự động hóa hoàn toàn từ phiên này; ACL Leader/member (LEAD-PERM-02) chưa chứng minh | NOT_RUN — PoC phải chạy tương tác bởi/với người dùng |
| B-04 | Python/Node chưa cài. Cài runtime mới ngoài preview cần người dùng xác nhận (nguyên tắc 10) | Chờ duyệt |
| B-05 | Engine Voice EN/JA chưa chốt; VieNeu-TTS chưa kiểm chứng trên máy | NEED_CONFIRM, chặn READY cho locale tương ứng |
| B-06 | Trust root/khóa ký, URL repo/release, danh sách MCP thật, license nội dung seed chưa quyết (Mục 24.3) | NEED_CONFIRM |
| B-07 | Git `team/dev-factory` + `main` cần repo; chưa có remote. Push/publish cấm khi chưa duyệt | Chờ duyệt |

## 3. Mâu thuẫn trong tài liệu (ưu tiên Mục 5 và 23 theo chỉ thị)

| # | Mâu thuẫn | Cách giải quyết đề xuất |
|---|---|---|
| C-1 | Registry `scope=public` (Mục 11.1, 20) vs manifest `"scope": "user"` (Mục 23.4) | Giữ manifest `scope:"user"` (nguồn), registry map nội bộ `public:dev-factory`; ghi rõ trong schema. Cần user xác nhận |
| C-2 | Mục 9.1 liệt kê `setup/`, `catalog/`, `locales/{vi,en,ja}/` (thư mục) vs Mục 23.1 `locales/{vi,en,ja}.json` (file) | Theo Mục 23.1 (file JSON) |
| C-3 | Mục 11.2 Manager không có `.venv`; Mục 23.3 có `manager/.venv/` | Theo Mục 23.3 |
| C-4 | Mục 9.1 team branch có `runtime/locks/`; 23.2 có `runtime/{requirements.lock,package-lock.json}` | Theo Mục 23.2; locks thật là 2 file này |
| C-5 | Mục 1 bảng "Menu Setup: Scope USER/GLOBAL (registry value: public)" — dễ gây hiểu nhầm với "không hỏi Public/Private" | Chỉ hiển thị, không là lựa chọn |
| C-6 | Mục 5/16: tên teammate hiển thị (Research & Agent Designer…) vs ID (research-agent…) | Dùng ID ở Mục 23.4 |
| C-7 | Mục 16.0 cho Leader dùng Git đầy đủ; nguyên tắc 10 cấm push/merge/publish khi chưa duyệt | Không mâu thuẫn: Git local OK, push/merge/publish cần user |

Chưa sửa tài liệu gốc; chờ user xác nhận C-1 trước khi sửa.

## 4. Ma trận Requirement → Code → Test → Trạng thái

PASSED(logic) = test chạy được trên Windows và đạt, **không** chứng minh enforcement ở mức OS · BLOCKED = không thể trên môi trường hiện tại · NOT_RUN = chưa chạy · NEED_CONFIRM = chờ người dùng.

| Req | Code | Test | Trạng thái |
|---|---|---|---|
| Native team spawn/ACL/auth PoC | chưa có `poc/` | LEAD-03, ACL-01/04, UI-02 | BLOCKED (B-01..03) |
| Sandbox deny-by-default | `strict_isolation` check luôn BLOCKED; `manager/security.py` (path policy) | SEC-01..10 OS-level | BLOCKED (B-02). Mức hook: SEC-01..06,08,10 PASSED(logic) |
| 1 Lead + 7 teammate, không có agent leader | `team/dev-factory/*`, `manager/bundle.py`, `validate_team.py` | FAC-01, LEAD-01/02 | PASSED(logic) |
| 11 Skill nền tảng | `.claude/agents`, `.claude/skills` | FAC-05 (tests/agents), cases.json | PASSED(static); chạy Skill NOT_RUN |
| install.sh (menu, thay setup.sh), không root | `install.sh`, `install.ps1`, `setup/` | SET-04, BOOT-01 (E2E temp HOME) | PASSED(logic, Windows+Git Bash, ubuntu CI) |
| Bundle digest/chữ ký | `packaging/*`, `bundle.lock.json` | SET-01/02/03 | digest PASSED; chữ ký BLOCKED (chưa có trust root) |
| Manager, registry, ledger, journal | `manager/*`, `schemas/*` | SET-05..14, HOME-01..04, SEC-07 | PASSED(logic) |
| Profile compiler + hook settings | `manager/install.py` | ACL-03 | inventory + settings.json PASSED(logic); `mapping_verified:false` → runtime BLOCKED |
| Voice | `voice/README.md` (spec) | SET-08, UI-01 | vi/en: engine chosen (VieNeu-TTS), model + licence chưa xác minh, chưa tải; ja: hoãn |
| Web monitor | `team/dev-factory/web/` (stdlib, loopback, token) | `test_web_server.py` | PASSED(logic). React/TS + 3D chưa làm (cần Node) |
| Authoring pipeline | `workflows/*`, `scripts/generate_team.py`, `validate_team.py` | FAC-02..11 (tools) | PASSED(logic); vận hành thật NOT_RUN |
| Sơ đồ deterministic | `scripts/generate_diagrams.py` | GIT-01 | PASSED |
| Delete broker P0/P1/P2 | `manager/broker.py` | DEL-01..10, LEAD-PERM-06 | PASSED(logic); enforcement chống bypass BLOCKED |
| Leader permission policy | `.claude/skills/run-team`, `.claude/team.settings.json`, hooks | LEAD-PERM-01..08 | hook mức PASSED(logic); 01..05,08 NOT_RUN/BLOCKED |
| Update/Repair/Rollback/Uninstall | `manager/{update,repair,rollback,uninstall}.py` | UPD, LIFE, UN | PASSED(logic) |
| CI | `.github/workflows/ci.yml` | GIT-02..04 | ubuntu PASSED (tự động); macOS chạy tay qua workflow_dispatch, chưa có lần chạy nào thành công |
| QA/release matrix | `tests/`, `docs/SECURITY.md` | toàn bộ | một phần; không có READY |

## 5. Những gì có thể làm ngay không phụ thuộc blocker

1. Seed Factory (P1): `CLAUDE.md`, `.claude/skills/run-team/SKILL.md`, `manifest.json`, 7 `.claude/agents/*.md`, 11 SKILL.md có nội dung, workflows, standards — là văn bản/JSON, viết được trên Windows.
2. Schema JSON (`manifest`, `bundle`, `registry`) và validator logic (từ chối `agents/leader`, đếm 7 agent, path traversal/symlink).
3. Code Manager/Setup/broker xóa viết bằng Python thuần + bash, **nhưng chỉ chạy test được khi có Python** (B-04) và test hệ thống thật cần macOS (B-01).

## 6. Quyết định cần người dùng

1. Nền tảng phát triển/nghiệm thu: Mac thật, máy Mac từ xa, hay chấp nhận viết code trên Windows và gắn BLOCKED cho mọi test macOS.
2. Cho phép cài Python 3.x (và Node LTS nếu làm web-app) trên máy này.
3. Cho phép `git init` tại `D:\Project\CCP` (local, không push).
4. Xác nhận C-1 (scope `user` vs `public`).
5. Có chạy PoC Native Agent Teams tương tác (bật cờ experimental, tốn quota) hay không.
