# Fiber Network Node (`fnn v0.10.1`) for Railway

Ready-to-deploy **Nervos Fiber Network Testnet Node** configured for **Railway** with persistent volume support.

## Deploy on Railway (3 steps)

1. **New Project** $\rightarrow$ **Deploy from GitHub repo** $\rightarrow$ select `vantuann205/fiber-node-railway`.
2. **Add Persistent Volume** (bắt buộc để giữ khóa ví & trạng thái kênh):
   - Service $\rightarrow$ **Settings / Volumes** $\rightarrow$ **Add Volume** $\rightarrow$ Mount Path: **`/data`**
3. **Environment Variables** (tùy chọn):
   - `FIBER_ANNOUNCED_NODE_NAME`: `bidlock-fiber-node`
   - `FIBER_SECRET_KEY_PASSWORD`: mật khẩu mã hóa key (hoặc để trống)
   - `CKB_RPC_URL`: mặc định `https://testnet.ckbapp.dev/`
4. **Networking:**
   - **Nội bộ (Khuyên dùng cho Backend BidLock cùng Railway Project):** dùng `http://<service-name>.railway.internal:8227` (không expose RPC port `8227` ra public).
   - **P2P (Nếu muốn node khác kết nối vào):** **Settings $\rightarrow$ Networking $\rightarrow$ TCP Proxy** $\rightarrow$ nhập port **`8228`**.
