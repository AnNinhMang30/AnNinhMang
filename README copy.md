# Phát hiện bất thường lưu lượng mạng và giám sát sai lệch mô hình

Đề tài 30, môn An ninh mạng.

## 1. Đề tài làm gì?

**Bài toán:** một mạng máy tính sinh ra rất nhiều kết nối mỗi ngày, người không thể xem hết. Nhóm xây dựng một công cụ tự chấm xem kết nối nào giống tấn công để người kiểm tra.

Mỗi kết nối được tóm tắt thành một **flow**, tức một dòng số liệu (kéo dài bao lâu, gửi bao nhiêu gói, tốc độ bao nhiêu). Công cụ chỉ nhìn các con số này, không đọc nội dung.

**Ví dụ:** một máy thử hàng loạt cổng của máy khác (PortScan) tạo ra rất nhiều flow cực ngắn, mỗi flow chỉ vài gói. Mô hình học được dấu hiệu kiểu này và gắn cờ.

**Nhóm phải trả lời 3 câu hỏi:**

1. Mô hình phát hiện được bao nhiêu tấn công và báo nhầm bao nhiêu?
2. Gặp kiểu tấn công chưa từng học thì nó bỏ sót bao nhiêu?
3. Khi dữ liệu thay đổi, làm sao biết để huấn luyện lại?

**Không làm:** bắt gói tin trực tiếp, tự động chặn kết nối, thử nghiệm nhiễu hoặc poisoning (chỉ giải thích khái niệm).

## 2. Sản phẩm: đưa gì vào, nhận gì ra?

Sản phẩm là một app Streamlit. Người dùng tải lên file CSV chứa các flow mới, app trả về bảng kết quả.

**Đưa vào** (rút gọn, số minh họa):

| Flow | Flow Duration (µs) | Total Fwd Packets | Flow Packets/s |
|---|---|---|---|
| 1 | 1200000 | 12 | 18 |
| 2 | 45 | 1 | 44000 |

**Nhận ra:**

| Flow | Điểm đáng ngờ (0 đến 1) | Việc cần làm |
|---|---|---|
| 1 | 0,03 | Chỉ ghi log |
| 2 | 0,96 | Cảnh báo ưu tiên, người xác nhận |

App cũng cho biết lô dữ liệu này có khác nhiều so với dữ liệu lúc huấn luyện không.

## 3. Dữ liệu

**Dùng bộ nào:** [Improved CICIDS2017](https://www.kaggle.com/datasets/ernie55ernie/improved-cicids2017-and-csecicids2018), lưu lượng ghi lại 5 ngày trong một mạng thử nghiệm. Chỉ tải thư mục `CICIDS2017_improved` vào `data/raw/`, không đưa lên Git. Nếu không dùng được thì thay bằng UNSW-NB15.

**Xử lý theo thứ tự:**

1. Đọc 5 file, kiểm tra có cột `Timestamp` và `Label`.
2. Tạo nhãn: `BENIGN` và "Attempted" (tấn công không thành) là 0, còn lại là 1.
3. Xóa dòng thiếu giá trị hoặc có giá trị vô hạn.
4. Cất riêng toàn bộ flow PortScan để làm bài thử "tấn công lạ" (lô C).
5. Trong mỗi ngày và mỗi loại nhãn, sắp theo thời gian rồi chia:

| Tập | Phần | Dùng để |
|---|---|---|
| Train | 60% đầu | Dạy mô hình |
| Validation | 20% tiếp theo | Chọn ngưỡng cảnh báo |
| Test | 20% cuối | Chấm điểm cuối cùng |

6. Bỏ các cột Flow ID, địa chỉ IP, Timestamp (và cân nhắc bỏ số cổng), để mô hình không "học vẹt" máy nào hay giờ nào là tấn công.
7. Loại các dòng trùng lặp, kể cả trùng giữa các tập.

Không chia ngẫu nhiên, vì các flow cùng một đợt tấn công gần giống nhau: mô hình sẽ như được xem trước đề thi.

## 4. Pipeline

```mermaid
flowchart TD
    A[Dữ liệu flow thô] --> B[Làm sạch]
    B --> C[Chia train / validation / test theo thời gian]
    C --> D[Huấn luyện 2 mô hình]
    D --> E[Chọn ngưỡng trên validation]
    E --> F[Đánh giá trên test]
    F --> G[Lưu pipeline và phiên bản]
    G --> H[Streamlit: chấm điểm flow mới]
    H --> I[Người xác minh]
    H --> L[Lấy mẫu flow chỉ ghi log]
    L --> I
    H --> J[Giám sát drift]
    I --> K[Huấn luyện lại, phiên bản mới]
    J --> K
    K --> D
```

Tiền xử lý và mô hình được lưu chung trong một file `.joblib`, để lúc huấn luyện và lúc chạy app xử lý giống nhau.

## 5. Mô hình và điểm rủi ro

| Mô hình | Cách học | Vai trò | Điểm |
|---|---|---|---|
| Random Forest | Có giám sát | Phát hiện tấn công đã biết | `s_RF`: xác suất lớp tấn công (`predict_proba`) |
| Isolation Forest | Chỉ học flow bình thường | Thử phát hiện tấn công lạ | `s_IF`: tỉ lệ flow bình thường trên validation ít bất thường hơn (theo `-score_samples`) |

Cả hai điểm từ 0 đến 1. `s_IF` không phải xác suất nên không lấy trung bình hai điểm.

## 6. Cảnh báo và con người xác minh

Các ngưỡng `t_low`, `t_high`, `t_IF` chọn trên tập validation (ví dụ `t_IF = 0,99`).

| Điều kiện | Hành động |
|---|---|
| `s_RF` ≥ `t_high` | Cảnh báo ưu tiên, người xác nhận trước khi xử lý |
| `t_low` ≤ `s_RF` < `t_high` | Đưa vào hàng chờ |
| `s_RF` < `t_low` và `s_IF` ≥ `t_IF` | Đưa vào hàng chờ, ghi "bất thường lạ" |
| Còn lại | Ghi log |

Mỗi lô lấy ngẫu nhiên khoảng 1% flow chỉ ghi log để kiểm tra, nhằm phát hiện tấn công bị bỏ sót. Lưu nguồn và xác suất chọn của từng nhãn để đặt trọng số khi huấn luyện lại. Trong đồ án, nhãn có sẵn được dùng để giả lập người xác minh.

## 7. Đánh giá

Precision, recall, F1, false positive rate (FPR) và confusion matrix. Phân tích thêm theo từng loại tấn công.

## 8. Giám sát drift

Mốc so sánh được lưu lúc huấn luyện và giữ nguyên đến phiên bản mô hình mới.

| Theo dõi | So cái gì | Với cái gì | Cần nhãn? |
|---|---|---|---|
| Phân phối đặc trưng | PSI từng cột của lô mới | Tập train | Không |
| Tỉ lệ cảnh báo | % flow có `s_RF` ≥ `t_low` | % trên validation | Không |
| Hiệu năng | Precision, recall, F1, FPR | Kết quả trên test gốc | Có |

PSI đo mức thay đổi phân phối. Chia mỗi đặc trưng thành tối đa 10 khoảng theo phân vị của train:

`PSI = Σ (p_mới − p_train) × ln(p_mới / p_train)`

Mốc tham khảo: dưới 0,1 ổn định; 0,1 đến 0,25 cần theo dõi; trên 0,25 thay đổi đáng kể.

```python
import numpy as np

def psi(ref, cur, bins=10, eps=1e-6):
    q = np.linspace(0, 1, bins + 1)[1:-1]
    edges = np.unique(np.quantile(ref, q))
    def ratio(x):
        idx = np.searchsorted(edges, x, side="left")
        counts = np.bincount(idx, minlength=len(edges) + 1)
        return np.clip(counts / len(x), eps, None)
    r, c = ratio(ref), ratio(cur)
    return float(np.sum((c - r) * np.log(c / r)))
```

### Ba lô thử nghiệm

| Lô | Cách tạo | Câu hỏi |
|---|---|---|
| A: đối chứng | Lấy mẫu từ tập test | Mọi thứ có ổn định? |
| B: đổi phân phối | Từ lô A, nhân vài đặc trưng (ví dụ Flow Packets/s) lên 3 lần | Có nhận ra thay đổi? |
| C: tấn công mới | Trộn thêm PortScan | Bỏ sót bao nhiêu? |

| Kết quả | Kết luận |
|---|---|
| PSI cao, F1 giữ nguyên | Mô hình còn dùng được, tiếp tục theo dõi |
| PSI thấp, F1 giảm | PSI chưa đủ, cần người kiểm tra mẫu |
| PSI cao, F1 giảm | Xác minh, gán nhãn, huấn luyện lại |

## 9. Hạn chế

- Dữ liệu từ một mạng mô phỏng, chưa chắc đúng với mạng thật.
- Flow ở ranh giới hai tập vẫn có thể thuộc cùng một đợt tấn công.
- Lô B là thay đổi nhân tạo.

## 10. Cấu trúc thư mục

```
.
├── README.md
├── requirements.txt
├── data/
│   ├── raw/
│   └── processed/
├── src/
│   ├── preprocess.py
│   ├── train.py
│   ├── evaluate.py
│   └── drift.py
├── models/
├── app/
│   └── streamlit_app.py
└── reports/
```

**Chú thích:**

| Thư mục / file | Dùng để làm gì |
|---|---|
| `README.md` | Giới thiệu đề tài và kế hoạch thực hiện |
| `requirements.txt` | Danh sách thư viện Python cần cài |
| `data/raw/` | File CSV gốc tải từ Kaggle, giữ nguyên, không đưa lên Git |
| `data/processed/` | Dữ liệu đã làm sạch và chia tập, không đưa lên Git |
| `src/preprocess.py` | Làm sạch, tạo nhãn, chia train / validation / test |
| `src/train.py` | Huấn luyện 2 mô hình, chọn ngưỡng, lưu pipeline |
| `src/evaluate.py` | Tính các chỉ số và confusion matrix |
| `src/drift.py` | Tính PSI, tỉ lệ cảnh báo, so sánh 3 lô |
| `models/` | Pipeline `.joblib`, ngưỡng, mốc drift, thông tin phiên bản |
| `app/streamlit_app.py` | Giao diện tải file CSV, chấm điểm, xác nhận cảnh báo |
| `reports/` | Bảng kết quả, biểu đồ và báo cáo nộp môn |

## 11. Phân công

| Thành viên | Phần việc |
|---|---|
| (tên) | Dữ liệu, tiền xử lý, tập drift |
| (tên) | Huấn luyện, đánh giá, chọn ngưỡng |
| (tên) | Ứng dụng Streamlit |

## 12. Kết quả

Chưa có. Cập nhật sau khi thực nghiệm.

| Mô hình | Precision | Recall | F1 | FPR |
|---|---|---|---|---|
| Random Forest | | | | |
| Isolation Forest | | | | |
