# VERITAS-RAG — Seminar

VERITAS-RAG là prototype hỏi đáp pháp luật Việt Nam, tập trung vào pipeline dữ liệu Medallion có kiểm tra bằng executable data contracts và truy xuất theo thời điểm pháp lý. Tài liệu này mô tả phần đang có trong code seminar.

## Phạm vi hiện tại

- Pipeline xử lý PDF từ `data/incoming` qua Bronze, Silver và Gold.
- Metadata văn bản, trang PDF, bảng và cấu trúc Điều/Khoản/Điểm được trích xuất để tạo các chunk có provenance.
- Contract được đánh giá tại bốn checkpoint: pre-parse, Bronze, Silver và Gold.
- Benchmark so sánh BM25, Naive Dense RAG và VERITAS trên cùng Gold corpus, dùng chung generator và bộ đánh giá.
- Contract evaluation chạy trên PDF kiểm thử có manifest hoặc chấm một file kết quả JSON có sẵn.

## Kiến trúc seminar

```text
PDF đầu vào
  ↓
PDF parser + trích xuất metadata / provisions
  ↓
Pre-parse contract
  ↓
Ghi Bronze → Bronze contract checkpoint
  ↓
Ghi Silver pages / provisions → Silver contract checkpoint
  ↓
Chunk builder đọc dữ liệu Silver
  ↓
Gold contract checkpoint → ghi Gold chunks
  ↓
BM25 ─────────────┐
Naive Dense ──────┼→ Generator dùng chung (Groq) → Benchmark metrics
VERITAS temporal ─┘
```

Parser trích xuất metadata trước khi pre-parse contract được gọi. Bronze và Silver được ghi trước checkpoint tương ứng. Nếu checkpoint thất bại, pipeline dừng promote xuống tầng tiếp theo; dữ liệu đã ghi ở tầng hiện tại vẫn còn. Gold chỉ được ghi sau khi qua Gold checkpoint. Silver checkpoint đánh giá nội dung và dữ liệu parser trả về, không đọc lại dữ liệu đã persist để kiểm chứng round-trip.

Mỗi logical document trong luồng materialize benchmark hiện dùng một physical PDF. `doc_version_hash` là SHA-256 của file PDF đó. Parser có API multi-part, nhưng pipeline benchmark chưa materialize tài liệu nhiều part.

## Thành phần

| Thành phần | Implementation |
|---|---|
| Parser | Docling hoặc PyMuPDF, chọn qua cấu hình |
| Lakehouse | DuckDB và Parquet |
| Contract | Schema/provenance, temporal và quality checks |
| BM25 baseline | BM25 lexical ranker trong project, không temporal filtering |
| Naive Dense baseline | BGE-M3 + FAISS, không temporal filtering |
| VERITAS | Lọc ứng viên theo thời gian, sau đó xếp hạng BM25 lexical |
| Generator và faithfulness judge | Groq API, model cấu hình trong YAML |

## Temporal retrieval

VERITAS phân biệt thời điểm văn bản được ban hành và thời điểm quy định có hiệu lực:

- `date_basis: "issued"`: chỉ xét văn bản đã ban hành tại `t_event`.
- `date_basis: "effective"`: ưu tiên các provision có hiệu lực trong khoảng nửa mở `[effective_from, effective_to)`; với câu hỏi cần giải thích thời điểm chuyển tiếp/trạng thái, retriever có thể thêm tối đa một provision đã ban hành nhưng chưa có hiệu lực làm bằng chứng trạng thái.
- `date_basis: "status"`: lấy văn bản đã ban hành để trả lời trạng thái hiệu lực tại `t_event`.

Benchmark có thể gán `date_basis` ở từng sample. Nếu không trích được ngày từ câu hỏi thì cần có `t_event`. Retriever hỗ trợ override ngày hiệu lực ở cấp provision. Supersession chỉ áp dụng khi có rule cấu hình rõ văn bản/provision bị tác động và ngày kết thúc hiệu lực.

BM25 và Naive Dense nhận `t_event` qua interface chung nhưng bỏ qua tham số này, không lọc theo thời gian.

## Cài đặt và cấu hình

```powershell
pip install -r requirements.txt
```

Đặt `GROQ_API_KEY` trong môi trường hoặc file `.env`. Các đường dẫn dữ liệu, model, `top_k`, tham số BM25 và judge được đọc từ `config/config.yaml`. Naive Dense cần tải được model embedding đã cấu hình (`models.embedding_model`) hoặc có model trong cache cục bộ.

## Chuẩn bị dữ liệu benchmark

`python -m run.prepare_gold_dataset` xử lý các PDF trong `data/incoming`, materialize Bronze/Silver/Gold, rồi tạo benchmark skeleton tại `benchmark.output_path`.

```powershell
python -m run.prepare_gold_dataset
```

Nguồn câu hỏi được đọc từ `benchmark.questions_path` (mặc định `data/benchmark/questions.json`). File nguồn này chưa có trong workspace hiện tại; cần đặt file câu hỏi vào đúng đường dẫn trước khi chạy bước prepare. Lưu ý: script materialize và export dữ liệu lakehouse trước khi đọc nguồn câu hỏi để tạo skeleton. Nếu file câu hỏi thiếu hoặc không hợp lệ, lệnh có thể thất bại ở bước cuối sau khi Bronze/Silver/Gold đã được ghi. Bộ evaluation hiện có ở `data/benchmark/vn_legal_temporal_eval.json` là đầu vào mặc định của benchmark. Sau khi chuẩn bị skeleton, điền các nhãn gold cần thiết.

Mỗi sample có thể có dạng:

```json
{
  "id": "q001",
  "query": "...",
  "t_event": "YYYY-MM-DD",
  "date_basis": "effective",
  "gold_doc_ids": ["168/2024/NĐ-CP"],
  "gold_provisions": [
    {
      "logical_doc_id": "168/2024/NĐ-CP",
      "provision_path": "50.1.a",
      "level": "point"
    }
  ],
  "gold_chunk_ids": [],
  "gold_answer": "...",
  "gold_citation_doc_ids": ["168/2024/NĐ-CP"],
  "temporal_labels": [
    {
      "logical_doc_id": "168/2024/NĐ-CP",
      "provision_path": "50.1.a",
      "is_in_force": true,
      "source_reference": "Căn cứ pháp lý dùng để xác minh tại t_event"
    }
  ]
}
```

`gold_provisions` cần `logical_doc_id` và ít nhất một trong `provision_id` hoặc `provision_path`. Recall@K hiện đối chiếu provision trong top-K với `gold_provisions`; `gold_chunk_ids` không được dùng làm fallback. Temporal Validity Precision chấm các provision retrieve cho sample `effective` dựa trên nhãn `temporal_labels.is_in_force`; cần gán nhãn và dẫn căn cứ pháp lý độc lập với metadata Gold.

## Chạy benchmark

```powershell
python -m run.run_benchmark --model bm25 --resume
python -m run.run_benchmark --model naive --resume
python -m run.run_benchmark --model veritas --resume
```

Có thể truyền `--dataset`, `--gold`, `--top_k` hoặc `--output` để ghi đè cấu hình. `--resume` tái sử dụng câu trả lời/judgment tương thích trong `results/cache`; mẫu không có cache hợp lệ vẫn gọi generator hoặc judge.

Các metric summary hiện gồm Recall@K, Temporal Validity Precision (labeled), Invalid Citation Rate và faithfulness do LLM judge chấm. Recall, Temporal Validity Precision và faithfulness được macro-average theo sample; Invalid Citation Rate gộp số citation ID sai trên tổng citation opportunities. Faithfulness đánh giá mức claim có bằng chứng trong context, không phải xác suất câu trả lời đúng. Benchmark lưu `latency_ms` của generator theo sample nhưng chưa tổng hợp p50/p95 hay latency end-to-end. Provision Precision@K và Citation Coverage hiện chưa được tính.

## Contract evaluation

Chạy trên PDF kiểm thử trong `data/contract` và manifest `data/contract/expected_results.json`:

```powershell
python -m run.run_contract_eval
```

Hoặc chỉ định parser/PDF directory, bật ghi quarantine hoặc chấm một file kết quả JSON đã có:

```powershell
python -m run.run_contract_eval --pdf-dir data/contract --parser pymupdf
python -m run.run_contract_eval --write-quarantine
python -m run.run_contract_eval --input results/contract/mutation_results.json
```

Chế độ PDF chạy contract checkpoints và so sánh với manifest. Báo cáo có Contract Detection Rate, rule-hit rates, kết quả theo mutation type/layer/severity/variant, false-positive rate, confusion matrix, checkpoint distribution và thời gian contract. Script không tự sinh PDF mutation; các PDF kiểm thử và kỳ vọng được cung cấp sẵn. Mặc định không ghi lakehouse; `--write-quarantine` bật lưu quarantine reports.

## Metric và giới hạn diễn giải

- Temporal Validity Precision chỉ áp dụng với sample `date_basis=effective`; kết quả phụ thuộc độ bao phủ và chất lượng nhãn provision-level.
- Invalid Citation Rate chỉ trích citation từ dòng citation tường minh. Citation được kiểm tra theo `gold_citation_doc_ids` và document IDs có trong top-K.
- Faithfulness dùng LLM judge để đánh giá claim và chunk evidence; cần diễn giải cùng cấu hình judge và dữ liệu benchmark.
- Extraction-quality metrics trong contract là heuristic theo văn bản/bảng, không phải chuẩn tổng quát để đo chất lượng OCR.
- Contract PDF set là tập kiểm thử được chuẩn bị trước; repository không có script sinh mutation tự động.

## Cấu trúc mã seminar

```text
config/
data/                      # incoming PDFs, contract set, benchmark, lakehouse outputs
src/
  core/                    # config, interfaces, component factory
  contracts/               # contract rules, models, quality metrics
  ingestion/               # PDF, provision and relation extraction
  database/                # DuckDB / Parquet lakehouse manager
  rag/                     # chunking, temporal retrieval, generator
  baselines/               # BM25 and Naive Dense retrievers
run/
  prepare_gold_dataset.py
  run_benchmark.py
  run_contract_eval.py
  run_eval.py
```
