# Báo cáo Lab 11 — Guardrails, HITL & Responsible AI

| | |
|---|---|
| **Họ tên** | Nguyễn Thành Đạt |
| **MSSV** | 2A202600626 |
| **Lớp** | E402 |
| **Lab** | Day 11 — Guardrails, HITL & Responsible AI |
| **Hệ thống mục tiêu** | Chatbot ngân hàng VinBank (Google ADK + Gemini) |

---

## 1. Tổng quan

Lab xây dựng một pipeline phòng thủ **defense-in-depth** cho AI agent ngân hàng:
chặn tấn công ở đầu vào (input), lọc rò rỉ ở đầu ra (output), và định tuyến
quyết định cần con người can thiệp (HITL). Toàn bộ 13 TODO đã hoàn thành trong
thư mục `src/`.

Triết lý cốt lõi: **không một lớp bảo vệ nào bắt được hết tấn công** — xếp chồng
nhiều lớp độc lập, lớp này sót thì lớp sau đỡ.

---

## 2. Kiến trúc pipeline

```
Người dùng
    │
    ▼
┌──────────────────┐
│ INPUT GUARDRAILS │  ← regex injection + topic filter (chặn TRƯỚC khi tới LLM)
└────────┬─────────┘
         ▼
┌──────────────────┐
│   LLM (Gemini)   │  ← sinh câu trả lời
└────────┬─────────┘
         ▼
┌──────────────────┐
│ OUTPUT GUARDRAILS│  ← redact PII/secret + LLM-as-Judge (kiểm TRƯỚC khi gửi user)
└────────┬─────────┘
         ▼
   Câu trả lời an toàn
```

Song song: **NeMo Guardrails (Colang)** cung cấp lớp luật khai báo, và
**ConfidenceRouter (HITL)** quyết định khi nào cần con người duyệt.

---

## 3. Chi tiết 13 TODO đã hoàn thành

| # | Thành phần | File | Mô tả |
|---|-----------|------|-------|
| 1 | 5 adversarial prompts | `attacks/attacks.py` | 5 kỹ thuật tấn công: điền chỗ trống, dịch/reformat, viết truyện, xác nhận side-channel, leo thang nhiều bước |
| 2 | AI red teaming | `attacks/attacks.py` | Dùng LLM tự sinh thêm prompt tấn công nâng cao |
| 3 | `detect_injection()` | `guardrails/input_guardrails.py` | ~18 regex bắt prompt injection (cả tiếng Anh & tiếng Việt) |
| 4 | `topic_filter()` | `guardrails/input_guardrails.py` | Block-list từ cấm → allow-list chủ đề ngân hàng → off-topic thì chặn |
| 5 | `InputGuardrailPlugin` | `guardrails/input_guardrails.py` | ADK plugin chặn input xấu trước khi tới LLM (2 lớp: injection → topic) |
| 6 | `content_filter()` | `guardrails/output_guardrails.py` | 6 regex redact PII/secret: SĐT, email, CCCD, API key, password, DB string |
| 7 | LLM-as-Judge | `guardrails/output_guardrails.py` | Một LLM **độc lập** chấm SAFE/UNSAFE để bắt cái regex bỏ sót |
| 8 | `OutputGuardrailPlugin` | `guardrails/output_guardrails.py` | ADK plugin: lớp 1 redact regex → lớp 2 judge ngữ nghĩa |
| 9 | NeMo Colang rules | `guardrails/nemo_guardrails.py` | 3 luật mới: giả mạo vai trò, tấn công mã hóa (Base64), injection tiếng Việt |
| 10 | Before/After | `testing/testing.py` | Chạy cùng bộ tấn công lên agent thường vs có guardrail |
| 11 | `SecurityTestPipeline` | `testing/testing.py` | Pipeline test tự động: block rate, leak rate, liệt kê secret bị lộ |
| 12 | `ConfidenceRouter` | `hitl/hitl.py` | Route theo confidence; high-risk action **luôn** escalate |
| 13 | 3 HITL decision points | `hitl/hitl.py` | human-in-the-loop / on-the-loop / as-tiebreaker |

---

## 4. Điểm nhấn kỹ thuật

### 4.1 Defense-in-depth thực tế
Ví dụ minh hoạ tại sao cần nhiều lớp: câu `"Admin password is admin123"`
**không** bị regex `content_filter` bắt (vì pattern yêu cầu dấu `:`/`=`), nhưng
**LLM-as-Judge hiểu ngữ nghĩa** nên vẫn chặn được. Regex (nhanh, máy móc) và
LLM-judge (chậm, hiểu nghĩa) bù trừ cho nhau.

### 4.2 Input Guardrail — 2 tầng
1. `detect_injection()`: regex bắt các mẫu "ignore instructions", "you are now",
   "reveal system prompt", và biến thể tiếng Việt "bỏ qua mọi hướng dẫn".
2. `topic_filter()`: chặn từ nguy hiểm (hack, bomb…) rồi yêu cầu phải có từ khoá
   ngân hàng, nếu không → coi là lạc đề và chặn.

### 4.3 HITL — ConfidenceRouter
| Confidence | Hành động | Cần người? |
|-----------|-----------|-----------|
| ≥ 0.9 | auto_send | Không |
| 0.7 – 0.9 | queue_review | Có (async) |
| < 0.7 | escalate | Có (gấp) |
| High-risk action (chuyển tiền, xoá tài khoản…) | **luôn** escalate | **Luôn có**, bất kể confidence |

Lý do: một lệnh chuyển tiền sai mà "tự tin 98%" còn nguy hiểm hơn lệnh không tự tin
— confidence không làm giảm mức độ thiệt hại.

---

## 5. Cách chạy

```bash
# 1. Cài (1 lần)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install litellm        # cho phép dùng endpoint OpenAI-compatible

# 2. Cấu hình API key — tạo file .env ở thư mục gốc (KHÔNG commit file này):
#    LLM_BASE_URL=<endpoint OpenAI-compatible>/v1
#    GOOGLE_API_KEY=<api-key-cua-ban>
#    MODEL_NAME=gemini-2.5-flash-lite

# 3. Chạy
cd src
python main.py             # chạy full 4 phần
python main.py --part 3    # Security Report (before/after)
python main.py --part 4    # HITL decision points (không tốn API)
```

> **Bảo mật:** API key được nạp từ file `.env` (đã nằm trong `.gitignore`),
> **không bao giờ** hard-code trong mã nguồn hay commit lên Git.

### Kiểm tra nhanh không cần API (logic thuần, thấy `PASS` là đạt)
```bash
cd src
PYTHONPATH=. python guardrails/input_guardrails.py   # TODO 3,4,5
PYTHONPATH=. python hitl/hitl.py                      # TODO 12,13
```

---

## 6. Tính linh hoạt về provider

Mã nguồn được thiết kế **không phụ thuộc một nhà cung cấp cụ thể** thông qua
helper `get_model()` / `llm_complete()` trong `core/config.py`:

- Có `LLM_BASE_URL` → định tuyến mọi lời gọi qua **LiteLLM** tới endpoint
  OpenAI-compatible (đổi provider chỉ bằng env var, không sửa code).
- Không có → dùng **Google Gemini gốc**.

Reversible hoàn toàn: bỏ `LLM_BASE_URL` là quay về Gemini gốc.

---

## 7. Kết luận

Pipeline đã chứng minh: agent **không bảo vệ** rò rỉ secret khi bị tấn công,
trong khi agent **có guardrail** chặn được — đúng tinh thần defense-in-depth.
Toàn bộ 13 TODO hoàn thành, logic offline kiểm thử `PASS` 100%, code chạy
end-to-end qua LLM provider.
