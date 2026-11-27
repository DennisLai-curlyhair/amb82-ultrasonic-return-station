# 作業三韌體與燒錄

主程式：[ReturnStation/ReturnStation.ino](ReturnStation/ReturnStation.ino)。

## 接線與程式一致性

- Trig：Arduino GPIO 2＝D2／PF7，OUTPUT。
- Echo：Arduino GPIO 1＝D1／PF6，INPUT。
- 直連方案：模組須已確認支援 3.3V 供電及 Echo，VCC 接 VDD_3.3／VDD33。實際 HC-SR04 版本尚待確認。
- 5V 方案：VCC 接 V_USB，Echo 經 2.2kΩ／3.3kΩ 分壓。
- 兩方案共用韌體。供電電壓由實體接線決定，軟體不能選擇或驗證 VCC。

0.2.0 修正漏回波重置全部進度的問題：12 筆窗口需要 9 筆支持同一狀態；孤立無效回波不清空窗口。連續 5 次無效或整段有效率太低仍會中斷追蹤。新增票數、等待原因與確認狀態回報。

## 已實作功能

每 100ms 量距、即時回傳原始與濾波距離、空位校正、最近 12 筆至少 9 票的狀態判斷、取走／放回計時、逾時 LED 提醒、無回波異常、事件 ACK 與板端 32 筆快取。電腦端提供 localhost:8090 網頁及 SQLite 紀錄。

0.1.0 已於 2026-11-27 經 COM4 燒錄並啟動；0.2.0 修正版亦已成功燒錄，使用者已回報 RESET；驗證紀錄見 validation/upload-0.2.0-20261127.txt。

## 編譯與燒錄順序

在專案根目錄執行。以本機 Arduino CLI、Realtek AmebaPro2 4.1.0 編譯 AMB82-MINI：

```powershell
powershell -ExecutionPolicy Bypass -File .\Build.ps1
```

1. 關閉占用板子 COM 埠的程式，包括作業二監控或 Serial Monitor。
2. 使用 UART USB 連接開發板，按住 BOOT 再按 RESET 進燒錄模式。
3. 埠號以裝置管理員為準，COM4 只是範例：

```powershell
powershell -ExecutionPolicy Bypass -File .\Build.ps1 -Upload -SerialPort COM4
```

4. 確認輸出 upload success，按 RESET。
5. 使用已確認的接線方案接感測器；改線時斷電。只燒錄板子不需要先接感測器。
6. 開網站：

```powershell
powershell -ExecutionPolicy Bypass -File .\Start.ps1 -SerialPort COM4
```

網址 http://localhost:8090；先確認原始距離有更新，再清空放置區並按「設定空位距離」。

建置輸出位於 build/flash_ntz.bin；這個任務不需要另外上傳 NN 模型。驗證資料見 validation/flash-readiness.json。軟體完成與編譯成功不等於感測器電壓相容性或量距實測已完成。

### 上傳工具相容性修正

Arduino CLI 的 upload 檔案探索無法辨識 Realtek 固定名稱 flash_ntz.bin。Build.ps1 已改用 SDK platform.txt 同一條官方 image_windows.exe 上傳流程，並先核對 vendor 暫存映像與本專案 build/flash_ntz.bin 的 SHA256 相同；仍需 exit code 0 與 upload success 才判定成功。
