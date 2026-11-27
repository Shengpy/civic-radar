# 📡 Civic Radar

**Radar theo dõi vấn đề bạn quan tâm.** Civic Radar quét tin tức, chính sách và dữ liệu công khai liên quan đến **lạm quyền**, **minh bạch** và **cơ hội phát triển**. Nó tóm tắt từng tin, chấm điểm và chọn ra những vấn đề **đáng lên tiếng** hoặc **đáng làm thành dự án**. Nhờ vậy nội dung của bạn có chiều sâu và nhất quán quanh một chủ đề.

Mỗi sáng, một bản tin Markdown được tạo trong [`reports/`](reports/). Bản mới nhất luôn nằm ở [`reports/latest.md`](reports/latest.md).

## Cách hoạt động

```
Nguồn RSS / Google News ──► Lọc trùng & tin cũ ──► Lọc từ khóa theo chủ đề ──► Claude phân tích ──► Bản tin + lịch sử
   (sources.yaml)                                     (topics.yaml)            (tóm tắt, chấm điểm,     (reports/, data/)
                                                                                kết luận, góc nội dung)
```

1. **Thu thập**: đọc các feed trong `sources.yaml`. Nguồn hỏng sẽ bị bỏ qua và ghi vào cuối bản tin.
2. **Lọc sơ bộ**: so khớp từ khóa của từng chủ đề trong `topics.yaml`, khớp được cả khi viết không dấu. Bước này chạy rẻ và nhanh, chỉ những tin liên quan nhất (mặc định tối đa 40 tin) mới được gửi tiếp.
3. **Phân tích bằng Claude**: mỗi tin được chấm theo ba tiêu chí, mỗi tiêu chí 1-5 điểm:
   - **Lợi ích công**: ảnh hưởng tới bao nhiêu người, bao nhiêu tiền, quyền cơ bản nào.
   - **Dữ kiện**: có văn bản chính thức hay kết luận thanh tra không, hay chỉ là một nguồn.
   - **Khả năng hành động**: bạn có thể làm gì cụ thể với tin này.

   Sau đó tin được xếp vào một trong bốn kết luận: 📣 **Đáng lên tiếng**, 🛠️ **Đáng làm dự án**, 👀 **Theo dõi tiếp** hoặc **Bỏ qua**. Kèm theo là góc nội dung, ý tưởng dự án và các câu hỏi cần kiểm chứng.
4. **Nhất quán theo thời gian**: lịch sử được lưu trong `data/history.jsonl`. Bảng "Xu hướng chủ đề (30 ngày)" cho thấy chủ đề nào đang nóng và chủ đề nào có nhiều việc đáng làm.

## Bắt đầu nhanh

```bash
pip install -e ".[dev]"
```

Thử với dữ liệu mẫu, không cần mạng và không cần khóa API:

```bash
python -m civic_radar run --no-llm --dry-run --from-file tests/fixtures/sample.rss
```

Chạy thật với Claude:

```bash
export ANTHROPIC_API_KEY=...
```

```bash
python -m civic_radar run
```

Nếu không có `ANTHROPIC_API_KEY`, Radar vẫn chạy ở chế độ **heuristic**: chỉ chấm điểm theo từ khóa, không có tóm tắt hay góc nội dung.

### Tùy chọn

| Tham số | Ý nghĩa |
|---|---|
| `--since-days N` | Chỉ lấy tin trong N ngày gần nhất (mặc định 2) |
| `--max-items N` | Số tin tối đa gửi cho Claude mỗi lượt, dùng để kiểm soát chi phí (mặc định 40) |
| `--min-relevance X` | Ngưỡng điểm từ khóa để tin được giữ lại (mặc định 1.0) |
| `--no-llm` | Không gọi Claude |
| `--include-seen` | Phân tích lại cả tin đã xử lý ở lượt trước |
| `--from-file F` | Đọc RSS từ file thay vì mạng (có thể lặp lại) |
| `--dry-run` | In bản tin ra màn hình, không ghi file |

Biến môi trường:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `CIVIC_RADAR_MODEL` | `claude-opus-5-5` | Model Claude dùng để phân tích |
| `CIVIC_RADAR_EFFORT` | `medium` | Mức suy nghĩ: `low`, `medium`, `high`. Cao hơn thì kỹ hơn nhưng tốn hơn |

## Tùy chỉnh cho chủ đề của bạn

- **`topics.yaml`**: các chủ đề, từ khóa và trọng số. Phần `profile` mô tả bạn là ai, khán giả của bạn là ai và bạn làm định dạng nội dung gì. Claude dựa vào phần này để gợi ý góc tiếp cận phù hợp, nên hãy viết thật cụ thể.
- **`sources.yaml`**: thêm báo, cổng thông tin hoặc feed bất kỳ. Dùng `type: google_news` kèm `query` để theo dõi một từ khóa trên Google News.

> Các URL RSS trong `sources.yaml` là gợi ý ban đầu và chưa được kiểm tra trực tiếp. Sau lượt chạy đầu tiên, hãy xem mục "Nguồn lỗi" ở cuối bản tin rồi sửa hoặc tắt (`enabled: false`) các nguồn không hoạt động.

## Chạy tự động trên GitHub Actions

Workflow [`radar.yml`](.github/workflows/radar.yml) chạy lúc **06:17 sáng giờ Việt Nam** mỗi ngày. Nó commit bản tin vào `reports/` và lịch sử vào `data/`.

1. Vào **Settings → Secrets and variables → Actions → New repository secret**.
2. Tạo secret tên `ANTHROPIC_API_KEY` chứa khóa API Claude của bạn.
3. Vào tab **Actions → Radar hằng ngày → Run workflow** để chạy thử ngay.

Chưa có khóa thì workflow vẫn chạy được ở chế độ heuristic.

> ⚠️ Repo đang **public**, nên bản tin và lịch sử trong `reports/` và `data/` ai cũng đọc được. Nếu muốn giữ riêng, hãy chuyển repo sang private.

## Chi phí

Mỗi lượt chạy gửi tối đa `--max-items` tin cho Claude, chia thành các lô 12 tin. Với mặc định 40 tin, mỗi ngày tốn khoảng 4 request. Muốn giảm chi phí thì hạ `--max-items`, đặt `CIVIC_RADAR_EFFORT=low`, hoặc dùng model rẻ hơn qua `CIVIC_RADAR_MODEL`.

Nếu bộ lọc an toàn của Claude từ chối một lô tin (điều có thể xảy ra với tin về tội phạm), API sẽ tự chạy lại lô đó trên model dự phòng (`fallbacks: "default"`). Lô nào vẫn lỗi sẽ được chấm bằng heuristic để không mất tin.

## Nguyên tắc biên tập

Claude được hướng dẫn:
- Chỉ dựa trên nội dung nguồn tin, không bịa chi tiết.
- Phân biệt **cáo buộc / điều tra / khởi tố** với **kết luận / bản án**, không quy kết cá nhân.
- Ưu tiên vấn đề mang tính hệ thống hơn vụ việc giật gân.

Tóm tắt do máy tạo vẫn có thể sai. **Luôn đọc nguồn gốc trước khi đăng.**

## Cấu trúc

```
civic_radar/
  config.py     đọc sources.yaml, topics.yaml
  fetch.py      tải và chuẩn hóa RSS, lọc trùng
  prefilter.py  lọc theo từ khóa (hỗ trợ không dấu)
  analyze.py    phân tích bằng Claude (structured output) + heuristic dự phòng
  store.py      lưu tin đã xem, lịch sử, xu hướng chủ đề
  report.py     xuất bản tin Markdown
  cli.py        dòng lệnh
tests/          kiểm thử với feed mẫu và client Claude giả lập
```

## Phát triển

```bash
pytest -q
```

## Hướng mở rộng

- Thêm nguồn dữ liệu có cấu trúc: cổng đấu thầu quốc gia, kết luận thanh tra, cơ sở dữ liệu văn bản pháp luật.
- Gửi bản tin qua email, Telegram hoặc Slack.
- Gom các tin về cùng một vụ việc thành "hồ sơ theo dõi" kéo dài nhiều tuần.
