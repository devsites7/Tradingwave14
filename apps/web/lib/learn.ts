/* Learning Academy: general education only. Not research, not a recommendation, not investment advice. */
export interface Article { slug: string; title: string; category: string; minutes: number; summary: string; body: { h?: string; p: string }[] }

export const ARTICLES: Article[] = [
  {
    slug: "reading-rsi", title: "What RSI actually measures", category: "Technical analysis", minutes: 4,
    summary: "The Relative Strength Index compares the size of recent up-moves with recent down-moves. Here is how it is calculated and where it misleads.",
    body: [
      { p: "The Relative Strength Index (RSI), introduced by J. Welles Wilder in 1978, is a momentum oscillator bounded between 0 and 100. Over a look-back window (14 bars by default) it averages the gains on up-bars and the losses on down-bars using Wilder's smoothing, then expresses the ratio as RSI = 100 − 100 / (1 + average gain / average loss)." },
      { h: "Common readings", p: "Readings above 70 are conventionally called overbought and below 30 oversold. These are descriptions of recent momentum, not forecasts: in a strong trend RSI can stay above 70 or below 30 for a long time." },
      { h: "Where it misleads", p: "RSI ignores volume and gaps, depends heavily on the chosen period, and its thresholds behave differently across instruments and timeframes. Test any RSI rule on the instrument and timeframe you intend to trade, including costs, before relying on it." },
      { h: "On TradingWave", p: "Markets in Motion draws RSI(14) in its own pane, computed by TradingWave from the same bars the chart shows. In the Strategy Builder RSI is available as an operand, so a rule such as \"RSI(14) crosses above 30\" can be backtested end to end." },
    ],
  },
  {
    slug: "macd-explained", title: "MACD: trend and momentum in one indicator", category: "Technical analysis", minutes: 4,
    summary: "MACD is the gap between two exponential moving averages, with a signal line and histogram on top. What each part tells you.",
    body: [
      { p: "Moving Average Convergence Divergence (MACD), developed by Gerald Appel, subtracts a slow exponential moving average (26 periods by default) from a fast one (12). A 9-period EMA of that difference is the signal line, and the histogram is MACD minus the signal line." },
      { h: "Reading it", p: "MACD above zero means the fast average is above the slow one, which describes an uptrend in the look-back window. Crossovers of MACD and its signal line are often used as entry or exit triggers, and the histogram shows whether that gap is widening or narrowing." },
      { h: "Limitations", p: "Because it is built from moving averages, MACD lags price and produces frequent false crossovers in sideways markets. Its values are in price units, so they are not comparable across instruments." },
    ],
  },
  {
    slug: "supertrend-and-atr", title: "Supertrend and the role of ATR", category: "Technical analysis", minutes: 3,
    summary: "Supertrend is a trailing line set a multiple of Average True Range away from price. Why traders use it as a stop and where it lags.",
    body: [
      { p: "Supertrend places a band a chosen multiple (commonly 3) of the Average True Range (ATR, commonly 10 periods) above or below the bar's median price. While price closes above the lower band, the indicator stays in an up state; a close below flips it." },
      { h: "Use and limits", p: "Because the line only moves in the trend's direction, many traders use it as a trailing stop. In range-bound markets it flips often, and every flip in a backtest should be charged realistic brokerage, taxes and slippage." },
    ],
  },
  {
    slug: "vwap-basics", title: "VWAP: the day's volume-weighted average price", category: "Market structure", minutes: 3,
    summary: "VWAP resets each session and weights every price by the volume traded at it. Why it needs real volume and how it is used.",
    body: [
      { p: "Volume-Weighted Average Price sums price × volume over the session and divides by total volume. It resets at the start of each trading day, so it is most meaningful on intraday charts." },
      { h: "Needs real volume", p: "VWAP is undefined without traded volume. Indices and FX reference rates have no traded volume of their own, so TradingWave omits VWAP for them instead of approximating it." },
    ],
  },
  {
    slug: "position-sizing", title: "Position sizing: risk per trade before return per trade", category: "Risk management", minutes: 5,
    summary: "How fixed-fractional sizing works, why stop distance drives quantity, and how drawdowns compound.",
    body: [
      { p: "Fixed-fractional sizing risks the same fraction of capital on each trade. If you risk 1% of ₹5,00,000 (₹5,000) and your stop is ₹25 below entry, the quantity is ₹5,000 ÷ ₹25 = 200 shares, before rounding to lot size and adding costs." },
      { h: "Drawdowns compound", p: "Losses need larger gains to recover: a 20% drawdown needs a 25% gain to get back to the start, and a 50% drawdown needs 100%. Smaller risk per trade keeps a losing streak survivable." },
      { h: "Costs and gaps", p: "A stop is not a guarantee: prices can gap through it, especially overnight and around results. Brokerage, STT, exchange charges, GST and stamp duty also reduce every trade's result; TradingWave's backtester models Indian charges for this reason." },
    ],
  },
  {
    slug: "options-basics", title: "Options basics: calls, puts and the Greeks", category: "Derivatives education", minutes: 6,
    summary: "What a call and a put give you, how premium is made up, and what delta, gamma, theta and vega describe.",
    body: [
      { p: "A call option gives the buyer the right, but not the obligation, to buy the underlying at the strike price; a put gives the right to sell. Index options on NSE are European-style and cash-settled, so they can only be exercised at expiry and settle in cash." },
      { h: "Premium", p: "An option's premium is its intrinsic value (how far it is in the money) plus time value, which reflects time to expiry and expected volatility. Time value decays towards zero at expiry." },
      { h: "The Greeks", p: "Delta is the premium's sensitivity to a move in the underlying; gamma is how fast delta changes; theta is the daily time decay; vega is sensitivity to implied volatility. Sellers of options receive premium but can face losses far larger than that premium." },
      { h: "Risk", p: "SEBI's studies of individual traders in equity F&O have found that a large majority of them incurred net losses. Understand the product, the margin requirement and the worst case before trading derivatives." },
    ],
  },
  {
    slug: "backtesting-pitfalls", title: "Five ways a backtest can lie", category: "Algorithmic trading", minutes: 5,
    summary: "Look-ahead bias, overfitting, survivorship, ignored costs and unrealistic fills — and how TradingWave guards against each.",
    body: [
      { h: "1. Look-ahead bias", p: "Using information that was not available at the time, such as a bar's close to trade at that same bar's open. TradingWave's indicators are causal: a value at bar i uses only bars up to i, and this is tested." },
      { h: "2. Overfitting", p: "Tuning parameters until the past looks perfect. Prefer few parameters, check nearby parameter values, and test on data you did not tune on." },
      { h: "3. Survivorship bias", p: "Testing only on instruments that still exist today ignores those that were delisted or dropped from an index." },
      { h: "4. Ignored costs", p: "Brokerage, STT, exchange transaction charges, SEBI fees, GST and stamp duty can turn a marginal edge negative, especially for frequent intraday strategies." },
      { h: "5. Unrealistic fills", p: "Assuming every order fills at the exact price you wanted. Add slippage, and remember liquidity differs across instruments and times of day. Past performance, simulated or real, does not guarantee future results." },
    ],
  },
  {
    slug: "market-sessions", title: "Market hours across the world, in IST", category: "Global markets", minutes: 3,
    summary: "When NSE, MCX, Wall Street, London and Asian exchanges trade, and why daylight-saving time moves some of them.",
    body: [
      { p: "NSE and BSE equities trade 09:15–15:30 IST on weekdays, after a pre-open session from 09:00. MCX runs from 09:00 until 23:30 IST while the US is on daylight-saving time and until 23:55 IST otherwise." },
      { h: "Global sessions", p: "NYSE and Nasdaq trade 09:30–16:00 New York time, which is 19:00–01:30 IST while the US observes daylight-saving time and 20:00–02:30 IST in US standard time. London trades 08:00–16:30 UK time; Tokyo, Hong Kong and Shanghai trade in Asian mornings and afternoons with a lunch break." },
      { h: "Live status", p: "The Global Market Overview on TradingWave shows each exchange's current state from its published regular hours and, where loaded, its official holiday list." },
    ],
  },
];

export const article = (slug: string) => ARTICLES.find((a) => a.slug === slug);
