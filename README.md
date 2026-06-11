# tw-stock-advisor

台股 **AI 決策輔助系統**（參考 MUKI 的文章，決策 LLM 用 **Claude** 取代 Codex）。

> 定位：AI 研究員 + 交易助理。AI 負責讀盤、依策略選股、寫出理由與風險，
> **不自動下單**——最後是否送單由人決定（human-in-the-loop）。

## 架構

```
公開行情/Shioaji → 策略選擇 → TradingAdvisor 產生提案 → Pydantic 驗證 + 風控 → 真人批准 → 手動下單與記帳
```

| 層級 | 技術 |
|---|---|
| 後端 | Python 3.12 + FastAPI |
| 前端 | Vue 3 + Vite + TypeScript |
| 資料 | SQLite |
| 驗證 | Pydantic v2 |
| 行情 | 永豐 Shioaji（未接前用合成行情） |
| 決策 | Anthropic Claude（tool use + prompt caching） |

## 安裝

```bash
uv sync                 # 安裝依賴（會用 Python 3.12）
cp .env.example .env    # 填入金鑰（.env 已被 git 忽略）
```

## 啟動畫面（Vue 前端 + FastAPI 後端）

需開兩個終端機。預設用合成行情 + Stub 決策，**無需任何金鑰即可看到完整畫面**。

```bash
# 終端機 1：後端 API
uv run uvicorn app.main:app --reload --port 8000

# 終端機 2：前端（首次先 npm install）
cd frontend && npm install && npm run dev
```

開瀏覽器 → http://localhost:5173

流程：輸入代號 → 選策略 → 產生提案 → 看行情/提案/風控 → 批准或婉拒 → 持倉損益表更新。
勾「用 Claude 決策」且已設 `ANTHROPIC_API_KEY` 時，提案會改由真正的 Claude 產生。

### 接真實行情（永豐 Shioaji）

在 `.env` 填入 `SHIOAJI_API_KEY` / `SHIOAJI_SECRET_KEY`（到
https://www.sinotrade.com.tw/newweb/PythonAPIKey/ 申請，先只勾 Market/Data 權限即可），
重啟後端即自動改用真實行情。沒填、或登入失敗時會**自動回退合成行情**，服務不會中斷。
目前狀態可打 `GET /api/status` 查看（`data_source` 為 `shioaji` 或 `synthetic`）。

## 測試

```bash
uv run pytest -m "not smoke"   # 一般單元測試，不需金鑰、不燒 token
uv run pytest -m smoke         # 需 ANTHROPIC_API_KEY，會實際呼叫 Claude
```

## 目前進度

- [x] **Phase 0** 專案地基、依賴、環境驗證
- [x] **Phase 1** 資料模型、FIFO 損益（含手續費/稅）、風控引擎 + 測試
- [x] **Phase 2** 決策層 `TradingAdvisor`（Stub + Claude tool use/caching）、5 種策略 + 流程測試
- [x] **畫面** Vue 前端 + FastAPI 端點（選策略→提案→批准→損益）
- [x] **Phase 4** 回測引擎 + K 線/權益曲線圖表
- [x] **Phase 3** 行情層 `ShioajiProvider`（接真實永豐行情，無金鑰自動回退合成）
- [ ] **Phase 5** 模擬/真實下單（需電子憑證 CA，維持人工批准）
- [ ] **Phase 5** 模擬/真實下單（需電子憑證 CA，維持人工批准）

## 設計重點

- **介面抽象**：`TradingAdvisor`（決策）與後續 `MarketDataProvider`（行情）皆抽象化，
  換模型或換券商只改一小塊。
- **測試不燒錢**：`StubAdvisor` 回固定提案，整條「決策→風控→記帳」流程可離線驗證。
- **成本控制**：預設用 Haiku 模型；策略提示詞走 prompt caching，回測重複呼叫省 token。
- **金融安全**：全程人工批准；金鑰只放 `.env`，絕不進版控。
