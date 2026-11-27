## Tính năng chính hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh

- **Tự động khám phá Peer (UDP Discovery):** Tự động phát hiện các người dùng khác trong cùng mạng LAN hoặc mạng LAN ảo (như Radmin VPN) mà không cần máy chủ trung tâm (Serverless).
- **Quản lý trạng thái trực tuyến:** Hỗ trợ chuyển trạng thái `online` / `away` và tự động phát hiện peer để ngắt kết nối khi quá thời gian chờ (`PEER_TIMEOUT`).
- **Chat P2P thời gian thực (TCP):** Hỗ trợ mở nhiều kết nối, chuyển đổi giữa các cuộc trò chuyện và lưu thông báo tin nhắn chưa đọc.
- **Truyền tập tin dung lượng lớn (TCP):** Chia nhỏ dữ liệu theo từng khối (`64 KB/chunk`), hiển thị tiến độ gửi/nhận theo phần trăm (`%`), ghi qua file tạm `.part` để tránh lỗi hỏng file khi mất kết nối giữa chừng.
- **Giao diện dòng lệnh đa luồng thân thiện:** Đồng bộ luồng xuất/nhập giúp thông báo đến không làm vỡ dòng lệnh đang gõ.

---


```text
MMT/
├── main.py            
├── config.py          
├── peer.py          
├── file_transfer.py   
├── ui.py            
├── downloads/        
└── README.md      
```

### Chi tiết các module

| Tập tin | Mô tả chức năng |
| :--- | :--- |
| `main.py` | Khởi tạo `PeerNode` từ các tham số dòng lệnh (`--name`, `--tcp-port`, `--udp-port`, `--ip`, `--broadcast-ip`). |
| `config.py` | Định nghĩa cấu hình mặc định: `TCP_PORT = 5000`, `UDP_PORT = 9999`, `BROADCAST_INTERVAL = 3s`, `PEER_TIMEOUT = 10s`, `CHUNK_SIZE = 64KB`. |
| `peer.py` | Quản lý các luồng lắng nghe UDP/TCP, gửi gói tin `HELLO`/`BYE`, bắt tay `HI` cho phiên `CHAT`/`FILE`, và vòng lặp xử lý lệnh người dùng. |
| `file_transfer.py` | Cài đặt các hàm `recv_until`, `recv_exact`, `recv_file_to_path` giúp đọc đúng cấu trúc khung dữ liệu trên luồng TCP. |
| `ui.py` | Cung cấp lớp `Console` dùng `RLock` và `msvcrt` (trên Windows) để vẽ lại dấu nhắc lệnh `>` khi có sự kiện mới. |

---

## Yêu cầu hệ thống & Cài đặt

### 1. Yêu cầu
- **Python 3.8 trở lên** (khuyến nghị Python 3.10+).
- **Không cần cài đặt thư viện ngoài:** Toàn bộ mã nguồn chỉ sử dụng Thư viện chuẩn của Python (Python Standard Library).
- Các máy tính tham gia cần nằm trong **cùng mạng LAN** hoặc kết nối chung một phòng mạng LAN ảo (ví dụ: **Radmin VPN**).

### 2. Cài đặt
Tải hoặc clone mã nguồn về máy và di chuyển vào thư mục `MMT`:

```bash
cd MMT
```

Kiểm tra phiên bản Python:

```bash
python --version
```

> **Lưu ý về Tường lửa (Firewall):** Trên Windows, khi chạy lần đầu có thể xuất hiện hộp thoại Windows Defender Firewall. Hãy chọn **Allow access** (hoặc mở cổng **TCP 5000** và **UDP 9999**) để các máy trong mạng có thể nhìn thấy nhau.

---

## Hướng dẫn sử dụng

### 1. Khởi chạy chương trình

Cú pháp chung:

```bash
python main.py [--name <TÊN>] [--tcp-port <CỔNG_TCP>] [--udp-port <CỔNG_UDP>] [--ip <IP_MÁY>] [--broadcast-ip <IP_BROADCAST>]
```

#### Các tham số dòng lệnh:
- `--name`: Tên hiển thị của bạn (nếu bỏ qua, chương trình sẽ yêu cầu nhập sau khi chạy). Không được chứa ký tự `|`.
- `--tcp-port`: Cổng TCP lắng nghe chat và nhận file (mặc định: `5000`).
- `--udp-port`: Cổng UDP gửi/nhận broadcast tìm peer (mặc định: `9999`).
- `--ip`: Địa chỉ IP của máy hiện tại (nên chỉ định rõ khi dùng Radmin VPN, ví dụ `26.x.x.x`). Nếu bỏ qua, hệ thống sẽ tự động dò IP mạng LAN.
- `--broadcast-ip`: Địa chỉ IP broadcast cho UDP (mặc định: `26.255.255.255` dành cho Radmin VPN).

#### Ví dụ cách chạy:

**Trường hợp 1: Chạy qua Radmin VPN (Mặc định)**
```bash
python main.py --name Alice --ip 26.10.20.30
```

**Trường hợp 2: Chạy trong mạng LAN nội bộ (Wi-Fi/Ethernet thông thường)**
```bash
python main.py --name Bob --broadcast-ip 255.255.255.255
```
*(Hoặc dùng địa chỉ broadcast của lớp mạng LAN, ví dụ `192.168.1.255`)*

**Trường hợp 3: Chạy thử nghiệm 2 người dùng trên cùng 1 máy tính**
Mở 2 cửa sổ Terminal khác nhau và dùng khác `--tcp-port` (lưu ý cùng `--udp-port`):
- Terminal 1:
  ```bash
  python main.py --name User1 --tcp-port 5001 --broadcast-ip 255.255.255.255
  ```
- Terminal 2:
  ```bash
  python main.py --name User2 --tcp-port 5002 --broadcast-ip 255.255.255.255
  ```

---

### 2. Các lệnh tương tác trong ứng dụng

Sau khi khởi động thành công, bạn có thể nhập trực tiếp các lệnh sau tại dấu nhắc `>`:

| Lệnh | Cú pháp | Chức năng |
| :--- | :--- | :--- |
| **Xem danh sách Peer** | `/list` | Hiển thị danh sách các máy đang online kèm IP, Port, trạng thái và số tin nhắn chưa đọc. |
| **Mở cuộc trò chuyện** | `/chat <tên \| số_thứ_tự>` | Kết nối và bắt đầu chat với một peer (nhập tên hoặc số thứ tự từ lệnh `/list`). |
| **Gửi tin nhắn** | `<nội dung tin nhắn>` | Gõ trực tiếp văn bản (không có dấu `/` ở đầu) và nhấn `Enter` để gửi tới peer đang chat. |
| **Gửi tập tin** | `/send <đường_dẫn_file>` | Gửi file cho peer đang mở chat. Nếu đường dẫn có khoảng trắng, bọc trong dấu ngoặc kép `"..."`. |
| **Đổi trạng thái** | `/status <online \| away>` | Cập nhật trạng thái của bản thân và thông báo tới các peer khác. |
| **Rời cuộc trò chuyện** | `/leave` | Đóng kết nối chat hiện tại. |
| **Trợ giúp** | `/help` | Hiển thị danh sách tất cả các lệnh hỗ trợ. |
| **Thoát chương trình** | `/quit` (hoặc `Ctrl + C`) | Gửi thông báo rời mạng (`BYE`), đóng toàn bộ socket và thoát ứng dụng. |

#### Ví dụ một phiên làm việc:
```text
> /list
1. Bob  26.10.20.31:5000  online
> /chat 1
Connected to Bob at 26.10.20.31:5000
> Xin chào Bob!
[You -> Bob] Xin chào Bob!
> /send "C:\Users\Alice\Documents\baocao.pdf"
Sending baocao.pdf: 100%
File sent to Bob: baocao.pdf
> /status away
Status is now away
> /quit
Goodbye.
```

---

## Tóm tắt giao thức truyền thông (Protocol)

- **UDP Discovery (Port 9999):**
  - Quảng bá hiện diện định kỳ mỗi 3 giây: `HELLO|<name>|<tcp_port>|<status>|`
  - Thông báo rời mạng: `BYE|<name>|<tcp_port>|`
- **TCP Chat & File Transfer (Port 5000):**
  - Gói tin bắt tay (Handshake): `HI|<name>|<tcp_port>|<CHAT|FILE>|`
  - Gửi tin nhắn: `MSG|<độ_dài_byte>|<nội_dung_utf8>`
  - Đóng phiên chat: `BYE|`
  - Gửi tập tin: `FILE|<tên_file>|<kích_thước_byte>|<dữ_liệu_nhị_phân>`
