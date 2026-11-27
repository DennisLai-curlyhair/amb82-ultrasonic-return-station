# 有借有還：AMB82-MINI 超音波智慧借還提醒站

版本：0.2.0-return-station。作業三獨立專案，不修改作業一、二的程式或資料。

利用固定朝下的 HC-SR04，判斷指定放置區的盒子是否被取走／放回，顯示離開時間及逾時提醒。這是位置占用監測，不辨識物品或人員身分。沒有攝影機、NPU 或馬達需求。

## 先看這兩份文件

- [韌體與燒錄說明](firmware/README.md)／[燒錄準備紀錄](validation/flash-readiness.json)

- [接線與操作手冊](docs/接線與測試操作手冊.html)（也提供同名 PDF）
- [完整測試流程](docs/測試流程.md)／[接線圖](docs/wiring.svg)／[放置示意](docs/mounting.svg)
- [USB 完整麵包板接線圖](docs/usb-breadboard-wiring.svg)／[列印版](docs/USB供電完整麵包板接線圖.html)（含電腦、開發板與插孔，同名 PDF、PNG）
- [USB 供電完整電路圖](docs/complete-usb-circuit.svg)／[可列印版](docs/USB供電完整電路圖.html)（同名 PDF、PNG）
- [麵包板孔位接線圖](docs/breadboard-wiring.svg)／[可列印版](docs/麵包板接線示意圖.html)（同名 PDF、PNG）
- [硬體實測紀錄表](docs/test-results-template.csv)

**0.2.0 已編譯、測試並燒錄成功，使用者已回報重置。已有實際取走、放回及逾時紀錄；量尺精度與完整成功率驗收仍待補齊。** 自動測試使用合成距離與隔離資料庫；不得當成真實量測結果。GitHub 與示範影片連結見文末。

## 接線版本先確認

新增 [3.3V 直連版說明](docs/3.3V直連版說明.md)／[四條線接線圖](docs/direct-3v3-wiring.svg)（同名 PNG、PDF：3.3V直連版接線圖）。

| 接線版本 | 模組供電 | Echo 接法 | 適用條件 |
| --- | --- | --- | --- |
| 原 5V 分壓版 | V_USB 5V | 經 2.2kΩ／3.3kΩ 分壓 | 已確認的 5V 模組 |
| HW-DIRECT-3V3-01 | VDD_3.3 3.3V | 直接接 GPIO 1 | 模組明確支援 3.3V 供電與 3.3V Echo |

目前僅收到型號「HC-SR04」，未確認確切硬體版本。課堂 PPT 第三頁採 3.3V 直連，但不能據此推定每個 HC-SR04 都適用。切換直連版須改供電腳，不可只拆掉電阻仍接 5V。兩版沿用同一份韌體。

## 原 5V 分壓版：環境與接線

- AMB82-MINI（RTL8735B）、一般 5V HC-SR04、UART USB、麵包板、杜邦線、R1=2.2kΩ、R2=3.3kΩ、固定支架、平頂盒子。
- GPIO 2 = D2/PF7，連 Trig；GPIO 1 = D1/PF6，連分壓後的 Echo 節點。數字是程式腳位，不是排針的實體第幾腳。
- 唯一電源：電腦 USB → AMB82-MINI 的 UART Micro USB；由 V_USB → 麵包板 ＋軌 → HC-SR04 VCC，板上 GND → −軌 → 模組 GND。
- HC-SR04 VCC → V_USB 5V，GND → GND；Echo → R1 → D1；D1 → R2 → GND。名義 5V 降為約 3.0V。切勿將 5V Echo 直接接 GPIO。
- 教學的 1kΩ／2kΩ 分壓名義為 3.33V；本版選 2.2kΩ／3.3kΩ 保留電壓餘裕。以你實際模組規格為準；接線前斷電，確認模組 VCC 腳順序。
- 若共用作業二的開發板，先移除占用 D1、D2 的 HX711 接線。作業三韌體會替換板上程式；原有作業二的檔案與資料庫不變。
- 不需要 OTG USB。UART 序列埠需 115200；不要同時開 Arduino Serial Monitor 與本系統占用同一 COM。

## 安裝與啟動（Windows）

需 Python 3.10+、Chrome 或 Edge。首次在此資料夾執行：

```powershell
powershell -ExecutionPolicy Bypass -File .\Setup.ps1
```

Setup 會建立本專案 .venv，只安裝 pyserial 3.5，不更改其他專案環境。可用 -PythonPath 指定 python.exe。

```powershell
powershell -ExecutionPolicy Bypass -File .\Start.ps1 -SerialPort COM4
```

COM4 是範例，請改成裝置管理員的實際 COM。也可雙擊 Start.cmd，自動選擇唯一的非 COM1 序列埠；多個埠時會提示，不猜測。網站：http://localhost:8090。

無硬體時只看介面：`Start.ps1 -Offline`，不會製造假資料。停止用 Stop.cmd。啟動後需保持服務視窗開啟；USB 失聯後會每 2 秒嘗試重連。此網址是本機服務，不是雲端網站。

## 韌體編譯與燒錄

Arduino IDE：安裝 Realtek AmebaPro2 4.1.0，選 AMB82-MINI，開啟 firmware/ReturnStation/ReturnStation.ino。只用內建 Arduino GPIO、Serial 與 pulseIn，無外加感測器函式庫。

Windows 腳本支援 Arduino CLI 工具目錄，內含 cli/arduino-cli.exe、arduino-data/（已裝 SDK）、downloads/；可明確指定 -ToolsRoot。這台電腦自動沿用作業一的既有 SDK，不修改 SDK 檔案。

```powershell
powershell -ExecutionPolicy Bypass -File .\Build.ps1
# 確認切換專案、接線正確，並手動進入 BOOT 模式後才執行：
powershell -ExecutionPolicy Bypass -File .\Build.ps1 -Upload -SerialPort COM4
```

燒錄會取代開發板目前程式。完成後按 RESET，再啟動網站。韌體只需 flash_ntz.bin，不使用作業二的鳥類 NN 模型；不要把鳥類程式的模型當成此作業依賴。

## 日常操作

1. 支架固定，感測器朝下約 30 cm，放置區清空。
2. 網頁按「設定空位距離」，等「空位設定完成」。20 筆讀值跨度不超過 2 cm，範圍 10–100 cm；最多等 10 秒。
3. 放盒子：比空位近至少 5 cm，最近 12 筆中至少 9 筆支持在位、且當筆也符合時確認在位，綠燈亮。
4. 拿走：回到空位 ±2 cm，最近 12 筆中至少 9 筆支持空位、且當筆也符合後記取走、藍燈亮並計時。
5. 超過提醒時間（預設 10 秒）藍燈快閃，網頁顯示未放回。
6. 放回：記錄離開時長，回到綠燈。首次確認位置不算一次取放。
7. 連續 5 次無效回波時標異常、藍燈慢閃；若正在借還，該段標為中斷。恢復後重新建立起始狀態，不補猜中斷期間操作。

每 100 ms 觸發一次，Echo 最長等待 30 ms。判斷使用最近 12 筆原始讀值的 9 票共識；無效讀值不投票。畫面的濾波距離取此窗口內最新 5 筆有效值的中位數。過渡距離保留等待，不把短暫手掌或無回波直接當成借還。長時間手部遮擋、太矮物品、斜面或吸音材質仍可能誤判。

## 紀錄、時間與版本

SQLite 位於 data/events.sqlite3，主機接收到合法事件後先交易提交，再回 ACK；以開機碼＋事件序號去重。板端保留 32 筆未確認事件，超過會覆寫，斷電也會消失；不保證離線零遺失。

網頁的日期及時間為電腦接收時間（UTC+8），不是精確物理動作時間。離開時長由板端確認取走／放回的 millis 差計算。電腦延遲與最近 12 筆的共識判斷會影響事件與實際動作間的差。頁面最多顯示所選接收日期 300 筆，統計包含該日期全部事件。

停止服務後複製 data 資料夾備份。不要只複製運行中的 SQLite 主檔而漏掉 WAL。資料、教學投影片、PDF、套件環境與編譯暫存不提交 Git。GitHub 尚待建立 Repo，無自動公開或上傳。

## 專案結構

- firmware/ReturnStation：超音波讀取、可測試的判斷核心、LED、串列協定。
- app/server.py：USB 串列橋接、HTTP 網頁與 SQLite 留存。
- app/static：網頁原始碼。
- docs：接線、操作、測試、AI 協作與實測表格。
- tests：核心 C++、Python HTTP／資料測試及瀏覽器測試。
- validation：本機實際執行的軟體驗證結果。

## 參考

- 課堂提供：1126超音波模組教學PPT (1).pptx（本地保留，不上傳）。
- Realtek 官方範例： https://www.amebaiot.com.cn/zh/amebapro2-arduino-gpio-ultrasonic/
- 本機 SDK 4.1.0：variants/ameba_amb82-mini/variant.cpp、variant.h，libraries/GPIO/examples/MeasureDistance_HCSR04_Ultrasonic。
- HC-SR04 5V 規格： https://www.sparkfun.com/ultrasonic-distance-sensor-hc-sr04.html

## 專案與示範影片

- GitHub：https://github.com/DennisLai-curlyhair/amb82-ultrasonic-return-station
- YouTube：https://youtu.be/Cz3JztaFFxo
- 實作報告另存於本地 reports/；不放入程式倉庫。
