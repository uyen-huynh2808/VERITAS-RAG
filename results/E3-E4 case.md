# Báo cáo phân tích các ca benchmark VERITAS

Tài liệu chọn 3 ca tốt và 3 ca chưa tốt trong mỗi nhóm để phân tích seminar. Cả ba model chạy cùng câu hỏi trong benchmark 200 mẫu.

`R/T/C/F` lần lượt là Recall@K / Temporal Validity Precision / Invalid Citation Rate / Faithfulness. Điểm theo từng câu hỏi. **Tốt hơn** chỉ nói về khía cạnh đang phân tích, không hàm ý thắng toàn diện. “Vì sao khác nhau” là giải thích hợp lý từ câu trả lời và evidence retrieved, chưa chứng minh quan hệ nhân quả.

**Lưu ý về gold:** `results/cache` lưu câu hỏi, câu trả lời, evidence và faithfulness judgment, không có trường đáp án gold. Vì vậy, “Đáp án theo gold” dưới đây ghi ý pháp lý cần có theo nội dung câu hỏi và kết quả hiện tại; cần đối chiếu bộ gold gốc nếu cần trích nguyên văn.

## 1. As-of-date và trạng thái hiệu lực

Nhóm này kiểm tra câu hỏi về hiệu lực của luật tại một ngày cụ thể. VERITAS có Temporal Validity cao hơn ở một số ca, nhưng đôi khi lọc mất điều khoản cần để trả lời hoặc nhầm hiệu lực riêng với hiệu lực chung.

### a. VERITAS làm tốt hơn

#### Câu q057

**Câu hỏi đang hỏi:** Ngày 01/01/2021, Bộ luật Lao động 45/2019/QH14 bắt đầu có hiệu lực từ thời điểm nào theo điều khoản thi hành?

**Đáp án theo gold (ý cần có):** Bộ luật Lao động 45/2019/QH14 có hiệu lực thi hành bắt đầu từ ngày 01 tháng 01 năm 2021.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/0.20/0.00/1.00 | Bộ luật Lao động 45/2019/QH14 có hiệu lực thi hành bắt đầu từ ngày 01 tháng 01 năm 2021.   Nguồn: 45/2019/QH14. (provision retrieved: 140, 44.1, 220, 30.2, 50) |
| NAIVE | 1.00/0.20/0.00/1.00 | Bộ luật Lao động 45/2019/QH14 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2021.   Nguồn: 45/2019/QH14. (provision retrieved: 220, 140, 43.1, 44.1, 50) |
| VERITAS | 1.00/1.00/0.00/1.00 | Bộ luật Lao động 45/2019/QH14 có hiệu lực thi hành bắt đầu từ ngày 01 tháng 01 năm 2021.   Nguồn: 45/2019/QH14:article:220. (provision retrieved: 220, 20, 123, 219, 70) |

**Vì sao điểm khác:** VERITAS cùng Recall và Faithfulness với hai baseline nhưng Temporal cao hơn; evidence về mốc hiệu lực phù hợp hơn ngày hỏi.

**Dùng cho E3:** đối chiếu temporal filtering tại ngày hiệu lực; lưu ý q057/q058/q061 đều có Recall cao nên khác biệt chủ yếu ở tính đúng thời gian.

#### Câu q058

**Câu hỏi đang hỏi:** Ngày 30/06/2025, Luật Bảo hiểm xã hội 41/2024/QH15 đã có hiệu lực thi hành chưa?

**Đáp án theo gold (ý cần có):** Chưa, Luật Bảo hiểm xã hội 41/2024/QH15 có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025, nên vào ngày 30 tháng 6 năm 2025 nó chưa có hiệu lực.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/0.00/0.00/1.00 | Chưa, Luật Bảo hiểm xã hội 41/2024/QH15 có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025, nên vào ngày 30/06/2025 nó chưa có hiệu lực.  Nguồn: 41/2024/QH15. (provision retrieved: 29.2, 140, 30.3, 44.1, 29.3) |
| NAIVE | 1.00/0.20/0.00/1.00 | Luật Bảo hiểm xã hội 41/2024/QH15 có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025, nên vào ngày 30/06/2025 chưa có hiệu lực thi hành.   Nguồn: 41/2024/QH15. (provision retrieved: 140, 44, 30, 44.1, 220) |
| VERITAS | 1.00/0.80/0.00/1.00 | Chưa, Luật Bảo hiểm xã hội 41/2024/QH15 có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025, nên vào ngày 30 tháng 6 năm 2025 nó chưa có hiệu lực.   Nguồn: 41/2024/QH15. (provision retrieved: 140, 220, 79, 121, 20) |

**Vì sao điểm khác:** Cả ba đều trả lời được, nhưng Temporal của VERITAS cao hơn (0.80 so với 0.00/0.20); lợi thế nằm ở trạng thái evidence theo ngày.

**Dùng cho E3:** đối chiếu temporal filtering tại ngày hiệu lực; lưu ý q057/q058/q061 đều có Recall cao nên khác biệt chủ yếu ở tính đúng thời gian.

#### Câu q061

**Câu hỏi đang hỏi:** Ngày 01/07/2025, các điều 11, 28 và 29 của Luật Công nghiệp công nghệ số đã có hiệu lực chưa?

**Đáp án theo gold (ý cần có):** Có, các điều 11, 28 và 29 của Luật Công nghiệp công nghệ số có hiệu lực thi hành từ ngày 01 /07 /2025.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/0.20/0.00/1.00 | Có, các điều 11, 28 và 29 của Luật đã có hiệu lực thi hành từ ngày 01/07/2025.   Nguồn: 71/2025/QH15. (provision retrieved: 50, 44.1, 30.3, 140, 49) |
| NAIVE | 1.00/0.00/0.00/1.00 | Có, các điều 11, 28 và 29 của Luật Công nghiệp công nghệ số có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025.   Nguồn: 71/2025/QH15. (provision retrieved: 51, 50, 49, 1, 44.2) |
| VERITAS | 1.00/0.80/0.00/1.00 | Có, các điều 11, 28 và 29 của Luật Công nghiệp công nghệ số có hiệu lực thi hành từ ngày 01 /07 /2025.   Nguồn: 71/2025/QH15. (provision retrieved: 50, 11, 140, 220) |

**Vì sao điểm khác:** VERITAS có Temporal cao nhất trong ba model trong khi Recall/Faithfulness cùng đạt 1.00; ca này ủng hộ lợi ích lọc theo hiệu lực riêng.

**Dùng cho E3:** đối chiếu temporal filtering tại ngày hiệu lực; lưu ý q057/q058/q061 đều có Recall cao nên khác biệt chủ yếu ở tính đúng thời gian.

### b. VERITAS chưa tốt

#### Câu q051

**Câu hỏi đang hỏi:** Một cơ sở giáo dục nghề nghiệp có điều khoản thuộc nhóm chỉ có hiệu lực từ 01/07/2026; nếu tình huống xảy ra ngày 30/06/2026 thì cần phân biệt hiệu lực chung và hiệu lực riêng của nhóm điều khoản này thế nào?

**Đáp án theo gold (ý cần có):** Cần trả lời trực tiếp nội dung pháp lý trong câu hỏi và nêu đúng provision/mốc thời gian; câu trả lời VERITAS hiện không đủ thông tin.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/0.80/0.00/1.00 | Các điều khoản thuộc nhóm được quy định có hiệu lực thi hành từ ngày 01/07/2026 (theo khoản 4 và khoản 5 Điều 24, các điều 26, 32, 35, 36, 39 và 42) không có hiệu lực vào ngày 30/06/2026; do đó vào thời điểm đó chỉ áp dụng các quy định có hiệu lực chung từ ngày 01/01/2026 và không áp dụng các điều khoản riêng có hiệu lực từ 01/07/2026.    Nguồn: 124/2025/QH1 (provision retrieved: 44.1, 50, 45.14, 44.2, 30.1) |
| NAIVE | 0.50/0.80/1.00/1.00 | Trước ngày 01/07/2026, các quy định của Luật 113/2025/QH15 (nhóm điều khoản có hiệu lực từ 01/07/2026) chưa có hiệu lực, vì vậy chúng không áp dụng cho tình huống xảy ra vào ngày 30/06/2026. Khi đó chỉ áp dụng những quy định có hiệu lực chung trước ngày 01/07/2026 (ví dụ: Luật 124/2025/QH15 có hiệu lực từ 01/01/2026). Nói cách khác, vào ngày 30/06/2026, hiệu (provision retrieved: 44.1, 45.12.a, 45.14, 30.1, 45.3) |
| VERITAS | 0.50/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 124/2025/QH15. (provision retrieved: 44.1, 45.14, 45.12.a, 45.9, 50) |

**Vì sao điểm khác:** VERITAS đạt Temporal 1.00 nhưng Recall chỉ 0.50 và Faithfulness 0.00; câu trả lời cache từ chối do thiếu thông tin, cho thấy lọc đúng thời gian chưa đủ để trả lời.

**Dùng cho E3/E4:** minh họa lỗi ranh ngày, thiếu evidence và nhầm hiệu lực riêng/chung; đọc cùng Recall, citation, Faithfulness.

#### Câu q056

**Câu hỏi đang hỏi:** Ngày 31/12/2020, Bộ luật Lao động 45/2019/QH14 đã có hiệu lực thi hành chưa?

**Đáp án theo gold (ý cần có):** Cần trả lời trực tiếp nội dung pháp lý trong câu hỏi và nêu đúng provision/mốc thời gian; câu trả lời VERITAS hiện không đủ thông tin.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/0.00/0.00/1.00 | Chưa; Bộ luật Lao động 45/2019/QH14 có hiệu lực thi hành từ ngày 01/01/2021, nên vào ngày 31/12/2020 nó chưa có hiệu lực.  Nguồn: 45/2019/QH14. (provision retrieved: 140, 44.1, 220, 43.1, 30.3) |
| NAIVE | 1.00/0.00/0.00/1.00 | Không, vào ngày 31/12/2020 Bộ luật Lao động 45/2019/QH14 chưa có hiệu lực thi hành; hiệu lực bắt đầu từ ngày 01/01/2021.   Nguồn: 45/2019/QH14. (provision retrieved: 220, 140, 43.1, 44, 30) |
| VERITAS | 0.00/0.00/1.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: DOCUMENT_ID (provision retrieved: không có) |

**Vì sao điểm khác:** VERITAS không retrieve gold evidence (Recall 0), có citation invalid và Faithfulness 0; cả hai baseline đều có Recall/Faithfulness 1.00 dù Temporal 0.

**Dùng cho E3/E4:** minh họa lỗi ranh ngày, thiếu evidence và nhầm hiệu lực riêng/chung; đọc cùng Recall, citation, Faithfulness.

#### Câu q060

**Câu hỏi đang hỏi:** Ngày 30/06/2025, Luật Công nghiệp công nghệ số 71/2025/QH15 đã có hiệu lực chung chưa?

**Đáp án theo gold (ý cần có):** Không, Luật Công nghiệp công nghệ số 71/2025/QH15 chưa có hiệu lực chung vào ngày 30/06/2025.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.00/0.00/1.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 124/2025/QH15. (provision retrieved: 43.1, 30.3, 29.3, 44.1, 140) |
| NAIVE | 0.00/0.00/1.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: None. (provision retrieved: 44, 30, 44.1, 30.3, 140) |
| VERITAS | 0.00/0.80/0.00/0.00 | Không, Luật Công nghiệp công nghệ số 71/2025/QH15 chưa có hiệu lực chung vào ngày 30/06/2025.   Nguồn: 71/2025/QH15. (provision retrieved: 49, 220, 25, 78, 123) |

**Vì sao điểm khác:** VERITAS nâng Temporal lên 0.80, không citation invalid, nhưng Recall/Faithfulness vẫn 0; có thể evidence lấy được liên quan hiệu lực riêng thay vì hiệu lực chung.

**Dùng cho E3/E4:** minh họa lỗi ranh ngày, thiếu evidence và nhầm hiệu lực riêng/chung; đọc cùng Recall, citation, Faithfulness.

## 2. Điều khoản chuyển tiếp, ngoại lệ và truy xuất provision cụ thể

Nhóm này hỏi về nhiều điều khoản, điều khoản chuyển tiếp hoặc quy tắc áp dụng cụ thể. Khác biệt Recall thường phản ánh hệ thống có lấy đúng và đủ gold provisions hay không.

### a. VERITAS làm tốt hơn

#### Câu q073

**Câu hỏi đang hỏi:** Ngày 30/06/2026, văn bản ủy quyền cho người khác nhận lương hưu hoặc trợ cấp theo Luật 58/2014/QH13 có còn được tiếp tục thực hiện theo quy định chuyển tiếp không?

**Đáp án theo gold (ý cần có):** Có, văn bản ủy quyền cho người khác nhận lương hưu hoặc trợ cấp theo Luật 58/2014/QH13 được tiếp tục thực hiện đến hết ngày 30 tháng 6 năm 2026.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/1.00/0.00/1.00 | Văn bản ủy quyền cho người khác nhận lương hưu, trợ cấp bảo hiểm xã hội và các chế độ khác theo Luật 58/2014/QH13 vẫn được tiếp tục thực hiện đến hết ngày 30 tháng 6 năm 2026.    Nguồn: 41/2024/QH15. (provision retrieved: 141.10, 115, 81, 10, 45.3) |
| NAIVE | 0.00/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 41/2024/QH15. (provision retrieved: 10, 141, 45, 115, 45.14) |
| VERITAS | 1.00/1.00/0.00/1.00 | Có, văn bản ủy quyền cho người khác nhận lương hưu hoặc trợ cấp theo Luật 58/2014/QH13 được tiếp tục thực hiện đến hết ngày 30 tháng 6 năm 2026.   Nguồn: 41/2024/QH15. (provision retrieved: 141.10, 115, 10, 81, 45.3) |

**Vì sao điểm khác:** VERITAS bằng BM25 (đều R/T/C/F 1/1/0/1) và hơn Naive; kết quả tốt nhưng không phải lợi thế riêng so với BM25.

**Dùng cho E3/E4:** dùng cho retrieval các khoản chuyển tiếp và câu hỏi cần ghép nhiều provision; so sánh riêng lợi thế so với từng baseline.

#### Câu q136

**Câu hỏi đang hỏi:** Tại ngày 30/06/2026, nếu cần xác định văn bản ủy quyền nhận lương hưu theo luật cũ còn được tiếp tục thực hiện không, nên truy xuất khoản chuyển tiếp nào?

**Đáp án theo gold (ý cần có):** Văn bản ủy quyền cho người khác nhận lương hưu, trợ cấp bảo hiểm xã hội và các chế độ khác theo quy định của Luật số 58/2014/QH13 vẫn được tiếp tục thực hiện đến hết ngày 30 /06/2026. Nên truy xuất khoản này tại Điều 141, khoản 141.10.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/1.00/0.00/1.00 | Văn bản ủy quyền nhận lương hưu, trợ cấp bảo hiểm xã hội theo quy định của Luật số 58/2014/QH13 vẫn được tiếp tục thực hiện đến hết ngày 30 /06/2026 (theo khoản 141.10).   Nguồn: 41/2024/QH15. (provision retrieved: 115, 75, 10, 141.10, 29) |
| NAIVE | 0.00/1.00/1.00/1.00 | Theo quy định chuyển tiếp, cần tham khảo Điều khoản chuyển tiếp tại Điều 45 của Luật 124/2025/QH15.   Nguồn: 124/2025/QH15. (provision retrieved: 45, 10, 93, 81, 114) |
| VERITAS | 1.00/1.00/0.00/1.00 | Văn bản ủy quyền cho người khác nhận lương hưu, trợ cấp bảo hiểm xã hội và các chế độ khác theo quy định của Luật số 58/2014/QH13 vẫn được tiếp tục thực hiện đến hết ngày 30 /06/2026. Nên truy xuất khoản này tại Điều 141, khoản 141.10.   Nguồn: 41/2024/QH15. (provision retrieved: 115, 75, 10, 141.10, 29) |

**Vì sao điểm khác:** VERITAS và BM25 đều có đủ Recall, Temporal, Faithfulness; Naive Recall 0 và citation error 1.00. Faithfulness cao của Naive trên evidence ít không bảo đảm đủ coverage.

**Dùng cho E3/E4:** dùng cho retrieval các khoản chuyển tiếp và câu hỏi cần ghép nhiều provision; so sánh riêng lợi thế so với từng baseline.

#### Câu q158

**Câu hỏi đang hỏi:** Một khu công nghệ thông tin tập trung đã được công nhận trước 01/01/2026; để xác định quy chế áp dụng sau mốc này, cần truy xuất đồng thời Điều 50 và Điều 51 của Luật Công nghiệp công nghệ số như thế nào?

**Đáp án theo gold (ý cần có):** - Điều 50 quy định rằng Luật này có hiệu lực thi hành từ ngày 01/01/2026 (trừ một số khoản quy định riêng) và rằng các quy định của Luật này sẽ được áp dụng thay cho các quy định khác nếu có mâu thuẫn.   - Điều 51 quy định rằng các khu công nghệ thông tin tập trung đã được quy hoạch, thành lập, công nhận, mở rộng, đang hoạt động theo quy định của pháp luật sẽ tự động chuyển thành khu công nghệ số tập trung và được điều chỉnh theo các quy định của Luật này.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.50/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 71/2025/QH15. (provision retrieved: 25, 23, 49, 3, 51) |
| NAIVE | 0.50/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 71/2025/QH15. (provision retrieved: 51, 23, 49, 22) |
| VERITAS | 1.00/1.00/0.00/1.00 | - Điều 50 quy định rằng Luật này có hiệu lực thi hành từ ngày 01/01/2026 (trừ một số khoản quy định riêng) và rằng các quy định của Luật này sẽ được áp dụng thay cho các quy định khác nếu có mâu thuẫn.   - Điều 51 quy định rằng các khu công nghệ thông tin tập trung đã được quy hoạch, thành lập, công nhận, mở rộng, đang hoạt động theo quy định của pháp luật s (provision retrieved: 51, 50, 25, 23, 3) |

**Vì sao điểm khác:** VERITAS đạt Recall/Faithfulness 1.00 còn hai baseline đều 0.50/0.00; câu hỏi cần kết hợp Điều 50 và 51, nên chênh lệch phù hợp với độ đầy đủ evidence.

**Dùng cho E3/E4:** dùng cho retrieval các khoản chuyển tiếp và câu hỏi cần ghép nhiều provision; so sánh riêng lợi thế so với từng baseline.

### b. VERITAS chưa tốt

#### Câu q074

**Câu hỏi đang hỏi:** Từ ngày 01/07/2026, văn bản ủy quyền nêu trong quy định chuyển tiếp của Luật Bảo hiểm xã hội có còn được tiếp tục thực hiện theo mốc thời gian được luật ghi nhận không?

**Đáp án theo gold (ý cần có):** Cần trả lời trực tiếp nội dung pháp lý trong câu hỏi và nêu đúng provision/mốc thời gian; câu trả lời VERITAS hiện không đủ thông tin.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/1.00/0.00/1.00 | Văn bản ủy quyền cho người khác nhận lương hưu, trợ cấp bảo hiểm xã hội chỉ được thực hiện đến hết ngày 30 / 06 / 2026; sau ngày 01 / 07 / 2026 không còn hiệu lực.   Nguồn: 41/2024/QH15. Nguồn: 41/2024/QH15. (provision retrieved: 115, 81, 10, 76, 141.10) |
| NAIVE | 0.00/1.00/0.00/0.50 | Có, văn bản ủy quyền vẫn được áp dụng kể từ ngày 01/07/2026; thời hạn hiệu lực tối đa của văn bản ủy quyền là 12 tháng kể từ ngày xác lập việc ủy quyền.   Nguồn: 41/2024/QH15:article:10. (provision retrieved: 10, 140, 50, 51, 30.1) |
| VERITAS | 0.00/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 41/2024/QH15. (provision retrieved: 115, 81, 10, 76, 82) |

**Vì sao điểm khác:** VERITAS Temporal 1.00 nhưng Recall/Faithfulness 0; BM25 trả lời được với các điểm còn lại 1/0/1. Đây là thiếu provision cần thiết.

**Dùng cho E3/E4:** kiểm tra độ phủ provision chuyển tiếp, nhiều mốc áp dụng, và trường hợp Temporal cao nhưng câu trả lời không đủ căn cứ.

#### Câu q142

**Câu hỏi đang hỏi:** Tại ngày 01/01/2026, nếu cần xác định cơ chế chuyển khu công nghệ thông tin tập trung thành khu công nghệ số tập trung, nên truy xuất điều khoản chuyển tiếp nào?

**Đáp án theo gold (ý cần có):** Cần trả lời trực tiếp nội dung pháp lý trong câu hỏi và nêu đúng provision/mốc thời gian; câu trả lời VERITAS hiện không đủ thông tin.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.00/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 71/2025/QH15. (provision retrieved: 25, 23, 24, 3, 22) |
| NAIVE | 1.00/1.00/0.00/1.00 | Điều 51 quy định về việc chuyển đổi khu công nghệ thông tin tập trung sang khu công nghệ số tập trung.   Nguồn: 71/2025/QH15. (provision retrieved: 51, 49, 22, 25) |
| VERITAS | 0.00/1.00/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 71/2025/QH15. (provision retrieved: 25, 23, 3, 24, 22) |

**Vì sao điểm khác:** VERITAS Recall/Faithfulness 0 trong khi Naive đạt 1/1; Temporal giống nhau. Lỗi chủ yếu là truy xuất provision chuyển tiếp cụ thể.

**Dùng cho E3/E4:** kiểm tra độ phủ provision chuyển tiếp, nhiều mốc áp dụng, và trường hợp Temporal cao nhưng câu trả lời không đủ căn cứ.

#### Câu q160

**Câu hỏi đang hỏi:** Một khóa đào tạo đã tuyển sinh trước 01/01/2026 nhưng nội dung quản lý mới có điều khoản riêng chỉ có hiệu lực từ 01/07/2026; tại 01/01/2026, cần kết hợp điều khoản hiệu lực và điều khoản chuyển tiếp nào để xác định quy định áp dụng?

**Đáp án theo gold (ý cần có):** Cần kết hợp khoản 2 Điều 30 (30.1) của Luật 113/2025/QH15, quy định rằng Luật này có hiệu lực từ ngày 01/07/2026, trừ trường hợp quy định tại khoản 2 Điều này, với khoản 3 Điều 45 (45.3) của Luật 124/2025/QH15, quy định rằng các khóa đào tạo đã tuyển sinh trước ngày 01/01/2026 được tiếp tục tổ chức và cấp bằng theo Luật Giáo dục nghề nghiệp cho đến khi kết thúc khóa học.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.50/0.80/0.50/0.75 | Cần áp dụng Điều 45 của Luật 124/2025/QH15 để cho các khóa tuyển sinh trước ngày 01/01/2026 tiếp tục theo quy định của Luật Giáo dục nghề nghiệp cũ, đồng thời lưu ý rằng các quy định mới của Luật này chỉ có hiệu lực từ ngày 01/07/2026 (theo Điều 1 của Luật 113/2025/QH15).   Nguồn: 124/2025/QH15; 113/2025/QH15. (provision retrieved: 50, 44.1, 30.1, 45.3, 45.12.a) |
| NAIVE | 0.50/0.80/0.00/1.00 | Cần áp dụng Điều 44 (điều khoản hiệu lực) để xác định ngày Luật mới có hiệu lực từ 01/01/2026, đồng thời kết hợp với Điều 45, khoản 45.3 (điều khoản chuyển tiếp) để quy định rằng các khóa đào tạo đã tuyển sinh trước ngày 01/01/2026 vẫn được tổ chức và cấp bằng, chứng chỉ theo quy định của Luật Giáo dục nghề nghiệp cũ cho đến khi kết thúc khóa học.    Nguồn:  (provision retrieved: 45.3, 44.1, 45.14, 45.12.a, 30.1) |
| VERITAS | 0.50/0.80/0.50/0.67 | Cần kết hợp khoản 2 Điều 30 (30.1) của Luật 113/2025/QH15, quy định rằng Luật này có hiệu lực từ ngày 01/07/2026, trừ trường hợp quy định tại khoản 2 Điều này, với khoản 3 Điều 45 (45.3) của Luật 124/2025/QH15, quy định rằng các khóa đào tạo đã tuyển sinh trước ngày 01/01/2026 được tiếp tục tổ chức và cấp bằng theo Luật Giáo dục nghề nghiệp cho đến khi kết t (provision retrieved: 30.1, 45.3, 50, 44.1, 45.12.a) |

**Vì sao điểm khác:** Cả ba Recall/Temporal chỉ 0.50/0.80; VERITAS có citation error 0.50 và Faithfulness 0.67, thấp hơn Naive (0/1.00). Câu hỏi cần phối hợp mốc hiệu lực và chuyển tiếp.

**Dùng cho E3/E4:** kiểm tra độ phủ provision chuyển tiếp, nhiều mốc áp dụng, và trường hợp Temporal cao nhưng câu trả lời không đủ căn cứ.

## 3. Faithfulness, câu trả lời có liên quan và citation

Faithfulness đánh giá claims được evidence hỗ trợ; không tự đảm bảo câu trả lời đúng trọng tâm. Đọc điểm này cùng Recall, citation và nội dung câu trả lời.

### a. VERITAS làm tốt hơn

#### Câu q153

**Câu hỏi đang hỏi:** Tại ngày 01/01/2021, nếu cần xác định cách áp dụng Bộ luật Lao động đối với cán bộ, công chức, viên chức và một số nhóm người có chế độ lao động do văn bản pháp luật khác quy định, cần truy xuất khoản nào của Điều 220?

**Đáp án theo gold (ý cần có):** Cần trả lời trực tiếp nội dung pháp lý trong câu hỏi và nêu đúng provision/mốc thời gian; câu trả lời VERITAS hiện không đủ thông tin.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/0.40/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 45/2019/QH14. (provision retrieved: 220, 141, 50, 43, 25) |
| NAIVE | 1.00/0.60/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 45/2019/QH14. (provision retrieved: 220, 2, 139, 219, 43.1) |
| VERITAS | 1.00/1.00/0.00/1.00 | Không đủ thông tin trong tài liệu.   Nguồn: 45/2019/QH14. (provision retrieved: 220, 25, 14, 107, 18) |

**Vì sao điểm khác:** Recall đều 1.00 nhưng VERITAS có Temporal/Faithfulness 1.00, cao hơn baseline; khác biệt nằm ở tính phù hợp thời gian và mức claim được evidence hỗ trợ.

**Dùng cho E4:** so sánh độ hỗ trợ claim và độ bao phủ evidence; q168/q037 là các ví dụ Recall và Faithfulness cùng cải thiện.

#### Câu q168

**Câu hỏi đang hỏi:** Luật Giáo dục nghề nghiệp 124/2025/QH15 sửa Bộ luật Lao động 45/2019/QH14 ở những điều nào liên quan đến đào tạo nghề?

**Đáp án theo gold (ý cần có):** - Điều 59 khoản 2, điểm a (thành lập cơ sở giáo dục nghề nghiệp hoặc mở lớp đào tạo nghề tại nơi làm việc…)   - Điều 61 khoản 3 (người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình thì không được thu học phí).

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.00/-/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 124/2025/QH15. (provision retrieved: 43.1, 44.1, 29.3, 49, 29.1) |
| NAIVE | 0.50/-/0.00/1.00 | Luật Giáo dục nghề nghiệp 124/2025/QH15 sửa đổi, bổ sung một số điều của Bộ luật Lao động số 45/2019/QH14 liên quan đến đào tạo nghề tại Điều 43 (phần 43.1).   Nguồn: 124/2025/QH15. (provision retrieved: 44.1, 43.1.a, 43.1, 5, 1) |
| VERITAS | 1.00/-/0.00/1.00 | - Điều 59 khoản 2, điểm a (thành lập cơ sở giáo dục nghề nghiệp hoặc mở lớp đào tạo nghề tại nơi làm việc…)   - Điều 61 khoản 3 (người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình thì không được thu học phí).    Nguồn: 124/2025/QH15. (provision retrieved: 43.1, 43.1.a, 43.1.b, 44.1, 45.7) |

**Vì sao điểm khác:** VERITAS Recall 1.00/Faithfulness 1.00; BM25 0/0 và Naive Recall 0.50. Câu trả lời VERITAS nêu các điều sửa đổi có evidence bao phủ hơn.

**Dùng cho E4:** so sánh độ hỗ trợ claim và độ bao phủ evidence; q168/q037 là các ví dụ Recall và Faithfulness cùng cải thiện.

#### Câu q037

**Câu hỏi đang hỏi:** Những nhóm đối tượng nào được ưu tiên truyền thông, vận động, giáo dục về dân số?

**Đáp án theo gold (ý cần có):** - Người chưa thành niên;   - Người trong độ tuổi sinh sản;   - Người cao tuổi;   - Người di cư, người khuyết tật, người có nguy cơ mắc bệnh truyền nhiễm; người dân tộc thiểu số, đặc biệt là người dân tộc thiểu số rất ít người;   - Người sử dụng lao động.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.20/-/0.00/1.00 | Các nhóm đối tượng được ưu tiên truyền thông, vận động, giáo dục về dân số là những nhóm có đặc điểm phù hợp với địa bàn và đối tượng được truyền thông, vận động, giáo dục.   Nguồn: 113/2025/QH15:article:8. (provision retrieved: 10.2, 8.2.c, 9.4, 10, 10.1) |
| NAIVE | 0.20/-/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 113/2025/QH15. (provision retrieved: 8, 10.2, 11, 9, 8.2.c) |
| VERITAS | 1.00/-/0.00/1.00 | - Người chưa thành niên;   - Người trong độ tuổi sinh sản;   - Người cao tuổi;   - Người di cư, người khuyết tật, người có nguy cơ mắc bệnh truyền nhiễm; người dân tộc thiểu số, đặc biệt là người dân tộc thiểu số rất ít người;   - Người sử dụng lao động.    Nguồn: 113/2025/QH15. (provision retrieved: 10.2, 10.2.a, 10.2.b, 10.2.c, 10.2.d) |

**Vì sao điểm khác:** VERITAS Recall 1.00 và Faithfulness 1.00; BM25 chỉ Recall 0.20, Naive Recall 0.20/Faithfulness 0. Đây là ca danh sách nhiều nhóm đối tượng.

**Dùng cho E4:** so sánh độ hỗ trợ claim và độ bao phủ evidence; q168/q037 là các ví dụ Recall và Faithfulness cùng cải thiện.

### b. VERITAS chưa tốt

#### Câu q191

**Câu hỏi đang hỏi:** Luật Dân số 113/2025/QH15 sửa quy định về thứ tự ưu tiên khi nhiều đối tượng có cùng tiêu chuẩn, điều kiện hỗ trợ theo Luật Nhà ở theo hướng thêm nhóm nào?

**Đáp án theo gold (ý cần có):** Nhóm “người có từ 02 con đẻ trở lên” được bổ sung vào danh sách các đối tượng ưu tiên.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/-/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 113/2025/QH15. (provision retrieved: 43.1, 29.3, 29.3.h, 17.2, 29.2) |
| NAIVE | 1.00/-/0.00/1.00 | Thêm nhóm “người có từ 02 con đẻ trở lên” vào thứ tự ưu tiên khi nhiều đối tượng có cùng tiêu chuẩn, điều kiện hỗ trợ.   Nguồn: 113/2025/QH15. (provision retrieved: 29.3.h, 29.3, 14.1.đ, 36a) |
| VERITAS | 0.00/-/0.00/1.00 | Nhóm “người có từ 02 con đẻ trở lên” được bổ sung vào danh sách các đối tượng ưu tiên.   Nguồn: 113/2025/QH15. Nguồn: 113/2025/QH15. (provision retrieved: 29.3, 29.3.a, 29.3.b, 29.3.c, 29.3.d) |

**Vì sao điểm khác:** VERITAS Faithfulness 1.00 nhưng Recall 0; cả baseline có Recall/Faithfulness 1.00. Điểm Faithfulness đơn lẻ không chứng minh câu trả lời chứa đúng gold provision.

**Dùng cho E4:** minh họa Faithfulness, Recall và citation đo các khía cạnh khác nhau; không dùng một chỉ số để kết luận toàn diện.

#### Câu q199

**Câu hỏi đang hỏi:** Một câu hỏi về tranh chấp lao động tại Tòa án yêu cầu biết cả điều kiện hòa giải và trường hợp lựa chọn trọng tài; cần truy xuất những phần sửa đổi nào của Điều 219 để trả lời đầy đủ?

**Đáp án theo gold (ý cần có):** Cần trả lời trực tiếp nội dung pháp lý trong câu hỏi và nêu đúng provision/mốc thời gian; câu trả lời VERITAS hiện không đủ thông tin.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 1.00/-/1.00/0.00 | Không đủ thông tin trong tài liệu. (provision retrieved: 188, 193, 189, 192, 219) |
| NAIVE | 1.00/-/0.00/1.00 | Các phần sửa đổi của Điều 219 bao gồm: bổ sung các khoản 1a, 1b và 1c vào sau khoản 1.   Nguồn: 45/2019/QH14. Nguồn: 45/2019/QH14. (provision retrieved: 219, 188, 193, 197) |
| VERITAS | 1.00/-/0.00/0.00 | Không đủ thông tin trong tài liệu.   Nguồn: 45/2019/QH14. (provision retrieved: 219, 188, 193, 189, 192) |

**Vì sao điểm khác:** VERITAS Recall 1 nhưng Faithfulness 0, trong khi Naive cả hai bằng 1. Citation invalid bằng 0 không đảm bảo nội dung đáp ứng đủ hai nhánh câu hỏi.

**Dùng cho E4:** minh họa Faithfulness, Recall và citation đo các khía cạnh khác nhau; không dùng một chỉ số để kết luận toàn diện.

#### Câu q139

**Câu hỏi đang hỏi:** Tại ngày 01/07/2025, nếu cần xác định nguồn tài chính cho phát triển công nghiệp công nghệ số, nên truy xuất điều khoản nào đang có hiệu lực riêng từ ngày này?

**Đáp án theo gold (ý cần có):** Điều 11 quy định về nguồn tài chính cho phát triển công nghiệp công nghệ số, có hiệu lực thi hành từ ngày 01/07/2025 và đang có hiệu lực tại thời điểm này.

| Model | R/T/C/F | Kết quả chính |
|---|---|---|
| BM25 | 0.50/0.40/0.00/0.50 | Điều 11 của Luật 71/2025/QH15 quy định về nguồn tài chính cho phát triển công nghiệp công nghệ số và vẫn đang có hiệu lực vào ngày 01/07/2025.    Nguồn: 71/2025/QH15. (provision retrieved: 29, 39, 11, 17, 44.1) |
| NAIVE | 0.50/0.20/0.00/1.00 | Điều 11 quy định các nguồn tài chính cho phát triển công nghiệp công nghệ số.   Nguồn: 71/2025/QH15. (provision retrieved: 11, 1, 21, 34, 49) |
| VERITAS | 0.50/0.80/0.00/0.33 | Điều 11 quy định về nguồn tài chính cho phát triển công nghiệp công nghệ số, có hiệu lực thi hành từ ngày 01/07/2025 và đang có hiệu lực tại thời điểm này.   Nguồn: 71/2025/QH15. (provision retrieved: 39, 29, 11, 140, 123) |

**Vì sao điểm khác:** VERITAS Temporal 0.80 cao hơn baseline nhưng Faithfulness 0.33, thấp hơn BM25 0.50 và Naive 1.00; evidence đúng thời gian không bảo đảm claim được hỗ trợ đầy đủ.

**Dùng cho E4:** minh họa Faithfulness, Recall và citation đo các khía cạnh khác nhau; không dùng một chỉ số để kết luận toàn diện.

## Kết luận rút ra từ các ca
- VERITAS có ưu thế dễ thấy ở Temporal Validity trên một số câu hỏi as-of-date; tuy nhiên điểm Temporal cao không đảm bảo Recall đủ hoặc câu trả lời được evidence hỗ trợ.
- Các ca chuyển tiếp cho thấy độ phủ provision thay đổi theo câu hỏi: có ca VERITAS nổi bật (q158), có ca baseline tốt hơn (q142, q074).
- Faithfulness, Recall và Invalid Citation Rate đo các mặt khác nhau. q191 có Faithfulness 1.00 nhưng Recall 0; q199 có Recall 1.00 nhưng Faithfulness 0.
- Các lý giải là quan sát định tính từ cache cho 18 mẫu được chọn; cần đối chiếu gold dataset gốc trước khi trình bày các “đáp án theo gold” như đáp án chuẩn.
