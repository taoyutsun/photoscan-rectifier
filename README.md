# PhotoScan Rectifier

繁體中文名稱：照片掃描校正器

PhotoScan Rectifier 是一個 Windows 本機可攜式小工具，用來批次校正手機拍攝的照片掃描影像。它可以自動偵測照片中的頁面、文件、投影幕或螢幕區域，進行透視校正與基本影像增強，最後匯出為圖片或合併成 PDF。

本工具特別適合處理研討會投影片照片，也可用於課程投影幕、紙本文件、合約、表單、收據、白板、黑板、公告、海報、書本頁面與展示螢幕照片。

[English README](README.en.md)

## 特色

- 完全本機處理，不上傳照片
- 不需要 API key，不依賴付費或雲端服務
- 支援多張圖片與整個資料夾拖放匯入
- 支援 JPG、JPEG、PNG、WEBP
- 自動修正 EXIF 方向
- 依檔名或 EXIF 拍攝時間排序
- 批次自動偵測頁面 / 文件區域邊界
- 自動透視校正與裁切
- 手動四角與四邊控制點修正
- 批次影像增強與濾鏡 preset
- 匯出 JPG / PNG 圖片
- 合併匯出 PDF
- 儲存與載入 `.psrproj` 專案檔

## 隱私與本機處理

PhotoScan Rectifier 不會把照片傳到雲端，也不使用任何需要 API key 的服務。圖片讀取、邊界偵測、透視校正、影像增強、PDF 產生都在本機完成。

程式不寫入 Windows registry。開發版會使用專案內 `.venv`，縮圖快取使用系統暫存資料夾。

## 下載與執行

### 使用 portable exe

若 GitHub Releases 已提供 Windows 版，下載 `PhotoScan Rectifier.exe` 後直接執行即可，不需要安裝。

### 從原始碼執行

需求：

- Windows 10 / Windows 11
- Python 3.10+

在專案資料夾執行：

```powershell
.\run_dev.bat
```

`run_dev.bat` 會建立本機 `.venv`、安裝相依套件，並啟動 GUI。

手動執行方式：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## 使用方式

1. 開啟 PhotoScan Rectifier。
2. 拖入多張圖片或整個資料夾，也可以按「加入圖片」或「加入資料夾」。
3. 選擇使用情境，例如「投影片 / 投影幕」、「紙本文件」、「白板 / 黑板」或「海報 / 公告」。
4. 按「批次自動偵測全部頁」。
5. 從左側縮圖查看狀態：
   - 綠色：自動偵測成功
   - 黃色：建議檢查
   - 紅色：需要手動修正
   - 灰色：尚未偵測
6. 點選需要檢查的頁面，在「原始照片」預覽中調整控制點。
7. 黃色控制點可調整四個角，青色控制點可平移整條邊。
8. 切換到「校正後照片」確認結果。
9. 必要時套用目前角點或影像設定到選取頁、後續頁或全部頁。
10. 選擇匯出格式、頁面比例與輸出寬度。
11. 按「匯出」，選擇輸出資料夾。

## 匯出

支援：

- 批次匯出校正後圖片：JPG / PNG
- 合併匯出 PDF：每張校正後圖片一頁
- 同時匯出圖片與 PDF

預設檔名：

- 圖片：`page_001.jpg`、`page_002.jpg`
- PDF：`photoscan_rectifier_output.pdf`

若使用情境選擇「投影片 / 投影幕」，檔名前綴會建議使用 `slide`。

## 專案檔

可儲存為 `.psrproj`，方便大量照片處理到一半時下次繼續。

專案檔會記錄：

- 原始圖片路徑
- 頁面順序
- 每張圖片的四角座標
- 偵測信心分數與狀態
- 使用情境 preset
- 影像增強設定
- 匯出設定

專案檔不會複製原始照片。若原始圖片被移動或刪除，重新開啟專案時會提示路徑失效。

## 快捷鍵

| 快捷鍵 | 功能 |
| --- | --- |
| `A` | 自動偵測目前頁 |
| `B` | 批次自動偵測全部頁 |
| `Left` / `Right` | 上一張 / 下一張 |
| `Ctrl+S` | 儲存專案 |
| `Ctrl+O` | 開啟專案 |
| `Ctrl+E` | 匯出 |
| `Delete` | 刪除目前頁 |
| `R` | 重新偵測目前頁 |
| `Space` | 切換原圖 / 校正後圖 |
| `Ctrl++` | 放大 |
| `Ctrl+-` | 縮小 |
| `Ctrl+0` | 適合視窗 |

## 已知限制

- 自動偵測使用傳統 OpenCV 影像處理，不使用 AI 模型。極暗、強反光、背景複雜或邊界不清楚時，可能需要手動修正。
- 手動修正需在「原始照片」模式操作，再切換到「校正後照片」檢查。

## 作者

PhotoScan Rectifier 由 Arthur Tao 設計與維護。

- 亞瑟 ASK 部落格：https://taoyutsun.blogspot.com/
- Facebook：https://facebook.com/arthurtaoyutsun
- 原始碼：https://github.com/taoyutsun/photoscan-rectifier

## 授權

MIT License
