// 與 FastAPI 後端溝通的薄封裝。dev 時透過 Vite proxy 轉到 :8000。

export interface Strategy {
  key: string
  label: string
}

export interface SymbolInfo {
  symbol: string
  name: string
}

export interface TradeMarker {
  date: string
  action: 'buy' | 'sell'
}

export interface Candle {
  date: string
  open: number
  high: number
  low: number
  close: number
  sma10?: number | null
  sma20?: number | null
}

export interface MarketSnapshot {
  symbol: string
  name: string
  is_etf: boolean
  current_price: number
  change_pct: number
  candles: Candle[]
}

export interface Proposal {
  symbol: string
  action: 'buy' | 'sell' | 'hold'
  price: number
  quantity: number
  confidence: number
  reason: string
  risk: string
  strategy: string
}

export interface RiskResult {
  approved: boolean
  message: string
}

export interface ProposeResult {
  market: MarketSnapshot
  proposal: Proposal
  risk: RiskResult
  used_claude: boolean
  source: 'shioaji' | 'synthetic'
}

export interface Status {
  data_source: 'shioaji' | 'synthetic'
  claude_available: boolean
  simulation: boolean
}

export interface PortfolioRow {
  symbol: string
  name: string
  open_shares: number
  avg_cost: number
  current_price: number
  change_pct: number
  realized_pnl: number
  unrealized_pnl: number
  return_pct: number
}

export interface DecisionRecord {
  ts: string
  symbol: string
  name: string
  action: 'buy' | 'sell' | 'hold'
  price: number
  quantity: number
  approved: boolean
}

async function http<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    const detail = body?.detail
    // FastAPI 驗證錯誤（422）的 detail 是陣列，逐筆取訊息
    const message = Array.isArray(detail)
      ? detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join('；')
      : detail
    throw new Error(message || `請求失敗：${res.status}`)
  }
  return res.json() as Promise<T>
}

export const getStatus = () => http<Status>('/api/status')

export const getStrategies = () => http<Strategy[]>('/api/strategies')

export const getSymbols = () => http<SymbolInfo[]>('/api/symbols')

export const getDecisions = () => http<{ decisions: DecisionRecord[] }>('/api/decisions')

export const propose = (body: { symbol: string; strategy: string; use_claude: boolean }) =>
  http<ProposeResult>('/api/propose', { method: 'POST', body: JSON.stringify(body) })

export const decide = (body: {
  symbol: string
  action: string
  price: number
  quantity: number
  is_etf: boolean
  approved: boolean
}) => http<{ recorded: boolean; message: string; portfolio: PortfolioRow[]; decisions: DecisionRecord[] }>('/api/decision', {
  method: 'POST',
  body: JSON.stringify(body),
})

export const getPortfolio = () =>
  http<{ portfolio: PortfolioRow[] }>('/api/portfolio')

export interface EquityPoint {
  date: string
  equity: number
}

export interface BacktestFill {
  date: string
  action: 'buy' | 'sell'
  price: number
  shares: number
}

export interface BacktestResult {
  symbol: string
  name: string
  strategy: string
  days: number
  initial_equity: number
  final_equity: number
  total_return: number
  trades: number
  win_rate: number
  expectancy: number
  max_drawdown: number
  buy_hold_return: number
  equity_curve: EquityPoint[]
  buy_hold_curve: EquityPoint[]
  candles: Candle[]
  fills: BacktestFill[]
  used_claude: boolean
  source: 'shioaji' | 'synthetic'
}

export const backtest = (body: {
  symbol: string
  strategy: string
  days: number
  use_claude: boolean
}) => http<BacktestResult>('/api/backtest', { method: 'POST', body: JSON.stringify(body) })
